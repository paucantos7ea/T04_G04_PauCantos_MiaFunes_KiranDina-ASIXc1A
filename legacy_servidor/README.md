# Archivos archivados y código heredado

Esta carpeta conserva el código heredado del antiguo despliegue basado en servidor Python (**Streamlit + Plotly**), túneles públicos (`cloudflared`, `pyngrok`, `localtunnel`) y scripts históricos de fases anteriores del proyecto, apartados de la raíz para mantener el repositorio limpio y enfocado **100 % en GitHub Pages**.

## Contenido archivado

- `web.py` — Antigua aplicación web interactiva con Streamlit y Plotly.
- `tunel.py` — Gestión de túneles HTTPS externos (`cloudflared`, `ngrok`, `localtunnel`) y código QR en terminal.
- `.streamlit/config.toml` — Configuración del servidor Streamlit.
- `legacy/` — Versión monolítica inicial (`filtro_monolito.py`, `desar_json_antiguo.py`).
- `+/` y `Programas +/` — Scripts auxiliares y pruebas de fases anteriores.

El despliegue web oficial actual es el dashboard estático **`index.html`** en la raíz del proyecto, generado con `python3 main.py --html` y publicado automáticamente por `.github/workflows/pages.yml`.
