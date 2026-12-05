"""Métricas de la línea base de V2 (herramientas/linea_base.py)."""

import pytest

from autopiloto.adaptadores.ficheros.log_v2 import DatosV2, MuestraV2
from autopiloto.herramientas.linea_base import (
    deceleracion,
    emergencias_v2,
    excesos,
    frenadas_del_tren,
    huecos,
    margen_max,
    paradas,
)
from autopiloto.herramientas.tren import CurvaFreno, Techo
from autopiloto.nucleo.medidas import MPH_A_MS, Medidas

LIM = 26.8  # 60 mph


def serie(velocidades: list[float], limite_ms: float | None = None) -> list[Medidas]:
    return [
        Medidas(t_s=i * 0.1, velocidad_ms=v, limite_ms=limite_ms) for i, v in enumerate(velocidades)
    ]


def test_sin_excesos_dentro_de_la_tolerancia() -> None:
    assert excesos(serie([LIM + 0.9 * MPH_A_MS] * 5, limite_ms=LIM)) == []


def test_excesos_se_juntan_por_tramos() -> None:
    v = [LIM, LIM + 1, LIM + 2, LIM, LIM, LIM + 0.5, LIM + 0.6, LIM]
    e = excesos(serie(v, limite_ms=LIM))
    assert len(e) == 2
    assert e[0].t_s == pytest.approx(0.1)
    assert e[0].duracion_s == pytest.approx(0.1)
    assert e[0].exceso_max_ms == pytest.approx(2.0)
    assert e[1].exceso_max_ms == pytest.approx(0.6)


def test_exceso_al_final_de_la_sesion() -> None:
    e = excesos(serie([LIM, LIM + 3, LIM + 3], limite_ms=LIM))
    assert len(e) == 1
    assert e[0].duracion_s == pytest.approx(0.1)


def test_sin_limite_no_hay_exceso() -> None:
    assert excesos(serie([99.0, 99.0])) == []


def test_deceleracion_suavizada_y_tiempo_sobre_el_techo() -> None:
    # 2 s frenando a 1,0 m/s² con un pico de ruido de 3 m/s² que la media de 1 s apaga.
    ms = [
        Medidas(t_s=i * 0.1, velocidad_ms=20.0, aceleracion_ms2=-3.0 if i == 10 else -1.0)
        for i in range(21)
    ]
    d = deceleracion(ms, Techo(0.91))
    assert d.max_ms2 is not None and d.max_ms2 < 1.3
    assert d.p95_ms2 is not None and d.p95_ms2 >= 1.0
    assert d.s_sobre_techo == pytest.approx(2.0)


def test_deceleracion_ignora_el_tren_parado() -> None:
    ms = [Medidas(t_s=i * 0.1, velocidad_ms=0.0, aceleracion_ms2=-2.0) for i in range(5)]
    d = deceleracion(ms, Techo(0.91))
    assert d.max_ms2 is None and d.s_sobre_techo == 0.0


def _mu(t: float, v: float, d_v2: float | None) -> MuestraV2:
    datos = DatosV2(None, d_v2, 150.0, None, None, None)
    return MuestraV2(Medidas(t_s=t, velocidad_ms=v, estacion="Hartsdale, vía 2"), datos)


def test_paradas_en_anden_y_fuera() -> None:
    ms: list[MuestraV2] = []
    t = 0.0
    for v, d, n in [(10.0, 50.0, 10), (0.0, 0.8, 30), (10.0, None, 10), (0.0, None, 30)]:
        for _ in range(n):
            ms.append(_mu(t, v, d))
            t += 0.1
    p = paradas(ms)
    assert [x.en_anden for x in p] == [True, False]
    assert p[0].dist_anden_v2_m == pytest.approx(0.8)
    assert p[0].t_s == pytest.approx(1.0)


def test_parada_corta_no_cuenta() -> None:
    ms = [_mu(i * 0.1, 10.0 if i < 5 else 0.0, 1.0) for i in range(12)]  # 0,6 s parado
    assert paradas(ms) == []


def test_huecos() -> None:
    ms = [Medidas(t_s=t) for t in (0.0, 0.05, 2.0, 2.05)]
    h = huecos(ms)
    assert len(h) == 1 and h[0].t_s == 0.05 and h[0].duracion_s == pytest.approx(1.95)


