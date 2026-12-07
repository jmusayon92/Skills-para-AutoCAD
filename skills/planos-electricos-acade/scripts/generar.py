"""Esquema de mando INTELIGENTE para AutoCAD Electrical (IEC) a partir de un JSON.

Uso:
    python generar.py esquema.json carpeta_salida [--png]

Genera en carpeta_salida:
    <clave>.lsp          AutoLISP para cargar en AutoCAD Electrical (APPLOAD) y ejecutar SKA_DIBUJAR.
                         Inserta los simbolos reales de la libreria IEC con sus atributos y dibuja los cables.
    <clave>_vista.dxf    Vista previa "tonta" (solo para revisar la topologia, NO es el entregable final).
    <clave>_vista.png    Imagen de la vista previa (con --png).
    <clave>_componentes.csv  Lista de componentes (tag, tipo, bloque, descripciones, fabricante, catalogo).
    <clave>_plc.csv      (si el JSON trae "plc") tabla para "Spreadsheet to PLC I/O" de Electrical.

Coordenadas en mm del dibujo de Electrical (plantilla IEC A3 por defecto). Ver SKILL.md.
"""
import csv, json, os, sys, unicodedata

AQUI = os.path.dirname(os.path.abspath(__file__))
MAPA = json.load(open(os.path.join(AQUI, "..", "referencias", "simbolos_iec.json"), encoding="utf-8"))["tipos"]

# Rotulado de cada componente (lo aplica el .lsp en AutoCAD): tag y descripciones a la izquierda del
# conductor, alineados a la derecha a TXT_DX mm del eje; pines horizontales a la derecha del conductor.
TXT_DX, H_TAG, H_DESC, ANCHO_CAR = 12.0, 3.0, 2.5, 0.9   # ANCHO_CAR: ancho de letra / altura
PASO_Y_MIN = 30.0
# Colores de lámparas: código IEC 60757 (atributo COLOR de los símbolos de lámpara de Electrical)
COLORES_IEC = {"ROJO": "RD", "VERDE": "GN", "AMARILLO": "YE", "AZUL": "BU", "BLANCO": "WH",
               "NARANJA": "OG", "GRIS": "GY", "NEGRO": "BK", "TRANSPARENTE": "WH"}
HOJA_DEF = {"origen": [40.0, 262.0], "riel_inferior": 45.0, "paso_x": 25.0, "paso_y": 30.0,
            "x_max": 395.0, "escala": 1.0, "libreria": "IEC-60617", "capa_cables": "WIRES"}


# ------------------------------------------------------------------ utilidades
def lisp_str(s):
    """Cadena AutoLISP en ASCII puro: acentos como \\U+XXXX (AutoCAD los muestra bien)."""
    out = []
    for ch in str(s):
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ord(ch) < 128:
            out.append(ch)
        else:
            out.append("\\\\U+%04X" % ord(ch))
    return '"' + "".join(out) + '"'


def pt(p):
    return "'(%.3f %.3f 0.0)" % (p[0], p[1])


