# -*- coding: utf-8 -*-
"""Tests del dashboard estático simplificado (index.html para GitHub Pages).

* Sin navegador: el HTML es autocontenido, muestra el nuevo diseño limpio
  (cabecera «Panel de Incidencias IT», 4 KPIs y 3 acordeones), no incluye
  secciones eliminadas (MTTR/SLA, auditoría web, reglas web, masivas ni barra
  de navegación rápida) y escapa correctamente cualquier contenido del XML.
* Con Chromium (si está instalado): verifica pantalla de PIN (Consultor solo
  lectura vs. Técnico editable), 4 KPIs, 3 acordeones, filtros, paginación de
  10 en 10, cambio de estado en Modo Técnico, descarga CSV y modal de detalle.
"""

from __future__ import annotations

import hashlib
import html as html_mod
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from conftest import HOY, RAIZ, escribir_xml, inc

from app.analytics import analizar_archivo
from app.html_builder import datos_embebidos, generar_html

_RUTAS_CHROME = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
)
NAVEGADOR = next(
    (r for n in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable")
     if (r := shutil.which(n))),
    next((p for p in _RUTAS_CHROME if Path(p).is_file()), None),
)
AHORA = datetime(2026, 11, 19, 10, 30)
PINES = {"consulta": "1234", "tecnico": "12345"}


def _carga(html: str) -> dict:
    m = re.search(r'<script type="application/json" id="datos">(.*?)</script>', html, re.S)
    assert m, "no hay bloque de datos"
    return json.loads(m.group(1))


def _ejecutar_en_chromium(html: str, arnes: str, tmp_path: Path, nombre: str) -> str:
    pagina = tmp_path / nombre
    pagina.write_text(html.replace("</body>", arnes + "</body>"), encoding="utf-8")
    proceso = subprocess.run(
        [NAVEGADOR, "--headless=new", "--no-sandbox", "--disable-gpu",
         f"--user-data-dir={tmp_path / ('perfil_' + nombre)}", "--virtual-time-budget=20000",
         "--dump-dom", pagina.as_uri()],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=180,
    )
    return proceso.stdout


@pytest.fixture
def casos(tmp_path, reglas):
    """XML con incidencias válidas (varias gravedades) y descartadas (anomalías)."""
    ruta = escribir_xml(tmp_path / "respotes.xml", [
        inc("1"),
        inc("2", fecha="2026-05-09", marca="hp", desc="No   funciona\tel teclat"),
        inc("3", desc="Cuba ciudad medios ii."),
        inc("4", fecha="09/10/1668"),
        inc("5", equipo=None),
        inc("6", marca=None, desc="Teclat trencat"),
        inc("7", equipo="Router/Switch", desc="Va molt lent"),
        inc("8", equipo="Router/Switch", desc="No funciona", afectados="Tota l’organització"),
        inc("9", equipo="Router/Switch", desc="Els dispositius perden la connexió i no hi ha internet."),
        inc("10", desc="01001000 01101111 01101100 01100001"),
        inc("11", desc="No funciona ሰላም"),
        inc("12", codigo="X" * 300),
        inc("13", desc="69"),
        inc("14", desc="No me funciona."),
        inc("15", fecha="31/02/2026"),
        inc("16", fecha="09/10/2040"),
        inc("17", desc="Noticia de Fox News sobre el ordenador que no arranca"),
        inc("18", marca="Tp-link", equipo="Router/Switch", desc="El switch fa fum."),
        inc("19", desc="L'ordinador s'encén, però el sistema operatiu no arriba a iniciar-se."),
        inc("20", marca=None, desc="La pantalla del portàtil Lenovo parpelleja."),
        inc("21", desc="Los manatíes, conocidos como vacas marinas, son mamíferos acuáticos que "
                       "habitan en aguas costeras poco profundas y se desplazan con gran "
                       "lentitud mientras se alimentan de plantas acuáticas y algas."),
        inc("22", desc="No funciona el monitor"),
        inc("23", desc="Error al obrir el correu"),
        inc("24", desc="El portàtil no arranca"),
    ])
    return analizar_archivo(ruta, hoy=HOY, reglas=reglas)


# ══════════════════════════════════════════════════════════════════════════
# Sin navegador: estructura simplificada, seguridad y datos embebidos
# ══════════════════════════════════════════════════════════════════════════

