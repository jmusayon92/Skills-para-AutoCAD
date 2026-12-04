# Guía rápida para alumnos: planos de AutoCAD con Claude

Con estas skills, Claude dibuja planos para AutoCAD a partir de un pedido escrito en español. Esta guía va desde
la instalación hasta tu primer plano eléctrico **inteligente** en AutoCAD Electrical.

| Skill | Qué hace | Estado |
|---|---|---|
| `planos-electricos-acade` | Esquema de mando inteligente para AutoCAD Electrical (tags, numeración de cables, referencias cruzadas) | **Probada en AutoCAD Electrical 2027** |
| `planta-arquitectonica` | Planta de vivienda u oficina en DXF (RNE A.010 / A.020) | Lista |
| `plano-mecanico` | Plano de fabricación de ejes, bridas y placas con tolerancias ISO | Lista |
| `pid-industrial` | Diagrama P&ID con instrumentación ISA-5.1 | Lista |

## 1. Lo que necesitas

- **Claude Code**: en la app de escritorio de Claude (pestaña Code), en VS Code o en la terminal.
- **Python 3** en Windows. Si no lo tienes: abre PowerShell y escribe `winget install Python.Python.3.12`.
- **AutoCAD** (cualquier versión desde 2018) y, para la parte eléctrica, **AutoCAD Electrical 2023 a 2027**.

## 2. Instala las skills (2 minutos)

Abre Claude Code y escribe este mensaje tal cual:

```
Instala las skills de este repositorio siguiendo su archivo INSTALAR.md:
https://github.com/jmusayon92/Skills-para-AutoCAD
```

Claude instala las 4 skills y las librerías de Python (ezdxf, matplotlib, shapely), y prueba que todo
funcione. Debe terminar diciendo **"OK: 6 de 6 ejemplos generados"**. Luego **cierra y vuelve a abrir Claude Code**.

> Si usas Claude en la web (claude.ai) sin Claude Code: descarga los zips de la carpeta `zips/` del repositorio
> y súbelos en Configuración › Capacidades › Skills, con la ejecución de código activada.

## 3. Prepara AutoCAD Electrical (solo la primera vez)

Este paso es obligatorio. Un proyecto con otros ajustes numera mal los cables (aparecen "?D") y muestra
referencias "?LOCBOX?".

1. Ficha **Proyecto** → **Nuevo proyecto**. Nombre: `MANDOS`.
2. En **"Copiar ajustes de"** elige `IEC60617DEMO.wdp`. Está en `Documentos\Acade 20xx\AeData\proj\IEC60617DEMO`.
3. En el Administrador de proyectos: clic derecho en `MANDOS` → **Nuevo dibujo** → nombre `E-201`.
   Si pregunta por los valores por defecto del proyecto, responde **Sí**.
4. En **Propiedades del dibujo → Formato de dibujo**, deja el **multiplicador de escala en 1**. Si no, los números de
   cable salen demasiado grandes.

## 4. Pide tu plano eléctrico

Copia este pedido en Claude Code:

```
Usa la skill planos-electricos-acade y genera el esquema de mando E-201 para AutoCAD Electrical,
220 VAC 60 Hz, rieles L1 y N, con estos componentes:

Rama 1 "Mando -KM1", de arriba hacia abajo:
- -F1 fusible de mando 2 A (pines 1-2)
- -S0 seta de parada de emergencia (11-12)
- -F2 contacto del relé térmico del motor M1 (95-96), su bobina está en otra hoja
- -S1 pulsador de parada (11-12)
- en paralelo: -S2 pulsador de marcha (13-14) y -KM1 contacto de autorretención (13-14)
- -KM1 bobina del contactor de la cinta CT-01, Schneider LC1D09M7 (A1-A2)
Rama 2 "En marcha": contacto -KM1 (23-24) y lámpara verde -H1 "EN MARCHA" (X1-X2)
Rama 3 "Parada": contacto -KM1 (31-32) y lámpara roja -H2 "PARADA" (X1-X2)

Guarda el .lsp en Documentos\AutoCAD y muéstrame la vista previa.
```

Claude te muestra una **vista previa** y te entrega el archivo **`E-201.lsp`**. Revisa la vista previa y pide
cambios si algo no cuadra.

## 5. Dibuja en AutoCAD Electrical

Esta parte **sí** se hace en **AutoCAD Electrical**, porque el `.lsp` usa sus funciones. Con el dibujo `E-201` abierto:

1. Escribe `APPLOAD`, busca `E-201.lsp` y pulsa **Cargar**.
2. Pega en la línea de comandos **con paréntesis**: `(c:SKA_DIBUJAR)` y presiona Enter.
   Si aparece el aviso del bloque **WD_M**, pulsa **OK** y vuelve a ejecutarlo.
3. Ficha **Proyecto** → **Actualizar/Reetiquetar todo el proyecto**: marca las referencias cruzadas y
   **no** marques reetiquetar componentes.
4. Escribe `AEWIRENO` y elige **Dibujo** para numerar los cables.

**Qué debes ver:**

