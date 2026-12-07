"""Prueba un .lsp de la skill en AutoCAD real (accoreconsole), sin abrir AutoCAD ni tocar proyectos.

Uso:  python probar_en_autocad.py archivo.lsp carpeta_salida [carpeta_libreria]
Hace: dibujo temporal + WD_M + SKA_DIBUJAR + DXFOUT. Imprime cuantos simbolos y cables se crearon y la
validacion de conectividad del propio .lsp, y deja carpeta_salida/resultado.dxf y resultado.png (lo que
AutoCAD dibujo de verdad). Revisar ese PNG, no solo la vista previa: la vista previa no detecta errores
de AutoCAD (p. ej. pines de bloques en espejo).
No toca proyectos ni configuracion: el codigo va dentro del .scr (SECURELOAD no aplica) y la busqueda
de libreria se fija a iec-60617 sin escribir SKA_LIB."""
import os, re, subprocess, sys

lsp, outdir = sys.argv[1], sys.argv[2]
LIB = (sys.argv[3] if len(sys.argv) > 3 else r"C:\Program Files\Libs\iec-60617").replace("\\", "/").rstrip("/") + "/"
import glob
ACC = next(iter(sorted(glob.glob(r"C:\Program Files\Autodesk\AutoCAD *\accoreconsole.exe") + glob.glob(r"C:\Program Files\AutoCAD *\accoreconsole.exe"), reverse=True)), None)
if not ACC:
    sys.exit("No encontre accoreconsole.exe")
os.makedirs(outdir, exist_ok=True)
src = open(lsp, encoding="ascii").read()


def sin_comentarios(s):
    out, i, cad = [], 0, False
    while i < len(s):
        c = s[i]
        if cad:
            out.append(c)
            if c == "\\":
                out.append(s[i + 1]); i += 2; continue
            if c == '"':
                cad = False
        elif c == '"':
            cad = True; out.append(c)
        elif c == ";":
            while i < len(s) and s[i] != "\n":
                i += 1
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


code = sin_comentarios(src)
lines = [l.rstrip() for l in code.replace("\r\n", "\n").split("\n") if l.strip()]
dxf = os.path.join(outdir, "resultado.dxf").replace("\\", "/")
lib = LIB
scr = lines + [
    '(defun ska:buscar-lib (pref) (setq *ska-lib* "' + lib + '"))',
    '(setvar "ATTREQ" 0)',
    '(command "_.-INSERT" "' + lib + 'wd_m.dwg" "_non" (list 0.0 0.0 0.0) 1.0 1.0 0.0)',
    "(c:SKA_DIBUJAR)",
    '(setq ss (ssget "_X" (list (cons 0 "INSERT"))) n 0)',
    '(princ (strcat "\\nINSERTS=" (itoa (if ss (sslength ss) 0))))',
    '(setq ss (ssget "_X" (list (cons 0 "LINE"))))',
    '(princ (strcat "\\nLINES=" (itoa (if ss (sslength ss) 0))))',
    '(command "_.DXFOUT" "' + dxf + '" "16")',
    "_.QUIT _Y",
]
open(os.path.join(outdir, "prueba.scr"), "w", encoding="ascii").write("\n".join(scr))
log = os.path.join(outdir, "log.txt")
with open(log, "wb") as f:
    p = subprocess.Popen([ACC, "/s", os.path.join(outdir, "prueba.scr")],
                         stdout=f, stderr=subprocess.STDOUT)
    try:
        p.wait(timeout=500)
    except subprocess.TimeoutExpired:
        p.kill()
txt = open(log, "rb").read().decode("utf-16-le", errors="ignore") if b"\x00" in open(log, "rb").read()[:200] \
    else open(log, encoding="latin-1").read()
txt = txt.replace("\x00", "")
for l in txt.splitlines():
    if re.search(r"INSERTS=|LINES=|Conectividad|Bornes sin cable|Faltan|no encontrados|error|Error|Libreria|Aviso|AVISO|WD_M", l):
        print(l.strip()[:600])
print("DXF:", os.path.exists(dxf))
if os.path.exists(dxf):
    import ezdxf, matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import RenderContext, Frontend
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from ezdxf.addons.drawing.config import Configuration, ColorPolicy, BackgroundPolicy
    doc = ezdxf.readfile(dxf)
    fig = plt.figure(figsize=(16.8, 11.88)); ax = fig.add_axes([0, 0, 1, 1])
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=Configuration(color_policy=ColorPolicy.BLACK, background_policy=BackgroundPolicy.WHITE)).draw_layout(doc.modelspace())
    ax.set_aspect("equal"); ax.axis("off")
    fig.savefig(os.path.join(outdir, "resultado.png"), dpi=200, facecolor="white")
    largas = [e for e in doc.modelspace().query("LINE") if min(e.dxf.start.x, e.dxf.end.x) < 0]
    if largas:
        print(f"AVISO: {len(largas)} cables llegan a x<0 (pin mal ubicado)")
