"""Simulador de bucle cerrado (arquitectura.md § 7, A6) con la física de la M3A."""

import math
from itertools import pairwise

import pytest

from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.herramientas.simulador import main
from autopiloto.montaje import montar
from autopiloto.nucleo.medidas import Medidas
from autopiloto.nucleo.normalizar import normalizar
from autopiloto.nucleo.traza import Traza
from autopiloto.simulador.bateria import PRECISION_PARADA_M, andenes, correr
from autopiloto.simulador.bucle import a_canonicos, simular
from autopiloto.simulador.escenario import Escenario, Parada, desde_episodio, genericos
from autopiloto.simulador.tren import FisicaSim, TrenSim, traccion

CONFIG = cargar("m3a_mnr")
PIEZAS = montar(CONFIG, cargar_muescas("m3a_mnr"))
FISICA = FisicaSim.de_config(CONFIG)


# ------------------------------------------------------------------ física


@pytest.mark.parametrize(
    ("x", "a"), [(0.27, 0.91), (0.45, 0.66), (0.64, 0.33), (0.72, 0.0), (0.85, 0.0)]
)
def test_la_curva_hacia_delante_da_los_puntos_medidos(x: float, a: float) -> None:
    assert FISICA.freno(x, 20.0) == pytest.approx(a)


def test_refuerzo_a_baja_velocidad_y_deriva() -> None:
    assert FISICA.freno(0.27, 3.0) == pytest.approx(0.91 * 1.15)
    assert FISICA.deriva(0.0, 0.0) == 0.0
    assert FISICA.deriva(20.0, 1.0) == pytest.approx(0.0148 + 0.000029 * 400 + 0.098)


def test_el_freno_no_actua_antes_del_tiempo_muerto() -> None:
    tren = TrenSim(FISICA, 0.0, 20.0, 0.72)
    tren.mover_palanca(0.0, 0.27)
    t = 0.0
    while t < FISICA.tiempo_muerto_s - 0.05:
        tren.avanzar(t, 0.1, 30.0, False, 0.0)
        t += 0.1
    assert tren.a_freno_ms2 == 0.0
    for _ in range(40):
        tren.avanzar(t, 0.1, 30.0, False, 0.0)
        t += 0.1
    assert tren.a_freno_ms2 == pytest.approx(0.91, abs=0.02)


def test_el_conductor_acelera_hasta_el_limite_y_mantiene() -> None:
    tren = TrenSim(FISICA, 0.0, 10.0, 0.72)
    for i in range(1200):
        tren.avanzar(i * 0.1, 0.1, 15.0, True, 0.0)
    assert 14.5 < tren.v_ms < 15.0
    assert traccion(1.0) == 0.8 and traccion(20.0) == pytest.approx(0.6)


# ------------------------------------------------------------------ escenario y lecturas


def test_escenario_limites_y_cartel() -> None:
    esc = Escenario("e", 20.0, ((0.0, 22.0), (500.0, 15.0), (900.0, 25.0)), 1300.0)
    assert esc.limite(499) == 22.0 and esc.limite(500) == 15.0
    assert esc.siguiente(100) == (400.0, 15.0) and esc.siguiente(600) == (300.0, 25.0)
    assert esc.cartel_que_baja() == (500.0, 15.0)


def test_lo_que_lee_el_nucleo_es_lo_que_da_el_simulador() -> None:
    esc = Escenario("e", 20.0, ((0.0, 22.0), (500.0, 15.0)), 900.0, Parada(800.0, "X"))
    gen = genericos(esc, 100.0, 19.0, -0.3, 0.6, False)
    m = normalizar(1.0, a_canonicos(gen, PIEZAS.campos), PIEZAS.campos)
    assert (m.velocidad_ms, m.aceleracion_ms2, m.mando_freno) == (19.0, -0.3, 0.6)
    assert m.dist_limite_m == pytest.approx(400.0) and m.limite_siguiente_ms == 15.0
    assert (m.dist_parada_m, m.parar_aqui, m.embarque_ok) == (700.0, True, False)


def test_escenario_desde_un_episodio() -> None:
    m = Medidas(
        t_s=0.0, velocidad_ms=15.0, limite_ms=22.35, limite_siguiente_ms=15.65, dist_limite_m=678.0
    )
    esc = desde_episodio("ep", m)
    assert esc is not None and esc.limites == ((0.0, 22.35), (678.0, 15.65))
    assert desde_episodio("ep", Medidas(t_s=0.0, velocidad_ms=15.0)) is None


# ------------------------------------------------------------------ bucle cerrado