def test_deceleracion_descarta_lo_que_no_es_fisico() -> None:
    ms = [
        Medidas(t_s=i * 0.1, velocidad_ms=11.0, aceleracion_ms2=-74.0 if i == 5 else -0.5)
        for i in range(20)
    ]
    d = deceleracion(ms, Techo(0.91))
    assert d.fuera_de_rango == 1
    assert d.max_ms2 is not None and d.max_ms2 < 0.6


def test_margen_max() -> None:
    assert margen_max(serie([LIM - 1, LIM + 0.3], limite_ms=LIM)) == pytest.approx(0.3)
    assert margen_max(serie([LIM - 1], limite_ms=LIM)) == pytest.approx(-1.0)
    assert margen_max(serie([LIM])) is None


def test_techo_mas_alto_a_baja_velocidad() -> None:
    techo = Techo(0.91, v_refuerzo_ms=4.0, factor_refuerzo=1.15)
    assert techo.en(10.0) == pytest.approx(0.91)
    assert techo.en(3.0) == pytest.approx(1.0465)
    ms = [Medidas(t_s=i * 0.1, velocidad_ms=3.0, aceleracion_ms2=-1.0) for i in range(20)]
    assert deceleracion(ms, techo).s_sobre_techo == 0.0


M3A = CurvaFreno(0.72, ((0.66, 0.30), (0.59, 0.40), (0.45, 0.66), (0.32, 0.87), (0.27, 0.91)))


def test_curva_freno() -> None:
    assert M3A.decel(0.72) == 0.0
    assert M3A.decel(0.80) == 0.0  # tracción
    assert M3A.decel(0.69) == pytest.approx(0.15)  # entre el neutro y el primer punto
    assert M3A.decel(0.66) == pytest.approx(0.30)
    assert M3A.decel(0.64) == pytest.approx(0.30 + 0.10 * 2 / 7)
    assert M3A.decel(0.27) == pytest.approx(0.91)
    assert M3A.decel(0.0) == pytest.approx(0.91)  # emergencia: más allá del último punto


def _frenada(mando: float, a: float = -1.2, n: int = 30) -> list[Medidas]:
    return [
        Medidas(t_s=i * 0.1, velocidad_ms=15.0, aceleracion_ms2=a, mando_freno=mando)
        for i in range(n)
    ]


def test_el_tren_frena_solo_con_la_palanca_en_neutro() -> None:
    t = frenadas_del_tren(_frenada(0.72), Techo(0.91), M3A)
    assert len(t) == 1
    assert t[0].decel_max_ms2 == pytest.approx(1.2)
    assert (t[0].mando_min, t[0].mando_max) == (0.72, 0.72)


def test_frenar_a_fondo_no_es_que_el_tren_frene_solo() -> None:
    assert frenadas_del_tren(_frenada(0.27), Techo(0.91), M3A) == []
    assert frenadas_del_tren(_frenada(0.72, a=-0.5), Techo(0.91), M3A) == []


def test_emergencias_de_v2() -> None:
    ms = [
        MuestraV2(
            Medidas(t_s=i * 0.1, velocidad_ms=20.0, aceleracion_ms2=-1.0, mando_freno=0.27),
            DatosV2(None, None, None, None, "APPLY", "emergency" if 5 <= i < 15 else "plan"),
        )
        for i in range(20)
    ]
    e = emergencias_v2(ms)
    assert len(e) == 1
    assert e[0].t_s == pytest.approx(0.5) and e[0].duracion_s == pytest.approx(0.9)


def test_soltar_tras_frenar_a_fondo_no_es_que_el_tren_frene_solo() -> None:
    # 1 s a fondo (0,27) y se suelta a 0,64: el aire sigue frenando ~1,5 s.
    ms = [
        Medidas(
            t_s=i * 0.1,
            velocidad_ms=15.0,
            aceleracion_ms2=-1.2,
            mando_freno=0.27 if i < 10 else 0.64,
        )
        for i in range(25)
    ]
    assert frenadas_del_tren(ms, Techo(0.91), M3A) == []
