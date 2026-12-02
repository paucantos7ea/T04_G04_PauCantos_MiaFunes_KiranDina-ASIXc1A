# Escáner de incidencias XML (CLI + GitHub Pages)

Aplicación de terminal y **dashboard web estático para GitHub Pages** que analiza un XML de incidencias (`respotes.xml` / `incidencies.xml`), **auto-repara** lo que se puede arreglar, separa los registros válidos de los anómalos (incluido texto aleatorio generado con Faker), detecta incidencias masivas y duplicadas por planta/oficina, controla tiempos **MTTR/SLA**, explica por qué se clasificó cada registro y exporta informes ejecutivos, XML limpio, CSV y JSON.

El despliegue web oficial es **exclusivamente GitHub Pages** (`index.html` autocontenido generado con `python3 main.py --html` y publicado automáticamente por `.github/workflows/pages.yml`).

Funciona igual en **Windows, Linux y macOS** y se puede lanzar desde cualquier carpeta.

## Requisitos

- Python 3.10 o superior (el generador `--html` y `--demo` solo usan la biblioteca estándar).
- Dependencias ligeras de `requirements.txt`: `rich`, `questionary` (menú interactivo de terminal) y `pytest` (tests).

## Instalación

Se recomienda un entorno virtual dentro de la carpeta del proyecto.

**Windows (PowerShell o CMD)**

```powershell
cd ruta\al\proyecto
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r requirements.txt
```

**Linux / macOS**