def test_llegada_al_anden_a_2_m_sin_emergencia() -> None:
    esc = Escenario("andén", 20.0, ((0.0, 22.35),), 3000.0, Parada(2000.0))
    r = simular(esc, PIEZAS, FISICA)
    assert r.error_parada_m is not None and abs(r.error_parada_m) <= PRECISION_PARADA_M
    assert "emergencia" not in r.modos and r.modos.get("parado", 0) > 0
    assert r.decel_max_ms2 < FISICA.puntos[0][1]


def test_retiene_en_el_anden_aunque_el_juego_quite_la_distancia() -> None:
    """Fase 5, paso 3: parado, el simulador (como el juego) no da distancia ni ``parar_aqui``."""
    esc = Escenario("andén", 20.0, ((0.0, 22.35),), 3000.0, Parada(2000.0, embarque_s=20.0))
    parado = [m for m in simular(esc, PIEZAS, FISICA).muestras if m.v_ms == 0.0]
    assert parado and parado[-1].t_s - parado[0].t_s >= 19.0  # hasta el embarque
    antes_del_embarque = [m for m in parado if m.t_s - parado[0].t_s < 19.0]
    assert {m.modo for m in antes_del_embarque} == {"parado"}
    assert all(m.palanca < 0.72 for m in antes_del_embarque)  # con freno puesto
    assert all(m.x_m == parado[0].x_m for m in parado)  # no se mueve


def test_el_jugador_toma_la_palanca_y_v3_no_se_la_disputa() -> None:
    """Fase 5, paso 4: a media frenada el jugador pone 0,45; V3 cede hasta acabar esa frenada."""
    esc = Escenario("andén", 20.0, ((0.0, 22.35),), 3000.0, Parada(2000.0), jugador=(1650.0, 0.45))
    r = simular(esc, PIEZAS, FISICA)
    modos = [m.modo for m in r.muestras]
    i = next(i for i, m in enumerate(r.muestras) if m.x_m >= 1650.0)
    assert "frenar" in modos[:i]  # V3 frenaba antes
    cede = [k for k, m in enumerate(modos) if m == "ceder"]
    assert cede and cede[0] <= i + 2  # lo nota enseguida
    assert all(r.muestras[k].palanca == 0.45 for k in cede[1:])  # y no se la disputa
    assert modos[cede[-1] + 1 :] and "ceder" not in modos[cede[-1] + 1 :]  # devuelve al acabar
    assert r.muestras[-1].palanca == 0.45  # sin nada que frenar, V3 no la toca


def test_en_llano_la_traccion_es_del_jugador() -> None:
    """Paso 4: sin carteles ni parada, V3 no toca la palanca aunque el conductor acelere."""
    esc = Escenario("llano", 10.0, ((0.0, 22.35),), 4000.0)
    r = simular(esc, PIEZAS, FISICA)
    assert {m.modo for m in r.muestras} <= {"libre", "vigilar"}
    assert any(m.palanca > 0.72 for m in r.muestras)  # el conductor ha traccionado
    assert all(m.palanca >= 0.72 for m in r.muestras)  # y nadie ha frenado


def test_en_bajada_la_zona_solo_frena_si_se_pasa() -> None:
    """Paso 4: la zona quita la tracción solo con el tren por encima de límite + margen."""
    margen = CONFIG.numero("frenado.margen_zona_ms")
    esc = Escenario("bajada", 20.0, ((0.0, 22.35),), 6000.0, pendiente_pct=-2.0)
    r = simular(esc, PIEZAS, FISICA)
    m = r.muestras
    empieza = [k for k in range(1, len(m)) if m[k].modo == "frenar" and m[k - 1].modo != "frenar"]
    assert empieza  # la bajada lo pasa del límite: hay motivo
    assert all(m[k - 1].v_ms > m[k - 1].limite_ms + margen for k in empieza)
    assert not r.excede


def test_al_cambiar_de_distancia_no_pide_mas_freno_de_golpe() -> None:
    """Sesiones 11–13: a 150 m del andén lo pedido saltaba de 0,43 a 0,48 m/s²."""
    trazas: list[Traza] = []
    esc = Escenario("andén", 22.0, ((0.0, 22.5),), 900.0, Parada(800.0))
    simular(esc, PIEZAS, FISICA, al_ciclo=trazas.append)
    (salto,) = [
        (a.decision.a_pedida_ms2, b.decision.a_pedida_ms2)
        for a, b in pairwise(trazas)
        if (a.mundo.parada.fuente, b.mundo.parada.fuente) == ("lejos", "cabeza")
    ]
    assert salto[0] is not None and salto[0] > 0.4
    assert salto[1] == pytest.approx(salto[0], abs=0.01)


