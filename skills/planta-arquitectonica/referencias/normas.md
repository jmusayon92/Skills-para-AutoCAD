# Normas y criterios — planta arquitectónica (Perú)

| Tema | Norma | Uso en la skill |
|---|---|---|
| Condiciones generales de diseño | RNE Norma A.010 (mod. RM 191-2021-VIVIENDA) | Vanos, circulaciones, alturas |
| Vivienda | RNE Norma A.020 (mod. RM 188-2021-VIVIENDA) | Altura libre ≥ 2.30 m (SS.HH. desde 2.10 m) según zona climática; área techada mínima 16 m² en vivienda colectiva |
| Accesibilidad | RNE Norma A.120 | Puertas y rampas cuando el uso lo exige |
| Representación y líneas | ISO 128 (principios de representación) | Grosores: muro cortado 0.50, carpintería 0.25, mobiliario 0.18, ejes 0.13 |
| Dibujos de edificación | ISO 7519, ISO 4157 (designación de ambientes y vanos) | Claves P-1/V-1, rotulado de ambientes |
| Organización de capas CAD | ISO 13567 (estructura de nombres de capa) | Prefijo de disciplina "A-" y nombre del elemento |
| Formatos y rótulo | ISO 5457 (A0-A3, margen de 20 mm para archivo), ISO 7200 | Marco y membrete |
| Escalas | ISO 5455 | 1/50 (distribución), 1/75, 1/100 |

## Anchos mínimos de vano que verifica el script (referencia para vivienda)
Ingreso 0.90 m (configurable con `vano_ingreso_min`; usar 1.00 m en edificaciones no residenciales),
dormitorios 0.80 m, otros ambientes 0.80 m, baños 0.70 m. Estos valores son la referencia habitual del RNE para
vivienda: confírmalos con el texto vigente de A.010/A.020 y la norma del uso (A.040, A.050, A.070, A.120).

## Práctica peruana incorporada
- Albañilería confinada: muro de cabeza 0.25 m en fachada y de soga 0.15 m interior, con columnas de concreto.
- Términos: dormitorio, SS.HH., vereda, lindero, N.P.T., alféizar, cuadro de vanos, lámina A-01.
- Membrete con propietario, ubicación (Mz./Lt., urbanización, distrito) y profesional responsable con N° CAP.

## Fuentes
- RM 188-2021-VIVIENDA (A.020): https://blog.prcp.com.pe/wp-content/uploads/2021/07/Aprueban-Resolucion-que-modifica-la-Norma-Tecnica-A.020-Vivienda-del-Reglamento-Nacional-de-Edificaciones-08.07.pdf
- RM 191-2021-VIVIENDA (A.010): https://blog.prcp.com.pe/wp-content/uploads/2021/07/lexinmobiliario_aprueban-resolucion-que-modifica-la-norma-tecnica-a.010-condiciones-generales-de-diseno-del-reglamento-nacional-de-edificaciones.pdf
- Norma A.120: https://cdn.www.gob.pe/uploads/document/file/2022869/2.%20Norma%20A.120%20Accesibilidad%20para%20personas%20con%20discapacidad%20y%20las%20personas%20adultas%20mayores.pdf
- Basado en la skill planta-arquitectonica de santmun/autocad-claude-skills (MIT).
