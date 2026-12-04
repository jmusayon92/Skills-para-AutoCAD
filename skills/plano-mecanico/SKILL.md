---
name: plano-mecanico
description: Genera en DXF (AutoCAD) planos de fabricación mecánica según normas ISO para piezas de revolución (ejes, bujes, poleas, bridas) y placas (platinas, bases, soportes), con vistas en primer o tercer ángulo, media sección achurada, cotas, ajustes ISO 286 con sus límites, tolerancias generales ISO 2768, rugosidad, chaveteros, agujeros, peso y rótulo ISO 7200 a escala normalizada. Úsala para dibujo mecánico, mantenimiento, taller, tornería o prácticas de dibujo industrial.
---

# Plano mecánico de fabricación (ISO)

Normas y criterios: `referencias/normas.md`. Los scripts están en la carpeta de esta skill (`scripts/`).

## Requisitos
`pip install ezdxf matplotlib`

## Pasos
1. Identifica el tipo de pieza:
   - `revolucion`: todo lo que se fabrica en torno (ejes escalonados, bujes, poleas, bridas, tapas).
   - `placa`: piezas planas cortadas o fresadas (platinas, placas base, cartelas, bridas planas).
   Pide las medidas en mm, el material y para qué sirve cada superficie (asiento de rodamiento, chaveta,
   superficie libre). Si el usuario da poco, propón medidas típicas y dilo en una frase.
2. Escribe un JSON como los de `ejemplos/`:
   - Revolución (`ejemplos/eje_reductor.json`, `ejemplos/brida_4in_150.json`): `segmentos` de izquierda a
     derecha con `d`, `L`, `di` (agujero, 0 = macizo), `tol` (ajuste ISO 286, p. ej. "k6", "h7", "H7"),
     `tol_di`, `ra` (rugosidad µm), `chaflan` y `chaflan_lado` ("izq", "der", "ambos").
     `chaveteros`: segmento, b, t1, L, `desde`. `agujeros` (bridas): segmento, n, d, pcd, `a_horcajadas`.
     `vista`: "media_seccion" (por defecto si hay agujero) o "exterior". `vista_lateral`: true/false.
   - Placa (`ejemplos/placa_base.json`): `ancho`, `alto`, `espesor`, `radio_esquinas`, `agujeros`
     [{x, y, d, tol, pasante, prof}] desde la esquina inferior izquierda, `ranuras` [{x, y, L, ancho}], `ra`.
   - Comunes: `titulo`, `material`, `norma` (o tratamiento), `densidad_g_cm3` (7.85 acero, 2.70 aluminio,
     8.5 bronce), `tolerancia_general` (f, m, c, v), `ra_general`, `proyeccion` ("primer" = ISO E, usual en
     Perú y Europa; "tercer" = ISO A / ASME), `notas`, `escala` ("1:2"...), `hoja` (A4, A3, A2, A1),
     `membrete` {empresa, dibujo, reviso, fecha, plano}.
3. Ejecuta: `python <carpeta de la skill>/scripts/generar.py pieza.json pieza.dxf --png vista.png`
   (en Windows `py` en lugar de `python` si hace falta).
4. Mira la vista previa: cotas legibles y sin encimarse, chaflanes y chaveteros en su sitio. Si algo choca,
   ajusta el JSON (por ejemplo `escala` u `hoja`) y repite. Reporta la escala, la hoja y el peso calculado.
5. Entrega el DXF. Se dibuja a tamaño real (1:1 en mm) y el marco se agranda según la escala: en AutoCAD se
   imprime desde Model con la escala del rótulo.

## Criterios que aplica el script
- Escala normalizada ISO 5455 (5:1, 2:1, 1:1, 1:2, 1:5, 1:10, 1:20): elige la mayor que entra en A4/A3.
- Líneas ISO 128: visible 0.5, oculta y eje 0.25 (en capas M-VISIBLE, M-OCULTA, M-EJES); achurado a 45°.
- Ajustes ISO 286-2 calculados (ejes f, g, h, js, k, m, n, p; agujeros H, G, F, JS; IT5 a IT11; hasta 500 mm)
  y listados en la tabla AJUSTES con sus desviaciones superior e inferior.
- Tabla ISO 2768 de la clase elegida, símbolo de proyección ISO 5456-2, rugosidad con símbolo ISO 1302.
- Chaveteros según DIN 6885 / ISO 773 (dimensiones b x t1 dadas por el usuario o tomadas de la tabla).

## Límites
Dibuja la geometría que se le da: no comprueba resistencia ni que el ajuste elegido sea el adecuado. Para
bridas ASME B16.5 u otras piezas normalizadas, toma las medidas de la norma o del catálogo y pide al usuario que
las verifique. Roscas, engranajes y soldaduras no están incluidos en esta versión (se pueden indicar en notas).
