"""Mide los bloques reales de la libreria de AutoCAD Electrical con accoreconsole (sin abrir AutoCAD).

Uso:
    python medir_bloques.py [carpeta_libreria] [BLOQUE1 BLOQUE2 ...]

Por defecto mide los bloques de referencias/simbolos_iec.json y de referencias/geometria_bloques.json
en "C:/Program Files/Libs/iec-60617". Escribe/actualiza referencias/geometria_bloques.json con:
    pines:     {"01": [[x, y, dir], ...], ...}   puntos X<dir>TERMnn relativos a la insercion
    geometria: lineas, circulos, arcos y polilineas del bloque (para la vista previa)
    familia:   atributo FAMILY
Sirve para que la vista previa dibuje el simbolo real y para colocar cables en sus pines.
No modifica ningun dibujo: trabaja en un dibujo temporal que se descarta.
"""
import glob, json, os, re, subprocess, sys, tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(AQUI, "..", "referencias")
GEO = os.path.join(REF, "geometria_bloques.json")


def accoreconsole():
    for c in sorted(glob.glob(r"C:\Program Files\Autodesk\AutoCAD *\accoreconsole.exe")
                    + glob.glob(r"C:\Program Files\AutoCAD *\accoreconsole.exe"), reverse=True):
        return c
    raise SystemExit("No encontre accoreconsole.exe (AutoCAD / AutoCAD Electrical).")


LISP = r'''(setq lib "%LIB%" salida "%OUT%")
(defun pa (d) (if (or (/= 0 (cdr (assoc 72 d))) (/= 0 (cdr (assoc 74 d)))) (cdr (assoc 11 d)) (cdr (assoc 10 d))))
(defun n2 (v) (rtos v 2 3))
(defun geo (nom / e d tp c) (setq e (cdr (assoc -2 (tblsearch "BLOCK" nom)))) (while e (setq d (entget e) tp (cdr (assoc 0 d))) (cond ((= tp "LINE") (write-line (strcat "L " (n2 (cadr (assoc 10 d))) " " (n2 (caddr (assoc 10 d))) " " (n2 (cadr (assoc 11 d))) " " (n2 (caddr (assoc 11 d)))) f)) ((= tp "CIRCLE") (setq c (cdr (assoc 10 d))) (write-line (strcat "C " (n2 (car c)) " " (n2 (cadr c)) " " (n2 (cdr (assoc 40 d)))) f)) ((= tp "ARC") (setq c (cdr (assoc 10 d))) (write-line (strcat "A " (n2 (car c)) " " (n2 (cadr c)) " " (n2 (cdr (assoc 40 d))) " " (n2 (cdr (assoc 50 d))) " " (n2 (cdr (assoc 51 d)))) f)) ((= tp "LWPOLYLINE") (write-line (strcat "P " (itoa (logand 1 (cdr (assoc 70 d)))) (apply 'strcat (mapcar '(lambda (x) (if (= (car x) 10) (strcat " " (n2 (cadr x)) " " (n2 (caddr x))) "")) d))) f)) ((= tp "SOLID") (write-line (strcat "S" (apply 'strcat (mapcar '(lambda (k) (strcat " " (n2 (cadr (assoc k d))) " " (n2 (caddr (assoc k d))))) '(10 11 13 12)))) f)) ((= tp "ATTDEF") (write-line (strcat "T " (cdr (assoc 2 d)) " " (n2 (car (pa d))) " " (n2 (cadr (pa d))) " " (itoa (logand 1 (cdr (assoc 70 d)))) " " (cdr (assoc 1 d))) f))) (setq e (entnext e))))
(setq f (open salida "w"))
(setvar "ATTREQ" 0)
(setvar "ATTDIA" 0)
(setvar "OSMODE" 0)
(foreach b '(%BLOQUES%) (setq ruta (strcat lib b ".dwg")) (if (findfile ruta) (progn (command "_.-INSERT" ruta "_non" '(0.0 0.0 0.0) 1.0 1.0 0.0) (write-line (strcat "BLOCK " b) f) (geo (cdr (assoc 2 (entget (entlast)))))) (write-line (strcat "MISSING " b) f)))
(close f)
_.QUIT _Y'''


def medir(lib, bloques):
    tmp = tempfile.mkdtemp(prefix="ska_medir_")
    out = os.path.join(tmp, "geo.txt").replace("\\", "/")
    scr = os.path.join(tmp, "medir.scr")
    txt = (LISP.replace("%LIB%", lib.replace("\\", "/").rstrip("/") + "/").replace("%OUT%", out)
           .replace("%BLOQUES%", " ".join(f'"{b}"' for b in bloques)))
    open(scr, "w", encoding="ascii").write(txt)
    p = subprocess.Popen([accoreconsole(), "/s", scr], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        p.wait(timeout=240)
    except subprocess.TimeoutExpired:
        p.kill()
    if not os.path.exists(out):
        raise SystemExit("accoreconsole no genero resultados.")
    res, cur = {}, None
    for lin in open(out, encoding="latin-1"):
        t = lin.rstrip("\n").split(" ")
        if t[0] == "BLOCK":
            cur = res.setdefault(t[1].upper(), {"pines": {}, "geometria": [], "familia": ""})
        elif t[0] == "MISSING":
            print("No existe en la libreria:", t[1])
        elif cur is None:
            continue
        elif t[0] == "T":
            tag, x, y = t[1].upper(), float(t[2]), float(t[3])
            val = " ".join(t[5:])
            m = re.fullmatch(r"X(\d)TERM(\d\d)", tag)
            if m:
                cur["pines"].setdefault(m.group(2), []).append([x, y, int(m.group(1))])
            elif tag == "FAMILY":
                cur["familia"] = val
        else:
            cur["geometria"].append([t[0]] + [float(v) for v in t[1:]])
    return res


def main():
    args = sys.argv[1:]
    lib = args.pop(0) if args and os.path.isdir(args[0]) else r"C:\Program Files\Libs\iec-60617"
    geo = json.load(open(GEO, encoding="utf-8")) if os.path.exists(GEO) else {}
    if args:
        bloques = [a.upper() for a in args]
    else:
        tipos = json.load(open(os.path.join(REF, "simbolos_iec.json"), encoding="utf-8"))["tipos"]
        bloques = sorted({t["bloque"].upper() for t in tipos.values()} | set(geo))
    nuevo = medir(lib, bloques)
    geo.update(nuevo)
    json.dump(geo, open(GEO, "w", encoding="utf-8"), indent=0, separators=(",", ":"))
    print(f"{len(nuevo)} bloques medidos -> {GEO}")


if __name__ == "__main__":
    main()