```bash
cd ruta/al/proyecto
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

## Uso

```bash
python3 main.py                              # menú interactivo de terminal; busca el XML en data/ automáticamente
python3 main.py --file data/incidencies.xml  # ruta concreta al archivo XML
python3 main.py --html                       # genera index.html estático para GitHub Pages (en la raíz)
python3 main.py --html --salida web.html     # genera el dashboard en una ruta personalizada
python3 main.py --demo                       # inyecta 1 crítica + 1 anomalía de prueba en el XML
python3 main.py --help
```

**Si no se pasa `--file`**, el programa busca `respotes.xml` o `incidencies.xml`, por este orden:

1. En el directorio actual (`Path.cwd()`) y su subcarpeta `data/`.
2. En la carpeta `data/` del proyecto (y, como respaldo, la raíz del proyecto).
3. Si no lo encuentra, en el modo terminal solicita la ruta de forma interactiva.

## Dashboard público en GitHub Pages (`index.html`)

GitHub Pages solo sirve archivos estáticos: `python3 main.py --html` ejecuta el motor completo (`parser -> validator -> analytics`) y genera un **`index.html` autocontenido** (CSS, JavaScript y datos embebidos en un único archivo; solo Chart.js se carga desde CDN).

### Diseño limpio y sencillo (PC y móvil)

La interfaz web (**Panel de Incidencias IT**) muestra únicamente lo esencial, en español claro y sin recargar la pantalla:

- **Cabecera limpia**: título **`Panel de Incidencias IT`**, fecha de última actualización, selector de tema **`☀️ Claro / 🌙 Oscuro`** (Claro por defecto), botón **`⬇️ Exportar JSON`** (`incidencies.json`), botón **`🖨️ Exportar PDF / Imprimir`** (vista optimizada para impresión) y acceso/salida por PIN.
- **4 tarjetas KPI siempre visibles**: `Total leídas`, `Incidencias válidas` (con %), `Descartadas (Anomalías)` (con %) y `Críticas`.
- **3 secciones desplegables (acordeones)**:
  1. **`📊 Gráficos resumen`** *(abierto por defecto, cuadrícula 2×2 en escritorio)* — 4 gráficos claros con `Chart.js`: **Válidas vs. Descartadas** (donut), **Incidencias por gravedad** (`Crítica`, `Alta`, `Media`, `Leve`), **Equipos con más incidencias** (barras horizontales) y **Marcas con más incidencias** (barras horizontales con marcas reales detectadas).
  2. **`✅ Listado de incidencias válidas`** — buscador simple, filtros por **Gravedad** y **Estado**, botón **`⬇️ Exportar JSON`**, tabla en PC / tarjetas en móvil paginada de 10 en 10 (`Anterior` / `Siguiente`) y edición de estado (`Pendiente`, `En curso`, `Resuelta`) en **Modo Técnico**.
  3. **`⚠️ Incidencias descartadas (Anomalías)`** — buscador, filtro por **Motivo del descarte**, botón **`⬇️ Descargar CSV`** (`cuarentena.csv`), tabla paginada de 10 en 10 y modal **`Ver detalle`** con el motivo del descarte y el contenido original del XML.

### Acceso por PIN y roles

Al abrir `index.html`, la pantalla de PIN protege el acceso con dos roles simples:

| PIN (de fábrica) | Rol | Permisos |
|---|---|---|
| `1234` | **👁️ Consultor** | Solo lectura de los KPIs, gráficos, listados, detalle de anomalías, descarga CSV e impresión PDF. |
| `12345` | **🛠️ Técnico** | Todo lo anterior más cambio de estado de las incidencias válidas (`Pendiente` / `En curso` / `Resuelta`). |

**Dónde se configuran los PINs** (por prioridad):

1. Variables de entorno `PIN_CONSULTA` y `PIN_TECNICO` (recomendado en GitHub Actions mediante *Settings → Secrets and variables → Actions*).
2. `config/pins.json` (se genera automáticamente con `1234` / `12345` si no existe y está en `.gitignore` para no exponerlo en repositorios públicos).

En `index.html` nunca se incrustan los PINs en texto plano: solo su huella **SHA-256 con sal aleatoria**. Incluye freno contra fuerza bruta (5 intentos fallidos) y registro de auditoría en formato `[YYYY-MM-DD HH:MM:SS] [ROL] [ACCIÓN] Detalle`.

> ⚠️ **Nota de privacidad:** Una página estática en GitHub Pages es pública y los datos van embebidos en el archivo HTML. No publiques datos personales confidenciales.

### Despliegue automático (GitHub Actions)

El flujo `.github/workflows/pages.yml` se dispara en cada `push` a `main` / `master` (o manualmente con *Run workflow*):

1. Instala las dependencias ligeras de `requirements.txt`.
2. Ejecuta toda la batería de tests (`pytest`), incluida la paridad exacta Python ↔ JavaScript si hay navegador disponible.
3. Regenera `index.html` con `python3 main.py --html` (usando `secrets.PIN_CONSULTA` / `secrets.PIN_TECNICO` si existen).
4. Empaqueta `_site/` (`index.html`, copia de `datos.xml` para recálculo de reglas en navegador y `.nojekyll`) y lo publica en **GitHub Pages**.

Configuración única en GitHub: **Settings → Pages → Build and deployment → Source: `GitHub Actions`**.

## Motor de análisis (`rules.json`, masivas, duplicados y SLA)

- **Auto-reparación** (antes de validar): normaliza fechas válidas a `DD/MM/AAAA`, espacios redundantes y capitalización de marcas conocidas.
- **Validación**: bloquea fechas imposibles, campos obligatorios vacíos, spam/binario/amárico, texto aleatorio tipo Faker (puntuación por léxico técnico) y desbordamientos (> 200 caracteres en campos breves).
- **Severidad** (`Crítica`, `Alta`, `Media`, `Leve`): evaluada por pasos ordenados con `rules.json` editable.
- **Tormentas**: ≥ 3 incidencias válidas de la misma categoría en la misma planta/oficina en el mismo día (o ventana configurada).
- **Duplicados**: mismo equipo, fechas a ≤ 3 días y similitud de descripción (`difflib.SequenceMatcher`) ≥ 0,75.
- **SLA / MTTR**: alertas para Críticas (> 4 h) y Altas (> 24 h) sin resolver y cálculo automático de MTTR desde *En curso* → *Resuelta*.

## Menú de terminal (`python3 main.py`)

Permite explorar válidas, anomalías, severidades, gráficas ASCII, filtros por marca/categoría/fechas, búsqueda por ID o texto, exportación a JSON y regeneración directa de `index.html`.

## Inyector de pruebas (`--demo`)

```bash
python3 main.py --demo
python3 main.py --html
```

Inyecta 1 incidencia válida Crítica (fecha de hoy) y 1 anomalía evidente en el XML para probar el motor y regenerar el dashboard. Para revertir en Git: `git checkout -- data/incidencies.xml`.

## Tests

```bash
python3 -m compileall .
python3 -m pytest
```

Cubren el motor de validación y auto-reparación, `config/rules.json`, `data/gestion.json`, detección de tormentas y duplicados, MTTR/SLA, informe ejecutivo, autenticación por PIN (`config/pins.json`) y `logs/audit.log`, así como el dashboard estático (`index.html`), pantalla de PIN, estructura en acordeones y paridad exacta Python ↔ JavaScript.

## Estructura del repositorio

```text
.github/workflows/
  pages.yml                  CI/CD: ejecuta tests, regenera index.html y despliega en GitHub Pages
