"""Planta arquitectónica profesional (Perú, RNE) en DXF para AutoCAD, a escala real de impresión.

Uso:  python generar.py proyecto.json salida.dxf [--png vista.png]
Coordenadas en metros, a ejes de muro, origen en la esquina inferior izquierda de la construcción.
Ver SKILL.md para el formato. Todas las secciones salvo "ambientes" son opcionales.

Basado en "planta-arquitectonica" de santmun/autocad-claude-skills (MIT, (c) 2026 Santiago), adaptado a Perú:
lámina ISO A a la escala elegida, textos y cotas en mm de papel, cuadro de vanos, columnas, verificación
de vanos y alturas del RNE y membrete peruano.
"""
import json, math, sys
import ezdxf
from ezdxf import bbox
from ezdxf.enums import TextEntityAlignment as TA
from shapely.geometry import box, Point
from shapely.ops import unary_union

HOJAS = [("A3", 420, 297), ("A2", 594, 420), ("A1", 841, 594), ("A0", 1189, 841)]
ALIAS = {"ducha": "REGADERA", "inodoro": "WC", "lavatorio": "LAVABO", "refrigeradora": "REFRI", "cocina": "COCINETA",
         "recamara": "CAMA", "cama_2p": "CAMA", "cama_1p": "CAMA_IND", "velador": "BURO", "ropero": "CLOSET",
         "lavadero_ropa": "LAVADERO"}
# Anchos mínimos de vano de puerta (m) para vivienda. Valores de referencia del RNE (A.010 / A.020):
# verificar con la versión vigente y la norma del uso (A.040 educación, A.050 salud, A.120 accesibilidad...).
VANOS_MIN = {"ingreso": 0.90, "dormitorio": 0.80, "bano": 0.70, "interior": 0.80}


def R(b, x1, y1, x2, y2):
    b.add_lwpolyline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], close=True)


