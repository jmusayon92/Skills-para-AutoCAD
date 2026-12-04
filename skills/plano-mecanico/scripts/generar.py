"""Plano de fabricación mecánico (ISO) en DXF para AutoCAD: piezas de revolución (ejes, bujes, poleas, bridas)
y placas (bridas planas, platinas, soportes), con lámina ISO a escala normalizada, cotas, ajustes ISO 286,
tolerancias generales ISO 2768, rugosidad y rótulo ISO 7200.

Uso:  python generar.py pieza.json salida.dxf [--png vista.png]
Medidas en mm. Ver SKILL.md. Inspirado en "brida-mecanica" de santmun/autocad-claude-skills (MIT).
"""
import json, math, sys
import ezdxf
from ezdxf import bbox
from ezdxf.enums import TextEntityAlignment as TA

# ------------------------------------------------------------------ ISO 286-2 (µm), rangos de diámetro nominal
RANGOS = [3, 6, 10, 18, 30, 50, 80, 120, 180, 250, 315, 400, 500]
IT = {5: [4, 5, 6, 8, 9, 11, 13, 15, 18, 20, 23, 25, 27],
      6: [6, 8, 9, 11, 13, 16, 19, 22, 25, 29, 32, 36, 40],
      7: [10, 12, 15, 18, 21, 25, 30, 35, 40, 46, 52, 57, 63],
      8: [14, 18, 22, 27, 33, 39, 46, 54, 63, 72, 81, 89, 97],
      9: [25, 30, 36, 43, 52, 62, 74, 87, 100, 115, 130, 140, 155],
      10: [40, 48, 58, 70, 84, 100, 120, 140, 160, 185, 210, 230, 250],
      11: [60, 75, 90, 110, 130, 160, 190, 220, 250, 290, 320, 360, 400]}
# desviación fundamental de ejes: es (f, g, h) o ei (k, m, n, p); k vale para IT4 a IT7
DESV_EJE = {"f": [-6, -10, -13, -16, -20, -25, -30, -36, -43, -50, -56, -62, -68],
            "g": [-2, -4, -5, -6, -7, -9, -10, -12, -14, -15, -17, -18, -20],
            "h": [0] * 13,
            "k": [0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5],
            "m": [2, 4, 6, 7, 8, 9, 11, 13, 15, 17, 20, 21, 23],
            "n": [4, 8, 10, 12, 15, 17, 20, 23, 27, 31, 34, 37, 40],
            "p": [6, 12, 15, 18, 22, 26, 32, 37, 43, 50, 56, 62, 68]}
ISO2768 = {  # clase: límites de rango -> ± mm
    "f": [0.05, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5], "m": [0.1, 0.1, 0.2, 0.3, 0.5, 0.8, 1.2],
    "c": [0.2, 0.3, 0.5, 0.8, 1.2, 2.0, 3.0], "v": [None, 0.5, 1.0, 1.5, 2.5, 4.0, 6.0]}
R2768 = ["0.5 – 3", "3 – 6", "6 – 30", "30 – 120", "120 – 400", "400 – 1000", "1000 – 2000"]
ESCALAS = [(5, 1), (2, 1), (1, 1), (1, 2), (1, 5), (1, 10), (1, 20)]       # ISO 5455
HOJAS = {"A4": (297, 210), "A3": (420, 297), "A2": (594, 420), "A1": (841, 594)}


def ajuste(d, cod):
    """'h7' -> (es, ei) en mm para el diámetro d. Mayúscula = agujero (H, G, F, JS)."""
    cod = cod.strip()
    letra = cod.rstrip("0123456789"); g = int(cod[len(letra):])
    i = next(k for k, r in enumerate(RANGOS) if d <= r)
    it = IT[g][i]
    if letra.lower() == "js":
        return it / 2000, -it / 2000
    if letra.islower():
        f = DESV_EJE[letra][i]
        es, ei = (f, f - it) if letra in "fgh" else (f + it, f)
    else:
        if letra not in ("H", "G", "F"):
            raise ValueError(f"ajuste de agujero '{cod}' no soportado (usa H, G, F o JS)")
        EI = -DESV_EJE[letra.lower()][i]
        es, ei = EI + it, EI
    return es / 1000, ei / 1000


