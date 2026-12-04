"""Crea zips/<skill>.zip para subir cada skill en Claude (app o web): Configuración > Capacidades > Skills.

Uso:  python scripts/empaquetar.py
"""
import glob, os, zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(os.path.join(RAIZ, "zips"), exist_ok=True)
for skill in sorted(glob.glob(os.path.join(RAIZ, "skills", "*"))):
    nombre = os.path.basename(skill)
    destino = os.path.join(RAIZ, "zips", nombre + ".zip")
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for ruta in sorted(glob.glob(os.path.join(skill, "**", "*"), recursive=True)):
            if os.path.isfile(ruta) and "__pycache__" not in ruta:
                z.write(ruta, os.path.join(nombre, os.path.relpath(ruta, skill)))
    print("zip:", os.path.relpath(destino, RAIZ))