def bloques(doc):
    nb = doc.blocks.new
    b = nb("PUERTA"); b.add_line((0, 0), (0, 1)); b.add_arc((0, 0), 1, 0, 90)
    b = nb("VENTANA")
    for y in (-0.5, -0.06, 0.06, 0.5):
        b.add_line((0, y), (1, y))
    b.add_line((0, -0.5), (0, 0.5)); b.add_line((1, -0.5), (1, 0.5))
    b = nb("CAMA"); R(b, 0, 0, 1.4, 1.9); R(b, 0.08, 1.48, 0.66, 1.84); R(b, 0.74, 1.48, 1.32, 1.84)
    b.add_line((0, 1.25), (1.4, 0.55)); b.add_line((0, 1.4), (1.4, 1.4))
    b = nb("CAMA_IND"); R(b, 0, 0, 1.0, 1.9); R(b, 0.12, 1.48, 0.88, 1.84); b.add_line((0, 1.25), (1.0, 0.7))
    b = nb("BURO"); R(b, 0, 0, 0.45, 0.4); b.add_circle((0.225, 0.2), 0.1)
    b = nb("CLOSET"); R(b, 0, 0, 1.6, 0.6); b.add_line((0, 0.5), (1.6, 0.5))
    for x in (0.2, 0.5, 0.8, 1.1, 1.4):
        b.add_line((x, 0.5), (x - 0.12, 0.08))
    b = nb("ESCRITORIO"); R(b, 0, 0, 1.2, 0.6); R(b, 0.4, 0.65, 0.8, 1.05)
    b = nb("SOFA"); R(b, 0, 0, 2.2, 0.9); R(b, 0, 0, 2.2, 0.22); R(b, 0, 0, 0.2, 0.9); R(b, 2.0, 0, 2.2, 0.9)
    b.add_line((0.9, 0.22), (0.9, 0.9)); b.add_line((1.3, 0.22), (1.3, 0.9))
    b = nb("SILLON"); R(b, 0, 0, 0.8, 0.8); R(b, 0, 0, 0.8, 0.2); R(b, 0, 0, 0.15, 0.8); R(b, 0.65, 0, 0.8, 0.8)
    b = nb("MESA_CENTRO"); R(b, 0, 0, 1.2, 0.6); R(b, 0.05, 0.05, 1.15, 0.55)
    b = nb("MUEBLE_TV"); R(b, 0, 0, 1.8, 0.45); b.add_line((0.2, 0.4), (1.6, 0.4))
    b = nb("COMEDOR6"); R(b, 0.45, 0, 1.35, 1.8)
    for y in (0.15, 0.7, 1.25):
        R(b, 0, y, 0.4, y + 0.4); R(b, 1.4, y, 1.8, y + 0.4)
    b = nb("COMEDOR"); R(b, 0, 0.4, 1.2, 1.2)
    for cx in (0.3, 0.9):
        R(b, cx - 0.2, 0, cx + 0.2, 0.35); R(b, cx - 0.2, 1.25, cx + 0.2, 1.6)
    b = nb("WC"); R(b, 0, 0, 0.42, 0.2); b.add_ellipse((0.21, 0.45), major_axis=(0, 0.25), ratio=0.72)
    b = nb("LAVABO"); R(b, 0, 0, 0.55, 0.45); b.add_ellipse((0.275, 0.22), major_axis=(0.18, 0), ratio=0.65)
    b = nb("REGADERA"); R(b, 0, 0, 0.9, 0.9); b.add_line((0, 0), (0.9, 0.9)); b.add_line((0, 0.9), (0.9, 0)); b.add_circle((0.45, 0.45), 0.05)
    b = nb("COCINA_INTEGRAL"); R(b, 0, 0, 3.0, 0.6); R(b, 1.25, 0.08, 1.95, 0.52)
    b.add_line((1.6, 0.08), (1.6, 0.52)); b.add_circle((1.42, 0.3), 0.06); b.add_circle((1.78, 0.3), 0.06)
    for cx in (0.3, 0.68):
        for cy in (0.17, 0.43):
            b.add_circle((cx, cy), 0.1)
    b = nb("COCINETA"); R(b, 0, 0, 1.8, 0.6); R(b, 0.1, 0.08, 0.7, 0.52)
    for cx in (1.15, 1.5):
        for cy in (0.17, 0.43):
            b.add_circle((cx, cy), 0.09)
    b = nb("REFRI"); R(b, 0, 0, 0.75, 0.7); b.add_line((0, 0.6), (0.75, 0.6)); b.add_line((0.375, 0), (0.375, 0.6))
    b = nb("LAVADERO"); R(b, 0, 0, 0.7, 0.6); R(b, 0.08, 0.08, 0.62, 0.35); b.add_line((0.08, 0.42), (0.62, 0.42))
    b = nb("LAVADORA"); R(b, 0, 0, 0.65, 0.65); b.add_circle((0.325, 0.3), 0.22)
    b = nb("AUTO")
    b.add_lwpolyline([(0.15, 0), (1.75, 0), (1.9, 0.35), (1.9, 4.25), (1.75, 4.6), (0.15, 4.6), (0, 4.25), (0, 0.35)], close=True)
    R(b, 0.2, 1.1, 1.7, 1.9); R(b, 0.25, 3.2, 1.65, 3.8); b.add_line((0.2, 1.9), (0.25, 3.2)); b.add_line((1.7, 1.9), (1.65, 3.2))
    b = nb("ARBOL"); b.add_circle((0, 0), 1.0); b.add_circle((0, 0), 0.08)
    for k in range(8):
        a = math.radians(k * 45)
        b.add_line((0.12 * math.cos(a), 0.12 * math.sin(a)), (0.8 * math.cos(a + 0.3), 0.8 * math.sin(a + 0.3)))
    b = nb("MACETA"); b.add_circle((0, 0), 0.3); b.add_circle((0, 0), 0.15)


PISOS = {"ceramico": ("NET", 2.4, 0), "porcelanato": ("NET", 3.0, 0), "madera": ("LINE", 1.2, 0), "deck": ("LINE", 1.2, 90),
         "jardin": ("GRASS", 0.5, 0), "concreto": ("AR-CONC", 0.03, 0), "adoquin": ("BRICK", 0.6, 0)}


def tipo_ambiente(nombre):
    n = nombre.lower()
    if any(k in n for k in ("baño", "bano", "ss.hh", "sshh", "s.h.", "medio baño")):
        return "bano"
    if any(k in n for k in ("dormitorio", "habitación", "habitacion", "cuarto", "recámara")):
        return "dormitorio"
    return "interior"


