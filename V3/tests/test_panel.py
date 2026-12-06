"""Fase 5, paso 6: el panel en vivo, solo de lectura (0007 § Enmienda)."""

import json
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from autopiloto.adaptadores.ficheros.conduccion import MemoriaConduccion, observar
from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.montaje import montar
from autopiloto.nucleo.traza import Traza
from autopiloto.panel.__main__ import escenario
from autopiloto.panel.estado import EstadoPanel
from autopiloto.panel.servidor import Servidor
from autopiloto.simulador.bucle import simular
from autopiloto.simulador.tren import FisicaSim

CONFIG = cargar("m3a_mnr")
PIEZAS = montar(CONFIG, cargar_muescas("m3a_mnr"))
FISICA = FisicaSim.de_config(CONFIG)
CABECERA = {"tren": "m3a_mnr", "clase": "simulador", "contrato": "—", "build": "prueba"}


def _conducir(estado: EstadoPanel, jugador: bool = False) -> None:
    estado.empezar(CABECERA, CONFIG, PIEZAS.campos, "demo")
    memoria = MemoriaConduccion()

    def al_ciclo(t: Traza) -> None:
        nonlocal memoria
        memoria, lineas = observar(t, datetime(2026, 12, 6, 21, 0).strftime("%H:%M:%S"), memoria)
        estado.ciclo(t, lineas, ms=3.0, latido_edad_s=0.1)

    simular(escenario(jugador), PIEZAS, FISICA, al_ciclo=al_ciclo)


@pytest.fixture(scope="module")
def foto() -> Any:
    """La foto tal como la recibe el navegador (JSON)."""
    estado = EstadoPanel(reloj=lambda: 100.0)
    _conducir(estado)
    return json.loads(json.dumps(estado.foto(), allow_nan=False))


# ---------------------------------------------------------------- la foto


def test_la_foto_es_json_valido_para_el_navegador(foto: Any) -> None:
    json.dumps(foto, allow_nan=False)  # sin Infinity ni NaN


def test_la_foto_lleva_sesion_ahora_y_origen_de_los_datos(foto: Any) -> None:
    assert foto["sesion"] == CABECERA and foto["modo_agente"] == "demo" and foto["edad_s"] == 0
    claves: set[str] = set(foto["ahora"])
    assert {"datos", "modo", "motivo", "palanca", "palanca_pedida", "envio"} <= claves
    assert foto["campos"]["velocidad_ms"] == "Function.HUD_GetSpeed.Speed (ms)"
    assert foto["campos"]["dist_limite_m"] == "DriverAid.Data.DistanceToNextSpeedLimit"  # de _cm


def test_la_configuracion_dice_de_que_capa_sale(foto: Any) -> None:
    filas: dict[str, Any] = {f["clave"]: f for f in foto["config"]}
    assert filas["frenado.margen_parada_m"]["capa"] == "usuario"
    assert filas["frenado.margen_parada_m"]["fichero"] == "usuario.toml"
    assert filas["fisica.decel_max_servicio_ms2"]["capa"] == "tren"


def test_la_frenada_y_la_parada(foto: Any) -> None:
    frenada = foto["frenada"]
    xs: list[float] = [p["x_m"] for p in frenada["puntos"]]
    assert len(xs) > 50 and xs == sorted(xs)  # lo recorrido solo crece
    assert frenada["activa"] is False and frenada["objetivo"] == "anden"  # la última, ya acabada
    paradas: list[Any] = foto["paradas"]
    assert len(paradas) == 1 and abs(paradas[0]["error_m"]) < 2
    textos: list[str] = [e["texto"] for e in foto["eventos"]]
    assert any("parado" in x for x in textos)


def test_con_el_jugador_se_ve_la_toma() -> None:
    estado = EstadoPanel()
    _conducir(estado, jugador=True)
    eventos: Any = estado.foto()["eventos"]
    tipos: list[str] = [e["tipo"] for e in eventos]
    assert "jugador" in tipos


def test_sin_sesion_y_al_terminar() -> None:
    estado = EstadoPanel()
    vacia = estado.foto()
    assert vacia["sesion"] is None and vacia["ahora"] is None and vacia["edad_s"] is None
    _conducir(estado)
    estado.terminar()
    assert estado.foto()["sesion"] is None


# ---------------------------------------------------------------- el servidor


def test_el_servidor_da_la_pagina_y_el_estado_y_nada_mas() -> None:
    estado = EstadoPanel()
    estado.empezar(CABECERA, CONFIG, PIEZAS.campos, "mira")
    servidor = Servidor(estado, puerto=0)
    url = servidor.arrancar()
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            assert "V3 · panel" in r.read().decode("utf-8")
        with urllib.request.urlopen(url + "estado", timeout=5) as r:
            assert r.headers["Cache-Control"] == "no-store"
            assert json.loads(r.read())["modo_agente"] == "mira"
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(url + "otra", timeout=5)
        assert e.value.code == 404
        with pytest.raises(urllib.error.HTTPError) as e:  # solo lectura: no hay POST
            urllib.request.urlopen(urllib.request.Request(url + "estado", b"{}"), timeout=5)
        assert e.value.code == 501
    finally:
        servidor.parar()


def test_puerto_ocupado_da_oserror() -> None:
    a = Servidor(EstadoPanel(), puerto=0)
    url = a.arrancar()
    try:
        with pytest.raises(OSError):
            Servidor(EstadoPanel(), puerto=a.puerto).arrancar()
    finally:
        a.parar()
    assert url.startswith("http://localhost:")


def test_la_pagina_existe_y_no_carga_nada_de_fuera() -> None:
    from autopiloto.panel.servidor import PAGINA

    html = Path(PAGINA).read_text("utf-8")
    assert 'fetch("/estado"' in html and "http" not in html.replace("http-equiv", "")
