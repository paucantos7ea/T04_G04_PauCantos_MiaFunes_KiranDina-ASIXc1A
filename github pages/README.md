# 🌐 GitHub Pages — Dashboard Web Estático

Esta carpeta contiene la **web pública estática** del proyecto (`index.html`), generada automáticamente a partir de los datos procesados en `terminal_python/`.

## Cómo funciona

- **`index.html`**: dashboard autocontenido (acceso por PIN, 4 KPIs, 4 gráficos interactivos con marcas, listado de incidencias válidas con exportación a JSON y sección de anomalías bloqueadas con exportación a `cuarentena.csv`).
- **Cómo regenerarlo en local** (desde la raíz del repositorio):
  ```bash
  python3 terminal_python/main.py --html
  ```
- **Cómo se publica**: en cada `git push` a `main`, el workflow `.github/workflows/pages.yml` ejecuta los tests, regenera `github pages/index.html` y publica directamente esta carpeta en **GitHub Pages** (sin necesidad de tener ningún servidor encendido).
