---
name: planos-electricos-acade
description: Genera esquemas eléctricos INTELIGENTES para AutoCAD Electrical 2023-2027 (librería IEC), de mando y de fuerza: inserta los símbolos reales de la librería con TAG, descripciones, fabricante, catálogo y pines, y dibuja los cables para que Electrical numere cables, haga referencias cruzadas y reportes. Replica fielmente un plano existente (imagen o PDF) en una sola hoja. Úsala para tableros, arranques e inversión de motores, mandos con contactores, relés, temporizadores, lámparas y PLC.
---

## Fidelidad: sigue el pedido y la referencia al pie de la letra
Cuando el usuario da un prompt detallado o una **imagen/PDF de referencia**:
- No cambies la topología ni la distribución para "ordenarla". Cada conexión, nodo, tag, pin, borne y texto
  del original va igual. No agregues ni quites componentes; si algo no se lee, márcalo como duda y pregunta.
- No dividas en varias hojas salvo que el usuario lo pida. Si no entra, reduce (`hoja.escala` 0.75, textos
  más pequeños) en vez de reorganizar, y di qué reduciste.
- Usa el **modo libre** (abajo): posiciones tomadas de la referencia (escala imagen→mm) y cables pin a pin.
  El modo escalera solo sirve para esquemas nuevos sin referencia.
- Antes de entregar: compara `<clave>_comparacion.png` (referencia arriba, resultado abajo) rama por rama:
  de dónde sale y a dónde llega cada cable, qué contacto es común/NA/NF, a qué riel vuelve cada bobina.
- Prueba el .lsp en AutoCAD real con `scripts/probar_en_autocad.py` (si hay AutoCAD instalado) y revisa su
  `resultado.png`; la vista previa no detecta todo (ver "Lecciones").

# Planos eléctricos inteligentes (AutoCAD Electrical, IEC)

Un DXF "simple" no sirve en AutoCAD Electrical, y la importación desde Excel solo actualiza componentes
que ya existen. Por eso esta skill genera un **AutoLISP (.lsp)** que, dentro de Electrical, inserta los
símbolos **de la propia librería IEC** (bloques con atributos TAG1/TAG2, DESC1-3, MFG, CAT, TERMxx...) y
traza los cables en la capa de cables conectándolos a los puntos X?TERMnn reales de cada símbolo.
Normas y criterios: `referencias/normas.md`. Tipos de símbolo: `referencias/simbolos_iec.json`.

## Requisitos
`pip install ezdxf matplotlib` (solo para la vista previa). AutoCAD Electrical 2023 a 2027 en Windows.

## Pasos (modo escalera: esquema de mando nuevo, sin plano de referencia)
1. Entiende el circuito: tensión de mando (en Perú normalmente 220 VAC 60 Hz o 24 VDC), qué hace cada
   rama, qué contactores/relés hay y sus contactos. Si el usuario es vago ("arranque directo de una bomba"),
   propón el mando típico y dilo en una frase.
2. Escribe un JSON como `ejemplos/arranque_directo_bomba.json`:
   - `ramas`: columnas verticales entre el riel superior y el inferior (estilo IEC), de izquierda a derecha.
     Cada rama tiene `titulo` y `elementos` en serie de arriba hacia abajo.
   - Elemento: `tipo` (ver tabla), `tag`, `pines` [entrada, salida], `desc` (hasta 3 líneas),
     `fabricante`, `catalogo`, `ubicacion`, `instalacion`, `valor`. Un contacto hijo usa el tag de su bobina.
   - Paralelo: `{"paralelo": [[...rama A...], [...rama B...]]}` (autorretención, mandos desde dos puntos).
   - `rieles`: nombres de los rieles (["L1","N"], ["+24V","0V"]). `hoja`: origen, riel_inferior, paso_x,
     paso_y (mm; el script los sube solo si los textos no caben: paso_y ≥ 30, paso_x según la descripción más larga), `libreria` ("IEC-60617" o "IEC2"), `escala` de inserción, `capa_cables` ("WIRES").
   - `plc` (opcional): `{"modulos": [{"codigo": "1769-IQ16", "tag": "-A1", "nueva_hoja": false,
     "puntos": [{"direccion": "I:1/0", "desc": "...", "cable": "101", "bloque": "VPB11", "tag": "-S11",
     "desc_componente": "..."}]}]}`. Genera `<clave>_plc.csv` para Electrical: ficha Importar/Exportar datos →
     "Spreadsheet to PLC I/O" (comando AESS2PLC). En el diálogo se asigna cada columna una vez. El código
     del módulo debe existir en la base de datos PLC de Electrical.
