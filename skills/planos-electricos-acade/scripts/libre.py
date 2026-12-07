"""Modo "libre" de planos-electricos-acade: plano FIEL a una referencia (imagen, PDF o croquis).

A diferencia del modo escalera (ramas entre dos rieles), aqui cada componente tiene su posicion (mm) y
cada cable es una lista de puntos que empieza y termina en pines reales ("id:nn"). Sirve para circuitos
de fuerza (polos de interruptores y contactores, motores, transformadores) y para replicar la
distribucion de un plano existente. El .lsp inserta los simbolos REALES de la libreria y conecta los
cables a sus puntos X?TERMnn, por lo que Electrical numera cables, cruza referencias y hace reportes.

JSON (ver ejemplos/ponte_rolante_libre.json):
{
  "modo": "libre", "clave": "E-401", "titulo": "...",
  "hoja": {"libreria": "IEC-60617", "escala": 1.0, "capa_cables": "WIRES", "marco": [x0, y0, x1, y1]},
  "referencia": "plano_original.png",          (opcional: genera <clave>_comparacion.png)
  "componentes": [
    {"id": "Q1a", "bloque": "VCB11THI", "tag": "-Q1", "pos": [x, y], "pines": {"01": "1", "02": "2"},
     "desc": ["DISJUNTOR", "MOTOR"], "espejo": false, "rot": 0,
     "hijo": false,                 (por defecto: 4.a letra del bloque = "2" -> hijo; VT0... -> borne)
     "familia": "CR",               (cambia el atributo FAMILY, p. ej. caja generica usada como rele)
     "tag_pos": [x, y, "der"], "desc_pos": [x, y, "izq"], "pin_pos": {"01": [x, y, "izq"]},
     "dx": 4, "ocultar": ["TAG2"], "sin_conectar": ["01"], "color": "rojo",
     "fabricante": "", "catalogo": "", "valor": ""}
  ],
  "cables": [["Q0a:2", [25, 222], "Q1a:1"], ...],   (tramos rectos; si no alinean: vertical y luego horizontal)
  "textos": [{"t": "3F - 220V", "pos": [x, y], "h": 2.5, "al": "izq"}]
}
"""
import csv, json, math, os

from generar import AQUI, MAPA, COLORES_IEC, Error, lisp_str, pt, sin_acentos

GEO = json.load(open(os.path.join(AQUI, "..", "referencias", "geometria_bloques.json"), encoding="utf-8"))
AL = {"izq": 0, "centro": 1, "der": 2, 0: 0, 1: 1, 2: 2}
H_TAG, H_DESC, H_PIN = 3.0, 2.5, 2.0


def norm_pin(n):
    n = str(n).upper().replace("TERM", "")
    return n.zfill(2)


