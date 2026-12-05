"""Extractor de episodios de V2 (herramientas/episodios.py)."""

from collections.abc import Sequence

import pytest

from autopiloto.herramientas.episodios import bajadas_de_limite, episodios, recortar
from autopiloto.nucleo.medidas import MPH_A_MS, Medidas


def _serie(limites_mph: Sequence[float], v_ms: float = 10.0) -> list[Medidas]:
    return [
        Medidas(t_s=i * 1.0, velocidad_ms=v_ms, limite_ms=x * MPH_A_MS)
        for i, x in enumerate(limites_mph)
    ]


def test_bajada_de_cinco_mph_o_mas() -> None:
    b = bajadas_de_limite(_serie([50, 50, 45, 45, 44, 30, 30]))
    assert [x.t_s for x in b] == [2.0, 5.0]  # 45 -> 44 no cuenta
    assert b[0].limite_despues_ms == pytest.approx(45 * MPH_A_MS)
    assert b[0].v_max_despues_ms == pytest.approx(10.0)


def test_subida_no_es_bajada() -> None:
    assert bajadas_de_limite(_serie([30, 50, 70])) == []


def test_ventanas_de_los_episodios() -> None:
    eps = episodios(_serie([50] * 60 + [30] * 20), "s", None, None, [])
    assert len(eps) == 1
    e = eps[0]
    assert (e.clase, e.t_evento_s, e.t_inicio_s, e.t_fin_s) == ("cartel", 60.0, 20.0, 70.0)
    assert e.nombre == "s_cartel_0060.0s"


def _tick(i: int) -> dict[str, object]:
    return {
        "type": "tick",
        "t_ms": i * 50.0,
        "spd_mph": 10.0,
        "signal_dist_m": None,
        "otro": 1,
        "p1": {"cmd": "APPLY", "reason": "plan", "extra": 3},
    }


def test_recortar_a_10_hz_sin_vacios() -> None:
    filas: list[dict[str, object]] = [{"type": "session"}, *(_tick(i) for i in range(40))]
    r = recortar(filas, 0.5, 1.5)
    assert [f["t_ms"] for f in r] == [500.0 + 100.0 * k for k in range(11)]
    assert r[0] == {
        "type": "tick",
        "t_ms": 500.0,
        "spd_mph": 10.0,
        "p1": {"cmd": "APPLY", "reason": "plan"},
    }