def fmt_tol(d, cod):
    es, ei = ajuste(d, cod)
    s = lambda v: "0" if abs(v) < 1e-9 else f"{v:+.3f}"
    return f"{cod} ({s(es)}/{s(ei)})"


class Plano:
    def __init__(self, d):
        self.d = d
        self.doc = ezdxf.new("R2018", setup=True)
        self.doc.units = ezdxf.units.MM
        self.msp = self.doc.modelspace()
        for n, c, lt, lw in (("M-VISIBLE", 7, "CONTINUOUS", 50), ("M-OCULTA", 8, "DASHED", 25), ("M-EJES", 1, "CENTER", 18),
                             ("M-ACHURADO", 4, "CONTINUOUS", 18), ("M-COTAS", 3, "CONTINUOUS", 18), ("M-TEXTOS", 7, "CONTINUOUS", 25),
                             ("M-MARCO", 7, "CONTINUOUS", 70), ("M-ROTULO", 7, "CONTINUOUS", 25)):
            self.doc.layers.add(n, color=c, linetype=lt, lineweight=lw)
        self.doc.styles.add("ISO", font="isocp.shx")
        self.k = 1.0  # mm de modelo por mm de papel (se fija con la escala)
        self.notas_ra = set()
        self.ajustes = []
        self.n_ext = self.n_izq = 0

    # escala: medidas reales 1:1 en el modelo; el marco y los textos se escalan por k
    def preparar_estilos(self):
        k = self.k
        ds = self.doc.dimstyles.new("ISO")
        for a, v in dict(dimtxt=3.5 * k, dimasz=3.0 * k, dimexe=2.0 * k, dimexo=1.0 * k, dimgap=1.0 * k, dimdec=2, dimzin=8,
                         dimtad=1, dimtih=0, dimtoh=0, dimclrd=3, dimclre=3, dimtxsty="ISO", dimdsep=44).items():
            ds.dxf.set(a, v)
        self.doc.header["$LTSCALE"] = k
        self.doc.header["$DIMSCALE"] = 1

    def T(self, s, p, h=3.5, al=TA.MIDDLE_CENTER, lay="M-TEXTOS", rot=0):
        self.msp.add_text(s, height=h * self.k, rotation=rot, dxfattribs={"layer": lay, "style": "ISO"}).set_placement(p, align=al)

    def L(self, a, b, lay="M-VISIBLE"):
        self.msp.add_line(a, b, dxfattribs={"layer": lay})

    def dim(self, p1, p2, base, ang=0, text="<>"):
        self.msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=ang, text=text, dimstyle="ISO",
                                dxfattribs={"layer": "M-COTAS"}).render()

    def rugosidad(self, p, ra, ang=0):
        """Símbolo ISO 1302 (mecanizado obligatorio) con Ra, apoyado en p, apuntando hacia abajo."""
        k = self.k
        x, y = p
        self.L((x, y), (x - 2.5 * k, y + 4.3 * k), "M-COTAS"); self.L((x, y), (x + 5 * k, y + 8.6 * k), "M-COTAS")
        self.L((x - 2.5 * k, y + 4.3 * k), (x + 2.5 * k, y + 4.3 * k), "M-COTAS")
        self.L((x + 5 * k, y + 8.6 * k), (x + 14 * k, y + 8.6 * k), "M-COTAS")
        self.T(f"Ra {ra}", (x + 5.5 * k, y + 9.5 * k), 2.5, TA.BOTTOM_LEFT, "M-COTAS")
        self.notas_ra.add(ra)

    # ------------------------------------------------------------------ pieza de revolución
    def revolucion(self):
        d = self.d
        segs = d["segmentos"]
        k = self.k
        x = 0.0
        tramos = []
        for s in segs:
            tramos.append((x, x + s["L"], s))
            x += s["L"]
        Lt = x
        Rmax = max(s["d"] for s in segs) / 2
        corte = d.get("vista", "media_seccion" if any(s.get("di") for s in segs) else "exterior")
        # contorno superior (exterior) y, si hay corte, inferior con achurado
        def perfil(sig):
            pts = []
            for x0, x1, s in tramos:
                r = s["d"] / 2; c = s.get("chaflan", 0)
                cl, cr = (c if s.get("chaflan_lado", "ambos") in ("ambos", "izq") else 0), (c if s.get("chaflan_lado", "ambos") in ("ambos", "der") else 0)
                pts += [(x0, sig * (r - cl)), (x0 + cl, sig * r), (x1 - cr, sig * r), (x1, sig * (r - cr))]
            return pts
        sup = perfil(1)
        self.msp.add_lwpolyline([(0, 0)] + sup + [(Lt, 0)], dxfattribs={"layer": "M-VISIBLE"})
        # líneas de hombro (cambios de diámetro) en la mitad exterior
        for x0, x1, s in tramos:
            for xx in (x0, x1):
                self.L((xx, 0), (xx, s["d"] / 2 - s.get("chaflan", 0) if xx in (0, Lt) else s["d"] / 2))
        if corte == "media_seccion":
            inf = perfil(-1)
            # agujero interior: di por segmento (0 = macizo)
            bore = []
            for x0, x1, s in tramos:
                ri = s.get("di", 0) / 2
                bore += [(x0, -ri), (x1, -ri)]
            cont = [bore[0]] + inf + [bore[-1]] + bore[::-1]
            self.msp.add_lwpolyline(cont, close=True, dxfattribs={"layer": "M-VISIBLE"})
            h = self.msp.add_hatch(dxfattribs={"layer": "M-ACHURADO"})
            h.set_pattern_fill("ANSI31", color=4, scale=0.5 * k)
            h.paths.add_polyline_path(cont, is_closed=True)
            # interior visible en la mitad superior (líneas ocultas del agujero)
            for x0, x1, s in tramos:
                if s.get("di"):
                    self.L((x0, s["di"] / 2), (x1, s["di"] / 2), "M-OCULTA")
        else:
            inf = perfil(-1)
            self.msp.add_lwpolyline([(0, 0)] + inf + [(Lt, 0)], dxfattribs={"layer": "M-VISIBLE"})
            for x0, x1, s in tramos:
                for xx in (x0, x1):
                    self.L((xx, 0), (xx, -(s["d"] / 2 - s.get("chaflan", 0) if xx in (0, Lt) else s["d"] / 2)))
                if s.get("di"):
                    for sg in (1, -1):
                        self.L((x0, sg * s["di"] / 2), (x1, sg * s["di"] / 2), "M-OCULTA")
        self.L((-6 * k, 0), (Lt + 6 * k, 0), "M-EJES")
        # agujeros axiales (bridas): se muestran girados al plano de corte
        for a in d.get("agujeros", []):
            x0, x1, s = tramos[a["segmento"]]
            for sg in ((1, -1) if corte == "media_seccion" else (1,)):
                yc = sg * a["pcd"] / 2
                self.L((x0 - 2 * k, yc), (x1 + 2 * k, yc), "M-EJES")
                for yy in (yc - a["d"] / 2, yc + a["d"] / 2):
                    self.L((x0, yy), (x1, yy), "M-VISIBLE" if sg < 0 and corte == "media_seccion" else "M-OCULTA")
        # chaveteros (vista superior del canal como rectángulo sobre el eje)
        for cv in d.get("chaveteros", []):
            x0, x1, s = tramos[cv["segmento"]]
            xa = x0 + cv.get("desde", (s["L"] - cv["L"]) / 2)
            b = cv["b"]; r = b / 2
            self.msp.add_lwpolyline([(xa + r, r), (xa + cv["L"] - r, r)], dxfattribs={"layer": "M-VISIBLE"})
            self.msp.add_lwpolyline([(xa + r, -r), (xa + cv["L"] - r, -r)], dxfattribs={"layer": "M-VISIBLE"})
            self.msp.add_arc((xa + r, 0), r, 90, 270, dxfattribs={"layer": "M-VISIBLE"})
            self.msp.add_arc((xa + cv["L"] - r, 0), r, 270, 90, dxfattribs={"layer": "M-VISIBLE"})
            self.dim((xa, r), (xa + cv["L"], r), (0, r + (s["d"] / 2 - r) * 0.5), text=f"<> CHAV. {b:g}x{cv['t1']:g}")
        # cotas: diámetros (a la izquierda de cada tramo, apiladas), longitudes en cadena y total
        for idx, (x0, x1, s) in enumerate(tramos):
            txt = "Ø<>" + (f" {s['tol']}" if s.get("tol") else "")
            if s.get("tol"):
                self.ajustes.append((f"Ø{s['d']:g} {s['tol']}", *ajuste(s["d"], s["tol"])))
            xm = (x0 + x1) / 2
            cvs = [c for c in d.get("chaveteros", []) if c["segmento"] == idx]
            if cvs:  # cota de diámetro en la zona libre del chavetero
                libre = cvs[0].get("desde", (s["L"] - cvs[0]["L"]) / 2)
                xm = x0 + libre / 2
            if s["L"] < 14 * k:  # tramo corto (discos, bridas): cota fuera de la pieza, a la derecha
                self.dim((x1, s["d"] / 2), (x1, -s["d"] / 2), (Lt + (10 + 9 * self.n_ext) * k, 0), 90, txt)
                self.n_ext += 1
            else:
                self.dim((xm, s["d"] / 2), (xm, -s["d"] / 2), (xm, 0), 90, txt)
            if s.get("di") and s["L"] < 14 * k:
                if not any(t[2].get("di") == s["di"] and t[0] < x0 for t in tramos):
                    self.dim((x0, s["di"] / 2), (x0, -s["di"] / 2), (-(10 + 9 * self.n_izq) * k, 0), 90,
                             "Ø<>" + (f" {s['tol_di']}" if s.get("tol_di") else ""))
                    self.n_izq += 1
            elif s.get("di"):
                txti = "Ø<>" + (f" {s['tol_di']}" if s.get("tol_di") else "")
                if s.get("tol_di"):
                    self.ajustes.append((f"Ø{s['di']:g} {s['tol_di']}", *ajuste(s["di"], s["tol_di"])))
                xq = x0 + (x1 - x0) * 0.75
                self.dim((xq, s["di"] / 2), (xq, -s["di"] / 2), (xq, 0), 90, txti)
            if s.get("ra"):
                self.rugosidad((x0 + (x1 - x0) * 0.3, s["d"] / 2), s["ra"])
        yb = -Rmax - 10 * k
        for x0, x1, s in tramos:
            self.dim((x0, -s["d"] / 2), (x1, -s["d"] / 2), (0, yb))
        self.dim((0, -tramos[0][2]["d"] / 2), (Lt, -tramos[-1][2]["d"] / 2), (0, yb - 9 * k))
        ch = sorted({s["chaflan"] for s in segs if s.get("chaflan")})
        if ch:
            self.T("CHAFLANES " + ", ".join(f"{c:g} x 45°" for c in ch), (Lt / 2, Rmax + 12 * k), 2.5)
        self.T("CORTE A-A" if corte == "media_seccion" else "VISTA FRONTAL", (Lt / 2, yb - 18 * k), 3.5)
        # vista lateral (primer ángulo: la vista desde la izquierda va a la derecha)
        if d.get("vista_lateral", True):
            cx = Lt + Rmax + 30 * k
            for s in sorted(segs, key=lambda s: -s["d"]):
                self.msp.add_circle((cx, 0), s["d"] / 2, dxfattribs={"layer": "M-VISIBLE"})
            for s in segs:
                if s.get("di"):
                    self.msp.add_circle((cx, 0), s["di"] / 2, dxfattribs={"layer": "M-VISIBLE"})
            for a in d.get("agujeros", []):
                n = a["n"]
                self.msp.add_circle((cx, 0), a["pcd"] / 2, dxfattribs={"layer": "M-EJES"})
                for j in range(n):
                    t = 2 * math.pi * j / n + math.pi / 2 + (math.pi / n if a.get("a_horcajadas", True) else 0)
                    hx, hy = cx + a["pcd"] / 2 * math.cos(t), a["pcd"] / 2 * math.sin(t)
                    self.msp.add_circle((hx, hy), a["d"] / 2, dxfattribs={"layer": "M-VISIBLE"})
                    self.L((hx - a["d"] * 0.8 * math.cos(t), hy - a["d"] * 0.8 * math.sin(t)),
                           (hx + a["d"] * 0.8 * math.cos(t), hy + a["d"] * 0.8 * math.sin(t)), "M-EJES")
                t = math.pi / 2 + math.pi / n
                tip = (cx + (a["pcd"] / 2 + a["d"] / 2) * math.cos(t), (a["pcd"] / 2 + a["d"] / 2) * math.sin(t))
                lab = (cx + Rmax * 0.9, Rmax + 8 * k)
                self.msp.add_leader([tip, lab, (lab[0] + 6 * k, lab[1])], dimstyle="ISO", dxfattribs={"layer": "M-COTAS"})
                self.T(f"{n} x Ø{a['d']:g} EQ. EN Ø{a['pcd']:g}", (lab[0] + 7 * k, lab[1]), 2.5, TA.MIDDLE_LEFT)
            e = Rmax + 6 * k
            self.L((cx - e, 0), (cx + e, 0), "M-EJES"); self.L((cx, -e), (cx, e), "M-EJES")
            self.T("VISTA LATERAL", (cx, yb - 18 * k), 3.5)
        # peso: volumen de revolución menos agujeros
        vol = sum(math.pi * ((s["d"] / 2) ** 2 - (s.get("di", 0) / 2) ** 2) * s["L"] for s in segs)
        for a in d.get("agujeros", []):
            vol -= a["n"] * math.pi * (a["d"] / 2) ** 2 * segs[a["segmento"]]["L"]
        return vol

    # ------------------------------------------------------------------ placa
    def placa(self):
        d = self.d
        k = self.k
        W, H, e, rc = d["ancho"], d["alto"], d["espesor"], d.get("radio_esquinas", 0)
        m = self.msp
        if rc:
            pts = [(rc, 0, 0), (W - rc, 0, math.tan(math.radians(22.5))), (W, rc, 0), (W, H - rc, math.tan(math.radians(22.5))),
                   (W - rc, H, 0), (rc, H, math.tan(math.radians(22.5))), (0, H - rc, 0), (0, rc, math.tan(math.radians(22.5)))]
            m.add_lwpolyline(pts, format="xyb", close=True, dxfattribs={"layer": "M-VISIBLE"})
        else:
            m.add_lwpolyline([(0, 0), (W, 0), (W, H), (0, H)], close=True, dxfattribs={"layer": "M-VISIBLE"})
        xs, ys = set(), set()
        for a in d.get("agujeros", []):
            m.add_circle((a["x"], a["y"]), a["d"] / 2, dxfattribs={"layer": "M-VISIBLE"})
            c = a["d"] / 2 + 2 * k
            self.L((a["x"] - c, a["y"]), (a["x"] + c, a["y"]), "M-EJES"); self.L((a["x"], a["y"] - c), (a["x"], a["y"] + c), "M-EJES")
            xs.add(a["x"]); ys.add(a["y"])
        for r in d.get("ranuras", []):  # colisos horizontales
            x0, y0, Lr, w = r["x"], r["y"], r["L"], r["ancho"]
            m.add_line((x0, y0 + w / 2), (x0 + Lr, y0 + w / 2), dxfattribs={"layer": "M-VISIBLE"})
            m.add_line((x0, y0 - w / 2), (x0 + Lr, y0 - w / 2), dxfattribs={"layer": "M-VISIBLE"})
            m.add_arc((x0, y0), w / 2, 90, 270, dxfattribs={"layer": "M-VISIBLE"}); m.add_arc((x0 + Lr, y0), w / 2, 270, 90, dxfattribs={"layer": "M-VISIBLE"})
            self.L((x0 - w, y0), (x0 + Lr + w, y0), "M-EJES")
            xs.update([x0, x0 + Lr]); ys.add(y0)
            self.T(f"COLISO {w:g} x {Lr + w:g}", (x0 + Lr / 2, y0 + w / 2 + 3 * k), 2.5)
        # acotado en paralelo desde la referencia (esquina inferior izquierda), ISO 129-1
        for i, x in enumerate(sorted(xs)):
            self.dim((0, 0), (x, 0), (0, -8 * k - i * 7 * k))
        yb = -8 * k - len(xs) * 7 * k
        self.dim((0, 0), (W, 0), (0, yb))
        for i, y in enumerate(sorted(ys)):
            self.dim((0, 0), (0, y), (-8 * k - i * 7 * k, 0), 90)
        self.dim((0, 0), (0, H), (-8 * k - len(ys) * 7 * k, 0), 90)
        # notas de agujeros agrupadas
        grupos = {}
        for a in d.get("agujeros", []):
            grupos.setdefault((a["d"], a.get("tol", ""), a.get("pasante", True)), []).append(a)
        for j, ((dd, tol, pas), lst) in enumerate(grupos.items()):
            a = lst[0]
            tip = (a["x"] + dd / 2 * 0.707, a["y"] + dd / 2 * 0.707)
            lab = (a["x"] + dd / 2 + 10 * k, a["y"] + dd / 2 + 10 * k + j * 2 * k)
            m.add_leader([tip, lab, (lab[0] + 5 * k, lab[1])], dimstyle="ISO", dxfattribs={"layer": "M-COTAS"})
            if tol:
                self.ajustes.append((f"Ø{dd:g} {tol}", *ajuste(dd, tol)))
            txt = f"{len(lst)} x Ø{dd:g}" + (f" {tol}" if tol else "") + (" PASANTE" if pas else f" x {a.get('prof', 0):g} PROF.")
            self.T(txt, (lab[0] + 6 * k, lab[1]), 2.5, TA.MIDDLE_LEFT)
        if rc:
            self.T(f"R{rc:g} (4 ESQUINAS)", (W - rc * 0.3, H + 4 * k), 2.5, TA.MIDDLE_RIGHT)
        if d.get("ra"):
            self.rugosidad((W * 0.6, H), d["ra"])
        self.T("VISTA FRONTAL", (W / 2, yb - 9 * k), 3.5)
        # vista lateral (espesor) a la derecha, con agujeros ocultos
        cx = W + 25 * k
        m.add_lwpolyline([(cx, 0), (cx + e, 0), (cx + e, H), (cx, H)], close=True, dxfattribs={"layer": "M-VISIBLE"})
        for a in d.get("agujeros", []):
            for yy in (a["y"] - a["d"] / 2, a["y"] + a["d"] / 2):
                self.L((cx, yy), (cx + e, yy), "M-OCULTA")
            self.L((cx - 2 * k, a["y"]), (cx + e + 2 * k, a["y"]), "M-EJES")
        self.dim((cx, H), (cx + e, H), (0, H + 8 * k))
        self.T("VISTA LATERAL", (cx + e / 2, yb - 9 * k), 3.5)
        vol = W * H * e - (4 - math.pi) * rc ** 2 * e - sum(math.pi * (a["d"] / 2) ** 2 * e for a in d.get("agujeros", []))
        vol -= sum((r["L"] * r["ancho"] + math.pi * (r["ancho"] / 2) ** 2) * e for r in d.get("ranuras", []))
        return vol

    # ------------------------------------------------------------------ lámina
    def lamina(self, vol, esc_txt, nom):
        d, k, m = self.d, self.k, self.msp
        Wp, Hp = HOJAS[nom]
        ext = bbox.extents(m)
        cx, cy = (ext.extmin.x + ext.extmax.x) / 2, (ext.extmin.y + ext.extmax.y) / 2
        # área útil: marco menos rótulo (abajo a la derecha, 180 x 56 mm) y bloque de notas (izquierda abajo)
        X0 = cx - (Wp / 2) * k; Y0 = cy - (Hp / 2) * k - 22 * k
        X1, Y1 = X0 + Wp * k, Y0 + Hp * k
        R = lambda a, b, c, e, lay="M-MARCO": m.add_lwpolyline([(a, b), (c, b), (c, e), (a, e)], close=True, dxfattribs={"layer": lay})
        R(X0, Y0, X1, Y1, "M-ROTULO")
        fx0, fy0, fx1, fy1 = X0 + 20 * k, Y0 + 10 * k, X1 - 10 * k, Y1 - 10 * k
        R(fx0, fy0, fx1, fy1)
        # rótulo ISO 7200 (180 mm)
        M = d.get("membrete", {})
        rx0 = fx1 - 180 * k; rh = 8 * k
        dens = d.get("densidad_g_cm3", 7.85)
        peso = vol * dens / 1e6
        filas = [("TÍTULO", d.get("titulo", "PIEZA")), ("MATERIAL", d.get("material", "-")),
                 ("PESO", f"{peso:.3f} kg (ρ = {dens} g/cm³)"), ("NORMA / TRATAMIENTO", d.get("norma", "-")),
                 ("PROPIETARIO", M.get("empresa", "-")), ("DIBUJÓ / REVISÓ", f"{M.get('dibujo', '-')} / {M.get('reviso', '-')}"),
                 ("FECHA", M.get("fecha", "-"))]
        top = fy0 + rh * len(filas)
        R(rx0, fy0, fx1, top)
        for i, (kk, v) in enumerate(filas):
            yy = top - (i + 1) * rh
            m.add_line((rx0, yy), (fx1 - 55 * k, yy), dxfattribs={"layer": "M-ROTULO"})
            self.T(kk, (rx0 + 1.5 * k, yy + rh - 1.8 * k), 1.8, TA.MIDDLE_LEFT, "M-ROTULO")
            self.T(str(v) if kk == "PESO" else str(v).upper(), (rx0 + 32 * k, yy + rh * 0.42), 3.5 if kk == "TÍTULO" else 2.5, TA.MIDDLE_LEFT, "M-ROTULO")
        xs = fx1 - 55 * k
        m.add_line((xs, fy0), (xs, top), dxfattribs={"layer": "M-ROTULO"})
        for j, (kk, v, hh) in enumerate((("N° DE PLANO", M.get("plano", "M-01"), 6), ("ESCALA", esc_txt, 5), ("FORMATO / HOJA", f"{nom}  1/1", 3.5))):
            y1_ = top - j * (top - fy0) / 3; y0_ = top - (j + 1) * (top - fy0) / 3
            m.add_line((xs, y0_), (fx1, y0_), dxfattribs={"layer": "M-ROTULO"})
            self.T(kk, (xs + 1.5 * k, y1_ - 2 * k), 1.8, TA.MIDDLE_LEFT, "M-ROTULO")
            self.T(v, (xs + 27 * k, (y0_ + y1_) / 2 - 1 * k), hh, TA.MIDDLE_CENTER, "M-ROTULO")
        # símbolo de proyección (ISO 5456-2)
        proy = d.get("proyeccion", "primer")
        px, py = rx0 - 22 * k, fy0 + 14 * k
        cone = [(px - 8 * k, py - 3 * k), (px - 8 * k, py + 3 * k), (px, py + 5 * k), (px, py - 5 * k)]
        circ_x = px + 8 * k if proy == "primer" else px - 16 * k
        if proy != "primer":
            cone = [(x + 16 * k, y) for x, y in cone]
        m.add_lwpolyline(cone, close=True, dxfattribs={"layer": "M-ROTULO"})
        m.add_circle((circ_x, py), 5 * k, dxfattribs={"layer": "M-ROTULO"}); m.add_circle((circ_x, py), 3 * k, dxfattribs={"layer": "M-ROTULO"})
        self.T("PRIMER ÁNGULO (ISO E)" if proy == "primer" else "TERCER ÁNGULO (ISO A)", (px, py - 9 * k), 2.0, TA.MIDDLE_CENTER, "M-ROTULO")
        # tolerancias generales ISO 2768
        cl = d.get("tolerancia_general", "m")
        tx, ty = fx0 + 5 * k, fy0 + 5 * k
        vals = ISO2768[cl]
        filas = [(r, f"±{v:g}") for r, v in zip(R2768, vals) if v is not None][:6]
        rw = 5 * k
        self.T(f"TOLERANCIAS GENERALES ISO 2768-{cl}{d.get('tolerancia_geom', 'K')}", (tx, ty + (len(filas) + 1) * rw + 2 * k), 2.5, TA.BOTTOM_LEFT)
        for i, (r, v) in enumerate([("RANGO (mm)", "TOL.")] + filas):
            yy = ty + (len(filas) - i) * rw
            R(tx, yy, tx + 30 * k, yy + rw, "M-ROTULO"); R(tx + 30 * k, yy, tx + 45 * k, yy + rw, "M-ROTULO")
            self.T(r, (tx + 1.5 * k, yy + rw / 2), 2.0, TA.MIDDLE_LEFT, "M-ROTULO"); self.T(v, (tx + 37.5 * k, yy + rw / 2), 2.0, TA.MIDDLE_CENTER, "M-ROTULO")
        # tabla de ajustes ISO 286 (límites calculados)
        if self.ajustes:
            ax0 = tx + 50 * k
            vistos, filas_a = set(), []
            for f in self.ajustes:
                if f[0] not in vistos:
                    vistos.add(f[0]); filas_a.append(f)
            filas_a = filas_a[:6]
            self.T("AJUSTES ISO 286", (ax0, ty + (len(filas_a) + 1) * rw + 2 * k), 2.5, TA.BOTTOM_LEFT)
            sg = lambda v: "0" if abs(v) < 1e-9 else f"{v:+.3f}"
            for i, (nomb, es, ei) in enumerate([("COTA", "SUP.", "INF.")] + filas_a):
                yy = ty + (len(filas_a) - i) * rw
                for j, (w_, v) in enumerate(((22, nomb), (14, es if i == 0 else sg(es)), (14, ei if i == 0 else sg(ei)))):
                    xx = ax0 + (0, 22, 36)[j] * k
                    R(xx, yy, xx + w_ * k, yy + rw, "M-ROTULO")
                    self.T(v, (xx + w_ * k / 2, yy + rw / 2), 2.0, TA.MIDDLE_CENTER, "M-ROTULO")
        # rugosidad general y notas (sobre el rótulo)
        notas = d.get("notas", ["Cotas en milímetros.", "Eliminar rebabas y aristas vivas 0.5 x 45°.",
                                "Ajustes según ISO 286-1/-2. Tolerancias no indicadas según ISO 2768."])
        if d.get("ra_general"):
            notas = [f"Rugosidad general Ra {d['ra_general']} µm (ISO 21920 / ISO 1302), salvo indicación."] + notas
        ny0 = top + 3 * k
        for i, n in enumerate(notas[::-1]):
            self.T(f"{len(notas) - i}. {n}", (rx0, ny0 + i * 4.2 * k), 2.2, TA.BOTTOM_LEFT)
        self.T("NOTAS", (rx0, ny0 + len(notas) * 4.2 * k + 1 * k), 2.5, TA.BOTTOM_LEFT)
        self.doc.set_modelspace_vport(height=Hp * k * 1.04, center=((X0 + X1) / 2, (Y0 + Y1) / 2))
        return peso, (X0, Y0, X1, Y1)

    def generar(self, out, png=None):
        d = self.d
        tipo = d.get("tipo", "revolucion")
        # tamaño aproximado de la pieza para elegir escala y hoja
        if tipo == "revolucion":
            Lt = sum(s["L"] for s in d["segmentos"]); D = max(s["d"] for s in d["segmentos"])
            w, h = Lt + D + 60, D + 60
        else:
            w, h = d["ancho"] + d["espesor"] + 60, d["alto"] + 50
        nom = d.get("hoja")
        elegida = None
        # preferir la escala más grande posible (ISO 5455) en A4/A3; si no entra, pasar a A2/A1
        for grupo in ([nom] if nom else ["A4", "A3"], [] if nom else ["A2", "A1"]):
            for a, b in ESCALAS:
                if d.get("escala") and d["escala"] != f"{a}:{b}":
                    continue
                for hn in grupo:
                    Wp, Hp = HOJAS[hn]
                    uw, uh = Wp - 40, Hp - 110            # área útil sin márgenes, rótulo, notas y tablas
                    if w * a / b <= uw and h * a / b <= uh:
                        elegida = (hn, a, b); break
                if elegida:
                    break
            if elegida:
                break
        if not elegida:
            elegida = (nom or "A1", 1, 20)
            print("AVISO: la pieza no entra en la hoja; se usa 1:20. Indica otra hoja o escala.")
        nom, a, b = elegida
        self.k = b / a
        self.preparar_estilos()
        vol = self.revolucion() if tipo == "revolucion" else self.placa()
        peso, _ = self.lamina(vol, f"{a}:{b}", nom)
        self.doc.saveas(out)
        print(f"DXF: {out} | {tipo} | hoja {nom} escala {a}:{b} | peso calculado {peso:.3f} kg")
        if png:
            import matplotlib; matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            from ezdxf.addons.drawing import RenderContext, Frontend
            from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
            Wp, Hp = HOJAS[nom]
            fig = plt.figure(figsize=(16, 16 * Hp / Wp)); ax = fig.add_axes([0, 0, 1, 1])
            Frontend(RenderContext(self.doc), MatplotlibBackend(ax)).draw_layout(self.msp)
            fig.savefig(png, dpi=130, facecolor="#212830"); print("PNG:", png)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    Plano(json.load(open(a[0], encoding="utf-8"))).generar(a[1], a[a.index("--png") + 1] if "--png" in a else None)