def sin_acentos(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


class Error(Exception):
    pass


# ------------------------------------------------------------------ modelo
class Esquema:
    def __init__(self, d):
        self.d = d
        self.h = {**HOJA_DEF, **d.get("hoja", {})}
        self.ajustar_pasos()
        self.comps = []          # dicts con id, tipo, bloque, pos, attrs
        self.ops = []            # operaciones lisp (texto)
        self.prev_lines = []     # cables para la vista previa
        self.textos = []         # (texto, pos, altura, alineacion)
        self.contador = {}
        self.tags_padre = set()
        self.n = 0

    def _elementos(self, cadena):
        for it in cadena:
            if "paralelo" in it:
                for r in it["paralelo"]:
                    yield from self._elementos(r)
            else:
                yield it

    def ajustar_pasos(self):
        """Paso horizontal suficiente para que tags y descripciones no se encimen con la rama vecina."""
        ancho = 0.0
        for r in self.d.get("ramas", []):
            for it in self._elementos(r["elementos"]):
                desc = it.get("desc", [])
                desc = [desc] if isinstance(desc, str) else desc
                ancho = max([ancho, len(str(it.get("tag", "-XX0"))) * H_TAG * ANCHO_CAR]
                            + [len(str(x)) * H_DESC * ANCHO_CAR for x in desc[:3]])
        px_min = round(TXT_DX + ancho + 8.0)   # 8 mm: pines a la derecha del conductor + aire
        for k, vmin in (("paso_x", px_min), ("paso_y", PASO_Y_MIN)):
            if self.h[k] < vmin:
                print(f"Nota: {k} sube de {self.h[k]:g} a {vmin:g} mm para que los textos no se encimen.")
                self.h[k] = float(vmin)

    # tamaño de cadenas (en ranuras y columnas)
    def alto(self, cadena):
        h = 0.0
        for it in cadena:
            h += (max(self.alto(r) for r in it["paralelo"]) + 1.0) if "paralelo" in it else 1.0
        return h

    def ancho(self, cadena):
        w = 1
        for it in cadena:
            if "paralelo" in it:
                w = max(w, sum(self.ancho(r) for r in it["paralelo"]))
        return w

    def nuevo_tag(self, tipo):
        pre = MAPA[tipo]["prefijo_tag"]
        self.contador[pre] = self.contador.get(pre, 0) + 1
        return f"{pre}{self.contador[pre]}"

    def componente(self, it, pos):
        tipo = it.get("tipo")
        if tipo not in MAPA:
            raise Error(f"Tipo desconocido '{tipo}'. Tipos validos: {', '.join(MAPA)}")
        m = MAPA[tipo]
        self.n += 1
        cid = f"C{self.n}"
        tag = it.get("tag") or self.nuevo_tag(tipo)
        bloque = it.get("bloque", m["bloque"])
        attrs = []
        if m.get("es_borne"):
            regleta, _, num = tag.partition(":")
            attrs += [("TAGSTRIP", regleta), ("TERM01", num or it.get("numero", "1"))]
        elif m["hijo"]:
            attrs.append(("TAG2", tag))
        else:
            attrs.append(("TAG1", tag))
            self.tags_padre.add(tag)
        desc = it.get("desc", [])
        if isinstance(desc, str):
            desc = [desc]
        for i, s in enumerate(desc[:3]):
            attrs.append((f"DESC{i + 1}", s.upper()))
        for k_json, k_attr in (("fabricante", "MFG"), ("catalogo", "CAT"), ("ubicacion", "LOC"),
                               ("instalacion", "INST"), ("valor", "RATING1")):
            if it.get(k_json):
                attrs.append((k_attr, str(it[k_json])))
        if m["dibujo"] == "lampara":
            col = sin_acentos(str(it.get("color", ""))).upper()
            if not col:
                col = next((w for d_ in desc for w in sin_acentos(d_).upper().split() if w in COLORES_IEC), "")
            cod = COLORES_IEC.get(col, col if len(col) == 2 else "")
            if cod:
                attrs.append(("COLOR", cod))
        for i, p in enumerate(it.get("pines", [])[:2]):
            attrs.append((f"TERM{i + 1:02d}", str(p)))
        c = {"id": cid, "tipo": tipo, "bloque": bloque, "pos": pos, "tag": tag, "attrs": attrs,
             "dibujo": m["dibujo"], "desc": desc, "hijo": m["hijo"], "it": it}
        self.comps.append(c)
        attr_l = " ".join(f"(cons {lisp_str(k)} {lisp_str(v)})" for k, v in attrs)
        self.ops.append(f'  (ska:comp "{cid}" {lisp_str(bloque)} {pt(pos)} (list {attr_l}))')
        return cid

    # conexiones: prev = ("pt", (x,y)) o ("c", id, pos)
    def conectar(self, a, b):
        if a[0] == "pt" and b[0] == "pt":
            self.ops.append(f"  (ska:linea {pt(a[1])} {pt(b[1])})")
            self.prev_lines.append((a[1], b[1]))
        elif a[0] == "pt":
            self.ops.append(f'  (ska:une-sup "{b[1]}" {pt(a[1])})')
            self.prev_lines.append((a[1], (a[1][0], b[2][1] + 4)))
            if abs(a[1][0] - b[2][0]) > 1e-6:
                self.prev_lines.append(((a[1][0], b[2][1] + 4), (b[2][0], b[2][1] + 4)))
        elif b[0] == "pt":
            self.ops.append(f'  (ska:une-inf "{a[1]}" {pt(b[1])})')
            self.prev_lines.append(((a[2][0], a[2][1] - 4), (a[2][0], b[1][1])))
            if abs(a[2][0] - b[1][0]) > 1e-6:
                self.prev_lines.append(((a[2][0], b[1][1]), b[1]))
        else:
            self.ops.append(f'  (ska:une "{a[1]}" "{b[1]}")')
            self.prev_lines.append(((a[2][0], a[2][1] - 4), (b[2][0], b[2][1] + 4)))

    def cadena(self, cad, x, y, prev):
        px, py = self.h["paso_x"], self.h["paso_y"]
        for it in cad:
            if "paralelo" in it:
                ramas = it["paralelo"]
                yj1 = y - 0.5 * py
                self.conectar(prev, ("pt", (x, yj1)))
                hmax = max(self.alto(r) for r in ramas)
                yj2 = yj1 - hmax * py - 0.5 * py
                xs, xx = [], x
                for r in ramas:
                    xs.append(xx)
                    xx += self.ancho(r) * px
                self.conectar(("pt", (x, yj1)), ("pt", (xs[-1], yj1)))
                for xb, r in zip(xs, ramas):
                    fin = self.cadena(r, xb, yj1, ("pt", (xb, yj1)))
                    self.conectar(fin, ("pt", (xb, yj2)))
                self.conectar(("pt", (x, yj2)), ("pt", (xs[-1], yj2)))
                prev = ("pt", (x, yj2))
                y = yj2
            else:
                pos = (x, y - 0.5 * py)
                cid = self.componente(it, pos)
                self.conectar(prev, ("c", cid, pos))
                prev = ("c", cid, pos)
                y -= py
        return prev

    def construir(self):
        h = self.h
        x0, ytop = h["origen"]
        ybot = h["riel_inferior"]
        ramas = self.d["ramas"]
        x = x0 + max(h["paso_x"] * 0.6, h["paso_x"] - 8.0)
        xs = []
        for r in ramas:
            cad = r["elementos"]
            alto = self.alto(cad) * h["paso_y"]
            if ytop - alto < ybot + 2:
                raise Error(f"La rama '{r.get('titulo', '?')}' no entra en la hoja: necesita {alto:.0f} mm "
                            f"y hay {ytop - ybot:.0f}. Reduce paso_y o divide el esquema en dos hojas.")
            xs.append(x)
            fin = self.cadena(cad, x, ytop, ("pt", (x, ytop)))
            self.conectar(fin, ("pt", (x, ybot)))
            if r.get("titulo"):
                self.textos.append((r["titulo"].upper(), (x, ytop + 6), 2.0, 1))
            x += self.ancho(cad) * h["paso_x"]
        x1 = x - h["paso_x"] * 0.4
        if x1 > h["x_max"]:
            raise Error(f"El esquema mide hasta x={x1:.0f} mm y la hoja llega a {h['x_max']:.0f}. "
                        "Reduce paso_x o divide en dos hojas.")
        # rieles al final para que las ramas terminen sobre ellos (conexion en T)
        riel_sup, riel_inf = self.d.get("rieles", ["L1", "N"])
        self.ops.insert(0, f"  (ska:linea {pt((x0, ytop))} {pt((x1, ytop))})")
        self.ops.insert(1, f"  (ska:linea {pt((x0, ybot))} {pt((x1, ybot))})")
        self.prev_lines += [((x0, ytop), (x1, ytop)), ((x0, ybot), (x1, ybot))]
        self.textos += [(riel_sup, (x0 - 3, ytop), 3.0, 2), (riel_inf, (x0 - 3, ybot), 3.0, 2)]
        if self.d.get("tension_mando"):
            self.textos.append((f"MANDO {self.d['tension_mando']}", (x0, ytop + 14), 2.5, 0))
        self.x1 = x1
        # hijos sin padre
        for c in self.comps:
            if c["hijo"] and c["tag"] not in self.tags_padre and not c["it"].get("padre_en_otra_hoja"):
                print(f"AVISO: el contacto {c['tag']} ({c['tipo']}) no tiene bobina/padre en esta hoja. "
                      "Si esta en otra hoja del proyecto, marca \"padre_en_otra_hoja\": true.")

    # ------------------------------------------------------------ salidas
    def lisp(self, ruta, clave):
        runtime = open(os.path.join(AQUI, "ska_acade.lsp"), encoding="ascii").read()
        bloques = sorted({c["bloque"] for c in self.comps})
        h = self.h
        txt = [f";;; {clave}.lsp - generado por la skill planos-electricos-acade",
               ";;; Uso: abra un dibujo NUEVO del proyecto en AutoCAD Electrical (plantilla IEC),",
               ";;;      APPLOAD este archivo y escriba SKA_DIBUJAR.  SKA_VERIFICAR solo revisa la libreria.",
               runtime,
               f'(setq *ska-escala* {float(h["escala"]):.4f} *ska-capa-cable* {lisp_str(h["capa_cables"])})',
               f"(setq *ska-txt* (list {TXT_DX} {H_TAG} {H_DESC}))",
               f"(setq *ska-bloques* (list {' '.join(lisp_str(b) for b in bloques)}))",
               "(defun c:SKA_VERIFICAR (/ f)",
               f'  (if (ska:preparar {lisp_str(h["libreria"])})',
               "    (if (setq f (ska:verificar *ska-bloques*))",
               '      (progn (princ "\\nFaltan estos bloques en la libreria: ") (foreach b f (princ (strcat b " "))))',
               '      (princ "\\nTodos los bloques existen. Puede ejecutar SKA_DIBUJAR.")))',
               "  (princ))",
               "(defun c:SKA_DIBUJAR (/ f oldlay)",
               f'  (if (not (ska:preparar {lisp_str(h["libreria"])})) (exit))',
               "  (if (setq f (ska:verificar *ska-bloques*))",
               '    (progn (princ "\\nFaltan bloques: ") (foreach b f (princ (strcat b " ")))',
               '      (initget "Si No")',
               '      (if (/= (getkword "\\nContinuar sin ellos? [Si/No] <No>: ") "Si") (exit))))',
               "  (if (not (ska:wdm)) (exit))",
               '  (command "_.UNDO" "_BE")',
               "  (setq *ska-ents* nil *ska-faltantes* nil *ska-puntos* nil)",
               "  (ska:sanear-wdm)",
               "  (ska:registrar-capa)"]
        txt += self.ops
        for s, p, hh, al in self.textos:
            txt.append(f"  (ska:texto {lisp_str(s)} {pt(p)} {hh} {al})")
        txt += ['  (command "_.UNDO" "_E")', "  (ska:fin))",
                f'(princ "\\nSkill planos-electricos-acade: escriba SKA_VERIFICAR y luego SKA_DIBUJAR (SKA_CABLES corrige la capa de cables). ({clave})")',
                "(princ)"]
        data = ("\n".join(txt) + "\n").replace("\r\n", "\n").replace("\n", "\r\n")
        data.encode("ascii")  # garantiza ASCII puro
        open(ruta, "w", encoding="ascii", newline="").write(data)

    def csv_componentes(self, ruta):
        with open(ruta, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["TAG", "TIPO", "BLOQUE", "PADRE/HIJO", "DESC1", "DESC2", "DESC3", "FABRICANTE", "CATALOGO",
                        "PINES", "X", "Y"])
            for c in self.comps:
                d = (c["desc"] + ["", "", ""])[:3]
                w.writerow([c["tag"], c["tipo"], c["bloque"], "hijo" if c["hijo"] else "padre", *d,
                            c["it"].get("fabricante", ""), c["it"].get("catalogo", ""),
                            "-".join(c["it"].get("pines", [])), f"{c['pos'][0]:.1f}", f"{c['pos'][1]:.1f}"])

    def csv_plc(self, ruta):
        plc = self.d["plc"]
        cols = ["CODE", "ADDR", "DESC1", "DESC2", "WIRENO", "TAG", "LOC", "BLOCK1", "TAG1", "DESC1_1", "MFG1", "CAT1"]
        with open(ruta, "w", encoding="cp1252", errors="replace", newline="") as f:
            w = csv.writer(f)
            w.writerow(cols)
            for mod in plc["modulos"]:
                for i, p in enumerate(mod["puntos"]):
                    w.writerow([mod["codigo"] if i == 0 else "", p.get("direccion", ""),
                                sin_acentos(p.get("desc", "")).upper(), sin_acentos(p.get("desc2", "")).upper(),
                                p.get("cable", ""), mod.get("tag", "") if i == 0 else "", mod.get("ubicacion", ""),
                                p.get("bloque", ""), p.get("tag", ""), sin_acentos(p.get("desc_componente", "")).upper(),
                                p.get("fabricante", ""), p.get("catalogo", "")])
                if mod.get("nueva_hoja"):
                    w.writerow(["NEW_DWG"] + [""] * (len(cols) - 1))

    def vista(self, ruta_dxf, ruta_png=None):
        import ezdxf
        from ezdxf.enums import TextEntityAlignment as TA
        doc = ezdxf.new("R2018", setup=True)
        doc.units = ezdxf.units.MM
        msp = doc.modelspace()
        for n, col in (("WIRES", 4), ("SIMBOLOS", 7), ("TAGS", 3), ("TEXTO", 8), ("MARCO", 7)):
            doc.layers.add(n, color=col)
        T = lambda s, p, hh=2.5, al=TA.MIDDLE_LEFT, lay="TAGS": msp.add_text(
            s, height=hh, dxfattribs={"layer": lay}).set_placement(p, align=al)
        L = lambda a, b, lay="SIMBOLOS": msp.add_line(a, b, dxfattribs={"layer": lay})
        for a, b in self.prev_lines:
            L(a, b, "WIRES")
        for c in self.comps:
            x, y = c["pos"]
            dib = c["dibujo"]
            L((x, y + 4), (x, y + 2.5)); L((x, y - 2.5), (x, y - 4))
            if dib in ("bobina", "bobina_t"):
                msp.add_lwpolyline([(x - 4, y - 2.5), (x + 4, y - 2.5), (x + 4, y + 2.5), (x - 4, y + 2.5)],
                                   close=True, dxfattribs={"layer": "SIMBOLOS"})
                if dib == "bobina_t":
                    msp.add_lwpolyline([(x - 7, y - 2.5), (x - 4, y - 2.5), (x - 4, y + 2.5), (x - 7, y + 2.5)],
                                       close=True, dxfattribs={"layer": "SIMBOLOS"})
            elif dib == "lampara":
                msp.add_circle((x, y), 2.5, dxfattribs={"layer": "SIMBOLOS"})
                L((x - 1.8, y - 1.8), (x + 1.8, y + 1.8)); L((x - 1.8, y + 1.8), (x + 1.8, y - 1.8))
            elif dib == "borne":
                L((x, y + 2.5), (x, y + 1)); L((x, y - 1), (x, y - 2.5))
                msp.add_circle((x, y), 1.0, dxfattribs={"layer": "SIMBOLOS"})
            elif dib == "fusible":
                msp.add_lwpolyline([(x - 1.2, y - 2.5), (x + 1.2, y - 2.5), (x + 1.2, y + 2.5), (x - 1.2, y + 2.5)],
                                   close=True, dxfattribs={"layer": "SIMBOLOS"})
                L((x, y + 2.5), (x, y - 2.5))
            else:  # contactos
                nc = dib.endswith("_nc")
                if nc:
                    L((x, y + 2.5), (x + 2.5, y - 2.0)); L((x, y + 2.5), (x + 3, y + 2.5))
                else:
                    L((x, y + 2.5), (x - 2.5, y - 2.0))
                L((x - 1, y - 2.5), (x + 1, y - 2.5) if not nc else (x, y - 2.5))
                if dib.startswith("pulsador"):
                    L((x - 1.2 if not nc else x + 1.2, y), (x - 6, y), "SIMBOLOS")
                    L((x - 6, y - 1.5), (x - 6, y + 1.5))
                if dib == "termico_nc":
                    msp.add_lwpolyline([(x - 8, y - 1.5), (x - 5, y - 1.5), (x - 5, y + 1.5), (x - 8, y + 1.5)],
                                       close=True, dxfattribs={"layer": "SIMBOLOS"})
                    L((x - 5, y), (x + 1.2, y))
            T(c["tag"], (x - TXT_DX, y + 2.0), H_TAG, TA.MIDDLE_RIGHT)
            for i, s_ in enumerate(c["desc"][:3]):
                T(s_.upper(), (x - TXT_DX, y - 2.5 - 3.5 * i), H_DESC, TA.MIDDLE_RIGHT, "TEXTO")
            for k_, v_ in c["attrs"]:
                if k_ in ("TERM01", "TERM02"):
                    T(v_, (x + 1.5, y + (4 if k_ == "TERM01" else -4)), 2.0, TA.MIDDLE_LEFT, "TEXTO")
        for s, p, hh, al in self.textos:
            T(s, p, hh, {0: TA.MIDDLE_LEFT, 1: TA.MIDDLE_CENTER, 2: TA.MIDDLE_RIGHT}[al], "TEXTO")
        # hoja A3 de referencia
        msp.add_lwpolyline([(0, 0), (420, 0), (420, 297), (0, 297)], close=True, dxfattribs={"layer": "MARCO"})
        msp.add_lwpolyline([(20, 10), (410, 10), (410, 287), (20, 287)], close=True, dxfattribs={"layer": "MARCO"})
        T("VISTA PREVIA - el dibujo inteligente se genera con el .lsp en AutoCAD Electrical", (25, 15), 3.0, lay="TEXTO")
        doc.set_modelspace_vport(height=310, center=(210, 148.5))
        doc.saveas(ruta_dxf)
        if ruta_png:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            from ezdxf.addons.drawing import RenderContext, Frontend
            from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
            x0, ytop = self.h["origen"]
            bx0, bx1 = x0 - 15, self.x1 + 45
            by0, by1 = self.h["riel_inferior"] - 10, ytop + 20
            w, hh = bx1 - bx0, by1 - by0
            fig = plt.figure(figsize=(14, 14 * hh / w))
            ax = fig.add_axes([0, 0, 1, 1])
            Frontend(RenderContext(doc), MatplotlibBackend(ax)).draw_layout(msp)
            ax.set_aspect("equal", adjustable="box"); ax.set_xlim(bx0, bx1); ax.set_ylim(by0, by1)
            fig.savefig(ruta_png, dpi=110, facecolor="#212830")


def main(src, outdir, png):
    d = json.load(open(src, encoding="utf-8"))
    if d.get("modo") == "libre":
        sys.path.insert(0, AQUI)
        from libre import main_libre
        return main_libre(d, src, outdir, png)
    clave = d.get("clave", os.path.splitext(os.path.basename(src))[0])
    os.makedirs(outdir, exist_ok=True)
    e = Esquema(d)
    try:
        e.construir()
    except Error as err:
        sys.exit(f"ERROR: {err}")
    base = os.path.join(outdir, clave)
    e.lisp(base + ".lsp", clave)
    e.csv_componentes(base + "_componentes.csv")
    if d.get("plc"):
        e.csv_plc(base + "_plc.csv")
    e.vista(base + "_vista.dxf", base + "_vista.png" if png else None)
    nv = sorted({c["bloque"] for c in e.comps if not MAPA[c["tipo"]].get("verificado")})
    print(f"LSP: {base}.lsp | componentes {len(e.comps)} | ramas {len(d['ramas'])} | ancho hasta x={e.x1:.0f} mm")
    if nv:
        print("Bloques por confirmar en la libreria (SKA_VERIFICAR lo comprueba): " + ", ".join(nv))


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    main(a[0], a[1], "--png" in a)