def test_html_autocontenido_y_simplificado(casos, reglas):
    html = generar_html(casos, reglas, AHORA, HOY, PINES)
    assert html.startswith("<!doctype html>")
    assert "{{" not in html                                   # Ninguna marca sin sustituir
    assert "Panel de Incidencias IT" in html
    assert "Actualizado: 19/11/2026 10:30" in html
    assert 'name="viewport"' in html
    assert 'id="btn-exportar-json"' in html
    assert 'id="val-exportar-json"' in html
    assert 'id="btn-imprimir"' in html
    assert 'id="descargar-cuarentena"' in html
    assert "4 gráficos" in html
    for canvas_id in ("g-validez", "g-gravedad", "g-equipos", "g-marcas"):
        assert f'id="{canvas_id}"' in html

    # Exactamente 3 acordeones claros (gráficos abierto por defecto)
    assert '<details class="acordeon" id="acc-graficos" open>' in html
    assert '<details class="acordeon" id="acc-validas">' in html
    assert '<details class="acordeon" id="acc-anomalias">' in html
    assert len(re.findall(r'<details class="acordeon"', html)) == 3

    # Secciones complejas eliminadas
    for prohibido in ("Reglas de Clasificación y Auditoría", "audit.log", "MTTR", "Fuera de SLA",
                      "Incidencias Masivas y Duplicadas", "Ir a sección", "Expandir todo",
                      "Contraer todo"):
        assert prohibido not in html, f"No debería aparecer «{prohibido}» en el HTML simplificado"

    # Sin recursos locales rotos: solo Chart.js por CDN y favicon data:
    externos = re.findall(r'(?:src|href)="([^"#]+)"', html)
    assert all(u.startswith(("https://", "data:")) for u in externos), externos


def test_datos_embebidos_coinciden(casos, reglas):
    carga = _carga(generar_html(casos, reglas, AHORA, HOY, PINES, seguimiento={"1": "En curso"}))
    assert carga["meta"]["total"] == 24
    assert carga["meta"]["validas"] == casos.resumen.validas
    assert carga["meta"]["anomalas"] == casos.resumen.anomalas
    assert carga["meta"]["criticas"] == casos.resumen.por_severidad.get("Crítica", 0)
    assert carga["seguimiento"] == {"1": "En curso"}
    assert carga["marcas"] == [[m, n] for m, n in casos.ranking_marcas()]
    assert all(m and n > 0 for m, n in carga["marcas"])

    S = carga["S"]
    validas = [S[r[0]] for r in carga["I"] if r[1]]
    assert validas == [i.id for i in casos.validas]
    dos = next(r for r in carga["I"] if S[r[0]] == "2")
    assert S[dos[6]] == "2026-05-09"                          # Fecha normalizada


def test_el_xml_no_puede_cerrar_el_script(tmp_path, reglas):
    ruta = escribir_xml(tmp_path / "x.xml", [inc("1", desc="No funciona </script><script>alert(1)</script>")])
    html = generar_html(analizar_archivo(ruta, hoy=HOY, reglas=reglas), reglas, AHORA, HOY, PINES)
    bloque = re.search(r'id="datos">(.*?)</script>', html, re.S).group(1)
    assert "<" not in bloque
    assert "</script><script>alert(1)" in json.dumps(_carga(html), ensure_ascii=False)


def test_valores_gigantes_se_recortan(tmp_path, reglas):
    ruta = escribir_xml(tmp_path / "x.xml", [inc("1", desc="No funciona " + "a" * 5000)])
    carga = datos_embebidos(analizar_archivo(ruta, hoy=HOY, reglas=reglas), reglas, AHORA, HOY, PINES)
    assert max(len(t) for t in carga["S"]) < 700


def test_main_html_genera_index(tmp_path):
    xml = escribir_xml(tmp_path / "respotes.xml", [inc("1"), inc("2", desc="Peso conocer presenta.")])
    salida = tmp_path / "web" / "index.html"
    salida.parent.mkdir()
    proceso = subprocess.run([sys.executable, str(RAIZ / "main.py"), "--html", "--file", str(xml),
                              "--salida", str(salida)], stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, encoding="utf-8", timeout=120,
                             env={**os.environ, "PIN_CONSULTA": "2468", "PIN_TECNICO": "13579"})
    assert proceso.returncode == 0, proceso.stderr
    assert _carga(salida.read_text(encoding="utf-8"))["meta"]["validas"] == 1


