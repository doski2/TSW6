"""Patinaje con poca adherencia, el límite absurdo y el tiempo en el log (sesión 20261220T222054Z).

Con nieve (adherencia 0,01) las ruedas se bloquearon al frenar a fondo: la velocidad del juego, que
es la de la rueda, cayó a 0 con el tren a 37 mph, y V3 soltó el freno creyendo que estaba parado.
"""

import dataclasses

import pytest

import autopiloto.nucleo.mundo as mundo_mod
from autopiloto.adaptadores.ficheros.conduccion import MemoriaConduccion, observar
from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.montaje import montar
from autopiloto.nucleo.medidas import MPH_A_MS, Medidas
from autopiloto.nucleo.mundo import MemoriaMundo, limite_de_fiar, sin_patinaje
from autopiloto.nucleo.tipos import Modo
from autopiloto.nucleo.traza import Traza
from autopiloto.simulador.bucle import simular
from autopiloto.simulador.escenario import Escenario, Parada
from autopiloto.simulador.tren import FisicaSim

CONFIG = cargar("m3a_mnr")
PIEZAS = montar(CONFIG, cargar_muescas("m3a_mnr"))
FISICA = FisicaSim.de_config(CONFIG)
MANDA = (Modo.FRENAR, Modo.PARADO, Modo.EMERGENCIA)


def _medidas(rueda: float, caja: float | None) -> Medidas:
    otros = {} if caja is None else {"velocidad_caja_ms": caja}
    return Medidas(t_s=1.0, velocidad_ms=rueda, aceleracion_ms2=-5.0, otros=otros)


def test_patinando_usa_la_caja_y_su_aceleracion() -> None:
    m, patina, caja = sin_patinaje(_medidas(0.0, 16.5), 16.8, 0.5)
    assert patina and caja == 16.5
    assert m.velocidad_ms == 16.5 and m.aceleracion_ms2 == pytest.approx(-0.6)


@pytest.mark.parametrize(("rueda", "caja"), [(16.5, 16.5), (16.0, 16.5), (3.0, None)])
def test_sin_patinar_no_cambia_nada(rueda: float, caja: float | None) -> None:
    m = _medidas(rueda, caja)
    nuevas, patina, _ = sin_patinaje(m, 16.5, 0.1)
    assert not patina and nuevas == m


def test_el_limite_absurdo_sigue_con_el_ultimo() -> None:
    m = Medidas(t_s=1.0, limite_ms=9.999999562e24)
    assert limite_de_fiar(m, 26.8) == (dataclasses.replace(m, limite_ms=26.8), 26.8)
    assert limite_de_fiar(m, None) == (m, None)  # sin uno de fiar antes, tal cual
    bueno = Medidas(t_s=1.0, limite_ms=26.8)
    assert limite_de_fiar(bueno, 11.2) == (bueno, 26.8)


def test_parada_con_poca_adherencia_sin_soltar_patinando() -> None:
    """Con 0,5 m/s² de adherencia patina al frenar fuerte: V3 afloja, no suelta, y para bien."""
    esc = Escenario("andén", 20.0, ((0.0, 22.35),), 3000.0, Parada(2000.0), adherencia_ms2=0.5)
    trazas: list[Traza] = []
    r = simular(esc, PIEZAS, FISICA, al_ciclo=trazas.append)
    patinando = [t for t in trazas if t.mundo.tren.patina]
    assert patinando, "el escenario tiene que patinar"
    assert all(t.decision.modo in MANDA for t in patinando)
    assert all(t.orden.ejes.get("freno") == pytest.approx(0.64) for t in patinando[3:4])
    assert r.error_parada_m is not None and abs(r.error_parada_m) <= 2.0


def test_sin_el_arreglo_soltaba_el_freno(monkeypatch: pytest.MonkeyPatch) -> None:
    """El mismo escenario sin mirar la caja: V3 cree que está parado y no para en el andén."""
    monkeypatch.setattr(mundo_mod, "PATINA_MS", 1e9)
    esc = Escenario("andén", 20.0, ((0.0, 22.35),), 3000.0, Parada(2000.0), adherencia_ms2=0.5)
    r = simular(esc, PIEZAS, FISICA)
    assert r.error_parada_m is None or abs(r.error_parada_m) > 2.0


def test_atc_con_poca_adherencia_no_suelta_patinando() -> None:
    mph = MPH_A_MS
    esc = Escenario(
        "atc", 40 * mph, ((0.0, 40 * mph),), 600.0, atc=((0.0, 30 * mph),), adherencia_ms2=0.35
    )
    trazas: list[Traza] = []
    r = simular(esc, PIEZAS, FISICA, al_ciclo=trazas.append)
    patinando = [t for t in trazas if t.mundo.tren.patina]
    rapido = [t for t in patinando if (t.mundo.tren.v_ms or 0.0) > 30 * mph]  # aún por encima
    assert rapido and all(t.decision.modo in MANDA for t in rapido)
    assert min(m.v_ms for m in r.muestras) < 30 * mph


def test_el_log_dice_el_tiempo_y_los_patinazos() -> None:
    esc = Escenario("andén", 20.0, ((0.0, 22.35),), 3000.0, Parada(2000.0), adherencia_ms2=0.5)
    trazas: list[Traza] = []
    simular(esc, PIEZAS, FISICA, al_ciclo=trazas.append)
    memoria, eventos = MemoriaConduccion(), list[str]()
    for i, t in enumerate(trazas):
        lluvia = 0.0 if i < 100 else (0.3 if i < 200 else 0.03 if i < 300 else 0.0)
        m = dataclasses.replace(t.mundo.medidas, otros={**t.mundo.medidas.otros, "lluvia": lluvia})
        t = dataclasses.replace(t, mundo=dataclasses.replace(t.mundo, medidas=m))
        memoria, lineas = observar(t, "h", memoria)
        eventos += [
            f"{x['evento']}:{x['texto']}" for x in lineas if x.get("evento") in ("tiempo", "patina")
        ]
    tiempo = [e for e in eventos if e.startswith("tiempo")]
    assert tiempo == ["tiempo:seco", "tiempo:llueve o nieva", "tiempo:seco"]  # 0,03: aún mojado
    assert any(e.startswith("patina:las ruedas patinan") for e in eventos)
    assert any(e == "patina:las ruedas agarran" for e in eventos)


def test_memoria_del_mundo_sin_caja_no_patina() -> None:
    assert MemoriaMundo().caja_ms is None
