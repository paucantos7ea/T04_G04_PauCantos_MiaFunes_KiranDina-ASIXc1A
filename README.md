# 📊 Monitor de Incidencias IT (XML → Terminal + GitHub Pages)

Proyecto para analizar, limpiar, validar y visualizar incidencias informáticas en XML (`incidencies.xml`), organizado en **3 carpetas principales**:

## Estructura del proyecto

```text
PROJECTE-1/
├── terminal_python/      # 1. Programa en Python para la terminal
│   ├── main.py           #    Punto de entrada principal (CLI y --html)
│   ├── app/              #    Motor modular (parser, validator, analytics, html_builder...)
│   ├── config/           #    Reglas de clasificación (rules.json) y PINs (pins.json)
│   ├── data/             #    Datos de entrada (incidencies.xml y gestion.json)
│   ├── output/           #    Exportaciones (cuarentena.csv, incidencies.json, etc.)
│   ├── logs/             #    Registro de auditoría (audit.log)
│   └── tests/            #    Tests automatizados (pytest)
│
├── github pages/         # 2. Web pública estática (GitHub Pages)
│   ├── index.html        #    Dashboard web generado automáticamente desde Python
│   └── README.md         #    Cómo se regenera y publica en GitHub Pages
│
├── legacy_servidor/      # 3. Versión inicial archivada (servidor local)
│   ├── web.py            #    Antigua versión con Streamlit que requería el PC encendido
│   └── README.md         #    Nota de archivo
│
├── .github/workflows/pages.yml
├── requirements.txt
└── README.md
```

### Las 3 partes de un vistazo

1. **`terminal_python/`** — Aplicación en Python para analizar `incidencies.xml` desde consola, filtrar válidas y anomalías, ver estadísticas, exportar resultados y generar la web estática.
2. **`github pages/`** — Página web estática pública (`index.html`) generada desde Python y publicada automáticamente por GitHub Actions (`.github/workflows/pages.yml`), con pantalla de PIN (`1234` Consultor / `12345` Técnico), 4 KPIs, 4 gráficos (incluyendo marcas), exportación a JSON y revisión de anomalías bloqueadas.
3. **`legacy_servidor/`** — Versión inicial archivada con servidor local (Streamlit + túneles) que requería tener el ordenador encendido.

---

## Instalación rápida

```bash
python3 -m pip install -r requirements.txt
```

## Los 3 comandos básicos

- **Ejecutar en terminal:**
  ```bash
  python3 terminal_python/main.py
  ```
- **Regenerar la web (`github pages/index.html`):**
  ```bash
  python3 terminal_python/main.py --html
  ```
- **Ejecutar tests:**
  ```bash
  pytest
  ```

> También puedes lanzar el programa desde dentro de `terminal_python/` con `python3 main.py` o `python3 main.py --html`.
