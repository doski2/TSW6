"""Parar ante un semáforo en rojo (ADR 0014): el mundo, la política y el simulador."""

import dataclasses

import pytest

from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.herramientas.semaforo_rojo import con_senal, escenario
from autopiloto.montaje import montar
from autopiloto.nucleo.medidas import Medidas, SemaforoVisto
from autopiloto.nucleo.mundo import EstadoMundo, MemoriaMundo, PerfilMundo, actualizar
from autopiloto.nucleo.rojo import CICLOS_SEGUIDOS, MemoriaRojo, seguir_rojo
from autopiloto.politicas import construir
from autopiloto.politicas.senal import Senal
from autopiloto.simulador.bucle import Resultado, simular
from autopiloto.simulador.escenario import Escenario, Parada
from autopiloto.simulador.semaforo import Semaforo
from autopiloto.simulador.tren import FisicaSim

CONFIG = cargar("m3a_mnr")
CONFIG_M7A = cargar("m7a_mnr")
PIEZAS = con_senal(CONFIG, montar(CONFIG, cargar_muescas("m3a_mnr")))
FISICA = FisicaSim.de_config(CONFIG)
SENAL = Senal.de_config(CONFIG)
CENTRO = 12.75


def _mundo(**medidas: object) -> EstadoMundo:
    m = Medidas(t_s=0.0, **medidas)  # type: ignore[arg-type]
    memoria = MemoriaMundo()
    for _ in range(CICLOS_SEGUIDOS - 1):
        _, memoria = actualizar(m, memoria, PerfilMundo())
    return actualizar(m, memoria, PerfilMundo())[0]


def _seguir(m: Medidas, memoria: MemoriaRojo | None = None) -> MemoriaRojo:
    """Los ciclos que hacen falta para confirmarlo, acercándose 2 m en cada uno."""
    memoria = memoria or MemoriaRojo()
    for i in reversed(range(CICLOS_SEGUIDOS)):
        d = None if m.dist_senal_m is None else m.dist_senal_m + 2 * i
        memoria = seguir_rojo(dataclasses.replace(m, dist_senal_m=d), 2, memoria)
    return memoria


def _rojo(t: float, d: float | None, roja: bool | None, *lista: tuple[int, float]) -> Medidas:
    vistos = tuple(SemaforoVisto(a, x) for a, x in lista) if lista else None
    return Medidas(t_s=t, velocidad_ms=20.0, dist_senal_m=d, senal_roja=roja, semaforos=vistos)


# ------------------------------------------------------------------ el primer rojo por delante


def test_el_rojo_es_el_siguiente_o_el_primero_de_la_lista() -> None:
    assert _seguir(_rojo(0, 300, True)).rojo_m == 300
    assert _seguir(_rojo(0, 300, False)).rojo_m is None
    m = _rojo(0, 300, False, (2, 305), (1, 700), (2, 1200), (2, 1600))
    assert _seguir(m).rojo_m == 1200  # el de 305 es el del juego: ya no rojo


def test_un_rojo_suelto_no_cuenta_ni_tapa_al_confirmado() -> None:
    uno = seguir_rojo(_rojo(0, 300, True), 2, MemoriaRojo())
    assert uno.rojo_m is None
    assert seguir_rojo(_rojo(0.1, None, None), 2, uno).rojos == ()
    lejos = _seguir(_rojo(0, 900, True))
    m = _rojo(0.1, 898, True, (2, 400))
    assert seguir_rojo(m, 2, lejos).rojo_m == 898


def test_si_se_pierde_se_recuerda_10_s_y_si_cambia_se_olvida_ya() -> None:
    visto = _seguir(_rojo(0, 300, True))
    perdido = seguir_rojo(_rojo(0.1, None, None), 2, visto)
    assert perdido.rojo_m == pytest.approx(298)
    assert seguir_rojo(_rojo(10.2, None, None), 2, perdido).rojo_m is None
    assert seguir_rojo(_rojo(0.1, 298, False), 2, visto).rojo_m is None


def test_un_rojo_que_no_se_acerca_al_avanzar_no_vale() -> None:
    memoria = MemoriaRojo()
    for i in range(130):
        memoria = seguir_rojo(_rojo(i / 10, 203.36, True), 2, memoria)
    assert memoria.rojo_m is None


# ------------------------------------------------------------------ la política


def test_apagada_por_defecto() -> None:
    assert "senal" not in [p.nombre for p in construir(CONFIG)]


def test_para_a_20_m_y_a_5_con_el_anden_justo_detras() -> None:
    base: dict[str, object] = {"velocidad_ms": 20.0, "senal_roja": True, "dist_senal_m": 500.0}
    (o,) = SENAL.proponer(_mundo(**base)).objetivos
    assert (o.v_obj_ms, o.distancia_m, o.margen_m, o.retener) == (0.0, 500.0, 20.0, False)

    def margen(anden_m: float, senal: Senal) -> float:
        mundo = _mundo(**base, parar_aqui=True, dist_parada_m=anden_m)
        return senal.proponer(mundo).objetivos[0].margen_m

    medida = dataclasses.replace(SENAL, sin_medir_m=0.0)
    assert margen(550.0, medida) == 5.0
    assert margen(550.0, SENAL) == 5.0 + CENTRO  # sin saber desde dónde mide, lo peor
    assert margen(3000.0, SENAL) == 20.0


