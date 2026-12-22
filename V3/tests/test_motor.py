"""El corte del motor (ADR 0017): la M7A sigue empujando ~2,15 s después de quitar la tracción."""

import pytest

import autopiloto.nucleo.arbitro as arbitro_mod
from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.montaje import montar
from autopiloto.nucleo.arbitro import MemoriaArbitro, PerfilArbitro, decidir
from autopiloto.nucleo.medidas import MPH_A_MS
from autopiloto.nucleo.motor import PerfilMotor, prever, seguir_motor
from autopiloto.nucleo.tipos import Decision, Modo, Objetivo, Propuesta, Seguridad
from autopiloto.nucleo.traza import Traza
from autopiloto.simulador.bucle import Resultado, simular
from autopiloto.simulador.escenario import Escenario, Parada
from autopiloto.simulador.tren import FisicaSim, TrenSim, traccion

CONFIG = cargar("m7a_mnr")
PIEZAS = montar(CONFIG, cargar_muescas("m7a_mnr"))
FISICA = FisicaSim.de_config(CONFIG)
MOTOR = PerfilMotor(corte_s=2.0, neutro=0.5, tope=1.0)
ARBITRO = PerfilArbitro.de_config(CONFIG)

# ---------------------------------------------------------------- la estimación


def test_el_motor_sigue_a_la_palanca_con_su_ritmo() -> None:
    assert seguir_motor(1.0, None, None, MOTOR) == 1.0  # al empezar, lo que pide la palanca
    assert seguir_motor(0.1, 1.0, 0.5, MOTOR) == pytest.approx(0.75)  # en el freno, aún empuja
    assert seguir_motor(0.5, 0.1, 0.5, MOTOR) == 0.0
    assert seguir_motor(1.0, 0.0, 0.5, MOTOR) == pytest.approx(0.25)
    assert seguir_motor(0.75, 1.0, 5.0, MOTOR) == pytest.approx(0.5)  # a media tracción, la mitad
    assert seguir_motor(None, 0.4, 0.1, MOTOR) == 0.4  # sin palanca leída, lo de antes


def test_el_neutro_leido_con_ruido_no_es_traccion() -> None:
    assert seguir_motor(0.5000001, 0.0, 0.1, MOTOR) == 0.0


def test_sin_dato_en_la_ficha_no_hay_motor() -> None:
    """La M3A corta casi al pasar por el neutro: no lleva ``fisica.traccion`` y no cambia nada."""
    assert PerfilMotor.de_config(cargar("m3a_mnr")) is None
    assert seguir_motor(1.0, None, 0.1, None) == 0.0
    assert prever(20.0, 0.0, -0.5, 0.0) is None


@pytest.mark.parametrize("cuesta", [-1.0, 0.0, 1.0])
def test_prever_como_integrando_a_pasos(cuesta: float) -> None:
    v0, a0, quedan = 16.0, 0.7, 2.0
    g = 9.81 * cuesta / 100
    v, x, dt = v0, 0.0, 0.001
    for i in range(int(quedan / dt)):
        v += ((a0 + g) * (1 - i * dt / quedan) - g) * dt
        x += v * dt
    e = prever(v0, quedan, -a0, cuesta)
    assert e is not None
    assert e.gana_ms == pytest.approx(v - v0, abs=0.01)
    assert e.avanza_m == pytest.approx(x, abs=0.05)


# ---------------------------------------------------------------- el árbitro


def _cartel(v_ms: float, dist_m: float, mantener: bool = False) -> Propuesta:
    o = Objetivo("cartel", v_ms - 0.447, dist_m, 10.0, holgura_ms=0.447, mantener=mantener)
    return Propuesta("cartel", (o,))


def _decidir(v: float, p: Propuesta, motor_s: float, cedida: bool = False) -> Decision:
    memoria = MemoriaArbitro()
    d, _ = decidir(v, [p], Seguridad(), ARBITRO, memoria, -0.5, 0.0, cedida=cedida, motor_s=motor_s)
    return d


def test_con_traccion_frena_antes() -> None:
    """La misma velocidad y distancia: a tope hay que frenar ya; en neutro, todavía no."""
    p = _cartel(26.8, 130.0)
    assert _decidir(27.6, p, 0.0).modo is Modo.VIGILAR
    assert _decidir(27.6, p, 2.15).modo is Modo.FRENAR


def test_por_debajo_del_cartel_si_lo_va_a_pasar() -> None:
    p = _cartel(26.8, 110.0, mantener=True)
    assert _decidir(26.6, p, 0.0).modo is Modo.LIBRE
    assert _decidir(26.6, p, 2.15).modo is Modo.FRENAR
    assert _decidir(26.6, p, 2.15, cedida=True).modo is Modo.LIBRE  # la palanca es del jugador


def test_la_zona_no_cambia_con_el_motor() -> None:
    zona = Propuesta("zona", (Objetivo("zona", 26.8, 5.0, a_ms2=0.447, mantener=True),))
    assert _decidir(26.9, zona, 2.15).modo is Modo.LIBRE


# ---------------------------------------------------------------- el simulador, como el juego