app/                         Código fuente modular
  config.py                  Constantes, rutas de carpetas, regex de campos y reglas por defecto
  rules.py                   Carga, validación y guardado de config/rules.json
  models.py                  Modelos de datos (Incidencia, Anomalia, Reparacion, etc.)
  utils.py                   Utilidades de texto, rutas y fechas
  parser.py                  Carga y validación estructural del XML
  validator.py               Auto-reparación, anomalías, coherencia técnica y severidad
  analytics.py               Métricas, radar, tormentas, duplicados, MTTR y SLA
  exporter.py                Exportación a output/ (XML limpio, CSV cuarentena, JSON e informe HTML)
  gestion.py                 Seguimiento de reparaciones y marcas de tiempo (data/gestion.json)
  demo.py                    Inyector de incidencias de prueba (--demo)
  auth.py                    Gestión de PINs (config/pins.json / env) y freno de fuerza bruta
  audit.py                   Registro de auditoría en formato logs/audit.log
  html_builder.py            Generador de index.html autocontenido para GitHub Pages
  estatico/                  Plantilla HTML limpia (4 KPIs y 3 acordeones), CSS Claro/Oscuro + impresión y JS (dashboard, acceso)
  ui/                        Menú interactivo de terminal (Rich + questionary)
config/                      Configuración editable sin tocar código
  rules.json                 Reglas editables de clasificación y léxico técnico
  pins.json                  PINs locales (autogenerado, en .gitignore)
data/                        Datos de entrada y estado persistente
  incidencies.xml            Dataset principal de incidencias
  incidències.csv            Dataset CSV original de apoyo
  gestion.json               Estado local de reparaciones (autogenerado, en .gitignore)
output/                      Archivos generados y exportados
  incidencies.json           Incidencias válidas exportadas en JSON
  respotes_limpio.xml        XML limpio exportado (al exportar)
  cuarentena.csv             Anomalías bloqueadas en CSV (al exportar)
  informe_estado.html        Informe ejecutivo imprimible (al exportar)
logs/                        Registros de auditoría
  audit.log                  Log persistente de eventos (autogenerado, en .gitignore)
tests/                       Suite de pruebas pytest
legacy_servidor/             Código antiguo archivado (web.py, tunel.py, .streamlit/, legacy/, +/, Programas +/)
index.html                   Dashboard público para GitHub Pages (generado en raíz, en .gitignore)
main.py                      Punto de entrada CLI (--html, --demo y menú interactivo)
requirements.txt             Dependencias ligeras (CLI + tests)
README.md                    Documentación del proyecto
.gitignore                   Exclusiones de Git
```

> **Archivos locales no versionados (`.gitignore`):** `index.html` (regenerado en cada despliegue por GitHub Actions), `config/pins.json`, `logs/audit.log`, `data/gestion.json` y cachés de Python/pytest.