@pytest.mark.parametrize("mph", [10, 35, 60])
@pytest.mark.parametrize("pendiente", [-0.8, -2.0, -3.0])
def test_en_bajada_la_zona_no_da_tirones(mph: int, pendiente: float) -> None:
    """Sesión 224017Z: a 10 mph frenaba y soltaba cada 0,1 s (en el simulador, 175 frenadas)."""
    limite = mph * 0.44704
    esc = Escenario(
        "bajada", limite, ((0.0, limite),), 1e5, pendiente_pct=pendiente, duracion_max_s=120.0
    )
    r = simular(esc, PIEZAS, FISICA)
    m = r.muestras
    cambios = [
        k for k in range(1, len(m)) if (m[k].modo == "frenar") != (m[k - 1].modo == "frenar")
    ]
    assert cambios and m[cambios[0]].modo == "frenar"
    frenadas = [m[b].t_s - m[a].t_s for a, b in zip(cambios[::2], cambios[1::2], strict=False)]
    assert frenadas and min(frenadas) > 1.5
    # Menos de 1 mph: ni el juego ni el ATC dan exceso. Al 3 % se pasa por poco (medido 1,11 mph con
    # la cuesta real, 9,8); en los logs de la M3A no hay bajadas de más del 2 %.
    tope_mph = 1.0 if pendiente >= -2.0 else 1.15
    assert r.exceso_max_ms <= tope_mph * 0.44704


def test_cartel_con_el_conductor_acelerando() -> None:
    esc = Escenario("cartel", 15.0, ((0.0, 22.35), (700.0, 15.65)), 1100.0)
    r = simular(esc, PIEZAS, FISICA)
    assert r.v_cartel_ms is not None and not r.pasa_cartel and not r.excede
    assert max(m.v_ms for m in r.muestras) > 20.0  # el conductor sí ha acelerado antes


