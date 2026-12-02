# -*- coding: utf-8 -*-
"""Generador del dashboard estático index.html (para GitHub Pages).

GitHub Pages solo sirve archivos estáticos: el análisis se ejecuta aquí en
Python (parser -> validator -> analytics) y el resultado queda embebido en un
único index.html autocontenido, limpio y fácil de consultar:

    * CSS y JavaScript en línea (app/estatico/*), sin rutas relativas rotas.
    * Datos compactos en <script type="application/json" id="datos">.
    * Solo Chart.js se carga desde CDN (si falla, el resto funciona igual).

Formato compacto de cada registro en I[k] (cadenas deduplicadas en S, -1 = vacío):
    [id, valida, sev, cat, marca, equipo, fecha_iso, fecha_xml, desc,
     anomalias[[tipo, campo, regla, motivo, valor]],
     reparada,
     campos[nombre, valor, nombre, valor, ...]]

Pantalla de PIN: lee config/pins.json o PIN_CONSULTA / PIN_TECNICO y solo
embebe su SHA-256 con sal aleatoria (nunca el PIN en claro).
"""

from __future__ import annotations

import hashlib
import json
import secrets
from collections.abc import Mapping
from datetime import date, datetime
from pathlib import Path
from typing import Any

from app import config as cfg
from app.analytics import Analizador, analizar_archivo
from app.auth import ROL_CONSULTA, ROL_TECNICO, GestorAuth
from app.gestion import ErrorGestion, GestorReparaciones
from app.models import Incidencia
from app.rules import Reglas, cargar_reglas

CARPETA_ESTATICA = Path(__file__).resolve().parent / "estatico"
NOMBRE_HTML = cfg.NOMBRE_HTML
MAX_VALOR = 600                 # Caracteres máximos por valor embebido
ZONA_HORARIA = "Europe/Madrid"  # Hora del sello "Actualizado" (GitHub Actions corre en UTC)


# ══════════════════════════════════════════════════════════════════════════
# Datos compactos
# ══════════════════════════════════════════════════════════════════════════

class _Tabla:
    """Tabla de cadenas: cada texto distinto se guarda una única vez."""

    def __init__(self):
        self.cadenas: list[str] = []
        self._indice: dict[str, int] = {}

    def __call__(self, texto: str | None) -> int:
        if texto is None:
            return -1
        texto = str(texto)
        if len(texto) > MAX_VALOR:
            texto = texto[:MAX_VALOR] + f"… [recortado: {len(texto):,} caracteres en total]"
        if texto not in self._indice:
            self._indice[texto] = len(self.cadenas)
            self.cadenas.append(texto)
        return self._indice[texto]


def _fecha_xml(inc: Incidencia) -> str:
    """Valor textual de la fecha en el XML (antes de normalizar si fue reparada)."""
    for rep in inc.reparaciones:
        if cfg.RE_CAMPO_FECHA.search(rep.campo) and not cfg.RE_CAMPO_NO_MARCA.search(rep.campo):
            return rep.antes
    for nombre, valor in inc.campos.items():
        if cfg.RE_CAMPO_FECHA.search(nombre) and not cfg.RE_CAMPO_NO_MARCA.search(nombre):
            return valor
    return ""


def _registro(inc: Incidencia, s: _Tabla) -> list:
    reparaciones_antes = {r.campo: r.antes for r in inc.reparaciones}
    campos: list[int] = []
    for nombre in inc.orden or [*inc.campos, *inc.vacios]:
        # Para anomalías conservamos el valor original tal como venía en el XML
        valor = inc.campos.get(nombre)
        if not inc.valida and nombre in reparaciones_antes:
            valor = reparaciones_antes[nombre]
        campos += [s(nombre), s(valor)]

    anomalias = [
        [s(a.tipo), s(a.campo), s(a.regla), s(a.motivo_detallado), s(a.valor)]
        for a in inc.anomalias
    ]
    return [
        s(inc.id),
        int(inc.valida),
        s(inc.severidad),
        s(inc.tipo),
        s(inc.marca),
        s(inc.equipo),
        s(inc.fecha.isoformat() if inc.fecha else None),
        s(_fecha_xml(inc)),
        s(inc.descripcion),
        anomalias,
        int(inc.auto_reparada),
        campos,
    ]


def _ahora() -> datetime:
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(ZONA_HORARIA))
    except Exception:  # noqa: BLE001 — sin base de datos de zonas (Windows sin tzdata)
        return datetime.now()


def huella_pin(sal: str, pin: str) -> str:
    """SHA-256 hexadecimal de «sal:pin» (lo mismo calcula acceso.js en el navegador)."""
    return hashlib.sha256(f"{sal}:{pin}".encode("utf-8")).hexdigest()


