"""Prueba rápida de las 4 skills: genera todos los ejemplos en una carpeta de salida.

Uso:  python scripts/probar_todo.py [carpeta_salida] [--png]
Si todo sale bien imprime "OK: n ejemplos generados". Sirve para comprobar la instalación.
"""
import glob, os, subprocess, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = [a for a in sys.argv[1:] if not a.startswith("--")]
out = os.path.abspath(args[0] if args else os.path.join(RAIZ, "salida"))
png = "--png" in sys.argv
os.makedirs(out, exist_ok=True)
errores, n = [], 0


def parentesis_ok(ruta):
    """Comprueba que un .lsp tenga los paréntesis balanceados (ignora cadenas y comentarios)."""
    s = open(ruta, encoding="ascii").read()
    d, i, cad = 0, 0, False
    while i < len(s):
        c = s[i]
        if cad:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                cad = False
        elif c == ";":
            while i < len(s) and s[i] != "\n":
                i += 1
            continue
        elif c == '"':
            cad = True
        elif c in "()":
            d += 1 if c == "(" else -1
            if d < 0:
                return False
        i += 1
    return d == 0 and not cad
for skill in sorted(glob.glob(os.path.join(RAIZ, "skills", "*"))):
    gen = os.path.join(skill, "scripts", "generar.py")
    for js in sorted(glob.glob(os.path.join(skill, "ejemplos", "*.json"))):
        base = os.path.join(out, os.path.splitext(os.path.basename(js))[0])
        if os.path.basename(skill) == "planos-electricos-acade":
            cmd = [sys.executable, gen, js, base] + (["--png"] if png else [])
        else:
            cmd = [sys.executable, gen, js, base + ".dxf"] + (["--png", base + ".png"] if png else [])
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        n += 1
        print(("OK   " if r.returncode == 0 else "FALLA") + f" {os.path.basename(skill)}/{os.path.basename(js)}")
        if r.returncode:
            errores.append(r.stderr[-800:])
        for lsp in glob.glob(os.path.join(base, "*.lsp")):
            if not parentesis_ok(lsp):
                errores.append(f"paréntesis desbalanceados en {lsp}")
for e in errores:
    print(e)
print(f"{'OK' if not errores else 'ERRORES'}: {n - len(errores)} de {n} ejemplos generados en {out}")
sys.exit(1 if errores else 0)
