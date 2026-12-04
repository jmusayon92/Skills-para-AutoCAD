---
name: pid-industrial
description: Genera en DXF (AutoCAD) diagramas P&ID industriales según ANSI/ISA-5.1-2024 e ISO 10628, con equipos, líneas numeradas, válvulas, instrumentos ISA, señales, simbología y rótulo, más las listas de líneas, instrumentos y equipos en CSV. Úsala para plantas de proceso, minería, agua, alimentos, tareas de instrumentación y control o diagramas de lazos.
---

# P&ID industrial (ISA-5.1 / ISO 10628)

Criterios, letras ISA y formato de numeración: `referencias/normas.md`. Léelo antes del primer P&ID.

## Requisitos
`pip install ezdxf matplotlib`

## Pasos
1. Entiende el proceso: equipos (tanques, bombas, intercambiadores...), por dónde va el fluido, qué se mide y
   qué se controla. Si el usuario es vago, propón un esquema típico (por ejemplo, control de nivel de un tanque
   con LT → LIC → bomba o válvula) y dilo en una frase antes de dibujar.
2. Asigna tags: equipos `TK-101`, `P-101`, `E-101` (área + correlativo); instrumentos con letras ISA + número
   de lazo (`FIT-101`, `FIC-101`, `FV-101` son el mismo lazo 101); líneas `Ø"-FLUIDO-N°-ESPEC[-AISL]`.
3. Escribe un JSON como `ejemplos/bombeo_intercambiador.json`. Coordenadas en **mm de la hoja** (los P&ID no
   van a escala). Zona de dibujo: x de 25 a ancho-200, y de 15 a alto-15 (la columna derecha es para
   simbología, notas y rótulo). `hoja`: A3, A2, A1 o A0.
   - `equipos`: tag, tipo (tanque_vertical, torre, recipiente_horizontal, bomba_centrifuga, compresor,
     intercambiador, filtro), x, y (base para tanques, centro para el resto), ancho, alto, servicio, datos,
     `rotulo` [x, y], `agitador`. Cada equipo expone boquillas `"TAG.boquilla"`:
     tanques: arriba, abajo, izq, der, izq_bajo, der_bajo, izq_alto, der_alto, arriba_izq/der, abajo_izq/der;
     bombas y compresores: succion, descarga; intercambiador y filtro: izq, der, arriba, abajo.
   - `lineas`: id, diametro, fluido, numero, spec, aislamiento, servicio, clase (principal/secundaria),
     `puntos` (boquillas, [x, y] o relativos {"dx": 15} / {"dy": -10}; trazado ortogonal),
     `valvulas` [{tipo: compuerta|globo|bola|mariposa|retencion|control, en: fracción 0-1 o mm, tag, falla: FC|FO|FL}],
     `flechas` (fracciones), `etiqueta` [x, y] para fijar el número de línea.
   - `valvulas_seguridad`: tag (PSV-xxx), en (boquilla), ajuste. Expone `"PSV-xxx.salida"`.
   - `instrumentos`: tag, ubicacion (campo, panel, panel_aux, panel_local, dcs, dcs_aux, dcs_local, plc,
     plc_aux, plc_local), x, y, `proceso` (boquilla o {"linea": id, "en": fracción}), servicio, rango, notas.
   - `senales`: desde, hasta (tags de instrumentos o de válvulas de control), tipo (electrica, neumatica,
     software, capilar), `primero` "h"/"v", `via` [[x, y]...].
   - `conectores`: x, y, dir (der/izq), texto, plano. `membrete`, `notas`, `revisiones`.
4. Ejecuta: `python <carpeta de la skill>/scripts/generar.py datos.json pid.dxf --png vista.png`
5. Lee los mensajes: `ERROR ISA` (letras inválidas, tags repetidos) y `AVISO` (dibujo fuera de zona). Mira la
   vista previa: textos encimados, líneas que cruzan equipos, flechas en el sentido del flujo. Corrige y repite.
6. Entrega el DXF y los CSV (`_lineas`, `_instrumentos`, `_equipos`). En AutoCAD: abrir, `ZOOM` `E`.

## Qué produce
Bloques con atributos (TAG, LETRAS, LAZO, SERVICIO, TAMANO, AJUSTE) en capas P-EQUIPOS, P-LINEAS-PPAL,
P-LINEAS-SEC, P-VALVULAS, P-INSTRUMENTOS, P-SENAL-*, P-TEXTOS, P-MARCO. Marco ISO 5457, rótulo tipo ISO 7200,
tabla de revisiones, notas y simbología automática con solo los símbolos usados. La función de cada
instrumento (columna FUNCIÓN del CSV) se decodifica de sus letras ISA.

## Límites
- Es un P&ID en AutoCAD "normal": bloques con atributos, no objetos de AutoCAD Plant 3D. Para un P&ID con base
  de datos de proyecto (validación de conexiones, Data Manager) usa Plant 3D con la norma ISA del proyecto.
- El diseño de proceso (dimensionamiento, ajuste de PSV, lógica de control) lo valida un ingeniero.