REAL = (
    # (t, velocidad, palanca): probar/20261221T224149Z, 35 mph, de 1,0 al freno con V3 al mando
    (0.0, 15.49, 1.0),
    (0.2, 15.64, 0.8),
    (0.4, 15.78, 0.6),
    (0.62, 15.91, 0.38),
    (0.82, 16.01, 0.33),
    (1.12, 16.14, 0.32),
    (1.54, 16.27, 0.31),
    (2.04, 16.35, 0.3),
    (2.46, 16.2, 0.29),
    (2.98, 15.77, 0.29),
    (3.5, 15.29, 0.31),
)


def test_el_tren_simulado_tarda_en_frenar_como_el_de_verdad() -> None:
    """Sigue subiendo ~2 s con la palanca ya en el freno, y después baja como el del juego."""
    tren = TrenSim(FISICA, 0.0, REAL[0][1], 1.0, motor=1.0)
    t, i, dt = 0.0, 0, 0.02
    maximo = 0.0
    while t < REAL[-1][0] - 1e-6:
        while i + 1 < len(REAL) and REAL[i + 1][0] <= t + 1e-6:
            i += 1
        if tren.palanca != REAL[i][2]:
            tren.mover_palanca(t, REAL[i][2])
        tren.avanzar(t, dt, 99.0, False, 0.68)
        t += dt
        maximo = max(maximo, tren.v_ms)
        if t <= 2.0:
            assert tren.a_ms2 > -0.12  # todavía no hay freno
    assert maximo == pytest.approx(16.35, abs=0.25)
    assert tren.v_ms == pytest.approx(REAL[-1][1], abs=0.4)


# ---------------------------------------------------------------- V3 con la M7A


def _a_tope(cartel_mph: float, v0_mph: float, dist_m: float, pend: float) -> Resultado:
    limites = ((0.0, 80 * MPH_A_MS), (dist_m, cartel_mph * MPH_A_MS))
    esc = Escenario(
        "a tope",
        v0_mph * MPH_A_MS,
        limites,
        dist_m + 300.0,
        pendiente_pct=pend,
        palanca0=1.0,
        motor0=1.0,
    )
    return simular(esc, PIEZAS, FISICA)


BAJADAS = [
    # (cartel, velocidad, distancia, cuesta): sin contar el motor, todos se pasan por más de 1 mph
    (30.0, 20.0, 100.0, 0.0),
    (40.0, 30.0, 150.0, 0.0),
    (40.0, 30.0, 150.0, 1.0),
    (50.0, 45.0, 150.0, 0.0),
    (60.0, 55.0, 200.0, -1.0),
    (70.0, 68.0, 150.0, -1.0),
]


@pytest.mark.parametrize(("cartel", "v0", "dist", "pend"), BAJADAS)
def test_a_tope_no_pasa_el_cartel(cartel: float, v0: float, dist: float, pend: float) -> None:
    r = _a_tope(cartel, v0, dist, pend)
    assert r.v_cartel_ms is not None and not r.pasa_cartel


def test_sin_contar_el_motor_se_pasaba(monkeypatch: pytest.MonkeyPatch) -> None:
    """Lo mismo sin ADR 0017: todos esos carteles se pasan por más de 1 mph."""

    def nada(*_: object) -> None:
        return None

    monkeypatch.setattr(arbitro_mod, "prever", nada)
    assert all(_a_tope(*b).pasa_cartel for b in BAJADAS)


def test_mientras_empuja_no_corrige_la_curva() -> None:
    """Sin freno que medir, la corrección subía a tope y luego frenaba de más."""
    esc = Escenario(
        "a tope",
        58 * MPH_A_MS,
        ((0.0, 80 * MPH_A_MS), (200.0, 60 * MPH_A_MS)),
        500.0,
        palanca0=1.0,
        motor0=1.0,
    )
    trazas: list[Traza] = []
    simular(esc, PIEZAS, FISICA, al_ciclo=trazas.append)
    frenando = [t for t in trazas if t.decision.modo is Modo.FRENAR and t.mundo.tren.motor_s > 0]
    assert len(frenando) > 10
    for t in frenando:
        pedida, palanca = t.decision.a_pedida_ms2, t.orden.ejes["freno"]
        assert pedida is not None and pedida <= ARBITRO.a_max_ms2
        assert FISICA.freno(palanca, 20.0) <= pedida + 0.02


@pytest.mark.parametrize("v0", [10.0, 20.0])
def test_andenes_de_la_m7a_con_la_palanca_continua(v0: float) -> None:
    """El conductor simulado llevaba la palanca al neutro de golpe mientras V3 la bajaba poco a
    poco: V3 creía que la había movido el jugador y se la cedía (hasta 35 m pasado)."""
    esc = Escenario("andén", v0, ((0.0, 26.8),), 2500.0, Parada(1200.0))
    r = simular(esc, PIEZAS, FISICA)
    assert r.error_parada_m is not None and abs(r.error_parada_m) <= 2.0


def test_acelerar_no_pasa_de_la_traccion_del_tren() -> None:
    tren = TrenSim(FISICA, 0.0, 10.0, 0.5)
    tren.mover_palanca(0.0, 1.0)
    tren.avanzar(0.0, 0.1, 99.0, False, 0.0)
    assert 0 < tren.motor < 0.1
    for i in range(40):
        tren.avanzar(0.1 * (i + 1), 0.1, 99.0, False, 0.0)
    assert tren.motor == 1.0
    assert tren.a_ms2 <= traccion(9.0)