def test_cartel_en_neutro_frena_una_sola_vez(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sesión 20261208T204210Z: ya bajo el límite nuevo, soltaba y volvía a apretar a 18 m."""

    def sin_traccion(_v_ms: float) -> float:
        return 0.0

    monkeypatch.setattr("autopiloto.simulador.tren.traccion", sin_traccion)
    mph = 0.44704
    esc = Escenario("cartel", 50 * mph, ((0.0, 50 * mph), (900.0, 35 * mph)), 1300.0)
    r = simular(esc, PIEZAS, FISICA)
    modos = [m.modo for m in r.muestras]
    assert sum(a != "frenar" and b == "frenar" for a, b in pairwise(modos)) == 1
    assert r.v_cartel_ms is not None and r.v_cartel_ms <= 35 * mph


@pytest.mark.parametrize("v0", [4.0, 6.0, 8.0])
def test_en_subida_el_conductor_acelera_hasta_que_v3_frena(v0: float) -> None:
    """Antes dejaba de acelerar a 400 m: en subida y despacio el tren se paraba solo, lejos."""
    punto = 500.0
    esc = Escenario("subida", v0, ((0.0, v0 + 0.47),), 1500.0, Parada(punto), pendiente_pct=1.5)
    r = simular(esc, PIEZAS, FISICA)
    assert r.error_parada_m is not None and abs(r.error_parada_m) <= PRECISION_PARADA_M
    i = next(k for k, m in enumerate(r.muestras) if m.modo == "frenar")
    assert any(m.palanca > 0.72 for m in r.muestras[:i] if m.x_m > punto - 400.0)
    assert all(m.palanca <= 0.72 for m in r.muestras[i:])  # desde que V3 frena, ya no tracciona


@pytest.mark.parametrize(("v", "atc", "pendiente"), [(54, 45, 0.0), (40, 30, 0.0), (36, 30, -1.0)])
def test_atc_baja_a_tiempo_y_suelta(v: float, atc: float, pendiente: float) -> None:
    """La señal baja lo que permite la cabina: V3 lo corrige antes de 8 s y suelta."""
    mph = 0.44704
    esc = Escenario(
        "atc", v * mph, ((0.0, v * mph),), 600.0, pendiente_pct=pendiente, atc=((0.0, atc * mph),)
    )
    r = simular(esc, PIEZAS, FISICA)
    assert not r.atc_salta and r.modos.get("frenar", 0) > 0
    assert min(m.v_ms for m in r.muestras) > (atc - 3.5) * mph  # suelta, no sigue frenando


@pytest.mark.parametrize("pendiente", [-0.8, -2.0])
def test_atc_en_bajada_se_mantiene_sin_avisos(
    monkeypatch: pytest.MonkeyPatch, pendiente: float
) -> None:
    """Sesión 20261208T212448Z: en neutro y bajada volvía a subir hasta el siguiente aviso."""

    def sin_traccion(_v_ms: float) -> float:
        return 0.0

    monkeypatch.setattr("autopiloto.simulador.tren.traccion", sin_traccion)
    mph = 0.44704
    esc = Escenario(
        "atc",
        43 * mph,
        ((0.0, 60 * mph),),
        1e6,
        pendiente_pct=pendiente,
        duracion_max_s=200.0,
        atc=((0.0, 45 * mph),),
    )
    excesos: list[bool] = []

    def ver(traza: Traza) -> None:
        assert traza.mundo.atc is not None
        excesos.append(traza.mundo.atc.exceso)

    r = simular(esc, PIEZAS, FISICA, al_ciclo=ver)
    assert not any(excesos) and r.modos.get("frenar", 0) > 0
    assert min(m.v_ms for m in r.muestras) > 42 * mph


def test_atc_con_una_senal_antes_del_anden_para_en_el_punto() -> None:
    mph = 0.44704
    atc = ((0.0, 90 * mph), (1600.0, 30 * mph))
    esc = Escenario("señal", 20.0, ((0.0, 22.35),), 3000.0, Parada(2000.0), atc=atc)
    r = simular(esc, PIEZAS, FISICA)
    assert r.error_parada_m is not None and abs(r.error_parada_m) <= PRECISION_PARADA_M


def test_mismo_escenario_y_semilla_dan_lo_mismo() -> None:
    esc = Escenario("andén", 15.0, ((0.0, 22.35),), 1500.0, Parada(1000.0))
    a = simular(esc, PIEZAS, FISICA, ruido_ms2=0.05, semilla=3)
    b = simular(esc, PIEZAS, FISICA, ruido_ms2=0.05, semilla=3)
    assert a.muestras == b.muestras


def test_bateria_reducida_cumple_a5() -> None:
    resumen = correr(PIEZAS, FISICA, list(andenes(completa=False)))
    assert len(resumen.paradas) == 18 + 9  # 9 lentas
    assert resumen.cumple(), resumen.a_json()
    assert not resumen.frenazos


def test_si_suelta_antes_de_tiempo_vuelve_a_frenar_sin_pasarse() -> None:
    """Con el freno un 15 % más fuerte soltaba a 8 m, rodaba a 1 m/s y frenaba pasado el punto."""
    esc = Escenario("8", 8.0, ((0.0, 8.47),), 1500.0, Parada(500.0), factor_real=1.15)
    r = simular(esc, PIEZAS, FISICA)
    assert r.error_parada_m is not None and -PRECISION_PARADA_M <= r.error_parada_m <= 0.0
    assert not r.frenazo


def test_la_herramienta_sale_con_0_si_cumple(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--tren", "m3a_mnr", "--rapida"]) == 0
    salida = capsys.readouterr().out
    assert "Cumple A.5 en el simulador." in salida and "Línea base de V2" in salida


def test_al_soltar_el_freno_se_va_mas_despacio_que_llega() -> None:
    """``fisica.soltar`` de la M3A (sesión 103235Z): 0,1 s y τ 1,5 s; apretar, 0,55 s y τ 0,9 s."""
    assert (FISICA.tiempo_muerto_soltar_s, FISICA.tau_soltar_s) == (0.1, 1.5)
    tren = TrenSim(FISICA, 0.0, 3.0, 0.64, objetivo_freno=0.38, a_freno_ms2=0.38)
    tren.mover_palanca(0.0, 0.72)
    t = 0.0
    for _ in range(16):  # 1,6 s
        tren.avanzar(t, 0.1, 30.0, False, 0.0)
        t += 0.1
    assert tren.a_freno_ms2 == pytest.approx(0.38 * math.exp(-1.5 / 1.5), abs=0.02)


@pytest.mark.parametrize("factor", [0.85, 1.0, 1.15])
def test_llegada_lenta_sostiene_el_freno_hasta_parar(factor: float) -> None:
    """La primera frenada en el juego: a 9 mph, V3 soltaba a 2 m del punto aún a 1 m/s, llegaba al
    punto a 0,4–0,6 m/s y frenaba al máximo. Ahora no suelta deprisa ni se pasa del punto (con el
    freno más fuerte que el modelo puede soltar, porque el mínimo lo pararía antes, y volver)."""
    esc = Escenario("lenta", 4.0, ((0.0, 4.47),), 3000.0, Parada(2000.0), factor_real=factor)
    r = simular(esc, PIEZAS, FISICA)
    assert r.error_parada_m is not None and abs(r.error_parada_m) <= PRECISION_PARADA_M
    frenada = [m for m in r.muestras if m.modo == "frenar"]
    assert frenada
    llegada = [m for m in r.muestras if m.t_s >= frenada[0].t_s and m.v_ms > 0]
    if factor <= 1.0:
        assert all(m.v_ms < 0.9 for m in llegada if m.modo in ("vigilar", "libre"))
    assert all(m.x_m <= esc.parada.x_m for m in llegada if esc.parada is not None)
    assert all(m.a_pedida_ms2 is None or m.a_pedida_ms2 < 0.7 for m in llegada)  # sin frenazo