def main(src, out, png=None):
    d = json.load(open(src, encoding="utf-8"))
    rooms = d.get("ambientes") or d["cuartos"]
    te, ti = d.get("muro_exterior", 0.25), d.get("muro_interior", 0.15)
    esc = float(str(d.get("membrete", {}).get("escala", "1/50")).replace("1:", "1/").split("/")[-1])
    pm = lambda mm: mm * esc / 1000.0                      # mm de papel -> m de modelo
    interiores = [r for r in rooms if not r.get("exterior")]
    doc = ezdxf.new("R2018", setup=True); doc.units = ezdxf.units.M
    msp = doc.modelspace()
    for n, c, lt in (("A-MUROS", 7, "CONTINUOUS"), ("A-MUROS-RELLENO", 8, "CONTINUOUS"), ("A-COLUMNAS", 7, "CONTINUOUS"),
                     ("A-PUERTAS", 2, "CONTINUOUS"), ("A-VENTANAS", 4, "CONTINUOUS"), ("A-MOBILIARIO", 3, "CONTINUOUS"),
                     ("A-SANITARIOS", 5, "CONTINUOUS"), ("A-PISOS", 251, "CONTINUOUS"), ("A-JARDIN", 94, "CONTINUOUS"),
                     ("A-COTAS", 1, "CONTINUOUS"), ("A-EJES", 8, "CENTER"), ("A-TEXTOS", 7, "CONTINUOUS"),
                     ("A-CORTES", 6, "DASHDOT"), ("A-LINDERO", 30, "PHANTOM"), ("A-VANOS", 4, "CONTINUOUS"),
                     ("A-ROTULO", 7, "CONTINUOUS"), ("A-MARCO", 7, "CONTINUOUS")):
        doc.layers.add(n, color=c, linetype=lt)
    doc.header["$LTSCALE"] = pm(0.5)
    doc.header["$PSLTSCALE"] = 0
    doc.styles.add("ARQ", font="arial.ttf")
    ds = doc.dimstyles.new("ARQ")
    for k, v in dict(dimtxt=pm(2.0), dimtsz=pm(1.0), dimexe=pm(1.25), dimexo=pm(1.5), dimgap=pm(0.6), dimdec=2, dimzin=0,
                     dimdsep=46, dimtad=1, dimclrd=1, dimclre=1, dimtxsty="ARQ").items():
        ds.dxf.set(k, v)
    bloques(doc)

    def txt(s, p, hmm=2.5, al=TA.MIDDLE_CENTER, col=256, lay="A-TEXTOS", rot=0):
        msp.add_text(s, height=pm(hmm), rotation=rot, dxfattribs={"layer": lay, "style": "ARQ", "color": col}).set_placement(p, align=al)

    def rect(x1, y1, x2, y2, lay="A-MARCO", **kw):
        msp.add_lwpolyline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], close=True, dxfattribs={"layer": lay, **kw})

    # ------------------------------------------------ terreno y exteriores
    T = d.get("terreno")
    if T:
        rect(T["x"], T["y"], T["x"] + T["ancho"], T["y"] + T["largo"], "A-LINDERO", lineweight=35)
    for r in rooms:
        piso = r.get("piso")
        if piso in PISOS:
            pat, sc, ang = PISOS[piso]
            h = msp.add_hatch(dxfattribs={"layer": "A-JARDIN" if piso == "jardin" else "A-PISOS"})
            h.set_pattern_fill(pat, color=94 if piso == "jardin" else 251, scale=sc, angle=ang)
            h.paths.add_polyline_path([(r["x"], r["y"]), (r["x"] + r["ancho"], r["y"]),
                                       (r["x"] + r["ancho"], r["y"] + r["largo"]), (r["x"], r["y"] + r["largo"])], is_closed=True)
        if r.get("exterior"):
            rect(r["x"], r["y"], r["x"] + r["ancho"], r["y"] + r["largo"], "A-LINDERO", color=8, linetype="DASHED")

    # ------------------------------------------------ muros (achurado) y columnas
    polys = [box(r["x"], r["y"], r["x"] + r["ancho"], r["y"] + r["largo"]) for r in interiores]
    outer = unary_union(polys)
    rings = [p.exterior for p in (outer.geoms if hasattr(outer, "geoms") else [outer])]
    walls = unary_union([p.exterior.buffer(ti / 2, cap_style=2, join_style=2) for p in polys] +
                        [r.buffer(te / 2, cap_style=2, join_style=2) for r in rings])

    def en_fachada(o):
        return min(r.distance(Point(o["x"], o["y"])) for r in rings) < 0.02
    thick = lambda o: te if en_fachada(o) else ti
    holes = []
    for o in d.get("puertas", []) + d.get("ventanas", []):
        w = o["ancho"] / 2; t = thick(o) + 0.02
        holes.append(box(o["x"] - w, o["y"] - t, o["x"] + w, o["y"] + t) if o["muro"] == "h"
                     else box(o["x"] - t, o["y"] - w, o["x"] + t, o["y"] + w))
    hueco = unary_union(holes) if holes else None
    cols = []
    if d.get("columnas"):
        cs = d.get("columna", [te, te])
        pts = d["columnas"] if isinstance(d["columnas"], list) else sorted(
            {(round(x, 3), round(y, 3)) for p in polys for x, y in list(p.exterior.coords)[:-1]})
        for x, y in pts:
            c = box(x - cs[0] / 2, y - cs[1] / 2, x + cs[0] / 2, y + cs[1] / 2)
            if hueco is None or not c.intersects(hueco):
                cols.append(c)
    if hueco is not None:
        walls = walls.difference(hueco)
    if cols:
        walls = walls.difference(unary_union(cols))
    for p in (walls.geoms if hasattr(walls, "geoms") else [walls]):
        h = msp.add_hatch(dxfattribs={"layer": "A-MUROS-RELLENO"})
        h.set_pattern_fill("ANSI31", color=8, scale=pm(0.4))
        for i, ring in enumerate([p.exterior] + list(p.interiors)):
            pts = list(ring.coords)[:-1]
            msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "A-MUROS", "lineweight": 50})
            h.paths.add_polyline_path(pts, is_closed=True, flags=1 if i == 0 else 0)
    for c in cols:
        pts = list(c.exterior.coords)[:-1]
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "A-COLUMNAS", "lineweight": 50})
        h = msp.add_hatch(color=7, dxfattribs={"layer": "A-COLUMNAS"}); h.paths.add_polyline_path(pts, is_closed=True)

    # ------------------------------------------------ vanos: puertas y ventanas con claves + verificación RNE
    tipos_p, tipos_v, avisos = {}, {}, []

    def tag(s, p, circ):
        if circ:
            msp.add_circle(p, pm(3.5), dxfattribs={"layer": "A-VANOS"})
        else:
            rect(p[0] - pm(4.5), p[1] - pm(2.3), p[0] + pm(4.5), p[1] + pm(2.3), "A-VANOS")
        txt(s, p, 2.0, lay="A-VANOS")

    def ambientes_de(o):
        pt = Point(o["x"], o["y"])
        return [r for r in interiores if box(r["x"], r["y"], r["x"] + r["ancho"], r["y"] + r["largo"]).exterior.distance(pt) < 0.02]
    for o in d.get("puertas", []):
        w = o["ancho"]
        amb = ambientes_de(o)
        if en_fachada(o):
            req, que = d.get("vano_ingreso_min", VANOS_MIN["ingreso"]), "ingreso"
        else:
            tipos = [tipo_ambiente(r["nombre"]) for r in amb]
            que = "bano" if "bano" in tipos else ("dormitorio" if "dormitorio" in tipos else "interior")
            req = VANOS_MIN[que]
        if w + 1e-6 < req:
            avisos.append(f"Puerta de {w:.2f} m en {' / '.join(r['nombre'] for r in amb) or 'fachada'}: "
                          f"menor que {req:.2f} m ({que}, referencia RNE)")
        if o.get("tipo") == "vano":
            continue
        s = 1 if o.get("abre", "+") == "+" else -1; t = thick(o)
        fin = o.get("bisagra", "inicio") == "fin"
        key = (w, o.get("alto", 2.10), o.get("descripcion", "Contraplacada, marco de madera"))
        clave = tipos_p.setdefault(key, {"clave": f"P-{len(tipos_p) + 1}", "n": 0}); clave["n"] += 1
        if o["muro"] == "h":
            ins = (o["x"] + (w / 2 if fin else -w / 2), o["y"] + s * t / 2); rot, xs, ys = 0, -w if fin else w, s * w
            tp = (o["x"], o["y"] - s * (t / 2 + pm(4)))
        else:
            ins = (o["x"] + s * t / 2, o["y"] + (w / 2 if fin else -w / 2)); rot, xs, ys = 90, -w if fin else w, -s * w
            tp = (o["x"] - s * (t / 2 + pm(6)), o["y"])
        msp.add_blockref("PUERTA", ins, dxfattribs={"layer": "A-PUERTAS", "xscale": xs, "yscale": ys, "rotation": rot})
        tag(clave["clave"], tp, False)
    for o in d.get("ventanas", []):
        w = o["ancho"]; t = thick(o)
        key = (w, o.get("alto", 1.20), o.get("alfeizar", o.get("antepecho", 0.90)), o.get("descripcion", "Vidrio crudo 6 mm, marco de aluminio"))
        clave = tipos_v.setdefault(key, {"clave": f"V-{len(tipos_v) + 1}", "n": 0}); clave["n"] += 1
        ins, rot = ((o["x"] - w / 2, o["y"]), 0) if o["muro"] == "h" else ((o["x"], o["y"] - w / 2), 90)
        msp.add_blockref("VENTANA", ins, dxfattribs={"layer": "A-VENTANAS", "xscale": w, "yscale": t, "rotation": rot})
        off = t / 2 + pm(5)
        if o["muro"] == "h":
            inside = outer.contains(Point(o["x"], o["y"] + 0.2))
            tag(clave["clave"], (o["x"], o["y"] + (-off if inside else off)), True)
        else:
            inside = outer.contains(Point(o["x"] + 0.2, o["y"]))
            tag(clave["clave"], (o["x"] + (-off if inside else off), o["y"]), True)

    for m in d.get("muebles", []):
        t = ALIAS.get(m["tipo"].lower(), m["tipo"].upper())
        if t not in doc.blocks:
            avisos.append(f"mueble '{m['tipo']}' no existe; se omite")
            continue
        lay = "A-SANITARIOS" if t in ("WC", "LAVABO", "REGADERA", "LAVADERO") else ("A-JARDIN" if t in ("ARBOL", "MACETA") else "A-MOBILIARIO")
        msp.add_blockref(t, (m["x"], m["y"]), dxfattribs={"layer": lay, "rotation": m.get("rot", 0)})

    # ------------------------------------------------ nombres, áreas y niveles
    areas = []
    for r in rooms:
        a = (r["ancho"] - (0 if r.get("exterior") else ti)) * (r["largo"] - (0 if r.get("exterior") else ti))
        areas.append((r["nombre"], a, bool(r.get("exterior"))))
        cx = r["x"] + r["ancho"] / 2 + r.get("etiqueta_dx", 0); cy = r["y"] + r["largo"] / 2 + r.get("etiqueta_dy", 0)
        txt(r["nombre"].upper(), (cx, cy + pm(1.2)), 3.0, TA.BOTTOM_CENTER)
        txt(f"A = {a:.2f} m²", (cx, cy - pm(0.3)), 2.0, TA.TOP_CENTER, 8)
        npt = r.get("npt", 0.0 if r.get("exterior") else d.get("npt_interior", 0.15))
        txt(f"N.P.T. {'±' if npt == 0 else '+' if npt > 0 else ''}{npt:.2f}", (cx, cy - pm(3.6)), 1.8, TA.TOP_CENTER, 8)
        if r.get("piso"):
            txt(f"PISO: {r['piso'].upper()}", (cx, cy - pm(6.3)), 1.6, TA.TOP_CENTER, 8)

    # ------------------------------------------------ ejes y cotas
    xs = sorted({round(v, 3) for r in interiores for v in (r["x"], r["x"] + r["ancho"])})
    ys = sorted({round(v, 3) for r in interiores for v in (r["y"], r["y"] + r["largo"])})
    bx0, by0, bx1, by1 = (T["x"], T["y"], T["x"] + T["ancho"], T["y"] + T["largo"]) if T else outer.bounds
    top = max(by1, outer.bounds[3]) + pm(12); left = min(bx0, outer.bounds[0]) - pm(12)

    def dim(p1, p2, base, ang=0):
        msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=ang, dimstyle="ARQ", dxfattribs={"layer": "A-COTAS"}).render()
    rb = pm(5)
    for i, x in enumerate(xs):
        msp.add_line((x, outer.bounds[1] - pm(6)), (x, top + pm(24)), dxfattribs={"layer": "A-EJES"})
        msp.add_circle((x, top + pm(24) + rb), rb, dxfattribs={"layer": "A-TEXTOS"})
        txt(str(i + 1), (x, top + pm(24) + rb), 4.0)
    for i, y in enumerate(ys):
        msp.add_line((left - pm(24), y), (outer.bounds[2] + pm(6), y), dxfattribs={"layer": "A-EJES"})
        msp.add_circle((left - pm(24) - rb, y), rb, dxfattribs={"layer": "A-TEXTOS"})
        txt(chr(65 + i), (left - pm(24) - rb, y), 4.0)
    for a, b in zip(xs, xs[1:]):
        dim((a, ys[-1]), (b, ys[-1]), (0, top + pm(2)))
    dim((xs[0], ys[-1]), (xs[-1], ys[-1]), (0, top + pm(12)))
    for a, b in zip(ys, ys[1:]):
        dim((xs[0], a), (xs[0], b), (left - pm(2), 0), 90)
    dim((xs[0], ys[0]), (xs[0], ys[-1]), (left - pm(12), 0), 90)
    if T:
        dim((bx0, by0), (bx1, by0), (0, by0 - pm(12)))
        dim((bx1, by0), (bx1, by1), (bx1 + pm(12), 0), 90)
        txt("LINDERO", ((bx0 + bx1) / 2, by1 + pm(2)), 2.0, TA.BOTTOM_CENTER, 8)
        txt(d.get("calle", "CALLE"), ((bx0 + bx1) / 2, by0 - pm(26)), 4.0)
        msp.add_line((bx0 - pm(15), by0 - pm(18)), (bx1 + pm(15), by0 - pm(18)), dxfattribs={"layer": "A-LINDERO", "color": 8})
        txt("VEREDA", ((bx0 + bx1) / 2, by0 - pm(15)), 2.0, TA.MIDDLE_CENTER, 8)

    # ------------------------------------------------ cortes
    for c in d.get("cortes", []):
        (x1, y1), (x2, y2) = c["p1"], c["p2"]
        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "A-CORTES"})
        L = math.hypot(x2 - x1, y2 - y1); ux, uy = (x2 - x1) / L, (y2 - y1) / L
        nx, ny = (-uy, ux) if c.get("mira", "+") == "+" else (uy, -ux)
        for (px, py), lab, sg in (((x1, y1), c["nombre"], 1), ((x2, y2), c["nombre"] + "'", -1)):
            msp.add_line((px, py), (px + nx * pm(10), py + ny * pm(10)), dxfattribs={"layer": "A-CORTES", "linetype": "CONTINUOUS", "lineweight": 50})
            tip = (px + nx * pm(10), py + ny * pm(10))
            msp.add_solid([(tip[0] + nx * pm(4), tip[1] + ny * pm(4)), (tip[0] + ux * pm(2), tip[1] + uy * pm(2)),
                           (tip[0] - ux * pm(2), tip[1] - uy * pm(2))], dxfattribs={"layer": "A-CORTES"})
            cc = (px - ux * pm(6) * sg, py - uy * pm(6) * sg)
            msp.add_circle(cc, pm(4), dxfattribs={"layer": "A-CORTES", "linetype": "CONTINUOUS"})
            txt(lab, cc, 3.0)

    # ------------------------------------------------ lámina ISO a escala, cuadros y rótulo
    ext = bbox.extents(msp)
    dx0, dy0, dx1, dy1 = ext.extmin.x - pm(8), ext.extmin.y - pm(8), ext.extmax.x + pm(8), ext.extmax.y + pm(8)
    colw = 185                                             # columna derecha (mm de papel): cuadros + rótulo
    need_w = (dx1 - dx0) / pm(1) + colw + 35; need_h = (dy1 - dy0) / pm(1) + 45
    pedida = d.get("membrete", {}).get("hoja")
    hoja = next((h for h in HOJAS if (pedida and h[0] == pedida) or (not pedida and h[1] >= need_w and h[2] >= need_h)), HOJAS[-1])
    nom, W, H = hoja
    if W < need_w or H < need_h:
        avisos.append(f"El dibujo no entra en {nom} a escala 1/{esc:g}: necesita {need_w:.0f} x {need_h:.0f} mm. Use otra escala u hoja.")
    X0 = dx0 - pm(25)
    Y0 = min((dy0 + dy1) / 2 - pm(H) / 2, dy0 - pm(32))   # deja 22 mm libres abajo para el título del dibujo
    X1, Y1 = X0 + pm(W), Y0 + pm(H)
    rect(X0, Y0, X1, Y1, "A-MARCO", lineweight=13)
    fx0, fy0, fx1, fy1 = X0 + pm(20), Y0 + pm(10), X1 - pm(10), Y1 - pm(10)   # ISO 5457: margen 20 mm para archivo
    rect(fx0, fy0, fx1, fy1, "A-MARCO", lineweight=70)
    PX = fx1 - pm(colw)
    msp.add_line((PX, fy0), (PX, fy1), dxfattribs={"layer": "A-MARCO", "lineweight": 50})

    def tabla(y, titulo, cols, filas):
        rh = pm(5.5); Wt = pm(colw - 8); x0 = PX + pm(4)
        txt(titulo, (x0, y), 3.0, TA.BOTTOM_LEFT); y -= pm(1.5)
        allrows = [[c for c, _ in cols]] + filas
        for k in range(len(allrows) + 1):
            msp.add_line((x0, y - k * rh), (x0 + Wt, y - k * rh), dxfattribs={"layer": "A-ROTULO", "color": 8})
        xx = x0
        for c, f in cols:
            msp.add_line((xx, y), (xx, y - len(allrows) * rh), dxfattribs={"layer": "A-ROTULO", "color": 8}); xx += Wt * f
        msp.add_line((x0 + Wt, y), (x0 + Wt, y - len(allrows) * rh), dxfattribs={"layer": "A-ROTULO", "color": 8})
        for k, row in enumerate(allrows):
            xx = x0
            for (c, f), v in zip(cols, row):
                txt(str(v), (xx + pm(1.2), y - (k + 0.5) * rh), 2.0 if k else 1.8, TA.MIDDLE_LEFT, 7 if k else 4); xx += Wt * f
        return y - len(allrows) * rh - pm(8)
    y = fy1 - pm(10)
    a_int = sum(a for _, a, e in areas if not e)
    a_tech = outer.buffer(te / 2, join_style=2).area
    filas = [[n, f"{a:.2f}"] for n, a, e in areas if not e]
    filas += [["Área techada (a ejes + 1/2 muro ext.)", f"{a_tech:.2f}"]]
    if T:
        at = T["ancho"] * T["largo"]
        filas += [["Área del terreno", f"{at:.2f}"], ["Área libre", f"{at - a_tech:.2f}"], ["% área libre", f"{(at - a_tech) / at * 100:.1f} %"]]
    y = tabla(y, "CUADRO DE ÁREAS (m²)", [("AMBIENTE", 0.72), ("ÁREA", 0.28)], filas)
    filas = [[v["clave"], f"{k[0]:.2f}", f"{k[1]:.2f}", v["n"], k[2]] for k, v in tipos_p.items()]
    y = tabla(y, "CUADRO DE VANOS · PUERTAS", [("TIPO", 0.12), ("ANCHO", 0.14), ("ALTO", 0.12), ("CANT.", 0.11), ("DESCRIPCIÓN", 0.51)], filas)
    filas = [[v["clave"], f"{k[0]:.2f}", f"{k[1]:.2f}", f"{k[2]:.2f}", v["n"], k[3]] for k, v in tipos_v.items()]
    y = tabla(y, "CUADRO DE VANOS · VENTANAS", [("TIPO", 0.11), ("ANCHO", 0.13), ("ALTO", 0.11), ("ALFÉIZAR", 0.15), ("CANT.", 0.1), ("DESCRIPCIÓN", 0.4)], filas)
    notas = d.get("notas", ["Cotas en metros, a ejes de muro, salvo indicación.", "Las cotas prevalecen sobre el dibujo.",
                            "Verificar medidas en obra antes de ejecutar.", "N.P.T. = nivel de piso terminado.",
                            "Diseño según el Reglamento Nacional de Edificaciones (A.010, A.020)."])
    txt("NOTAS GENERALES", (PX + pm(4), y), 3.0, TA.BOTTOM_LEFT); y -= pm(5)
    for i, n in enumerate(notas):
        txt(f"{i + 1}. {n}", (PX + pm(4), y - i * pm(4.2)), 2.0, TA.MIDDLE_LEFT)
    # norte (arriba a la derecha del área de dibujo)
    nx_, ny_ = PX - pm(18), fy1 - pm(18)
    msp.add_circle((nx_, ny_), pm(8), dxfattribs={"layer": "A-MARCO"})
    msp.add_solid([(nx_, ny_ + pm(8)), (nx_ - pm(2.8), ny_ - pm(4.5)), (nx_ + pm(2.8), ny_ - pm(4.5))], dxfattribs={"layer": "A-MARCO"})
    txt("N", (nx_, ny_ + pm(10)), 4.0, TA.BOTTOM_CENTER)
    # título bajo el dibujo
    txt(d.get("titulo", "PLANTA DISTRIBUCIÓN").upper(), ((fx0 + PX) / 2, fy0 + pm(12)), 5.0, TA.MIDDLE_CENTER)
    txt(f"ESC. 1/{esc:g}", ((fx0 + PX) / 2, fy0 + pm(6)), 3.0, TA.MIDDLE_CENTER)
    msp.add_line(((fx0 + PX) / 2 - pm(45), fy0 + pm(9)), ((fx0 + PX) / 2 + pm(45), fy0 + pm(9)), dxfattribs={"layer": "A-TEXTOS", "lineweight": 50})
    # rótulo (membrete peruano)
    M = d.get("membrete", {})
    campos = [("PROYECTO", M.get("proyecto", "VIVIENDA UNIFAMILIAR")), ("PROPIETARIO", M.get("propietario", "-")),
              ("UBICACIÓN", M.get("ubicacion", "-")), ("PLANO", M.get("plano", "ARQUITECTURA - PLANTA DE DISTRIBUCIÓN")),
              ("PROFESIONAL RESPONSABLE", M.get("profesional", "-")), ("DIBUJO", M.get("dibujo", "-"))]
    hb = pm(9); ymb = fy0 + hb * (len(campos) + 1.6)
    msp.add_line((PX, ymb), (fx1, ymb), dxfattribs={"layer": "A-ROTULO", "lineweight": 50})
    for i, (k, v) in enumerate(campos):
        yy = ymb - hb * (i + 1)
        msp.add_line((PX, yy), (fx1, yy), dxfattribs={"layer": "A-ROTULO", "color": 8})
        txt(k, (PX + pm(3), yy + hb * 0.75), 1.6, TA.MIDDLE_LEFT, 8)
        txt(str(v).upper(), (PX + pm(3), yy + hb * 0.33), 2.6, TA.MIDDLE_LEFT)
    yb = ymb - hb * len(campos)
    for xx in (PX + pm(60), PX + pm(120)):
        msp.add_line((xx, fy0), (xx, yb), dxfattribs={"layer": "A-ROTULO", "color": 8})
    for (xx, k, v, hh) in ((PX, "ESCALA", f"1/{esc:g}", 4.0), (PX + pm(60), "FECHA", M.get("fecha", "-"), 3.0),
                           (PX + pm(120), "LÁMINA", M.get("lamina", "A-01"), 7.0)):
        txt(k, (xx + pm(3), yb - pm(3)), 1.6, TA.MIDDLE_LEFT, 8)
        txt(v, (xx + pm(3), fy0 + (yb - fy0) * 0.4), hh, TA.MIDDLE_LEFT, 4 if k == "LÁMINA" else 256)

    doc.set_modelspace_vport(height=pm(H) * 1.03, center=((X0 + X1) / 2, (Y0 + Y1) / 2))
    doc.saveas(out)
    print(f"DXF: {out} | lámina {nom} esc. 1/{esc:g} | área útil {a_int:.2f} m² | techada {a_tech:.2f} m² | "
          f"puertas {sum(v['n'] for v in tipos_p.values())} | ventanas {sum(v['n'] for v in tipos_v.values())}")
    for a in avisos:
        print("AVISO:", a)
    if png:
        preview(doc, png, W / H)


def preview(doc, png, ratio):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import RenderContext, Frontend
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    fig = plt.figure(figsize=(16, 16 / ratio)); ax = fig.add_axes([0, 0, 1, 1])
    Frontend(RenderContext(doc), MatplotlibBackend(ax)).draw_layout(doc.modelspace())
    fig.savefig(png, dpi=140, facecolor="#212830"); print("PNG:", png)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    main(a[0], a[1], a[a.index("--png") + 1] if "--png" in a else None)
