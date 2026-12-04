# Skills para AutoCAD

Repositorio de skills de Claude para AutoCAD (Windows, normas usadas en Perú).

- Si el usuario pide instalar las skills, sigue `INSTALAR.md`.
- Cada skill está en `skills/<nombre>/` con `SKILL.md`, `scripts/generar.py`, `ejemplos/` y `referencias/`.
- Para comprobar cambios: `python scripts/probar_todo.py salida --png` y revisa las vistas previas.
- Después de modificar una skill, regenera su zip: `python scripts/empaquetar.py`.
- Idioma de los textos y planos: español (Perú).