def acceso_embebido(pins: Mapping[str, str] | None = None, sal: str | None = None) -> dict:
    """{"sal": ..., "huellas": [[sha256, rol], ...]} para la pantalla de PIN.

    Sin `pins` se leen de config/pins.json / variables de entorno (lanza ErrorAuth si
    la configuración no es válida: mejor no publicar que publicar sin PIN)."""
    pins = pins if pins is not None else GestorAuth().pins()
    sal = sal or secrets.token_hex(16)
    return {
        "sal": sal,
        "huellas": [
            [huella_pin(sal, pins["consulta"]), ROL_CONSULTA],
            [huella_pin(sal, pins["tecnico"]), ROL_TECNICO],
        ],
    }


def _estados_iniciales(seguimiento: Mapping[str, Any] | None) -> dict[str, str]:
    """Extrae {id: estado} válidos para pre-cargar estados desde data/gestion.json."""
    if not seguimiento:
        return {}
    salida: dict[str, str] = {}
    for id_, valor in seguimiento.items():
        estado = valor if isinstance(valor, str) else getattr(valor, "estado", None)
        if estado in cfg.ESTADOS_GESTION and estado != cfg.ESTADO_GESTION_DEFECTO:
            salida[str(id_)] = estado
    return salida


def datos_embebidos(datos: Analizador, reglas: Reglas, ahora: datetime | None = None,
                    hoy: date | None = None, pins: Mapping[str, str] | None = None,
                    seguimiento: Mapping[str, Any] | None = None) -> dict:
    ahora = ahora or _ahora()
    s = _Tabla()
    registros = [_registro(inc, s) for inc in datos.todas]
    r = datos.resumen
    marcas = [
        [marca, n]
        for marca, n in datos.ranking_marcas()
        if marca and marca.strip() and marca.strip().lower() not in cfg.VALORES_NULOS
    ]
    return {
        "meta": {
            "generado": f"{ahora:%d/%m/%Y %H:%M}",
            "fuente": datos.ruta.name,
            "hoy": (hoy or date.today()).isoformat(),
            "total": r.total,
            "validas": r.validas,
            "anomalas": r.anomalas,
            "criticas": r.por_severidad.get("Crítica", 0),
        },
        "acceso": acceso_embebido(pins),
        "niveles": list(cfg.NIVELES),
        "estados": list(cfg.ESTADOS_GESTION),
        "seguimiento": _estados_iniciales(seguimiento),
        "marcas": marcas,
        "S": s.cadenas,
        "I": registros,
    }


def _json_seguro(objeto) -> str:
    """JSON listo para ir dentro de <script>: «<» escapado (nunca cierra la etiqueta)."""
    texto = json.dumps(objeto, ensure_ascii=False, separators=(",", ":"))
    return texto.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


# ══════════════════════════════════════════════════════════════════════════
# Montaje del HTML
# ══════════════════════════════════════════════════════════════════════════

def _estatico(nombre: str) -> str:
    return (CARPETA_ESTATICA / nombre).read_text(encoding="utf-8")


def generar_html(datos: Analizador, reglas: Reglas, ahora: datetime | None = None,
                 hoy: date | None = None, pins: Mapping[str, str] | None = None,
                 seguimiento: Mapping[str, Any] | None = None) -> str:
    """index.html completo como texto."""
    carga = datos_embebidos(datos, reglas, ahora, hoy, pins, seguimiento)
    meta = carga["meta"]
    sello = f"Actualizado: {meta['generado']}"
    html = _estatico("plantilla.html")
    for marca, contenido in (
        ("{{CSS}}", _estatico("dashboard.css")),
        ("{{APP}}", _estatico("dashboard.js")),
        ("{{ACCESO}}", _estatico("acceso.js")),
        ("{{SELLO}}", sello.replace("&", "&amp;").replace("<", "&lt;")),
    ):
        html = html.replace(marca, contenido)
    return html.replace("{{DATOS}}", _json_seguro(carga))   # Los datos, los últimos


def escribir_index(datos: Analizador, reglas: Reglas | None = None,
                   destino: Path | None = None,
                   seguimiento: Mapping[str, Any] | None = None) -> Path:
    """Escribe index.html (de forma atómica) y devuelve su ruta."""
    destino = Path(destino or cfg.RUTA_INDEX_HTML)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if seguimiento is None:
        try:
            seguimiento = GestorReparaciones().todos()
        except ErrorGestion:
            seguimiento = {}
    html = generar_html(datos, reglas or cargar_reglas(), seguimiento=seguimiento)
    temporal = destino.with_name(destino.name + ".tmp")
    try:
        temporal.write_text(html, encoding="utf-8", newline="\n")
        temporal.replace(destino)
    except OSError:
        temporal.unlink(missing_ok=True)
        raise
    return destino


def generar_desde_xml(ruta_xml: Path, destino: Path | None = None) -> tuple[Path, Analizador]:
    """Tubería completa para `python3 main.py --html`. Lanza ErrorCarga u OSError."""
    reglas = cargar_reglas()
    datos = analizar_archivo(ruta_xml, reglas=reglas)
    return escribir_index(datos, reglas, destino), datos
