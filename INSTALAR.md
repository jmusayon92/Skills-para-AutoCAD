# Instrucciones de instalación (para Claude)

Si eres Claude y el usuario te pidió instalar estas skills (por ejemplo, te pasó el enlace
`https://github.com/jmusayon92/Skills-para-AutoCAD`), sigue estos pasos. Revisa primero el sistema operativo
y usa los comandos que le corresponden. En Windows usa PowerShell.

## 1. Elige el método según dónde estás

**A. Claude Code (terminal, VS Code, app de escritorio con Claude Code).** Es el método recomendado porque
permite actualizar las skills con un comando. Ejecuta en la terminal:

```
claude plugin marketplace add jmusayon92/Skills-para-AutoCAD
claude plugin install skills-autocad@skills-para-autocad
```

Si `claude` no está en el PATH o el comando falla, usa el método B. Dentro de una sesión también sirve:
`/plugin install skills-autocad --marketplace jmusayon92/Skills-para-AutoCAD`.

**B. Copia manual (Claude Code, cualquier sistema).**

1. Clona el repositorio en una carpeta temporal:
   - Windows: `git clone --depth 1 https://github.com/jmusayon92/Skills-para-AutoCAD "$env:TEMP\Skills-para-AutoCAD"`
   - Mac / Linux: `git clone --depth 1 https://github.com/jmusayon92/Skills-para-AutoCAD /tmp/Skills-para-AutoCAD`
   - Sin git: descarga `https://github.com/jmusayon92/Skills-para-AutoCAD/archive/refs/heads/main.zip` y descomprímelo.
2. Crea la carpeta de skills del usuario si no existe:
   Windows `%USERPROFILE%\.claude\skills\`, Mac / Linux `~/.claude/skills/`.
3. Copia las cuatro carpetas de `skills/` a esa carpeta: `planta-arquitectonica`, `plano-mecanico`,
   `planos-electricos-acade` y `pid-industrial`. Si ya existe una con el mismo nombre, pregunta antes de reemplazarla.

**C. Claude en la app o en la web (claude.ai) sin Claude Code.** No puedes instalarlas tú: dile al usuario que
descargue los zips de la carpeta `zips/` del repositorio y los suba en Configuración › Capacidades › Skills,
con la ejecución de código activada. Un zip por skill.

## 2. Instala las dependencias de Python
- Windows: `py -m pip install --user ezdxf matplotlib shapely` (o `python -m pip ...`).
  Si no hay Python, pide al usuario que lo instale con `winget install Python.Python.3.12` o desde python.org
  marcando "Add python.exe to PATH", y vuelve a intentarlo.
- Mac / Linux: `python3 -m pip install --user ezdxf matplotlib shapely`.

## 3. Prueba la instalación
Desde la carpeta del repositorio clonado:
- Windows: `py scripts\probar_todo.py "$env:TEMP\prueba-autocad"`
- Mac / Linux: `python3 scripts/probar_todo.py /tmp/prueba-autocad`

Debe terminar con `OK: 6 de 6 ejemplos generados`. Si usaste el método A y no tienes el repositorio clonado,
prueba solo una skill: ejecuta `generar.py` de `plano-mecanico` con `ejemplos/eje_reductor.json`.

## 4. Informa al usuario
Dile qué quedó instalado y que reinicie Claude Code (o ejecute `/reload-plugins`) para que cargue las skills.
Dale ejemplos de pedidos:
- "Dibuja la planta de una vivienda de 2 dormitorios en un lote de 8 x 15 m, escala 1/50."
- "Haz el plano de fabricación de un eje de Ø40 con asientos de rodamiento k6 y un chavetero."
- "Genera el esquema de mando de un arranque directo con parada, marcha y lámparas para AutoCAD Electrical."
- "Haz el P&ID de un tanque con control de nivel y una bomba de transferencia."

Cuando generes planos después, usa el comando de Python que funcionó aquí (`py` en Windows) y guarda los
archivos donde el usuario los pueda abrir, por ejemplo en `Documentos\AutoCAD`.