def test_index_sin_pins_en_claro(casos, reglas):
    html = generar_html(casos, reglas, AHORA, HOY, {"consulta": "4826", "tecnico": "97531"})
    acceso = _carga(html)["acceso"]
    sin_huellas = re.sub(r"[0-9a-f]{32,}", "", html)
    assert "4826" not in sin_huellas and "97531" not in sin_huellas
    huellas = {rol: h for h, rol in acceso["huellas"]}
    assert huellas["Consultor"] == hashlib.sha256(f"{acceso['sal']}:4826".encode()).hexdigest()
    assert huellas["Técnico"] == hashlib.sha256(f"{acceso['sal']}:97531".encode()).hexdigest()
    assert '<body class="bloqueado">' in html and '<main class="contenedor" inert>' in html


# ══════════════════════════════════════════════════════════════════════════
# Con navegador: PIN, 4 KPIs, 3 acordeones, filtros, estado y modal
# ══════════════════════════════════════════════════════════════════════════

ARNES_PIN = r"""
<script>
(() => {
  const r = {};
  const enviar = (pin) => {
    document.getElementById("acceso-pin").value = pin;
    document.getElementById("acceso-form").requestSubmit();
  };
  r.sha = window.Acceso.sha256("sal:PIN ñ€ " + "x".repeat(80));
  r.alAbrir = document.body.classList.contains("bloqueado");
  enviar("0000");
  r.trasFallo = document.body.classList.contains("bloqueado");
  r.error = document.getElementById("acceso-error").textContent;
  enviar("1234");
  r.trasConsultor = {
    bloqueado: document.body.classList.contains("bloqueado"),
    rol: document.documentElement.dataset.rol,
    selectoresEstado: document.querySelectorAll("#val-lista select[data-estado-id]").length,
  };
  document.getElementById("cerrar-sesion").click();
  r.trasSalir = document.body.classList.contains("bloqueado");
  enviar("12345");
  r.trasTecnico = {
    bloqueado: document.body.classList.contains("bloqueado"),
    rol: document.documentElement.dataset.rol,
    selectoresEstado: document.querySelectorAll("#val-lista select[data-estado-id]").length,
  };
  const pre = document.createElement("pre");
  pre.id = "resultado-pin";
  pre.textContent = JSON.stringify(r);
  document.body.append(pre);
})();
</script>
"""


@pytest.mark.skipif(NAVEGADOR is None, reason="no hay Chromium/Chrome instalado")
def test_pantalla_pin_en_el_navegador(casos, reglas, tmp_path):
    html = generar_html(casos, reglas, AHORA, HOY, PINES)
    dom = _ejecutar_en_chromium(html, ARNES_PIN, tmp_path, "pin.html")
    m = re.search(r'<pre id="resultado-pin">(.*?)</pre>', dom, re.S)
    assert m, "el arnés del PIN no ha escrito resultados"
    r = json.loads(html_mod.unescape(m.group(1)))
    assert r["sha"] == hashlib.sha256(("sal:PIN ñ€ " + "x" * 80).encode()).hexdigest()
    assert r["alAbrir"] and r["trasFallo"] and r["error"] == "PIN incorrecto."
    assert r["trasConsultor"] == {"bloqueado": False, "rol": "Consultor", "selectoresEstado": 0}
    assert r["trasSalir"] is True
    assert r["trasTecnico"]["bloqueado"] is False and r["trasTecnico"]["rol"] == "Técnico"
    assert r["trasTecnico"]["selectoresEstado"] > 0