- En la línea de comandos: `Conectividad OK: todos los bornes de los componentes tienen cable.`
- Componentes en vertical, con tag y descripción a la izquierda y pines a la derecha.
- Cables numerados 1, 2, 3...
- Bajo la bobina -KM1, la tabla de contactos (13-14, 23-24, 31-32).
- Lámparas con su color IEC: **GN** (verde) y **RD** (rojo).
- **Esquema → Editar** sobre -KM1 abre el diálogo de componente con el catálogo LC1D09M7.
  El doble clic abre el editor de atributos de AutoCAD, y es normal.

Para terminar, en la ficha **Informes** genera la lista de materiales y el reporte de cables (desde/hasta).

### Si algo falla

| Ves esto | Haz esto |
|---|---|
| Se ejecutó otro comando al escribir SKA_DIBUJAR | Pega `(c:SKA_DIBUJAR)` con paréntesis |
| "Faltan bloques: ..." | Responde **No** y pásale a Claude el texto exacto; corrige el nombre del símbolo |
| "Lines excluded: N (not on a wire layer)" | Escribe `SKA_CABLES` y repite `AEWIRENO` |
| Cables "?D" o "?LOCBOX?" | El proyecto no copió los ajustes de IEC60617DEMO: repite el paso 3 |
| Números de cable muy grandes | Multiplicador de escala = 1 (paso 3.4), borra los números y repite `AEWIRENO` |

## 6. Prueba las otras skills (en AutoCAD normal)

Las skills de planta arquitectónica, plano mecánico y P&ID **no usan AutoCAD Electrical**. Generan un archivo
**DXF** (un dibujo común) más una imagen de vista previa. Ábrelos en **AutoCAD**, el programa normal.
AutoCAD Electrical también abre un DXF porque incluye AutoCAD, pero ninguna de sus funciones eléctricas se usa aquí.
Para no confundirte, usa el AutoCAD normal.

### Pasos (iguales para las tres)
1. Copia el pedido en **Claude Code**. Al final del pedido va el nombre y la carpeta del archivo, para saber
   dónde buscarlo.
2. Claude te muestra la **vista previa (PNG)**. Revísala y pide cambios si algo no cuadra
   (por ejemplo: "agranda el dormitorio 2 a 3.20 m").
3. Abre **AutoCAD** (no Electrical) → **Abrir** (Ctrl+O). En **Tipo de archivo** elige **DXF (*.dxf)**, ve a
   `Documentos\AutoCAD` y abre el archivo.
4. Escribe `ZOOM`, Enter, `E` (Extensión) y Enter para ver todo el plano.
5. Revisa capas (`LAYER`), cotas y textos. El plano ya viene dentro de su marco con rótulo y escala.
6. Para guardarlo como dibujo de AutoCAD: **Guardar como** → tipo **DWG**.
7. Para imprimir o sacar un PDF: **Imprimir** (Ctrl+P), impresora **DWG To PDF.pc3**, área **Extensión**,
   escala **Ajustar a papel** o la del rótulo.

### Planta arquitectónica: qué debes ver
Muros, puertas y ventanas, ejes, cotas, nombres de ambientes con su área, cuadro de áreas y de vanos,
y el rótulo con la lámina A-01.
```
Usa la skill planta-arquitectonica: dibuja la planta de una vivienda de 2 dormitorios, sala-comedor,
cocina, 1 baño y lavandería en un lote de 8 x 15 m, retiro frontal de 3 m, muros de 0.25 m,
escala 1/50, lámina A-01. Incluye cuadro de áreas y de vanos.
Guarda el plano como Documentos\AutoCAD\A-01.dxf y muéstrame la vista previa.
```

### Plano mecánico: qué debes ver
La vista del eje acotada, los diámetros con su ajuste (Ø30 k6), el chavetero, la tabla de ajustes ISO 286, la nota ISO 2768-mK y el rótulo ISO 7200 en lámina A3.
```
Usa la skill plano-mecanico: plano de fabricación de un eje de acero AISI 4140 de 220 mm de largo,
tramos Ø30 k6 (rodamiento) x 25 mm, Ø35 x 120 mm con chavetero de 10 x 8 x 50 mm, y Ø30 k6 x 25 mm,
chaflanes 1x45°, tolerancias generales ISO 2768-mK, lámina A3.
Guarda el plano como Documentos\AutoCAD\M-01.dxf y muéstrame la vista previa.
```

### P&ID industrial: qué debes ver
El tanque TK-101, la bomba P-101, las líneas numeradas con flechas de flujo, las válvulas, los instrumentos
en círculos ISA (LT-101, LIC-101, PI-102), las señales punteadas, la leyenda y el rótulo en hoja A2.
Claude también entrega listas de líneas, instrumentos y equipos en CSV, que se abren con Excel.
```
Usa la skill pid-industrial: P&ID de un tanque TK-101 con control de nivel (LT-101 y LIC-101 en el
DCS), alarma de nivel alto LAH, válvula de control LV-101 a la salida, y una bomba P-101 con su
válvula de retención y manómetro PI-102 en la descarga. Hoja A2.
Guarda el plano como Documentos\AutoCAD\PID-01.dxf y muéstrame la vista previa.
```

> Este P&ID es un dibujo DXF común, no un P&ID inteligente de AutoCAD Plant 3D.

---
Repositorio: https://github.com/jmusayon92/Skills-para-AutoCAD