class Libre:
    def __init__(self, d):
        self.d = d
        self.h = {"libreria": "IEC-60617", "escala": 1.0, "capa_cables": "WIRES", "marco": [15, 15, 410, 287],
                  **d.get("hoja", {})}
        s = float(self.h["escala"])
        tx = {"tag": 3.0 * s, "desc": 2.5 * s, "pin": 2.0 * s, "dx": 4.0 * s, **self.h.get("texto", {})}
        self.htag, self.hdesc, self.hpin, self.dx = tx["tag"], tx["desc"], tx["pin"], tx["dx"]
        self.comps, self.por_id, self.segs, self.avisos = [], {}, [], []

    # ---------------------------------------------------------------- geometria
    def tf(self, c, x, y):
        """Coordenada local del bloque -> dibujo (escala, espejo y luego rotacion)."""
        s = float(self.h["escala"])
        x, y = x * s, y * s
        x *= -1 if c["espejo"] else 1
        a = math.radians(c["rot"])
        return (c["pos"][0] + x * math.cos(a) - y * math.sin(a), c["pos"][1] + x * math.sin(a) + y * math.cos(a))

    def pines_de(self, c):
        out = {}
        for n, lst in GEO[c["bloque"]]["pines"].items():
            out[n] = [self.tf(c, x, y) + (d,) for x, y, d in lst]
        return out

    def pin(self, ref, cerca=None):
        cid, _, n = ref.partition(":")
        if cid not in self.por_id:
            raise Error(f"Cable: el componente '{cid}' no existe (referencia '{ref}').")
        c = self.por_id[cid]
        n = norm_pin(n)
        pts = c["pines_xy"].get(n)
        if not pts:
            raise Error(f"Cable: {c['tag']} ({c['bloque']}) no tiene el pin {n}. Pines: {', '.join(sorted(c['pines_xy']))}")
        if cerca is None or len(pts) == 1:
            return cid, n, pts[0][:2]
        return cid, n, min(pts, key=lambda p: math.hypot(p[0] - cerca[0], p[1] - cerca[1]))[:2]

    # ---------------------------------------------------------------- modelo
    def construir(self):
        for i, it in enumerate(self.d["componentes"]):
            tipo = it.get("tipo")
            bloque = (it.get("bloque") or (MAPA[tipo]["bloque"] if tipo in MAPA else "")).upper()
            if not bloque:
                raise Error(f"Componente {it.get('id', i)}: falta 'bloque' o 'tipo'.")
            if bloque not in GEO:
                raise Error(f"No tengo la geometria de {bloque}. Ejecuta: python scripts/medir_bloques.py {bloque}")
            cid = it.get("id") or f"C{i + 1}"
            if it.get("espejo"):
                raise Error(f"{cid}: 'espejo' no se admite. AutoCAD deja los pines ocultos (X?TERMnn) de un bloque "
                            "insertado con escala X negativa en -x y los cables salen mal (probado en AutoCAD 2027). "
                            "Usa 'rot' (90/180/270) o la variante del bloque (p. ej. VCR23R girado 180 en lugar de VCR23 en espejo).")
            if cid in self.por_id:
                raise Error(f"id repetido: {cid}")
            borne = bloque.startswith("VT0")
            hijo = it.get("hijo", (MAPA[tipo]["hijo"] if tipo in MAPA else (len(bloque) > 3 and bloque[3] == "2")))
            c = {"id": cid, "it": it, "bloque": bloque, "tag": it.get("tag", ""), "pos": tuple(it["pos"]),
                 "espejo": bool(it.get("espejo")), "rot": float(it.get("rot", 0)), "borne": borne,
                 "hijo": bool(hijo) and not borne, "desc": it.get("desc", [])}
            if isinstance(c["desc"], str):
                c["desc"] = [c["desc"]]
            c["pines_xy"] = self.pines_de(c)
            c["attrs"] = self.atributos(c)
            self.comps.append(c)
            self.por_id[cid] = c
        # cables
        self.cables = []
        for k, cab in enumerate(self.d.get("cables", [])):
            crudos = [tuple(p) if isinstance(p, (list, tuple)) else p for p in cab]
            pts = []
            for j, p in enumerate(crudos):
                if isinstance(p, str):
                    vecinos = [crudos[j - 1] if j else None, crudos[j + 1] if j + 1 < len(crudos) else None]
                    vecino = next((q for q in vecinos if isinstance(q, tuple)), None)
                    if vecino is None:   # pin a pin: el punto del otro pin
                        otro = next((q for q in vecinos if isinstance(q, str)), None)
                        vecino = self.pin(otro)[2] if otro else None
                    pts.append(self.pin(p, vecino))
                else:
                    pts.append(p)
            self.cables.append(pts)
            xy = [p[2] if len(p) == 3 and isinstance(p[0], str) else p for p in pts]
            for a, b in zip(xy, xy[1:]):
                if abs(a[0] - b[0]) < 1e-6 or abs(a[1] - b[1]) < 1e-6:
                    self.segs.append((a, b))
                else:
                    m = (a[0], b[1])
                    self.segs += [(a, m), (m, b)]
        self.validar()

    def atributos(self, c):
        it, at = c["it"], []
        if c["borne"]:
            regleta, _, num = c["tag"].partition(":")
            at += [("TAGSTRIP", regleta), ("TERM01", num or it.get("numero", "1"))]
        else:
            at.append(("TAG2" if c["hijo"] else "TAG1", c["tag"]))
        for i, s in enumerate(c["desc"][:3]):
            at.append((f"DESC{i + 1}", s.upper()))
        for kj, ka in (("fabricante", "MFG"), ("catalogo", "CAT"), ("ubicacion", "LOC"), ("instalacion", "INST"),
                       ("valor", "RATING1"), ("familia", "FAMILY")):
            if it.get(kj):
                at.append((ka, str(it[kj])))
        if it.get("color"):
            col = sin_acentos(str(it["color"])).upper()
            at.append(("COLOR", COLORES_IEC.get(col, col)))
        pines = it.get("pines", {})
        if isinstance(pines, list):
            pines = {f"{i + 1:02d}": v for i, v in enumerate(pines)}
        if not c["borne"]:
            for n, v in pines.items():
                at.append((f"TERM{norm_pin(n)}", str(v)))
        return at

    def validar(self):
        """Cada pin con su cable (salvo sin_conectar); cables que terminan en el aire."""
        usados = {(p[0], p[1]) for cab in self.cables for p in cab if len(p) == 3 and isinstance(p[0], str)}
        for c in self.comps:
            libres = {norm_pin(n) for n in c["it"].get("sin_conectar", [])}
            for n in c["pines_xy"]:
                if (c["id"], n) not in usados and n not in libres:
                    self.avisos.append(f"{c['tag'] or c['id']} pin {n} sin cable")
        # extremos sueltos: un extremo de cable que no es pin debe tocar otro cable
        for cab in self.cables:
            for p in (cab[0], cab[-1]):
                if len(p) == 3 and isinstance(p[0], str):
                    continue
                if not any(self.en_segmento(p, s) for s in self.segs if p not in s) and \
                        sum(1 for s in self.segs if p in s) < 2:
                    self.avisos.append(f"cable que termina en el aire en {p}")

    @staticmethod
    def en_segmento(p, s, tol=0.05):
        (x1, y1), (x2, y2) = s
        if abs(x1 - x2) < 1e-6:
            return abs(p[0] - x1) < tol and min(y1, y2) - tol <= p[1] <= max(y1, y2) + tol
        if abs(y1 - y2) < 1e-6:
            return abs(p[1] - y1) < tol and min(x1, x2) - tol <= p[0] <= max(x1, x2) + tol
        return False

    def nodos(self):
        """Puntos de union (T o cruce con punto): extremo de un cable sobre el interior de otro tramo,
        o 3+ extremos en el mismo punto. Los cruces sin punto no se marcan (no hay union)."""
        ext = {}
        for a, b in self.segs:
            for p in (a, b):
                k = (round(p[0], 2), round(p[1], 2))
                ext[k] = ext.get(k, 0) + 1
        out = set()
        for k, n in ext.items():
            interior = any(self.en_segmento(k, s) and k not in ((round(s[0][0], 2), round(s[0][1], 2)),
                                                               (round(s[1][0], 2), round(s[1][1], 2))) for s in self.segs)
            if n >= 3 or (interior and n >= 1):
                out.add(k)
        return out

    # ---------------------------------------------------------------- salidas
    def opts_lisp(self, c):
        it, o = c["it"], []
        if it.get("tag_pos"):
            x, y, al = it["tag_pos"]
            o.append(f'(list "tag" {x} {y} {AL[al]})')
        if it.get("desc_pos"):
            x, y, al = it["desc_pos"]
            o.append(f'(list "desc" {x} {y} {AL[al]})')
        if "dx" in it:
            o.append(f'(cons "dx" {float(it["dx"])})')
        for n, (x, y, al) in it.get("pin_pos", {}).items():
            o.append(f'(list "TERM{norm_pin(n)}" {x} {y} {AL[al]})')
        if it.get("ocultar"):
            o.append('(list "ocultar" ' + " ".join(lisp_str(t.upper()) for t in it["ocultar"]) + ")")
        return "(list " + " ".join(o) + ")"

    def lisp(self, ruta, clave):
        runtime = open(os.path.join(AQUI, "ska_acade.lsp"), encoding="ascii").read()
        bloques = sorted({c["bloque"] for c in self.comps})
        h = self.h
        libres = [f'{c["id"]}:TERM{norm_pin(n)}' for c in self.comps for n in c["it"].get("sin_conectar", [])]
        txt = [f";;; {clave}.lsp - generado por la skill planos-electricos-acade (modo libre)",
               ";;; Uso: abra un dibujo NUEVO del proyecto en AutoCAD Electrical (plantilla IEC A3),",
               ";;;      APPLOAD este archivo y escriba SKA_DIBUJAR.  SKA_VERIFICAR solo revisa la libreria.",
               runtime,
               f'(setq *ska-escala* {float(h["escala"]):.4f} *ska-capa-cable* {lisp_str(h["capa_cables"])})',
               f"(setq *ska-txt* (list {self.dx} {self.htag} {self.hdesc}) *ska-hpin* {self.hpin})",
               f"(setq *ska-bloques* (list {' '.join(lisp_str(b) for b in bloques)}))",
               "(defun c:SKA_VERIFICAR (/ f)",
               f'  (if (ska:preparar {lisp_str(h["libreria"])})',
               "    (if (setq f (ska:verificar *ska-bloques*))",
               '      (progn (princ "\\nFaltan estos bloques en la libreria: ") (foreach b f (princ (strcat b " "))))',
               '      (princ "\\nTodos los bloques existen. Puede ejecutar SKA_DIBUJAR.")))',
               "  (princ))",
               "(defun c:SKA_DIBUJAR (/ f)",
               f'  (if (not (ska:preparar {lisp_str(h["libreria"])})) (exit))',
               "  (if (setq f (ska:verificar *ska-bloques*))",
               '    (progn (princ "\\nFaltan bloques: ") (foreach b f (princ (strcat b " ")))',
               '      (initget "Si No")',
               '      (if (/= (getkword "\\nContinuar sin ellos? [Si/No] <No>: ") "Si") (exit))))',
               "  (if (not (ska:wdm)) (exit))",
               '  (command "_.UNDO" "_BE")',
               "  (setq *ska-ents* nil *ska-faltantes* nil *ska-puntos* nil)",
               f"  (setq *ska-libres* (list {' '.join(lisp_str(x) for x in libres)}))",
               "  (ska:sanear-wdm)",
               "  (ska:registrar-capa)"]
        for c in self.comps:
            attr_l = " ".join(f"(cons {lisp_str(k)} {lisp_str(v)})" for k, v in c["attrs"])
            txt.append(f'  (ska:comp2 {lisp_str(c["id"])} {lisp_str(c["bloque"])} {pt(c["pos"])} '
                       f'{-1.0 if c["espejo"] else 1.0} {c["rot"]} (list {attr_l}) {self.opts_lisp(c)})')
        for cab in self.cables:
            items = []
            for p in cab:
                if len(p) == 3 and isinstance(p[0], str):
                    items.append(f'(list {lisp_str(p[0])} {lisp_str(p[1])} {p[2][0]:.3f} {p[2][1]:.3f})')
                else:
                    items.append(f"(list {p[0]:.3f} {p[1]:.3f})")
            txt.append(f"  (ska:cable (list {' '.join(items)}))")
        for t in self.d.get("textos", []):
            txt.append(f"  (ska:texto {lisp_str(t['t'])} {pt(t['pos'])} {t.get('h', 2.5)} {AL[t.get('al', 'izq')]})")
        txt += ['  (command "_.UNDO" "_E")', "  (ska:fin))",
                f'(princ "\\nSkill planos-electricos-acade: escriba SKA_VERIFICAR y luego SKA_DIBUJAR. ({clave})")',
                "(princ)"]
        data = ("\n".join(txt) + "\n").replace("\r\n", "\n").replace("\n", "\r\n")
        data.encode("ascii")
        open(ruta, "w", encoding="ascii", newline="").write(data)

    def csv_componentes(self, ruta):
        with open(ruta, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["ID", "TAG", "BLOQUE", "PADRE/HIJO", "DESC1", "DESC2", "DESC3", "PINES", "X", "Y"])
            for c in self.comps:
                d = (c["desc"] + ["", "", ""])[:3]
                pines = "-".join(v for k, v in c["attrs"] if k.startswith("TERM"))
                w.writerow([c["id"], c["tag"], c["bloque"], "borne" if c["borne"] else ("hijo" if c["hijo"] else "padre"),
                            *d, pines, f"{c['pos'][0]:.1f}", f"{c['pos'][1]:.1f}"])

    # ---------------------------------------------------------------- vista previa
    def vista(self, ruta_dxf, ruta_png=None, referencia=None, ruta_comp=None):
        import ezdxf
        from ezdxf.enums import TextEntityAlignment as TA
        ALI = {0: TA.MIDDLE_LEFT, 1: TA.MIDDLE_CENTER, 2: TA.MIDDLE_RIGHT}
        doc = ezdxf.new("R2018", setup=True)
        doc.units = ezdxf.units.MM
        msp = doc.modelspace()
        for n, col in (("WIRES", 7), ("SIMBOLOS", 7), ("TAGS", 7), ("TEXTO", 7), ("MARCO", 7), ("NODOS", 7)):
            doc.layers.add(n, color=col)
        T = lambda s, p, hh, al, lay="TEXTO": msp.add_text(s, height=hh, dxfattribs={"layer": lay}).set_placement(p, align=ALI[al])
        for a, b in self.segs:
            msp.add_line(a, b, dxfattribs={"layer": "WIRES"})
        for k in self.nodos():
            msp.add_circle(k, 0.6, dxfattribs={"layer": "NODOS"})
            msp.add_solid([(k[0] - .42, k[1] - .42), (k[0] + .42, k[1] - .42), (k[0] - .42, k[1] + .42), (k[0] + .42, k[1] + .42)],
                          dxfattribs={"layer": "NODOS"})
        for c in self.comps:
            self.dibujar_bloque(msp, c, T)
        for t in self.d.get("textos", []):
            T(t["t"], tuple(t["pos"]), t.get("h", 2.5), AL[t.get("al", "izq")], "TEXTO")
        x0, y0, x1, y1 = self.h["marco"]
        msp.add_lwpolyline([(0, 0), (420, 0), (420, 297), (0, 297)], close=True, dxfattribs={"layer": "MARCO"})
        msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": "MARCO"})
        doc.set_modelspace_vport(height=310, center=(210, 148.5))
        doc.saveas(ruta_dxf)
        if not ruta_png:
            return
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from ezdxf.addons.drawing import RenderContext, Frontend
        from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
        from ezdxf.addons.drawing.config import Configuration, ColorPolicy, BackgroundPolicy
        fig = plt.figure(figsize=(16.8, 11.88))
        ax = fig.add_axes([0, 0, 1, 1])
        cfg = Configuration(color_policy=ColorPolicy.BLACK, background_policy=BackgroundPolicy.WHITE)
        Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(msp)
        ax.set_aspect("equal"); ax.set_xlim(0, 420); ax.set_ylim(0, 297); ax.axis("off")
        fig.savefig(ruta_png, dpi=200, facecolor="#ffffff")
        plt.close(fig)
        if referencia and ruta_comp and os.path.exists(referencia):
            from PIL import Image
            a, b = Image.open(referencia).convert("RGB"), Image.open(ruta_png).convert("RGB")
            w = max(a.width, b.width)
            a = a.resize((w, round(a.height * w / a.width)))
            b = b.resize((w, round(b.height * w / b.width)))
            out = Image.new("RGB", (w, a.height + b.height + 20), "white")
            out.paste(a, (0, 0)); out.paste(b, (0, a.height + 20))
            out.save(ruta_comp)

    def dibujar_bloque(self, msp, c, T):
        g = GEO[c["bloque"]]
        lay = {"layer": "SIMBOLOS"}
        for e in g["geometria"]:
            k = e[0]
            if k == "L":
                msp.add_line(self.tf(c, e[1], e[2]), self.tf(c, e[3], e[4]), dxfattribs=lay)
            elif k == "C":
                msp.add_circle(self.tf(c, e[1], e[2]), e[3] * float(self.h["escala"]), dxfattribs=lay)
            elif k == "A":
                a0, a1 = math.degrees(e[4]), math.degrees(e[5])
                if c["espejo"]:
                    a0, a1 = 180 - a1, 180 - a0
                msp.add_arc(self.tf(c, e[1], e[2]), e[3] * float(self.h["escala"]), a0 + c["rot"], a1 + c["rot"], dxfattribs=lay)
            elif k == "P":
                pts = [self.tf(c, e[i], e[i + 1]) for i in range(2, len(e) - 1, 2)]
                if len(pts) > 1:
                    msp.add_lwpolyline(pts, close=bool(e[1]), dxfattribs=lay)
            elif k == "S":
                msp.add_solid([self.tf(c, e[i], e[i + 1]) for i in (1, 3, 5, 7)], dxfattribs=lay)
        it = c["it"]
        x, y = c["pos"]
        dx = float(it.get("dx", self.dx))
        oc = {t.upper() for t in it.get("ocultar", [])}
        tagk = "TAGSTRIP" if c["borne"] else ("TAG2" if c["hijo"] else "TAG1")
        if c["tag"] and tagk not in oc:
            etiqueta = c["tag"].partition(":")[0] if c["borne"] else c["tag"]
            if it.get("tag_pos"):
                tx, ty, al = it["tag_pos"]
                T(etiqueta, (tx, ty), self.htag, AL[al], "TAGS")
            else:
                T(etiqueta, (x - dx, y + 2.0), self.htag, 2, "TAGS")
        for i, s in enumerate(c["desc"][:3]):
            if f"DESC{i + 1}" in oc:
                continue
            if it.get("desc_pos"):
                tx, ty, al = it["desc_pos"]
                T(s.upper(), (tx, ty - 3.5 * i), self.hdesc, AL[al])
            else:
                T(s.upper(), (x - dx, y - 2.5 - 3.5 * i), self.hdesc, 2)
        pp = {norm_pin(k): v for k, v in it.get("pin_pos", {}).items()}
        for k, v in c["attrs"]:
            if not k.startswith("TERM") or not v or k in oc:
                continue
            n = k[4:]
            if n in pp:
                tx, ty, al = pp[n]
                T(v, (tx, ty), self.hpin, AL[al])
                continue
            pts = c["pines_xy"].get(n)
            if not pts:
                continue
            px, py, d = pts[0]
            T(v, (px + 1.0, py - self.hpin if d == 2 else (py + self.hpin if d == 8 else py + 1.5)), self.hpin, 0)


def main_libre(d, src, outdir, png):
    clave = d.get("clave", os.path.splitext(os.path.basename(src))[0])
    os.makedirs(outdir, exist_ok=True)
    e = Libre(d)
    try:
        e.construir()
    except Error as err:
        raise SystemExit(f"ERROR: {err}")
    base = os.path.join(outdir, clave)
    e.lisp(base + ".lsp", clave)
    e.csv_componentes(base + "_componentes.csv")
    ref = d.get("referencia")
    if ref and not os.path.isabs(ref):
        ref = os.path.join(os.path.dirname(os.path.abspath(src)), ref)
    e.vista(base + "_vista.dxf", base + "_vista.png" if png else None, ref, base + "_comparacion.png" if png else None)
    print(f"LSP: {base}.lsp | modo libre | componentes {len(e.comps)} | cables {len(e.cables)} | nodos {len(e.nodos())}")
    for a in e.avisos:
        print("AVISO:", a)
