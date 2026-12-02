# -*- coding: utf-8 -*-
"""Tests de las piezas modulares: rules.json, gestion.json, radar y minería."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest
from conftest import HOY, escribir_xml, inc

from app.analytics import (NIVEL_CRONICO, NIVEL_REINCIDENTE, analizar_archivo,
                           equipos_reincidentes, palabras_emergentes, radar_zonas)
from app.gestion import ErrorGestion, GestorReparaciones
from app.rules import ErrorReglas, anadir_palabra, cargar_reglas, guardar_reglas

# ══════════════════════════════════════════════════════════════════════════
# rules.json
# ══════════════════════════════════════════════════════════════════════════

def test_rules_se_genera_si_no_existe(tmp_path):
    ruta = tmp_path / "rules.json"
    reglas = cargar_reglas(ruta)
    assert ruta.exists() and reglas.origen == "rules.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    assert {"anyos", "severidad", "marcas", "lexico_tecnico"} <= set(datos)


def test_rules_corrupto_no_se_sobrescribe(tmp_path):
    ruta = tmp_path / "rules.json"
    ruta.write_text("{ esto no es json", encoding="utf-8")
    reglas = cargar_reglas(ruta)
    assert reglas.origen == "fábrica" and reglas.aviso
    assert ruta.read_text(encoding="utf-8") == "{ esto no es json"


def test_rules_valida_anyos(tmp_path):
    with pytest.raises(ErrorReglas):
        guardar_reglas({"anyos": {"minimo": 2030, "maximo": 2020}}, tmp_path / "r.json")


def test_anadir_palabra_cambia_la_severidad(tmp_path):
    ruta_reglas = tmp_path / "rules.json"
    xml = escribir_xml(tmp_path / "x.xml", [inc("1", desc="El navegador es tanca sol.")])
    antes = analizar_archivo(xml, hoy=HOY, reglas=cargar_reglas(ruta_reglas)).todas[0]
    assert antes.severidad != "Alta"
    reglas = anadir_palabra("alta_hardware", "Navegador", ruta_reglas)   # Se normaliza
    assert "navegador" in reglas.datos["severidad"]["alta_hardware"]
    despues = analizar_archivo(xml, hoy=HOY, reglas=reglas).todas[0]
    assert despues.severidad == "Alta"


def test_rango_de_anyos_editable(tmp_path):
    ruta_reglas = tmp_path / "rules.json"
    reglas = guardar_reglas({"anyos": {"minimo": 2026, "maximo": None}}, ruta_reglas)
    xml = escribir_xml(tmp_path / "x.xml", [inc("1", fecha="01/09/2025")])
    assert not analizar_archivo(xml, hoy=HOY, reglas=reglas).todas[0].valida


def test_marca_completa_no_encaja_dentro_de_otra_palabra(una):
    incidencia = una(marca=None, desc="No funciona acerca del monitor")
    assert incidencia.marca is None                       # "acer" no está en "acerca"


# ══════════════════════════════════════════════════════════════════════════
# gestion.json
# ══════════════════════════════════════════════════════════════════════════

def test_gestion_por_defecto_y_actualizacion(tmp_path):
    gestor = GestorReparaciones(tmp_path / "gestion.json")
    assert gestor.estado("42").estado == "Pendiente"
    gestor.actualizar("42", "En curso", "  Cable   cambiat ")
    gestor.actualizar("42", "Resuelta", "Fet")
    estado = gestor.estado("42")
    assert estado.estado == "Resuelta" and estado.nota == "Fet"
    datos = json.loads((tmp_path / "gestion.json").read_text(encoding="utf-8"))
    assert [h["estado"] for h in datos["42"]["historial"]] == ["En curso", "Resuelta"]


def test_gestion_rechaza_estado_invalido(tmp_path):
    with pytest.raises(ErrorGestion):
        GestorReparaciones(tmp_path / "g.json").actualizar("1", "Inventado")


def test_gestion_corrupta_no_se_pierde(tmp_path):
    ruta = tmp_path / "gestion.json"
    ruta.write_text("[roto", encoding="utf-8")
    with pytest.raises(ErrorGestion):
        GestorReparaciones(ruta).actualizar("1", "Resuelta")
    assert ruta.read_text(encoding="utf-8") == "[roto"


# ══════════════════════════════════════════════════════════════════════════
# Analítica avanzada
# ══════════════════════════════════════════════════════════════════════════

def _fecha(dias_atras: int) -> str:
    return f"{date(2026, 7, 31) - timedelta(days=dias_atras):%d/%m/%Y}"


def test_equipos_reincidentes_y_cronicos(analizar):
    datos = analizar(
        *[inc(str(i), codigo="PC-A", fecha=_fecha(i * 5)) for i in range(3)],    # 3 recientes
        *[inc(f"b{i}", codigo="PC-B", fecha=_fecha(200 + i)) for i in range(3)],  # 3 antiguos
        inc("c", codigo="PC-C"),
    )
    niveles = {p.clave: p.nivel for p in equipos_reincidentes(datos.todas)}
    assert niveles == {"PC-A": NIVEL_CRONICO, "PC-B": NIVEL_REINCIDENTE}


def test_radar_de_zonas(analizar):
    zona = "En quina zona de l'empresa es troba l'equip?"
    datos = analizar(*[inc(str(i), fecha=_fecha(i * 20), **{zona: "Recepció"})
                       for i in range(10)])
    zonas = radar_zonas(datos.todas)
    assert zonas[0].clave == "Recepció" and zonas[0].total == 10


def test_palabras_emergentes(analizar, reglas):
    datos = analizar(*[inc(str(i), desc="El navegador es tanca inesperadament.")
                       for i in range(3)])
    conocidos = [reglas.patron(c) for c in reglas.datos["severidad"]]
    textos = {t.texto for t in palabras_emergentes(datos.todas, conocidos)}
    assert "navegador" in textos and "tanca inesperadament" in textos
    assert "error" not in textos                          # Ya es palabra clave


# ══════════════════════════════════════════════════════════════════════════
# Estructura de carpetas y rutas por defecto
# ══════════════════════════════════════════════════════════════════════════

def test_rutas_por_defecto_organizadas():
    from conftest import PROJECT_ROOT, RAIZ
    from app import audit, auth, config, exporter, gestion, rules
    import main as cli

    assert config.PYTHON_DIR == config.BASE_DIR == RAIZ
    assert config.PROJECT_ROOT == PROJECT_ROOT
    assert config.PAGES_DIR == PROJECT_ROOT / "github pages"
    assert config.CONFIG_DIR == config.CARPETA_CONFIG == RAIZ / "config"
    assert config.DATA_DIR == config.CARPETA_DATA == RAIZ / "data"
    assert config.OUTPUT_DIR == config.CARPETA_OUTPUT == RAIZ / "output"
    assert config.LOGS_DIR == config.CARPETA_LOGS == RAIZ / "logs"

    assert config.RUTA_REGLAS == rules.RUTA_REGLAS == RAIZ / "config" / "rules.json"
    assert config.RUTA_PINS == auth.RUTA_PINS == RAIZ / "config" / "pins.json"
    assert config.RUTA_XML == RAIZ / "data" / "incidencies.xml"
    assert config.RUTA_GESTION == gestion.RUTA_GESTION == RAIZ / "data" / "gestion.json"
    assert config.RUTA_AUDITORIA == audit.RUTA_AUDITORIA == RAIZ / "logs" / "audit.log"
    assert config.RUTA_JSON == exporter.RUTA_JSON == RAIZ / "output" / "incidencies.json"
    assert config.RUTA_XML_LIMPIO == exporter.RUTA_XML_LIMPIO == RAIZ / "output" / exporter.NOMBRE_XML_LIMPIO
    assert config.RUTA_CUARENTENA == exporter.RUTA_CUARENTENA == RAIZ / "output" / exporter.NOMBRE_CUARENTENA
    assert config.RUTA_INFORME == exporter.RUTA_INFORME == RAIZ / "output" / exporter.NOMBRE_INFORME
    assert config.RUTA_INDEX_HTML == PROJECT_ROOT / "github pages" / "index.html"

    assert rules.RUTA_REGLAS.is_file()
    ruta_xml, aviso = cli.localizar_xml(None)
    assert aviso is None and ruta_xml is not None
    assert ruta_xml.parent == config.CARPETA_DATA


def test_creacion_automatica_de_carpetas_al_guardar(analizar, tmp_path):
    from app import audit, auth, exporter

    ruta_reglas = tmp_path / "cfg" / "rules.json"
    assert cargar_reglas(ruta_reglas).origen == "rules.json"
    assert ruta_reglas.is_file()

    ruta_pins = tmp_path / "cfg_pins" / "pins.json"
    assert auth.GestorAuth(ruta_pins, entorno={}).pins()["consulta"] == "1234"
    assert ruta_pins.is_file()

    ruta_gestion = tmp_path / "datos" / "gestion.json"
    GestorReparaciones(ruta_gestion).actualizar("1", "En curso")
    assert ruta_gestion.is_file()

    ruta_log = tmp_path / "registros" / "audit.log"
    audit.registrar("Técnico", audit.ACCESO, "Prueba", ruta_log)
    assert ruta_log.is_file()

    datos = analizar(inc("1"), inc("2", fecha="09/10/1668"))
    assert exporter.guardar_xml_limpio(datos.validas, tmp_path / "out" / "limpio.xml").is_file()
    assert exporter.guardar_cuarentena_csv(datos.anomalas, tmp_path / "out" / "c.csv").is_file()
    assert exporter.guardar_informe_estado(datos, ruta=tmp_path / "out" / "inf.html").is_file()


def test_exportacion_json_sobrescribir_y_fusionar_sin_duplicados(analizar, tmp_path):
    from app.exporter import escribir_json, fusionar, leer_json_existente, registros_json

    ruta_json = tmp_path / "output" / "incidencies.json"
    d1 = analizar(inc("1"), inc("2", desc="No funciona el monitor"))
    escribir_json(ruta_json, registros_json(d1.validas))
    assert [r["id"] for r in leer_json_existente(ruta_json)] == ["1", "2"]

    # Añadir solo las nuevas evitando duplicados por ID
    d2 = analizar(inc("2", desc="No funciona el monitor"), inc("3", desc="Teclat trencat"))
    total, anadidas = fusionar(leer_json_existente(ruta_json), registros_json(d2.validas))
    assert anadidas == 1
    escribir_json(ruta_json, total)
    assert [r["id"] for r in leer_json_existente(ruta_json)] == ["1", "2", "3"]
