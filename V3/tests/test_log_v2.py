"""Lectura de logs de V2 (adaptadores/ficheros/log_v2.py)."""

import json
from pathlib import Path

import pytest

from autopiloto.adaptadores.ficheros.log_v2 import leer_cabecera, leer_log_v2, muestra_desde_tick
from autopiloto.nucleo.medidas import MPH_A_MS

TICK: dict[str, object] = {
    "type": "tick",
    "t_ms": 1500.0,
    "seq": 42,
    "spd_mph": 30.0,
    "eff_mph": 60.0,
    "lim_mph": 45.0,
    "lim_dist_m": 812.5,
    "accel_ms2": -0.61,
    "grad_pct": -0.3,
    "mc_input": 0.45,
    "signal_red": False,
    "signal_dist_m": None,
    "stn_dist_m": 0.9,
    "raw_stn_dist_m": 164.9,
    "stn_fsm": "STOPPED",
    "station_name": "White Plains, vía 2",
    "vehicle": "RVM_NYH_MNR_M3a-A_C",
    "p1": {"cmd": "APPLY", "reason": "plan"},
}


def test_unidades_si() -> None:
    m = muestra_desde_tick(TICK).medidas
    assert m.t_s == pytest.approx(1.5)
    assert m.velocidad_ms == pytest.approx(30 * MPH_A_MS)
    assert m.limite_ms == pytest.approx(60 * MPH_A_MS)
    assert m.limite_siguiente_ms == pytest.approx(45 * MPH_A_MS)
    assert m.dist_limite_m == pytest.approx(812.5)
    assert m.aceleracion_ms2 == pytest.approx(-0.61)
    assert m.mando_freno == pytest.approx(0.45)
    assert m.senal_roja is False
    assert m.dist_senal_m is None
    assert m.estacion == "White Plains, vía 2"


def test_la_distancia_al_anden_de_v2_no_es_la_del_juego() -> None:
    mu = muestra_desde_tick(TICK)
    assert mu.medidas.dist_parada_m is None
    assert mu.v2.dist_anden_v2_m == pytest.approx(0.9)
    assert mu.v2.dist_anden_bruta_m == pytest.approx(164.9)
    assert mu.v2.estado_anden == "STOPPED"
    assert (mu.v2.orden, mu.v2.motivo, mu.v2.seq) == ("APPLY", "plan", 42)


def test_campos_raros_o_ausentes() -> None:
    mu = muestra_desde_tick({"type": "tick", "spd_mph": True, "p1": None, "station_name": ""})
    assert mu.medidas.t_s == 0.0
    assert mu.medidas.velocidad_ms is None  # un booleano no es un número
    assert mu.medidas.estacion is None
    assert mu.v2.orden is None


def test_leer_fichero(tmp_path: Path) -> None:
    ruta = tmp_path / "s.jsonl"
    lineas = [
        json.dumps({"type": "session", "route": "gct-mnr", "git": "abc1234", "ts": "2026-10-22"}),
        json.dumps({"type": "session_detect", "service_name": "500"}),
        json.dumps(TICK),
        "",
        json.dumps({**TICK, "t_ms": 1550.0}),
        '{"type": "tick", "t_ms": 16',  # sesión cortada a media línea
    ]
    ruta.write_text("\n".join(lineas), encoding="utf-8")
    cab = leer_cabecera(ruta)
    assert (cab.ruta, cab.servicio, cab.commit) == ("gct-mnr", "500", "abc1234")
    assert cab.vehiculo == "RVM_NYH_MNR_M3a-A_C"
    assert [m.medidas.t_s for m in leer_log_v2(ruta)] == pytest.approx([1.5, 1.55])
