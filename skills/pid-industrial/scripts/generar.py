"""P&ID industrial (ISA-5.1 / ISO 10628) en DXF para AutoCAD, con listas de líneas, instrumentos y equipos.

Uso:  python generar.py pid.json salida.dxf [--png vista.png]
Coordenadas en mm sobre la hoja (los P&ID no van a escala). Ver SKILL.md para el formato.
Todos los equipos, válvulas e instrumentos son BLOQUES CON ATRIBUTOS (TAG, SERVICIO...), así que en AutoCAD
se pueden extraer con DATAEXTRACTION. Además se generan los CSV junto al DXF.
"""
import csv, json, math, os, re, sys
import ezdxf
from ezdxf.enums import TextEntityAlignment as TA

HOJAS = {"A3": (420, 297), "A2": (594, 420), "A1": (841, 594), "A0": (1189, 841)}

# ---------------------------------------------------------------- ISA-5.1: letras de identificación
PRIMERA = {"A": "análisis", "B": "llama/combustión", "C": "conductividad", "D": "densidad", "E": "tensión eléctrica",
           "F": "caudal", "G": "posición/calibre", "H": "manual", "I": "corriente eléctrica", "J": "potencia",
           "K": "tiempo", "L": "nivel", "M": "humedad", "N": "(a elección)", "O": "(a elección)", "P": "presión",
           "Q": "cantidad", "R": "radiación", "S": "velocidad/frecuencia", "T": "temperatura", "U": "multivariable",
           "V": "vibración", "W": "peso/fuerza", "X": "sin clasificar", "Y": "evento/estado", "Z": "posición/dimensión"}
MOD_PRIMERA = {"D": "diferencial", "F": "relación", "J": "barrido", "K": "tasa de cambio", "Q": "totalizador",
               "S": "de seguridad"}
SIGUIENTES = {"A": "alarma", "B": "(a elección)", "C": "controlador", "E": "elemento primario", "G": "visor",
              "I": "indicador", "K": "estación de control", "L": "luz piloto", "O": "orificio de restricción",
              "P": "punto de prueba", "R": "registrador", "S": "interruptor", "T": "transmisor", "U": "multifunción",
              "V": "válvula", "W": "termopozo", "X": "sin clasificar", "Y": "relé/convertidor/cálculo",
              "Z": "actuador/elemento final"}
MOD_FINAL = {"H": "alto", "L": "bajo", "M": "medio", "HH": "muy alto", "LL": "muy bajo"}
TAG_RE = re.compile(r"^([A-Z]{1,5})-?(\d{2,5}[A-Z]?)$")


def decodificar(letras):
    """Devuelve (descripción, errores) de un identificador ISA, p. ej. 'FIT' -> transmisor indicador de caudal."""
    errs = []
    if not letras or letras[0] not in PRIMERA:
        return "", [f"primera letra '{letras[:1]}' no válida"]
    var, resto = PRIMERA[letras[0]], letras[1:]
    antes, despues = [], []          # modificadores: "totalizador" va antes de "de <variable>", "diferencial" después
    if resto[:1] == "S" and resto[1:2] in ("V", "E"):            # PSV, TSE: seguridad
        antes.append("de seguridad"); resto = resto[1:]
    elif resto[:1] in ("D", "F", "J", "K", "Q") and len(resto) > 1:
        m = {"D": "diferencial", "F": "de relación", "J": "de barrido", "K": "de tasa de cambio", "Q": "totalizador"}[resto[0]]
        (despues if resto[0] in "DK" else antes).append(m); resto = resto[1:]
    fin = ""
    for k in ("HH", "LL", "H", "L", "M", "O", "C"):
        if resto.endswith(k) and len(resto) > len(k) and resto[-len(k) - 1] in ("S" if k in "OC" else "ASI"):
            fin = {**MOD_FINAL, "O": "abierto", "C": "cerrado"}[k]; resto = resto[:-len(k)]; break
    funcs = []
    for ch in resto:
        if ch in SIGUIENTES:
            funcs.append(SIGUIENTES[ch])
        else:
            errs.append(f"letra '{ch}' no válida en posición de función")
    funcs = funcs[::-1] or ["instrumento"]   # en español el sustantivo va primero
    if fin and funcs[0] in ("alarma", "luz piloto", "válvula"):
        fin = {"alto": "alta", "bajo": "baja", "medio": "media", "muy alto": "muy alta", "muy bajo": "muy baja",
               "abierto": "abierta", "cerrado": "cerrada"}[fin]
    de_var = " manual" if letras[0] == "H" else " de " + var
    desc = " ".join(funcs + antes) + de_var + "".join(" " + m for m in despues) + (" " + fin if fin else "")
    return desc[0].upper() + desc[1:], errs