def test_la_m7a_para_a_35_m_aunque_el_usuario_lo_tenga_apagado() -> None:
    assert CONFIG_M7A.valor("frenado.para_en_rojo") is False
    (senal,) = [p for p in construir(CONFIG_M7A) if p.nombre == "senal"]
    base: dict[str, object] = {"velocidad_ms": 20.0, "senal_roja": True, "dist_senal_m": 500.0}
    for anden in ({}, {"parar_aqui": True, "dist_parada_m": 550.0}):
        (o,) = senal.proponer(_mundo(**base, **anden)).objetivos
        assert o.margen_m == 35.0


def test_parado_retiene_cerca_y_lejos_no() -> None:
    def retiene(dist: float) -> bool:
        mundo = _mundo(velocidad_ms=0.0, senal_roja=True, dist_senal_m=dist)
        return SENAL.proponer(mundo).objetivos[0].retener

    assert retiene(18.0)
    assert not retiene(332.0)  # en la estación, con el rojo lejos: se puede salir


def test_con_el_anden_antes_manda_el_anden_hasta_el_embarque() -> None:
    base: dict[str, object] = {
        "velocidad_ms": 10.0,
        "senal_roja": True,
        "dist_senal_m": 210.0,
        "parar_aqui": True,
        "dist_parada_cabeza_m": 200.0,
    }
    assert SENAL.proponer(_mundo(**base, embarque_ok=False)).objetivos == ()
    assert SENAL.proponer(_mundo(**base, embarque_ok=True)).objetivos != ()
    base["dist_parada_cabeza_m"] = 400.0
    assert SENAL.proponer(_mundo(**base, embarque_ok=False)).objetivos != ()


# ------------------------------------------------------------------ en el simulador


def _simular(esc: Escenario) -> Resultado:
    return simular(esc, PIEZAS, FISICA)


@pytest.mark.parametrize(("origen", "queda"), [(0.0, 20.0), (CENTRO, 20.0 - CENTRO)])
def test_para_retiene_y_sigue_al_cambiar(origen: float, queda: float) -> None:
    r = _simular(escenario(45, Semaforo(1500.0, origen_m=origen)))
    assert not r.rojo_rebasado
    assert r.queda_rojo_m == pytest.approx(queda, abs=1.0)
    parados = [m for m in r.muestras if m.v_ms == 0.0]
    assert len(parados) * 0.1 == pytest.approx(20.0, abs=4.0)  # la espera; no se mueve antes
    assert r.muestras[-1].x_m >= 1800.0  # y después sigue
    assert "emergencia" not in r.modos


@pytest.mark.parametrize("mph", [10, 15, 30, 60])
def test_la_m7a_no_entra_en_la_curva_del_acses(mph: float) -> None:
    """La curva medida en ``tsw7/20261223T191557Z`` (de 8 a 15 mph; más allá, extrapolada)."""
    piezas = montar(CONFIG_M7A, cargar_muescas("m7a_mnr"))
    r = simular(escenario(mph, Semaforo(1500.0)), piezas, FisicaSim.de_config(CONFIG_M7A))
    assert r.queda_rojo_m == pytest.approx(35.0, abs=1.5)
    parado = next(i for i, m in enumerate(r.muestras) if m.v_ms == 0.0)
    for m in r.muestras[: parado + 1]:
        assert 1500.0 - m.x_m > 29.1 + 0.575 * m.v_ms + m.v_ms**2 / 2.16


@pytest.mark.parametrize("factor", [0.85, 1.0, 1.15])
def test_si_ya_no_caben_los_35_m_no_apura_hasta_el_semaforo(factor: float) -> None:
    """De golpe, a 45 mph y midiendo desde el centro: frenaba para parar en el propio rojo."""
    piezas = montar(CONFIG_M7A, cargar_muescas("m7a_mnr"))
    sem = Semaforo(1500.0, rojo_a_m=200.0, origen_m=13.0)
    r = simular(escenario(45, sem, factor=factor), piezas, FisicaSim.de_config(CONFIG_M7A))
    assert not r.rojo_rebasado
    assert r.queda_rojo_m is not None and r.queda_rojo_m > 3.0


def test_si_cambia_a_tiempo_no_para() -> None:
    r = _simular(escenario(45, Semaforo(1500.0, verde_a_m=250.0)))
    assert r.queda_rojo_m is None
    assert min(m.v_ms for m in r.muestras) > 5.0
    assert r.modos["frenar"] > 0


def test_un_rojo_de_golpe_sin_sitio_va_al_maximo_y_el_simulador_dice_que_se_pasa() -> None:
    r = _simular(escenario(45, Semaforo(1500.0, rojo_a_m=150.0)))
    assert r.rojo_rebasado and r.modos["emergencia"] > 0


def test_un_anden_justo_antes_del_rojo_para_en_su_punto() -> None:
    esc = dataclasses.replace(
        escenario(30, Semaforo(1505.0, origen_m=CENTRO, espera_s=60.0)),
        parada=Parada(1500.0, embarque_s=10.0),
    )
    r = _simular(esc)
    assert r.error_parada_m == pytest.approx(0.0, abs=2.0)
    assert not r.rojo_rebasado
