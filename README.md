# Skills para AutoCAD

Skills de Claude para hacer planos de AutoCAD en Windows con las normas que se usan en la industria peruana.
Describes el plano en lenguaje natural, Claude arma los datos y un script genera el archivo para AutoCAD con
su vista previa.

Mantenido por Juan Diego Musayón, docente de CETEMIN.

| Skill | Qué hace | Normas |
|---|---|---|
| [`planta-arquitectonica`](skills/planta-arquitectonica/SKILL.md) | Planta de distribución a escala real (lámina A1-A3, 1/50-1/100): muros, columnas, vanos, mobiliario, ejes, cotas, cuadro de áreas y de vanos, membrete peruano. Verifica anchos de puertas. | RNE A.010, A.020, A.120; ISO 128, 5457, 7200, 13567 |
| [`plano-mecanico`](skills/plano-mecanico/SKILL.md) | Plano de fabricación de ejes, bujes, poleas, bridas y placas: vistas, media sección, chaveteros, agujeros, ajustes con límites calculados, rugosidad, peso. | ISO 128, 129-1, 286, 2768, 5455, 5456, 21920; ASME B16.5 |
| [`planos-electricos-acade`](skills/planos-electricos-acade/SKILL.md) | Esquemas de mando y fuerza **inteligentes** para AutoCAD Electrical 2023-2027: genera un AutoLISP que inserta los símbolos reales de la librería IEC con tags, descripciones, catálogo y pines, y dibuja los cables. Electrical luego numera cables, hace referencias cruzadas y reportes. Con el modo libre replica fielmente un plano existente (imagen o PDF) en una sola hoja. | IEC 60617, 81346, 61082, 60445, 60204-1; CNE-Utilización |
| [`pid-industrial`](skills/pid-industrial/SKILL.md) | P&ID con equipos, líneas numeradas, válvulas, instrumentos ISA, señales, simbología automática y listas de líneas, instrumentos y equipos en CSV. | ANSI/ISA-5.1-2024, ISO 10628, PIP PIC001 |


**¿Eres alumno?** Empieza por la [guía rápida](GUIA_ALUMNOS.md): instalación, primer plano en AutoCAD Electrical y pedidos de ejemplo.

## Instalación

### Opción 1: pídeselo a Claude (recomendada)
En Claude Code (terminal, VS Code o app de escritorio) escribe:

> Instala las skills de https://github.com/jmusayon92/Skills-para-AutoCAD siguiendo su INSTALAR.md

Claude instala las skills, las dependencias de Python y prueba que funcionen.

### Opción 2: plugin de Claude Code
```
/plugin install skills-autocad --marketplace jmusayon92/Skills-para-AutoCAD
```
o desde la terminal:
```
claude plugin marketplace add jmusayon92/Skills-para-AutoCAD
claude plugin install skills-autocad@skills-para-autocad
```
Para actualizar más adelante: `claude plugin marketplace update skills-para-autocad`.

### Opción 3: Claude en la app o en la web
Descarga los zips de la carpeta [`zips/`](zips/) y súbelos uno por uno en Configuración › Capacidades › Skills
(con la ejecución de código activada).

**Requisitos:** Python 3.10 o superior con `ezdxf`, `matplotlib` y `shapely` (`py -m pip install -r requirements.txt`).
AutoCAD 2018 o superior para abrir los DXF. AutoCAD Electrical 2023-2027 para la skill eléctrica.

## Ejemplos de pedidos
- "Dibuja la planta de una vivienda de 2 dormitorios en un lote de 8 x 15 m, escala 1/50, con columnas."
- "Plano de fabricación de un eje de Ø40 con asientos de rodamiento k6 y un chavetero de 12 x 5, acero 4140."
- "Placa base de 220 x 160 x 12 con 4 agujeros de Ø14 y un agujero central Ø40 H7."
- "Esquema de mando para AutoCAD Electrical: arranque directo de una bomba con parada, marcha, térmico y lámparas."
- "P&ID de un tanque con control de nivel LIC en el DCS, una bomba y un intercambiador."

## Vista previa de los ejemplos
| Planta arquitectónica | Plano mecánico |
|---|---|
| ![planta](ejemplos/planta-arquitectonica.png) | ![eje](ejemplos/plano-mecanico-eje.png) |
| **P&ID industrial** | **Eléctrico (vista previa; el plano real se genera en AutoCAD Electrical)** |
| ![pid](ejemplos/pid-industrial.png) | ![electrico](ejemplos/electrico-vista-previa.png) |

## Cómo funciona el eléctrico inteligente
Un DXF común no se vuelve "inteligente" en AutoCAD Electrical, y su importación desde Excel solo actualiza
componentes que ya existen. Por eso la skill genera un archivo `.lsp`:
1. En AutoCAD Electrical, crea el proyecto copiando los ajustes de `IEC60617DEMO.wdp` y agrega un dibujo nuevo.
2. `APPLOAD` → carga el `.lsp` → escribe `SKA_VERIFICAR` y luego `SKA_DIBUJAR`.
3. Ficha Proyecto → "Actualizar/Reetiquetar todo el proyecto" y luego "Insertar números de cable" (`AEWIRENO`).
4. Ya puedes sacar informes: lista de materiales, componentes, cables y bornes.

Algunos nombres de bloques de la librería IEC están marcados para verificar; `SKA_VERIFICAR` te dice si falta
alguno y se corrige en `referencias/simbolos_iec.json`.

**Modo libre (replicar un plano):** con `"modo": "libre"` en el JSON, cada componente va en la posición del
plano de referencia y cada cable de pin a pin, incluida la fuerza; puede reducir la escala de inserción para que
todo entre en una hoja (ajusta el Multiplicador de escala del dibujo al mismo valor). Los pines salen de
`referencias/geometria_bloques.json`, medido de la librería IEC con `scripts/medir_bloques.py`, y
`scripts/probar_en_autocad.py` dibuja el `.lsp` en AutoCAD (accoreconsole) para comprobarlo antes de entregarlo.

## Mejoras frente al repositorio de referencia
Basado en [santmun/autocad-claude-skills](https://github.com/santmun/autocad-claude-skills) (MIT), con estos cambios:
- Normas peruanas e internacionales en lugar de mexicanas (RNE, CNE, 220/380 V 60 Hz, ISO, IEC, ISA).
- Láminas a escala real de impresión con marco ISO 5457 y rótulo ISO 7200; la escala y la hoja se eligen solas.
- Planta: columnas, cuadro de vanos con alféizar, % de área libre, verificación de anchos de puertas, membrete con CAP.
- Mecánica: cualquier pieza de revolución o placa (no solo bridas), ajustes ISO 286 con límites calculados,
  chaveteros, media sección, primer o tercer ángulo.
- Eléctrica: dibujos inteligentes de AutoCAD Electrical (antes solo un DXF de unifilar), con modo libre
  para replicar planos de mando y fuerza al pie de la letra.
- Nueva skill de P&ID con validación de letras ISA y listas en CSV.
- Plugin de Claude Code, prueba automática (`scripts/probar_todo.py`) y zips listos para la app.

## Aviso
Las skills ayudan a dibujar; no reemplazan el criterio profesional. Los planos de arquitectura los firma un
arquitecto colegiado (CAP), los eléctricos un ingeniero colegiado (CIP), y los cálculos, ajustes y datos de
proceso se verifican con las normas vigentes.

## Licencia
MIT. Ver [LICENSE](LICENSE).