# ---------------------------------------------------------------- geometría auxiliar
def plen(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def punto_en(pts, s):
    """Punto y dirección unitaria a la distancia s a lo largo de la polilínea."""
    for a, b in zip(pts, pts[1:]):
        L = math.dist(a, b)
        if s <= L or b == pts[-1]:
            t = 0 if L == 0 else min(max(s / L, 0), 1)
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        s -= L


def recortar(pts, huecos):
    """Divide la polilínea quitando los intervalos [s0, s1] (huecos de válvulas)."""
    total = plen(pts)
    cortes, cur = [], 0.0
    for s0, s1 in sorted(huecos):
        if s0 > cur:
            cortes.append((cur, s0))
        cur = max(cur, s1)
    if cur < total:
        cortes.append((cur, total))
    tramos = []
    for s0, s1 in cortes:
        tramo, acc = [punto_en(pts, s0)[0]], 0.0
        for a, b in zip(pts, pts[1:]):
            L = math.dist(a, b)
            if s0 < acc + L < s1:
                tramo.append(b)
            acc += L
        tramo.append(punto_en(pts, s1)[0])
        tramos.append(tramo)
    return tramos


class PID:
    def __init__(self, d):
        self.d = d
        self.doc = ezdxf.new("R2018", setup=True)
        self.doc.units = ezdxf.units.MM
        self.msp = self.doc.modelspace()
        self.boq = {}         # "TAG.boquilla" -> (x, y)
        self.inst_pts = {}    # tag -> (x, y, radio) de instrumentos y actuadores
        self.usados = set()
        self.errores, self.avisos = [], []
        self.filas_lineas, self.filas_inst, self.filas_eq = [], [], []
        doc = self.doc
        for n, c, lt in (("P-EQUIPOS", 7, "CONTINUOUS"), ("P-LINEAS-PPAL", 7, "CONTINUOUS"),
                         ("P-LINEAS-SEC", 8, "CONTINUOUS"), ("P-VALVULAS", 3, "CONTINUOUS"),
                         ("P-INSTRUMENTOS", 4, "CONTINUOUS"), ("P-SENAL-ELEC", 4, "DASHED"),
                         ("P-SENAL-NEUM", 4, "CONTINUOUS"), ("P-SENAL-SOFT", 4, "CONTINUOUS"),
                         ("P-TEXTOS", 7, "CONTINUOUS"), ("P-MARCO", 7, "CONTINUOUS")):
            doc.layers.add(n, color=c, linetype=lt)
        doc.styles.add("PID", font="arial.ttf")
        self.bloques()

    # ------------------------------------------------------------ texto
    def T(self, s, p, h=2.5, al=TA.MIDDLE_CENTER, lay="P-TEXTOS", rot=0):
        self.msp.add_text(s, height=h, rotation=rot, dxfattribs={"layer": lay, "style": "PID"}).set_placement(p, align=al)

    # ------------------------------------------------------------ bloques con atributos
    def bloques(self):
        nb = self.doc.blocks.new
        def att(b, tag, p, h=2.5, invisible=False, al=TA.MIDDLE_CENTER):
            a = b.add_attdef(tag, p, dxfattribs={"height": h, "style": "PID"})
            a.set_placement(p, align=al)
            if invisible:
                a.is_invisible = True
        # válvulas (largo 6 mm, centradas en el origen, eje X)
        b = nb("V_COMPUERTA"); b.add_lwpolyline([(-3, -2), (3, 2), (3, -2), (-3, 2)], close=True)
        b = nb("V_GLOBO"); b.add_lwpolyline([(-3, -2), (3, 2), (3, -2), (-3, 2)], close=True); b.add_circle((0, 0), 0.9)
        b.add_hatch(color=256).paths.add_edge_path().add_arc((0, 0), 0.9, 0, 360)
        b = nb("V_BOLA"); b.add_lwpolyline([(-3, -2), (3, 2), (3, -2), (-3, 2)], close=True); b.add_circle((0, 0), 1.3)
        b = nb("V_MARIPOSA"); b.add_line((-2, -2.5), (-2, 2.5)); b.add_line((2, -2.5), (2, 2.5))
        b.add_line((-1.5, -1.5), (1.5, 1.5)); b.add_circle((0, 0), 0.5)
        b = nb("V_RETENCION"); b.add_lwpolyline([(-3, -2), (3, 2), (3, -2), (-3, 2)], close=True)
        h = b.add_hatch(color=256); h.paths.add_polyline_path([(0, 0), (3, 2), (3, -2)], is_closed=True)
        b = nb("V_CONTROL"); b.add_lwpolyline([(-3, -2), (3, 2), (3, -2), (-3, 2)], close=True)
        b.add_line((0, 0), (0, 6)); b.add_arc((0, 6), 3, 0, 180); b.add_line((-3, 6), (3, 6))
        for v in ("V_COMPUERTA", "V_GLOBO", "V_BOLA", "V_MARIPOSA", "V_RETENCION", "V_CONTROL"):
            att(self.doc.blocks[v], "TAG", (0, -4), 2.0, invisible=True)
            att(self.doc.blocks[v], "TAMANO", (0, -6), 1.8, invisible=True)
        # válvula de seguridad (entrada abajo, salida a la derecha), origen = entrada
        b = nb("V_SEGURIDAD"); b.add_lwpolyline([(-2, 0), (2, 0), (0, 3)], close=True)
        b.add_lwpolyline([(0, 3), (3, 1), (3, 5)], close=True); b.add_line((0, 3), (0, 5))
        b.add_lwpolyline([(0, 5), (-1.2, 5.6), (1.2, 6.4), (-1.2, 7.2), (1.2, 8), (0, 8.6)])
        att(b, "TAG", (4.5, 9.5), 2.5, al=TA.MIDDLE_LEFT); att(b, "AJUSTE", (4.5, 6.5), 2.0, al=TA.MIDDLE_LEFT)
        # burbujas de instrumento ISA (diámetro 11 mm)
        r = 5.5
        def burbuja(nombre, forma):
            b = nb(nombre)
            if forma in ("campo", "panel", "panel_aux", "panel_local"):
                b.add_circle((0, 0), r)
            if forma in ("dcs", "dcs_aux", "dcs_local"):
                b.add_lwpolyline([(-r, -r), (r, -r), (r, r), (-r, r)], close=True); b.add_circle((0, 0), r)
            if forma in ("plc", "plc_aux", "plc_local"):
                b.add_lwpolyline([(-r, -r), (r, -r), (r, r), (-r, r)], close=True)
                b.add_lwpolyline([(0, -r), (r, 0), (0, r), (-r, 0)], close=True)
            if forma in ("panel", "dcs", "plc"):
                b.add_line((-r, 0), (r, 0))
            if forma in ("panel_aux", "dcs_aux", "plc_aux"):
                b.add_line((-r, 0), (r, 0), dxfattribs={"linetype": "DASHED"})
            if forma.endswith("local") and forma != "panel_local":
                b.add_line((-r, 0.3), (r, 0.3)); b.add_line((-r, -0.3), (r, -0.3))
            if forma == "panel_local":
                b.add_circle((0, 0), r); b.add_line((-r, 0.3), (r, 0.3)); b.add_line((-r, -0.3), (r, -0.3))
            att(b, "LETRAS", (0, 2.2), 2.5); att(b, "LAZO", (0, -2.4), 2.2)
            att(b, "SERVICIO", (0, -8), 1.8, invisible=True)
        self.formas = ("campo", "panel", "panel_aux", "panel_local", "dcs", "dcs_aux", "dcs_local", "plc", "plc_aux", "plc_local")
        for f in self.formas:
            burbuja("I_" + f.upper(), f)
        # conector de continuación (flecha pentagonal 20 x 7)
        b = nb("CONECTOR"); b.add_lwpolyline([(0, -3.5), (16, -3.5), (20, 0), (16, 3.5), (0, 3.5)], close=True)
        att(b, "DESTINO", (8, 0), 2.0); att(b, "PLANO", (10, -6), 2.0)

    # ------------------------------------------------------------ equipos
    def equipo(self, e):
        msp, tipo, tag = self.msp, e["tipo"], e["tag"]
        x, y = e["x"], e["y"]
        w, h = e.get("ancho", 30), e.get("alto", 50)
        A = {"layer": "P-EQUIPOS", "lineweight": 50}
        bq = {}
        if tipo in ("tanque_vertical", "torre"):
            r = w / 2; c = h * (0.08 if tipo == "torre" else 0.15)
            msp.add_line((x - r, y + c), (x - r, y + h - c), dxfattribs=A); msp.add_line((x + r, y + c), (x + r, y + h - c), dxfattribs=A)
            msp.add_ellipse((x, y + h - c), major_axis=(r, 0), ratio=c / r, start_param=0, end_param=math.pi, dxfattribs=A)
            msp.add_ellipse((x, y + c), major_axis=(r, 0), ratio=c / r, start_param=math.pi, end_param=2 * math.pi, dxfattribs=A)
            bq = {"arriba": (x, y + h), "abajo": (x, y), "izq": (x - r, y + h / 2), "der": (x + r, y + h / 2),
                  "izq_bajo": (x - r, y + h * 0.2), "der_bajo": (x + r, y + h * 0.2),
                  "izq_alto": (x - r, y + h * 0.8), "der_alto": (x + r, y + h * 0.8),
                  "arriba_izq": (x - r / 2, y + h - c + 0.866 * c), "arriba_der": (x + r / 2, y + h - c + 0.866 * c),
                  "abajo_izq": (x - r / 2, y + c - 0.866 * c), "abajo_der": (x + r / 2, y + c - 0.866 * c)}
            if tipo == "torre":
                for k in range(1, int(e.get("platos", 6)) + 1):
                    yy = y + c + (h - 2 * c) * k / (int(e.get("platos", 6)) + 1)
                    a, b = ((x - r, yy), (x + r * 0.4, yy)) if k % 2 else ((x - r * 0.4, yy), (x + r, yy))
                    msp.add_line(a, b, dxfattribs={"layer": "P-EQUIPOS"})
            if e.get("agitador"):
                msp.add_line((x, y + h + 4), (x, y + h * 0.3), dxfattribs=A)
                msp.add_ellipse((x - 4, y + h * 0.3), major_axis=(4, 0), ratio=0.4, dxfattribs=A)
                msp.add_ellipse((x + 4, y + h * 0.3), major_axis=(4, 0), ratio=0.4, dxfattribs=A)
                msp.add_circle((x, y + h + 7), 3, dxfattribs=A); self.T("M", (x, y + h + 7), 2.5)
            lab = (x, y - 6)
        elif tipo == "recipiente_horizontal":
            r = h / 2; c = w * 0.12
            msp.add_line((x - w / 2 + c, y + r), (x + w / 2 - c, y + r), dxfattribs=A)
            msp.add_line((x - w / 2 + c, y - r), (x + w / 2 - c, y - r), dxfattribs=A)
            msp.add_ellipse((x + w / 2 - c, y), major_axis=(c, 0), ratio=r / c, start_param=-math.pi / 2, end_param=math.pi / 2, dxfattribs=A)
            msp.add_ellipse((x - w / 2 + c, y), major_axis=(c, 0), ratio=r / c, start_param=math.pi / 2, end_param=3 * math.pi / 2, dxfattribs=A)
            bq = {"arriba": (x, y + r), "abajo": (x, y - r), "izq": (x - w / 2, y), "der": (x + w / 2, y),
                  "arriba_izq": (x - w * 0.3, y + r), "arriba_der": (x + w * 0.3, y + r),
                  "abajo_izq": (x - w * 0.3, y - r), "abajo_der": (x + w * 0.3, y - r)}
            lab = (x, y - r - 6)
        elif tipo == "bomba_centrifuga":
            r = 6
            msp.add_circle((x, y), r, dxfattribs=A)
            msp.add_line((x, y + r), (x + 9, y + r), dxfattribs=A); msp.add_line((x + 9, y + r), (x + 9, y + r - 2), dxfattribs=A)
            msp.add_lwpolyline([(x - 5, y - 8.5), (x + 5, y - 8.5), (x + 3.5, y - 4.5), (x - 3.5, y - 4.5)], close=True, dxfattribs=A)
            bq = {"succion": (x - r, y), "descarga": (x + 9, y + r)}
            lab = (x, y - 13)
        elif tipo == "compresor":
            r = 8
            msp.add_circle((x, y), r, dxfattribs=A)
            msp.add_line((x - r * 0.8, y + r * 0.6), (x + r * 0.8, y + r * 0.3), dxfattribs=A)
            msp.add_line((x - r * 0.8, y - r * 0.6), (x + r * 0.8, y - r * 0.3), dxfattribs=A)
            bq = {"succion": (x - r, y), "descarga": (x + r, y)}
            lab = (x, y - r - 5)
        elif tipo == "intercambiador":
            r = 8
            msp.add_circle((x, y), r, dxfattribs=A)
            msp.add_lwpolyline([(x - r, y), (x - 4, y), (x - 2, y + 4), (x + 2, y - 4), (x + 4, y), (x + r, y)], dxfattribs=A)
            bq = {"izq": (x - r, y), "der": (x + r, y), "arriba": (x, y + r), "abajo": (x, y - r)}
            lab = (x, y - r - 5)
        elif tipo == "filtro":
            msp.add_lwpolyline([(x - 5, y - 9), (x + 5, y - 9), (x + 5, y + 9), (x - 5, y + 9)], close=True, dxfattribs=A)
            msp.add_line((x - 5, y - 9), (x + 5, y + 9), dxfattribs={"layer": "P-EQUIPOS", "linetype": "DASHED"})
            bq = {"arriba": (x, y + 9), "abajo": (x, y - 9), "izq": (x - 5, y), "der": (x + 5, y)}
            lab = (x, y - 14)
        else:
            raise ValueError(f"tipo de equipo desconocido: {tipo}")
        for k, v in bq.items():
            self.boq[f"{tag}.{k}"] = v
        # rotulado de equipo (estilo PIP/ISO: tag subrayado + servicio + datos)
        lx, ly = e.get("rotulo", lab)
        self.T(tag, (lx, ly), 3.5)
        self.msp.add_line((lx - len(tag) * 1.4, ly - 2.4), (lx + len(tag) * 1.4, ly - 2.4), dxfattribs={"layer": "P-TEXTOS"})
        for i, s in enumerate([e.get("servicio", "")] + e.get("datos", [])):
            if s:
                self.T(s.upper(), (lx, ly - 5 - i * 3.2), 2.2)
        self.filas_eq.append([tag, tipo.replace("_", " "), e.get("servicio", ""), "; ".join(e.get("datos", []))])

    def resolver(self, p, prev=None):
        if isinstance(p, dict):  # punto relativo al anterior: {"dx": 15} o {"dy": -10}
            return (prev[0] + p.get("dx", 0), prev[1] + p.get("dy", 0))
        if isinstance(p, str):
            if p in self.boq:
                return self.boq[p]
            if p in self.inst_pts:
                return self.inst_pts[p][:2]
            raise ValueError(f"no existe la boquilla o punto '{p}'. Disponibles: {', '.join(sorted(self.boq))}")
        return tuple(p)

    def puntos(self, lista):
        pts = []
        for p in lista:
            pts.append(self.resolver(p, pts[-1] if pts else None))
        return pts

    # ------------------------------------------------------------ líneas de proceso
    def numero_linea(self, L):
        if L.get("numero_completo"):
            return L["numero_completo"]
        partes = [f'{L["diametro"]}"', L["fluido"], str(L["numero"]), L.get("spec", "")]
        if L.get("aislamiento"):
            partes.append(L["aislamiento"])
        return "-".join(p for p in partes if p)

    def linea(self, L):
        pts = self.puntos(L["puntos"])
        lay = "P-LINEAS-PPAL" if L.get("clase", "principal") == "principal" else "P-LINEAS-SEC"
        lw = 70 if lay == "P-LINEAS-PPAL" else 35
        huecos, total = [], plen(pts)
        for v in L.get("valvulas", []):
            s = v["en"] * total if v["en"] <= 1 else v["en"]
            (px, py), (ux, uy) = punto_en(pts, s)
            blk = "V_" + v["tipo"].upper()
            if blk not in self.doc.blocks:
                raise ValueError(f"válvula desconocida '{v['tipo']}'")
            ang = math.degrees(math.atan2(uy, ux))
            if v["tipo"] == "control":
                ang = 0 if abs(ux) >= abs(uy) else 90
            ref = self.msp.add_blockref(blk, (px, py), dxfattribs={"layer": "P-VALVULAS", "rotation": ang})
            ref.add_auto_attribs({"TAG": v.get("tag", ""), "TAMANO": f'{v.get("diametro", L.get("diametro", ""))}"'})
            self.usados.add(blk)
            huecos.append((s - 3, s + 3))
            if v.get("tag"):
                off = (0, -5) if abs(ux) >= abs(uy) else (5, 0)
                if v["tipo"] == "control":
                    act = (px, py + 9) if abs(ux) >= abs(uy) else (px - 9, py)
                    self.inst_pts[v["tag"]] = (act[0], act[1], 0)
                    off = (6, 7) if abs(ux) >= abs(uy) else (-6, 7)
                    self.T(v["tag"], (px + off[0], py + off[1]), 2.2, TA.MIDDLE_LEFT if off[0] > 0 else TA.MIDDLE_RIGHT)
                else:
                    self.T(v["tag"], (px + off[0], py + off[1]), 2.0, TA.TOP_CENTER if off[1] else TA.MIDDLE_LEFT)
                if v["tipo"] == "control":
                    self.filas_inst.append([v["tag"], *self.desc_tag(v["tag"]), "campo", L.get("servicio", ""),
                                            self.numero_linea(L), v.get("falla", "")])
            if v.get("falla"):  # FC / FO / FL
                self.T(v["falla"], (px, py - 5 if abs(ux) >= abs(uy) else py), 2.0, TA.TOP_CENTER)
        for tramo in recortar(pts, huecos):
            if plen(tramo) > 0.01:
                self.msp.add_lwpolyline(tramo, dxfattribs={"layer": lay, "lineweight": lw})
        # flechas de flujo en el tramo más largo (o en 'flechas': [fracciones])
        segs = list(zip(pts, pts[1:]))
        fr = L.get("flechas")
        if fr is None:
            i = max(range(len(segs)), key=lambda k: math.dist(*segs[k]))
            a, b = segs[i]
            base = sum(math.dist(*s) for s in segs[:i])
            fr = [(base + math.dist(a, b) * 0.25) / total]
        for f in fr:
            (px, py), (ux, uy) = punto_en(pts, f * total)
            nx, ny = -uy, ux
            self.msp.add_solid([(px + ux * 2.5, py + uy * 2.5), (px - ux * 1.5 + nx * 1.4, py - uy * 1.5 + ny * 1.4),
                                (px - ux * 1.5 - nx * 1.4, py - uy * 1.5 - ny * 1.4)], dxfattribs={"layer": lay})
        # número de línea sobre el tramo más largo
        num = self.numero_linea(L)
        i = max(range(len(segs)), key=lambda k: math.dist(*segs[k]))
        (a, b) = segs[i]
        ocupados = [punto_en(pts, (v["en"] * total if v["en"] <= 1 else v["en"]))[0] for v in L.get("valvulas", [])]
        for f in (0.5, 0.35, 0.65, 0.2, 0.8):
            mx, my = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
            if all(math.dist((mx, my), o) > 16 for o in ocupados):
                break
        if L.get("etiqueta"):
            mx, my = L["etiqueta"]
            self.T(num, (mx, my), 2.2, TA.MIDDLE_CENTER)
        elif abs(b[0] - a[0]) >= abs(b[1] - a[1]):
            self.T(num, (mx, my + 2.5), 2.2, TA.BOTTOM_CENTER)
        else:
            self.T(num, (mx - 2.5, my), 2.2, TA.BOTTOM_CENTER, rot=90)
        desde = L["puntos"][0] if isinstance(L["puntos"][0], str) else L.get("desde", "")
        hasta = L["puntos"][-1] if isinstance(L["puntos"][-1], str) else L.get("hasta", "")
        self.filas_lineas.append([num, L.get("diametro", ""), L.get("fluido", ""), L.get("numero", ""), L.get("spec", ""),
                                  L.get("aislamiento", ""), desde, hasta, L.get("servicio", ""),
                                  L.get("presion_op", ""), L.get("temp_op", "")])

    # ------------------------------------------------------------ instrumentos
    def desc_tag(self, tag):
        m = TAG_RE.match(tag.replace(" ", ""))
        if not m:
            self.errores.append(f"tag '{tag}' no sigue el formato ISA LETRAS-NÚMERO (p. ej. FIT-101)")
            return tag, "", ""
        letras, lazo = m.groups()
        desc, errs = decodificar(letras)
        for e in errs:
            self.errores.append(f"{tag}: {e}")
        return letras, lazo, desc

    def instrumento(self, I):
        tag = I["tag"]
        letras, lazo, desc = self.desc_tag(tag)
        ub = I.get("ubicacion", "campo")
        if ub not in self.formas:
            raise ValueError(f"ubicación '{ub}' no válida: {', '.join(self.formas)}")
        x, y = I["x"], I["y"]
        ref = self.msp.add_blockref("I_" + ub.upper(), (x, y), dxfattribs={"layer": "P-INSTRUMENTOS"})
        ref.add_auto_attribs({"LETRAS": letras, "LAZO": lazo, "SERVICIO": I.get("servicio", "")})
        self.usados.add("I_" + ub.upper())
        self.inst_pts[tag] = (x, y, 5.5)
        if I.get("proceso"):  # conexión a proceso (línea fina continua)
            p = self.resolver(I["proceso"]) if not isinstance(I["proceso"], dict) else None
            if isinstance(I["proceso"], dict):
                L = next(l for l in self.d["lineas"] if l.get("id") == I["proceso"]["linea"])
                pts = self.puntos(L["puntos"])
                p = punto_en(pts, I["proceso"]["en"] * plen(pts))[0]
            self.orto_a_burbuja(p, (x, y), 5.5, "P-INSTRUMENTOS")
        for i, s in enumerate(I.get("notas", [])):  # p. ej. alarmas "H 80%"
            self.T(s, (x + 7, y + 3 - i * 3), 2.0, TA.MIDDLE_LEFT)
        self.filas_inst.append([tag, letras, lazo, desc, ub.replace("_", " "), I.get("servicio", ""),
                                I.get("linea_equipo", ""), I.get("rango", "")])

    def orto_a_burbuja(self, p, c, r, lay, lt=None):
        """Línea desde p hasta el borde de la burbuja en c (vertical y luego horizontal si hace falta)."""
        x, y = c
        dx, dy = p[0] - x, p[1] - y
        if abs(dx) < r:                      # entra por arriba/abajo
            pts = [p, (p[0], y + math.copysign(math.sqrt(r * r - dx * dx), dy))]
        elif abs(dy) < r:                    # entra por un lado
            pts = [p, (x + math.copysign(math.sqrt(r * r - dy * dy), dx), p[1])]
        else:
            pts = [p, (p[0], y), (x + math.copysign(r, dx), y)]
        dxf = {"layer": lay}
        if lt:
            dxf["linetype"] = lt
        self.msp.add_lwpolyline(pts, dxfattribs=dxf)
        return pts

    def senal(self, S):
        a = self.inst_pts[S["desde"]] if S["desde"] in self.inst_pts else (*self.resolver(S["desde"]), 0)
        b = self.inst_pts[S["hasta"]] if S["hasta"] in self.inst_pts else (*self.resolver(S["hasta"]), 0)
        tipo = S.get("tipo", "electrica")
        lay = {"electrica": "P-SENAL-ELEC", "neumatica": "P-SENAL-NEUM", "software": "P-SENAL-SOFT",
               "capilar": "P-SENAL-NEUM", "mecanica": "P-SENAL-NEUM"}[tipo]
        # punto de salida en el borde de a hacia b
        (ax, ay, ar), (bx, by, br) = a, b
        if S.get("via"):
            pts = [(ax, ay)] + [tuple(v) for v in S["via"]] + [(bx, by)]
        elif abs(ax - bx) < 1e-6 or abs(ay - by) < 1e-6:
            pts = [(ax, ay), (bx, by)]
        else:
            pts = [(ax, ay), (bx, ay), (bx, by)] if S.get("primero", "h") == "h" else [(ax, ay), (ax, by), (bx, by)]
        # recortar por los radios de las burbujas
        def recorta(p0, p1, r):
            L = math.dist(p0, p1)
            return p0 if L == 0 else (p0[0] + (p1[0] - p0[0]) * r / L, p0[1] + (p1[1] - p0[1]) * r / L)
        pts[0] = recorta(pts[0], pts[1], ar)
        pts[-1] = recorta(pts[-1], pts[-2], br)
        self.msp.add_lwpolyline(pts, dxfattribs={"layer": lay})
        self.usados.add("S_" + tipo)
        # marcas de tipo de señal a lo largo del tramo más largo
        segs = list(zip(pts, pts[1:]))
        (p0, p1) = max(segs, key=lambda s: math.dist(*s))
        L = math.dist(p0, p1)
        if L < 8:
            return
        ux, uy = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L
        nx, ny = -uy, ux
        for k in range(1, int(L // 12) + 1):
            cx, cy = p0[0] + ux * 12 * k - ux * 6, p0[1] + uy * 12 * k - uy * 6
            if tipo == "neumatica":
                for o in (-0.8, 0.8):
                    qx, qy = cx + ux * o, cy + uy * o
                    self.msp.add_line((qx - nx * 1.5 - ux * 0.8, qy - ny * 1.5 - uy * 0.8),
                                      (qx + nx * 1.5 + ux * 0.8, qy + ny * 1.5 + uy * 0.8), dxfattribs={"layer": lay})
            elif tipo == "software":
                self.msp.add_circle((cx, cy), 0.8, dxfattribs={"layer": lay})
            elif tipo == "capilar":
                for o in (-0.8, 0.8):
                    qx, qy = cx + ux * o, cy + uy * o
                    self.msp.add_line((qx - nx * 1.5, qy - ny * 1.5), (qx + nx * 1.5, qy + ny * 1.5), dxfattribs={"layer": lay})

    def seguridad(self, V):
        p = self.resolver(V["en"])
        ref = self.msp.add_blockref("V_SEGURIDAD", p, dxfattribs={"layer": "P-VALVULAS"})
        ref.add_auto_attribs({"TAG": V["tag"], "AJUSTE": V.get("ajuste", "")})
        self.usados.add("V_SEGURIDAD")
        self.boq[V["tag"] + ".salida"] = (p[0] + 3, p[1] + 3)
        letras, lazo, desc = self.desc_tag(V["tag"])
        self.filas_inst.append([V["tag"], letras, lazo, desc, "campo", V.get("servicio", ""), V["en"] if isinstance(V["en"], str) else "",
                                "Ajuste " + V.get("ajuste", "")])

    def conector(self, C):
        x, y = C["x"], C["y"]
        rot = {"der": 0, "izq": 180}.get(C.get("dir", "der"), 0)
        ins = (x, y) if rot == 0 else (x, y)
        ref = self.msp.add_blockref("CONECTOR", ins, dxfattribs={"layer": "P-TEXTOS", "rotation": rot})
        ref.add_auto_attribs({"DESTINO": C.get("texto", ""), "PLANO": C.get("plano", "")})
        if rot == 180:  # mantener el texto legible
            for a in ref.attribs:
                a.dxf.rotation = 0

    # ------------------------------------------------------------ hoja
    def hoja(self):
        W, H = HOJAS[self.d.get("hoja", "A1")]
        m = self.msp
        R = lambda x0, y0, x1, y1, lw=25: m.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True,
                                                           dxfattribs={"layer": "P-MARCO", "lineweight": lw})
        R(0, 0, W, H, 13)
        R(20, 10, W - 10, H - 10, 70)       # ISO 5457: margen 20 mm a la izquierda para archivar
        # rótulo ISO 7200 (180 mm de ancho)
        M = self.d.get("membrete", {})
        x0, y0, x1 = W - 10 - 180, 10, W - 10
        alto = 8 * 7
        R(x0, y0, x1, y0 + alto, 50)
        filas = [("EMPRESA / CLIENTE", M.get("empresa", "-")), ("PROYECTO", M.get("proyecto", "-")),
                 ("TÍTULO", self.d.get("titulo", "DIAGRAMA DE TUBERÍAS E INSTRUMENTACIÓN")),
                 ("ÁREA / UNIDAD", M.get("area", "-")), ("ELABORÓ", M.get("elaboro", "-")),
                 ("REVISÓ / APROBÓ", M.get("reviso", "-")), ("FECHA", M.get("fecha", "-"))]
        for i, (k, v) in enumerate(filas):
            yy = y0 + alto - (i + 1) * 8
            m.add_line((x0, yy), (x1 - 50, yy), dxfattribs={"layer": "P-MARCO"})
            self.T(k, (x0 + 2, yy + 6), 1.6, TA.MIDDLE_LEFT)
            self.T(str(v).upper(), (x0 + 38, yy + 3.5), 2.8 if k == "TÍTULO" else 2.4, TA.MIDDLE_LEFT)
        m.add_line((x1 - 50, y0), (x1 - 50, y0 + alto), dxfattribs={"layer": "P-MARCO"})
        m.add_line((x1 - 50, y0 + alto / 2), (x1, y0 + alto / 2), dxfattribs={"layer": "P-MARCO"})
        self.T("N° DE PLANO", (x1 - 48, y0 + alto - 3), 1.6, TA.MIDDLE_LEFT)
        self.T(M.get("plano", "PID-001"), (x1 - 25, y0 + alto * 0.72), 5, TA.MIDDLE_CENTER)
        self.T("REV.", (x1 - 48, y0 + alto / 2 - 3), 1.6, TA.MIDDLE_LEFT)
        self.T(str(M.get("revision", "A")), (x1 - 25, y0 + alto * 0.22), 6, TA.MIDDLE_CENTER)
        self.T("ESCALA: SIN ESCALA", (x0 + 2, y0 + alto + 3), 2.0, TA.MIDDLE_LEFT)
        # tabla de revisiones
        revs = self.d.get("revisiones", [{"rev": M.get("revision", "A"), "fecha": M.get("fecha", ""), "descripcion": "EMITIDO PARA REVISIÓN"}])
        yr = y0 + alto + 8
        for i, rv in enumerate(revs):
            yy = yr + i * 6
            R(x0, yy, x1, yy + 6, 18)
            self.T(str(rv.get("rev", "")), (x0 + 5, yy + 3), 2.0); self.T(rv.get("fecha", ""), (x0 + 25, yy + 3), 2.0)
            self.T(rv.get("descripcion", "").upper(), (x0 + 45, yy + 3), 2.0, TA.MIDDLE_LEFT)
        self.T("REV.   FECHA          DESCRIPCIÓN", (x0 + 2, yr + len(revs) * 6 + 3), 1.8, TA.MIDDLE_LEFT)
        self.ylibre = yr + len(revs) * 6 + 8
        # notas
        notas = self.d.get("notas", [])
        for i, n in enumerate(notas):
            self.T(f"{i + 1}. {n}", (x0, self.ylibre + 6 + (len(notas) - i) * 4), 2.2, TA.MIDDLE_LEFT)
        if notas:
            self.T("NOTAS", (x0, self.ylibre + 8 + (len(notas) + 1) * 4), 2.8, TA.MIDDLE_LEFT)
            self.ylibre += 14 + (len(notas) + 1) * 4
        self.leyenda(x0, self.ylibre + 6, x1)
        return W, H

    def leyenda(self, x0, y0, x1):
        items = []
        nombres = {"V_COMPUERTA": "Válvula de compuerta", "V_GLOBO": "Válvula de globo", "V_BOLA": "Válvula de bola",
                   "V_MARIPOSA": "Válvula mariposa", "V_RETENCION": "Válvula de retención", "V_CONTROL": "Válvula de control con actuador de diafragma",
                   "V_SEGURIDAD": "Válvula de seguridad / alivio", "I_CAMPO": "Instrumento en campo",
                   "I_PANEL": "Instrumento en panel principal (sala de control)", "I_PANEL_AUX": "Instrumento en panel auxiliar",
                   "I_PANEL_LOCAL": "Instrumento en panel local", "I_DCS": "Función en DCS/BPCS, accesible al operador",
                   "I_DCS_AUX": "Función en DCS, panel auxiliar", "I_DCS_LOCAL": "Función en DCS, local",
                   "I_PLC": "Función en PLC, accesible al operador", "I_PLC_AUX": "Función en PLC, auxiliar", "I_PLC_LOCAL": "Función en PLC, local"}
        for b in sorted(self.usados):
            if b in nombres:
                items.append(("blk", b, nombres[b]))
        for t, nombre in (("electrica", "Señal eléctrica"), ("neumatica", "Señal neumática"), ("software", "Enlace de datos / software"),
                          ("capilar", "Tubo capilar")):
            if "S_" + t in self.usados:
                items.append(("sen", t, nombre))
        items = [("lin", "P-LINEAS-PPAL", "Línea de proceso principal"), ("lin", "P-LINEAS-SEC", "Línea secundaria / servicios")] + items
        y = y0 + len(items) * 9 + 4
        self.T("SIMBOLOGÍA (ISA-5.1 / ISO 10628)", (x0, y + 4), 2.8, TA.MIDDLE_LEFT)
        for k, (tipo, ref, nombre) in enumerate(items):
            yy = y - 4 - k * 9
            cx = x0 + 10
            if tipo == "blk":
                sc = 0.75 if ref.startswith("I_") else 1.0
                br = self.msp.add_blockref(ref, (cx, yy), dxfattribs={"layer": "P-TEXTOS", "xscale": sc, "yscale": sc})
                if ref.startswith("I_"):
                    br.add_auto_attribs({"LETRAS": "", "LAZO": "", "SERVICIO": ""})
                elif ref == "V_SEGURIDAD":
                    br.add_auto_attribs({"TAG": "", "AJUSTE": ""}); br.dxf.insert = (cx, yy - 3)
                else:
                    br.add_auto_attribs({"TAG": "", "TAMANO": ""})
            elif tipo == "lin":
                self.msp.add_line((cx - 8, yy), (cx + 8, yy), dxfattribs={"layer": ref, "lineweight": 70 if ref == "P-LINEAS-PPAL" else 35})
            else:
                lay = {"electrica": "P-SENAL-ELEC", "neumatica": "P-SENAL-NEUM", "software": "P-SENAL-SOFT", "capilar": "P-SENAL-NEUM"}[ref]
                self.msp.add_line((cx - 8, yy), (cx + 8, yy), dxfattribs={"layer": lay})
                if ref in ("neumatica", "capilar"):
                    for o in (-0.8, 0.8):
                        self.msp.add_line((cx + o - 0.8, yy - 1.5), (cx + o + 0.8, yy + 1.5), dxfattribs={"layer": lay})
                elif ref == "software":
                    self.msp.add_circle((cx, yy), 0.8, dxfattribs={"layer": lay})
            self.T(nombre, (x0 + 24, yy), 2.2, TA.MIDDLE_LEFT)
        self.T("Identificación: LETRAS ISA (variable + función) - N° de lazo.  Línea: Ø\"-FLUIDO-N°-ESPEC.-AISL.", (x0, y0 - 2), 1.8, TA.MIDDLE_LEFT)

    # ------------------------------------------------------------ salida
    def generar(self, out, png=None):
        d = self.d
        for e in d.get("equipos", []):
            self.equipo(e)
        for V in d.get("valvulas_seguridad", []):
            self.seguridad(V)
        for L in d.get("lineas", []):
            self.linea(L)
        for I in d.get("instrumentos", []):
            self.instrumento(I)
        for S in d.get("senales", []):
            self.senal(S)
        for C in d.get("conectores", []):
            self.conector(C)
        tags = [r[0] for r in self.filas_inst] + [r[0] for r in self.filas_eq]
        for t in {t for t in tags if tags.count(t) > 1}:
            self.errores.append(f"tag duplicado: {t}")
        nums = [r[0] for r in self.filas_lineas]
        for t in {t for t in nums if nums.count(t) > 1}:
            self.avisos.append(f"número de línea repetido: {t} (válido solo si es la misma línea en dos tramos)")
        W, H = HOJAS[d.get("hoja", "A1")]
        from ezdxf import bbox
        ext = bbox.extents(self.msp)
        if ext.has_data and (ext.extmax.x > W - 195 or ext.extmin.x < 22 or ext.extmin.y < 12 or ext.extmax.y > H - 12):
            self.avisos.append(f"el dibujo ocupa x {ext.extmin.x:.0f}-{ext.extmax.x:.0f}, y {ext.extmin.y:.0f}-{ext.extmax.y:.0f} mm; "
                               f"la zona libre es x 25-{W - 200}, y 15-{H - 15} (la columna derecha es para simbología, notas y rótulo)")
        W, H = self.hoja()
        self.doc.header["$LTSCALE"] = 1.0
        self.doc.set_modelspace_vport(height=H * 1.05, center=(W / 2, H / 2))
        self.doc.saveas(out)
        base = os.path.splitext(out)[0]
        def csvw(nombre, cab, filas):
            with open(f"{base}_{nombre}.csv", "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f, delimiter=";"); w.writerow(cab); w.writerows(filas)
        csvw("lineas", ["N° LÍNEA", "Ø (pulg)", "FLUIDO", "SECUENCIA", "ESPECIFICACIÓN", "AISLAMIENTO", "DESDE", "HASTA",
                        "SERVICIO", "P. OPERACIÓN", "T. OPERACIÓN"], self.filas_lineas)
        csvw("instrumentos", ["TAG", "LETRAS", "LAZO", "FUNCIÓN (ISA-5.1)", "UBICACIÓN", "SERVICIO", "LÍNEA/EQUIPO", "RANGO/AJUSTE"],
             self.filas_inst)
        csvw("equipos", ["TAG", "TIPO", "SERVICIO", "DATOS"], self.filas_eq)
        print(f"DXF: {out} | equipos {len(self.filas_eq)} | líneas {len(self.filas_lineas)} | instrumentos {len(self.filas_inst)}")
        for e in self.errores:
            print("ERROR ISA:", e)
        for a in self.avisos:
            print("AVISO:", a)
        if png:
            import matplotlib; matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            from ezdxf.addons.drawing import RenderContext, Frontend
            from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
            fig = plt.figure(figsize=(18, 18 * H / W)); ax = fig.add_axes([0, 0, 1, 1])
            Frontend(RenderContext(self.doc), MatplotlibBackend(ax)).draw_layout(self.msp)
            fig.savefig(png, dpi=120, facecolor="#212830"); print("PNG:", png)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    PID(json.load(open(a[0], encoding="utf-8"))).generar(a[1], a[a.index("--png") + 1] if "--png" in a else None)