3. Ejecuta: `python <carpeta de la skill>/scripts/generar.py datos.json carpeta_salida --png`
4. Revisa la vista previa PNG (topología, tags, paralelos) y corrige el JSON si hace falta.
5. Entrega el `.lsp` (y los CSV) con estas instrucciones para el usuario:
   1. **Proyecto con ajustes IEC (probado en AcE 2027):** Proyecto → Nuevo proyecto → "Copiar ajustes de"
      `IEC60617DEMO.wdp` (Documentos\Acade 20xx\AeData\proj\IEC60617DEMO). Proyectos con ajustes dañados o
      NEC dan números de cable "?D" y referencias "?LOCBOX?". Causa más probable (dic 2026): proyectos con la
      librería antigua `IEC2` dejan el WD_M con valores "LOCBOX"; usar `iec-60617` en Propiedades del
      proyecto → Rutas de librería (y menús ACE_IEC-60617_MENU.DAT / ACE_PANEL_MENU_IEC-60617.DAT).
      `SKA_DIBUJAR` y `SKA_CONFIG` reponen esos valores en dibujos ya creados.
      Luego clic derecho en el proyecto → Nuevo dibujo y acepta los valores por defecto del proyecto.
      Si falta el bloque WD_M, `SKA_DIBUJAR` se detiene y pide dejar que Electrical lo inserte
      (Actualizar/Reetiquetar → aviso WD_M → OK). Los cables se dibujan en una capa que el dibujo ya acepta
      como capa de cables (p. ej. `BLK_WIRES`); `SKA_CABLES` corrige dibujos antiguos con cables en `WIRES`.
      Tamaño de números de cable: Propiedades del dibujo → Formato de dibujo → Multiplicador de escala = 1
      (los símbolos se insertan a escala 1; `SKA_DIBUJAR` avisa si el dibujo tiene otro valor).
   2. `APPLOAD` → carga el `.lsp`. Escribe `SKA_VERIFICAR` (comprueba que existan todos los bloques).
   3. Escribe `SKA_DIBUJAR`. Todo queda en un solo paso de deshacer.
   4. Ficha Proyecto → "Actualizar/Reetiquetar todo el proyecto": marca referencias cruzadas y NO marques
      "Reetiquetar componentes", para conservar los tags IEC del JSON (-KM1, -S1...).
   6. Comprueba: Esquema → Editar sobre -KM1 abre el diálogo de componente de Electrical (el doble clic
      abre el editor de atributos de AutoCAD salvo que se cambie en la CUI; es normal).
   Si el autocompletado de la línea de comandos cambia el comando, escribe `(c:SKA_DIBUJAR)`.
   5. "Insertar números de cable" (`AEWIRENO`) y luego Informes esquemáticos (lista de materiales, componentes, cables, bornes).

Lámparas: `"color"` (verde, rojo, amarillo, azul, blanco, naranja) o el color en `desc`; se escribe en el
atributo COLOR con el código IEC 60757 (GN, RD, YE, BU, WH, OG). Sin color, la librería muestra "OG".

## Tags (IEC 81346, práctica usual)
-Q interruptor, -F protección (fusible, térmico), -KM contactor, -KA relé, -KT temporizador, -S pulsador o
selector, -B sensor o final de carrera, -H lámpara, -M motor, -X bornera (`"-X1:5"` = regleta X1, borne 5).
Pines IEC: bobina A1/A2; contactos principales 1-2, 3-4, 5-6; auxiliares NA x3-x4, NC x1-x2 (13-14, 21-22);
térmico NC 95-96, NA 97-98; lámpara X1/X2.

