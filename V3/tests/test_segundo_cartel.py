"""El segundo cartel en el simulador (R-16): la política de prueba y la comparación."""

import pytest

from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.herramientas.segundo_cartel import (
    con_segundo,
    escenario,
    main,
    sobre_el_ultimo,
)
from autopiloto.montaje import montar
from autopiloto.nucleo.medidas import MPH_A_MS
from autopiloto.simulador.bucle import simular
from autopiloto.simulador.tren import FisicaSim

CONFIG = cargar("m3a_mnr")
PIEZAS = montar(CONFIG, cargar_muescas("m3a_mnr"))
FISICA = FisicaSim.de_config(CONFIG)


def test_con_los_carteles_muy_juntos_solo_llega_si_conoce_el_segundo() -> None:
    esc = escenario((60, 45, 20), 150.0, 0.0, 1.0)
    hoy = simular(esc, PIEZAS, FISICA)
    con = simular(esc, con_segundo(PIEZAS, esc, CONFIG), FISICA)
    assert sobre_el_ultimo(esc, hoy) > MPH_A_MS
    assert sobre_el_ultimo(esc, con) <= 0.0
    assert not con.excede
    assert con.decel_max_ms2 < hoy.decel_max_ms2


def test_con_los_carteles_lejos_da_igual() -> None:
    esc = escenario((60, 45, 20), 800.0, 0.0, 1.0)
    hoy = simular(esc, PIEZAS, FISICA)
    con = simular(esc, con_segundo(PIEZAS, esc, CONFIG), FISICA)
    assert sobre_el_ultimo(esc, hoy) <= 0.0
    assert con.muestras[-1].t_s == pytest.approx(hoy.muestras[-1].t_s, abs=1.0)


def test_las_velocidades_tienen_que_bajar() -> None:
    with pytest.raises(SystemExit):
        main(["--mph", "60", "20", "45"])
