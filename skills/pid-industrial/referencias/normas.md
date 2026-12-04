# Normas y criterios para P&ID

| Tema | Norma / práctica | Qué se toma |
|---|---|---|
| Símbolos e identificación de instrumentos | ANSI/ISA-5.1-2024 *Instrumentation and Control Symbols and Identification* | Letras, burbujas, líneas de señal |
| Guías del sistema de identificación y de símbolos | ISA-TR5.1.02 e ISA-TR5.1.03 (anexos de la 5.1 desde 2024) | Criterios de aplicación |
| Diagramas de lógica binaria | ISA-5.2 | Enclavamientos (no los dibuja esta versión) |
| Diagramas de lazo | ISA-5.4 | Detalle de lazos |
| Diagramas de la industria química y de proceso | ISO 10628-1:2014 (especificación de diagramas) e ISO 10628-2:2012 (símbolos) | Contenido mínimo del P&ID, símbolos de equipos y válvulas |
| Documentación de P&ID (práctica de industria) | PIP PIC001 *Piping and Instrumentation Diagram Documentation Criteria* | Rotulado de equipos, numeración de líneas, notas |
| Formato y rótulo | ISO 5457 (formatos A), ISO 7200 (cuadro de rótulo) | Marco, margen de archivo de 20 mm, rótulo |
| Tuberías | ASME B31.3 / especificación de tuberías del proyecto | Clase de material en el número de línea |

En Perú se usan estas normas internacionales. No hay una NTP propia de simbología de P&ID; las mineras y las
EPC trabajan con ISA-5.1 y con el estándar de dibujo del cliente, que siempre manda.

## Letras ISA-5.1 (resumen)
Primera letra (variable): A análisis, B llama, C conductividad*, D densidad*, E tensión, F caudal, H manual,
I corriente, J potencia, K tiempo, L nivel, M humedad*, P presión, Q cantidad, R radiación, S velocidad,
T temperatura, U multivariable, V vibración, W peso/fuerza, X sin clasificar, Y evento/estado, Z posición.
(*) letras "a elección del usuario" que deben definirse en la leyenda.
Modificadores de la primera: D diferencial, F relación, J barrido, K tasa de cambio, Q totalizador, S seguridad (PSV).
Letras de función: A alarma, C controlador, E elemento primario, G visor, I indicador, K estación de control,
L luz, O orificio, P punto de prueba, R registrador, S interruptor, T transmisor, U multifunción, V válvula,
W termopozo, Y relé/convertidor/cálculo, Z actuador. Modificadores finales: H alto, L bajo, M medio, HH, LL.

Burbujas: círculo = discreto; círculo en cuadrado = DCS/BPCS; rombo en cuadrado = PLC. Sin línea = campo,
línea continua = sala de control (accesible al operador), línea discontinua = panel auxiliar o no accesible,
doble línea = local.

## Numeración de líneas
`Ø"-FLUIDO-N°-ESPECIFICACIÓN-AISLAMIENTO`, p. ej. `3"-SL-103-A1A-IH`. Códigos típicos de fluido: SL solución,
W agua, CW agua de enfriamiento, LPS vapor de baja, CD condensado, IA aire de instrumentos, PA aire de planta,
N nitrógeno, VT venteo, D drenaje. Aislamiento: IH conservación de calor, IC frío, PP protección personal.

## Fuentes
- ISA, 2024: https://www.isa.org/news-press-releases/2024/october/widely-used-engineering-symbols-and-drawings-stand
- Cambios ISA-5.1-2024: https://www.automation.com/en-us/articles/november-2024/document-projects-updated-isa51-standard
- ISO 10628-2: https://www.iso.org/standard/51841.html
- Plant 3D (P&ID con bibliotecas PIP, ISA, ISO/DIN, JIS): https://www.autodesk.com/products/autocad/included-toolsets/autocad-plant-3d