## Tipos disponibles
pulsador_na, pulsador_nc, seta_emergencia, selector_na, final_carrera_na/nc, bobina, contacto_na/nc,
bobina_temporizador, contacto_temp_na/nc, termico_nc, lampara, lampara_prueba, fusible, borne.
Si un bloque no existe, el .lsp usa uno de la misma familia (p. ej. VLT1 → VLT1G) y lo avisa. Si no hay
ninguno, `SKA_VERIFICAR` lo dice: corrige el nombre en
`referencias/simbolos_iec.json` (o usa `"bloque": "NOMBRE"` en el elemento) y vuelve a generar.

## Modo libre (fuerza + mando, plano fiel a una referencia)
JSON con `"modo": "libre"` (ejemplo completo: `ejemplos/ponte_rolante_libre.json`, puente grúa de una hoja con
fuerza, mando y señalización; su generador `armar_E-300.py` muestra cómo armar el JSON con funciones):
- `componentes`: `id`, `bloque` (nombre real de la librería) o `tipo`, `tag`, `pos` [x, y] mm (punto de
  inserción), `rot` (0/90/180/270), `pines` {"01": "13", "02": "14"} (TERM01, TERM02...), `desc`,
  `tag_pos`/`desc_pos` [x, y, "izq"|"centro"|"der"], `pin_pos` {"01": [x, y, al]}, `ocultar` ["TAG2", "TERM01"],
  `sin_conectar` ["05"], `familia` (cambia FAMILY, p. ej. caja genérica usada como relé "CR"), `color`, `hijo`.
  Hijo por defecto si la 4.ª letra del bloque es "2" (VCR21, VCB21THI, VPB22); `VT0...` = borne ("X:4").
- `cables`: listas de puntos; los extremos son pines `"id:01"`. Tramos rectos; si dos puntos no están
  alineados, primero vertical y luego horizontal. Un cable que empieza sobre otro forma un nodo (punto).
- `hoja`: `escala` (0.75 = símbolos al 75 %, pide al usuario Multiplicador de escala = 0.75), `texto`
  {"tag", "desc", "pin", "dx"} en mm, `marco`. `referencia`: imagen original → `<clave>_comparacion.png`.
- Multipolares: un bloque por polo, mismo tag (padre VCB11THI + hijos VCB21THI; polos de contactor = VCR21
  hijos de la bobina VCR1). Motor 3~ `VMO13` (01 U, 02 V, 03 W, 04 PE), trafo `VXF1` (01-02 primario,
  03-04 secundario), borne redondo `VT0002`, sirena `VAN1S`, seta `VPB12ML`, conmutado `VCR23`/`VCR23R`,
  caja genérica 4 bornes `VDV1TF`, contactos aux. de disyuntor `VCB21`/`VCB22`.
- Solo se pueden usar bloques medidos en `referencias/geometria_bloques.json` (pines y dibujo reales). Para
  uno nuevo: `python scripts/medir_bloques.py BLOQUE1 BLOQUE2` (usa accoreconsole de AutoCAD; no abre ni
  modifica dibujos). Los nombres están en el menú `ACE_IEC-60617_MENU.DAT` (p. ej. "Siren|...|VAN1S").

## Lecciones (probado en AutoCAD 2027)
- NO insertes bloques en espejo (escala X negativa): AutoCAD deja sus pines ocultos en -x y los cables salen
  mal. El generador lo rechaza; usa `rot` o la variante del bloque (VCR23R girado 180 = común arriba,
  NA abajo, NF abajo a la derecha).
- No edites con PowerShell (Get-Content/Set-Content) archivos con acentos: los guarda en otra codificación y
  salen "OPERAÃ‡ÃƒO". Usa las herramientas de edición o Python con encoding="utf-8".
- `iec-60617` no tiene VSS11 ni VTD1/VTD21/VTD22 (tipos selector y temporizador del modo escalera): el .lsp
  usa un bloque de la misma familia y lo avisa; revisa el aviso de `SKA_VERIFICAR`.

## Límites (dilos con honestidad)
- El modo escalera dibuja solo mando. La fuerza (polos, motores, trafos) se dibuja con el modo libre.
- Las referencias cruzadas y los números de cable los calcula Electrical en el paso 4-5, no el script.
- Probar primero en un proyecto de prueba. Los cálculos (calibres, protecciones) se validan con el CNE y
  los firma un ingeniero colegiado.