ARNES_PANEL = r"""
<script>
(() => {
  const r = {};
  try {
    document.getElementById("acceso-pin").value = "12345";
    document.getElementById("acceso-form").requestSubmit();

    r.listo = document.documentElement.dataset.listo;
    r.kpis = [...document.querySelectorAll("#kpis .kpi-etiqueta")].map((e) => e.textContent);
    const accs = [...document.querySelectorAll("details.acordeon")];
    r.acordeones = accs.map((a) => [a.id, a.open]);
    r.graficos = [...document.querySelectorAll("#acc-graficos canvas")].map((c) => c.id);
    r.badgeGraficos = document.getElementById("badge-graficos").textContent;

    // Abrir válidas y comprobar paginación de 10 en 10
    document.getElementById("acc-validas").open = true;
    r.valFilasPag1 = document.querySelectorAll("#val-lista tbody tr").length;
    r.valContador = document.getElementById("val-contador").textContent;

    // Cambiar estado en Modo Técnico y comprobar exportación JSON actualizada
    const sel = document.querySelector("#val-lista select[data-estado-id]");
    const idEditado = sel.dataset.estadoId;
    sel.value = "Resuelta";
    sel.dispatchEvent(new Event("change", { bubbles: true }));
    r.estadoGuardado = window.Dashboard.estadoDe(idEditado);
    const jsonTexto = window.Dashboard.incidenciesJsonTexto();
    const jsonDatos = JSON.parse(jsonTexto);
    r.jsonCantidad = jsonDatos.length;
    r.jsonFormateado = jsonTexto.includes("\n  {");
    r.jsonEstadoEditado = (jsonDatos.find((x) => x.id === idEditado) || {}).estado;

    const fEst = document.getElementById("val-estado");
    fEst.value = "Resuelta";
    fEst.dispatchEvent(new Event("change", { bubbles: true }));
    r.filtradasResueltas = document.querySelectorAll("#val-lista tbody tr").length;
    document.getElementById("val-limpiar").click();

    // Filtrar por gravedad Crítica
    const fSev = document.getElementById("val-gravedad");
    fSev.value = "Crítica";
    fSev.dispatchEvent(new Event("change", { bubbles: true }));
    r.filtradasCriticas = document.querySelectorAll("#val-lista tbody tr").length;

    // Anomalías: comprobar filas, CSV y modal de detalle
    document.getElementById("acc-anomalias").open = true;
    r.anomFilas = document.querySelectorAll("#anom-lista tbody tr").length;
    r.csvCabecera = window.Dashboard.cuarentenaCsvTexto(window.Dashboard.ANOMALAS).split("\r\n")[0];
    document.querySelector("#anom-lista button[data-ver-anom]").click();
    r.modalAbierto = document.getElementById("modal").open;
    r.modalTexto = document.getElementById("modal-cuerpo").textContent;

    // Cambio de tema Claro -> Oscuro
    document.querySelector('#selector-tema button[data-tema="oscuro"]').click();
    r.temaOscuro = document.documentElement.dataset.tema;
  } catch (e) {
    r.error = String(e && e.stack || e);
  }
  const pre = document.createElement("pre");
  pre.id = "resultado-panel";
  pre.textContent = JSON.stringify(r);
  document.body.append(pre);
})();
</script>
"""


@pytest.mark.skipif(NAVEGADOR is None, reason="no hay Chromium/Chrome instalado")
def test_panel_simplificado_en_el_navegador(casos, reglas, tmp_path):
    html = generar_html(casos, reglas, AHORA, HOY, PINES)
    dom = _ejecutar_en_chromium(html, ARNES_PANEL, tmp_path, "panel.html")
    m = re.search(r'<pre id="resultado-panel">(.*?)</pre>', dom, re.S)
    assert m, "el arnés del panel no ha escrito resultados"
    r = json.loads(html_mod.unescape(m.group(1)))
    assert "error" not in r, r.get("error")
    assert r["listo"] == "1"
    assert r["kpis"] == ["Total leídas", "Incidencias válidas", "Descartadas (Anomalías)", "Críticas"]
    assert r["acordeones"] == [["acc-graficos", True], ["acc-validas", False], ["acc-anomalias", False]]
    assert r["graficos"] == ["g-validez", "g-gravedad", "g-equipos", "g-marcas"]
    assert r["badgeGraficos"] == "4 gráficos"
    assert r["valFilasPag1"] == 10
    assert "Mostrando 1–10 de" in r["valContador"]
    assert r["estadoGuardado"] == "Resuelta"
    assert r["jsonCantidad"] == casos.resumen.validas
    assert r["jsonFormateado"] is True
    assert r["jsonEstadoEditado"] == "Resuelta"
    assert r["filtradasResueltas"] == 1
    assert r["filtradasCriticas"] == casos.resumen.por_severidad.get("Crítica", 0)
    assert r["anomFilas"] == 10
    assert r["csvCabecera"] == "\ufeffid,tipo_anomalia,campo_afectado,regla,motivo,valor_detectado,auto_reparada"
    assert r["modalAbierto"] is True
    assert "¿Por qué se descartó?" in r["modalTexto"]
    assert "Contenido original del XML" in r["modalTexto"]
    assert r["temaOscuro"] == "oscuro"


@pytest.mark.skipif(NAVEGADOR is None, reason="no hay Chromium/Chrome instalado")
@pytest.mark.skipif(not (RAIZ / "data" / "incidencies.xml").exists(), reason="sin el XML real")
def test_panel_arranca_con_xml_real(reglas, tmp_path):
    datos = analizar_archivo(RAIZ / "data" / "incidencies.xml", hoy=HOY, reglas=reglas)
    html = generar_html(datos, reglas, AHORA, HOY, PINES)
    dom = _ejecutar_en_chromium(html, "", tmp_path, "real.html")
    assert 'data-listo="1"' in dom
