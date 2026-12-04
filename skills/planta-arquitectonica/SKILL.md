---
name: planta-arquitectonica
description: Genera en DXF (AutoCAD) una planta arquitectónica de distribución a escala real de impresión (lámina ISO A1-A3, 1/50, 1/75, 1/100) con muros achurados, columnas, puertas con abatimiento, ventanas, mobiliario, ejes, cotas, cuadro de áreas, cuadro de vanos y membrete peruano, y verifica anchos de vanos con el RNE. Úsala para viviendas, departamentos, locales, anteproyectos o tareas de arquitectura en Perú.
---

# Planta arquitectónica (Perú, RNE)

Criterios y normas: `referencias/normas.md`.

## Requisitos
`pip install ezdxf matplotlib shapely`

## Pasos
1. Entiende el programa: ambientes y medidas aproximadas, terreno (frente x fondo), qué ambiente conecta con
   cuál, uso (vivienda, oficina...). Si el pedido es vago ("casa de 2 dormitorios en lote de 8 x 15"), propón
   una distribución y dila en una frase antes de dibujar.
2. Escribe un JSON como `ejemplos/vivienda_2_dormitorios.json`. Medidas en metros, a ejes de muro, origen en la
   esquina inferior izquierda de la construcción:
   - `ambientes`: nombre, x, y, ancho, largo (rectángulos que se tocan; los muros salen solos). `piso`
     (ceramico, porcelanato, madera, deck, jardin, concreto, adoquin), `npt`, `etiqueta_dx/dy`.
     `"exterior": true` para jardín, patio, cochera, terraza (sin muros). Usa nombres peruanos: Dormitorio,
     SS.HH., Sala-Comedor, Cocina, Lavandería, Estudio... (los nombres sirven para verificar vanos).
   - `muro_exterior` (0.25 por defecto, muro de cabeza) y `muro_interior` (0.15, muro de soga).
     `"columnas": true` pone columnas de concreto en las esquinas de los ambientes (o lista de [x, y]);
     `columna`: [0.25, 0.25].
   - `puertas`: x, y (centro del vano sobre el eje), `muro` "h"/"v", ancho, `abre` "+"/"-", `bisagra`
     "inicio"/"fin", alto, descripcion. `"tipo": "vano"` deja el hueco sin puerta.
   - `ventanas`: x, y, muro, ancho, alto, `alfeizar`, descripcion.
   - `muebles`: tipo (cama, cama_1p, velador, ropero, escritorio, sofa, sillon, mesa_centro, mueble_tv,
     comedor, comedor6, inodoro, lavatorio, ducha, cocina_integral, cocineta, refrigeradora, lavadero_ropa,
     lavadora, auto, arbol, maceta), x, y de la esquina inferior izquierda, `rot`. A 0.15 m de la cara del
     muro y fuera del barrido de las puertas.
   - `terreno` {x, y, ancho, largo}, `calle`, `cortes` [{nombre, p1, p2, mira}], `notas`, `titulo`.
   - `membrete`: proyecto, propietario, ubicacion, plano, profesional (Arq. ... CAP N°), dibujo, fecha,
     `escala` ("1/50", "1/75", "1/100"), `lamina` (A-01), `hoja` (A3/A2/A1/A0; si no se da, elige la menor que entra).
3. Ejecuta: `python <carpeta de la skill>/scripts/generar.py datos.json planta.dxf --png vista.png`
4. Lee los `AVISO` (vanos menores que el mínimo del RNE, hoja insuficiente) y mira la vista previa: puertas
   que abren hacia el ambiente correcto, muebles sin choques, textos sin encimarse. Corrige y repite.
5. Entrega el DXF. En AutoCAD: abrir, `ZOOM` `E`, imprimir desde Model a la escala del rótulo
   (1/50 = 1 mm papel : 50 mm; unidades del dibujo en metros, así que 1 mm = 0.05 unidades).
   Reporta área útil, área techada y % de área libre.

## Qué dibuja
Muros achurados ANSI31 y columnas sólidas, puertas y ventanas como bloques (claves P-1, V-1), cuadro de vanos
con alféizar, cuadro de áreas con área techada, área libre y % de área libre, ejes numerados (1, 2, 3...) y con
letras (A, B, C...), cotas parciales y totales, N.P.T., cortes, norte, lindero, vereda y calle, marco ISO 5457
con margen de archivo y membrete (proyecto, propietario, ubicación, profesional, escala, fecha, lámina).
Todos los tamaños de texto y cotas están en mm de papel según la escala.

## Límites
Es un plano de distribución para anteproyecto o docencia. Las dimensiones mínimas, la iluminación, la
ventilación, la evacuación y los parámetros urbanísticos se verifican con el RNE vigente y el certificado de
parámetros de la municipalidad; el plano lo firma un arquitecto colegiado (CAP).
