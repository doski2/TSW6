"""Normalizar y mundo (arquitectura.md § 3.1 y § 3.2), con la configuración real de la M3A."""

import dataclasses
import json
import math

import pytest

from autopiloto.config.carga import cargar
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.nucleo.medidas import CartelVisto, Medidas, SemaforoVisto
from autopiloto.nucleo.mundo import (
    CERCA_PARADA_M,
    HORA_PAUSA_S,
    EstadoMundo,
    MemoriaMundo,
    PerfilMundo,
    ReglaSeguridad,
    actualizar,
    campos_de,
    elegir_distancia,
    filtrar,
)
from autopiloto.nucleo.normalizar import en_si, normalizar

CONFIG = cargar("m3a_mnr")
CAMPOS = campos_de(CONFIG)
PERFIL = PerfilMundo.de_config(CONFIG)
ACSES = ReglaSeguridad("ACSES", "demanda_freno", -4, sin_mando=True)

# Un ciclo de la M3A con nombres canónicos (los de campos.json)
CICLO: dict[str, object] = {
    "Function.HUD_GetSpeed.Speed (ms)": 20.0,
    "Function.HUD_GetAcceleration.Acceleration (ms2)": -0.5,
    "MasterController.Property.CurrentInputValue": 0.45,
    "Simulation/A-23 Braking Computer.BrakePos": -2.62,
    "Simulation/BrakeCylinder_1.Pressure": 413750.5,
    "DriverAid.Data.SpeedLimit": 26.8,
    "DriverAid.Data.NextSpeedLimit": 17.9,
    "DriverAid.Data.DistanceToNextSpeedLimit": 81234.0,
    "DriverAid.Data.SignalAspectClass": 2,
    "DriverAid.Data.DistanceToSignal": 45000.0,
    "DriverAid.Data.Gradient": -0.4,
    "HUD.Objetivo.DistanciaParada": 300.0,
    "HUD.Objetivo.Cabeza": 287.0,
    "HUD.Objetivo.Property.bCheckForStoppingOnTrackMarker": True,
    "Tren.MasaFormacion": 330000.0,
    "Juego.Hora": "06:36:12",
    "Function.HUD_GetAmmeter.Amps": float("nan"),
}


# ------------------------------------------------------------------ normalizar


def test_normaliza_nombres_y_unidades() -> None:
    m = normalizar(12.5, CICLO, CAMPOS)
    assert (m.t_s, m.velocidad_ms, m.aceleracion_ms2) == (12.5, 20.0, -0.5)
    assert m.dist_limite_m == pytest.approx(812.34)  # cm → m
    assert m.dist_senal_m == pytest.approx(450.0)
    assert (m.aspecto_senal, m.senal_roja) == (2, True)
    assert (m.parar_aqui, m.embarque_ok) == (True, None)
    assert m.demanda_freno == -2.62 and m.masa_kg == 330000.0


def test_lo_que_no_tiene_nombre_propio_va_a_otros_y_se_lee_igual() -> None:
    m = normalizar(0, CICLO, CAMPOS)
    assert m.otros["cilindro_pa"] == 413750.5
    assert m.otros["hora"] == "06:36:12"
    assert m.valor("cilindro_pa") == 413750.5 and m.valor("velocidad_ms") == 20.0
    assert m.valor("amperios") is None  # NaN no es un dato
    assert m.valor("no_existe") is None


def test_el_ciclo_del_contrato_tambien_se_normaliza() -> None:
    f = RAIZ_V3 / "mods" / "shared" / "fixtures" / "contrato" / "ciclo.json"
    ciclo = json.loads(f.read_text(encoding="utf-8"))
    m = normalizar(ciclo["t"], ciclo["v"], CAMPOS)
    assert (m.velocidad_ms, m.mando_freno, m.demanda_freno) == (10.03, 0.45, -1.8)
    assert m.dist_parada_m is None  # en fallos: ausente


def test_en_si() -> None:
    assert en_si("dist_senal_cm", 250.0) == ("dist_senal_m", 2.5)
    assert en_si("velocidad_ms", 3.0) == ("velocidad_ms", 3.0)
    assert en_si("dist_cm", True) == ("dist_cm", True)


# ------------------------------------------------------------------ mundo


def test_filtro_de_primer_orden() -> None:
    assert filtrar(None, 0.5, 0.1) == 0.5
    assert filtrar(0.0, 0.6, 0.1) == pytest.approx(0.1)  # α = 0,1 / 0,6
    assert filtrar(0.3, None, 0.1) == 0.3


def test_la_deceleracion_se_filtra_y_es_positiva_al_frenar() -> None:
    m0 = normalizar(0.0, {**CICLO, "Function.HUD_GetAcceleration.Acceleration (ms2)": 0.0}, CAMPOS)
    mundo, mem = actualizar(m0, MemoriaMundo(), PERFIL)
    assert mundo.tren.decel_ms2 == 0.0
    mundo, mem = actualizar(normalizar(0.1, CICLO, CAMPOS), mem, PERFIL)
    assert mundo.tren.decel_ms2 == pytest.approx(0.5 / 6)
    assert (mem.t_s, mem.decel_ms2) == (0.1, mundo.tren.decel_ms2)


def test_distancia_a_la_parada_segun_0006() -> None:
    lejos = Medidas(0, dist_parada_m=2000, dist_parada_cabeza_m=2400)
    assert elegir_distancia(lejos) == (2000, "lejos")  # desde lejos la de la cabeza no vale
    cerca = Medidas(0, dist_parada_m=CERCA_PARADA_M - 1, dist_parada_cabeza_m=120)
    assert elegir_distancia(cerca) == (120, "cabeza")
    pasado = Medidas(0, dist_parada_m=10, dist_parada_cabeza_m=-3)
    assert elegir_distancia(pasado) == (-3, "cabeza")
    assert elegir_distancia(Medidas(0, dist_parada_m=80)) == (80, "lejos")
    assert elegir_distancia(Medidas(0)) == (None, None)
    # La de lejos, desde el centro del primer coche: se pasa a la cabeza. La de la cabeza, tal cual.
    assert elegir_distancia(lejos, 12.75) == (1987.25, "lejos")
    assert elegir_distancia(cerca, 12.75) == (120, "cabeza")


def test_mundo_completo_de_un_ciclo() -> None:
    mundo, _ = actualizar(normalizar(5, CICLO, CAMPOS), MemoriaMundo(), PERFIL)
    assert mundo.via.limite_siguiente_ms == 17.9 and mundo.via.senal_roja is True
    assert mundo.parada.dist_m == 300.0 - 12.75 and mundo.parada.fuente == "lejos"
    assert mundo.seguridad.activos == frozenset()
    assert mundo.calidad.faltan == frozenset()


def test_la_calidad_dice_lo_que_falta() -> None:
    mundo, _ = actualizar(Medidas(0, velocidad_ms=3.0), MemoriaMundo(), PERFIL)
    assert mundo.calidad.faltan == {"aceleracion_ms2", "limite_ms", "mando_freno"}


# ------------------------------------------------------------------ seguridad


def test_el_perfil_de_la_m3a_trae_el_acses_y_el_fondo() -> None:
    respaldo = ReglaSeguridad("ATC/ACSES", "demanda_freno", -4, sin_mando=True)
    regla = ReglaSeguridad("ATC/ACSES", "cabina_frena", True, respaldo=respaldo)
    assert PerfilMundo((regla,), 0.27, 0.72, 12.75) == PERFIL


@pytest.mark.parametrize(
    ("cabina", "mando", "frena"),
    [
        (True, 0.27, True),  # con la palanca a fondo también se ve (sesión 224017Z, t = 1238 s)
        (False, 0.37, False),  # freno al máximo aún llegando, pero el sistema no frena (t = 482 s)
        (None, 0.45, True),  # el dato no llega: la regla de antes
        (None, 0.27, False),
    ],
)
def test_el_dato_del_sistema_manda_y_si_falta_hay_respaldo(
    cabina: bool | None, mando: float, frena: bool
) -> None:
    otros = {} if cabina is None else {"cabina_frena": cabina}
    m = Medidas(0, demanda_freno=-4, mando_freno=mando, otros=otros)
    mundo, _ = actualizar(m, MemoriaMundo(), PERFIL)
    assert mundo.seguridad.frenando is frena


def test_el_atc_cuenta_cuanto_lleva_en_exceso() -> None:
    memoria, vistos = MemoriaMundo(), list[float]()
    for t, exceso in ((0.0, False), (0.5, True), (1.0, True), (1.5, False), (2.0, True)):
        m = Medidas(t, velocidad_ms=20.0 + t, otros={"atc_limite_ms": 15.0, "atc_exceso": exceso})
        mundo, memoria = actualizar(m, memoria, PERFIL)
        assert mundo.atc is not None
        vistos.append(mundo.atc.exceso_s)
    assert vistos == pytest.approx([0.0, 0.5, 1.0, 0.0, 0.5])
    assert actualizar(Medidas(3.0, velocidad_ms=20.0), memoria, PERFIL)[0].atc is None


@pytest.mark.parametrize(
    ("demanda", "mando", "frena"),
    [
        (-4.0, 0.45, True),  # BrakePos −4 sin que la palanca lo pida: ACSES
        (-4.0, 0.27, False),  # a fondo: lo pide la palanca
        (-3.995, 0.6, True),  # dentro de la tolerancia
        (-2.62, 0.45, False),
        (-4.0, None, True),  # sin saber la palanca, se cede
    ],
)
def test_regla_del_acses(demanda: float, mando: float | None, frena: bool) -> None:
    assert ACSES.frena(Medidas(0, demanda_freno=demanda, mando_freno=mando), 0.27) is frena


@pytest.mark.parametrize(
    ("mando", "frena"),
    [
        (0.0, False),  # preparando o apagando el tren (sesión 211346Z, t = 32 y 2632 s)
        (0.07, False),
        (0.2629, False),  # el jugador, un poco más allá del fondo (t = 1152,9 s)
        (0.27, False),
        (0.42, True),  # ACSES de verdad (t = 683,6 s)
        (0.72, True),
    ],
)
def test_mas_alla_del_fondo_tambien_lo_pide_la_palanca(mando: float, frena: bool) -> None:
    assert ACSES.frena(Medidas(0, demanda_freno=-4, mando_freno=mando), 0.27, 0.72) is frena


def test_mas_alla_del_fondo_con_la_palanca_al_reves() -> None:
    def frena(mando: float) -> bool:
        return ACSES.frena(Medidas(0, demanda_freno=-4, mando_freno=mando), 0.8, 0.2)

    assert not frena(0.9) and not frena(0.8) and frena(0.6)


def test_varios_sistemas_a_la_vez() -> None:
    atc = ReglaSeguridad("ATC", "atc_frenando", 1)
    perfil = PerfilMundo((ACSES, atc), 0.27)
    m = Medidas(0, demanda_freno=-4, mando_freno=0.6, otros={"atc_frenando": 1.0})
    mundo, _ = actualizar(m, MemoriaMundo(), perfil)
    assert mundo.seguridad.activos == {"ACSES", "ATC"} and mundo.seguridad.frenando


def test_una_regla_sobre_un_campo_que_no_llega_no_frena() -> None:
    assert not ReglaSeguridad("X", "no_existe", 1).frena(Medidas(0), None)
    assert not ReglaSeguridad("X", "hora", 1).frena(Medidas(0, otros={"hora": "06:00"}), None)
    assert math.isfinite(CERCA_PARADA_M)


# ---------------------------------------------------------------- parada sin distancia (Fase 5)


def _llegar(*muestras: Medidas) -> list[tuple[float | None, str | None, bool | None]]:
    """Pasa las muestras por el mundo y devuelve (distancia, fuente, parar_aqui) de cada una."""
    memoria = MemoriaMundo()
    salida: list[tuple[float | None, str | None, bool | None]] = []
    for m in muestras:
        mundo, memoria = actualizar(m, memoria, PERFIL)
        p = mundo.parada
        salida.append((p.dist_m, p.fuente, p.parar_aqui))
    return salida


def _cerca(t: float, v: float, d: float) -> Medidas:
    return Medidas(t, velocidad_ms=v, dist_parada_cabeza_m=d, parar_aqui=True, estacion="Botanic")


def test_al_parar_sin_distancia_se_estima_desde_la_ultima() -> None:
    """El juego quita la distancia y ``parar_aqui`` por debajo de ~0,1 m/s (NOTAS de la M3A)."""
    salida = _llegar(
        _cerca(0.0, 0.5, 1.0),
        _cerca(0.1, 0.12, 0.35),
        Medidas(0.2, velocidad_ms=0.05, embarque_ok=False),  # 0,005 m más
        Medidas(0.3, velocidad_ms=0.0, embarque_ok=False),
        Medidas(30.0, velocidad_ms=0.0, embarque_ok=False),  # parado mucho rato
    )
    assert salida[1] == (0.35, "cabeza", True)
    for dist, fuente, parar in salida[2:]:
        assert fuente == "estimada" and parar is True
        assert dist == pytest.approx(0.345)


def test_la_estimada_lleva_la_estacion() -> None:
    m = MemoriaMundo()
    _, m = actualizar(_cerca(0.0, 0.12, 0.35), m, PERFIL)
    mundo, _ = actualizar(Medidas(0.1, velocidad_ms=0.0), m, PERFIL)
    assert mundo.parada.estacion == "Botanic"


@pytest.mark.parametrize(
    "despues",
    [
        Medidas(0.2, velocidad_ms=0.0, embarque_ok=True),  # embarque hecho: no frenar al arrancar
        Medidas(0.2, velocidad_ms=1.5),  # ha arrancado
        Medidas(0.2, velocidad_ms=0.0, parar_aqui=False),  # el objetivo ya no es parar aquí
    ],
)
def test_se_olvida_la_parada(despues: Medidas) -> None:
    salida = _llegar(_cerca(0.0, 0.12, 0.35), despues, Medidas(0.3, velocidad_ms=0.0))
    assert salida[1][0] is None and salida[2][0] is None


def test_sin_velocidad_no_estima_pero_no_olvida() -> None:
    salida = _llegar(_cerca(0.0, 0.12, 0.35), Medidas(0.1), Medidas(0.2, velocidad_ms=0.0))
    assert salida[1][0] is None
    assert salida[2] == (0.35, "estimada", True)


def test_sin_parar_aqui_no_se_recuerda() -> None:
    pasar = Medidas(0.0, velocidad_ms=0.5, dist_parada_cabeza_m=3.0, parar_aqui=False)
    assert _llegar(pasar, Medidas(0.1, velocidad_ms=0.0))[1][0] is None


# ---------------------------------------------------------------- pausa del juego (Fase 5)


def _pausas(*muestras: Medidas) -> list[bool]:
    memoria = MemoriaMundo()
    salida: list[bool] = []
    for m in muestras:
        mundo, memoria = actualizar(m, memoria, PERFIL)
        salida.append(mundo.pausa)
    return salida


def _fisica(t: float, v: float, a: float, hora: str | None) -> Medidas:
    otros = {} if hora is None else {"hora": hora}
    return Medidas(t, velocidad_ms=v, aceleracion_ms2=a, otros=otros)


def test_la_pausa_real_de_la_primera_frenada() -> None:
    """Sesión 103235Z: la física se congela en el ciclo 19629; con tres ciclos iguales es pausa y la
    parada estimada no sigue contando (antes llegaba a 15 m «pasado» en 25 s)."""
    ruta = RAIZ_V3 / "trenes/m3a_mnr/tests/fixtures/pausa_20261206T103235Z.json"
    ciclos = json.loads(ruta.read_text(encoding="utf-8"))["ciclos"]
    memoria = MemoriaMundo()
    pausas: list[int] = []
    mundo = None
    for c in ciclos:
        mundo, memoria = actualizar(Medidas(**c["medidas"]), memoria, PERFIL)
        if mundo.pausa:
            pausas.append(c["seq"])
    assert pausas == list(range(19631, 19661))
    assert mundo is not None and mundo.parada.fuente == "estimada"
    assert mundo.parada.dist_m == pytest.approx(-0.23, abs=0.02)


def test_en_marcha_tres_ciclos_iguales_con_hora_es_pausa() -> None:
    h = "2019.12.05-06.43.37"
    salida = _pausas(*(_fisica(t / 10, 5.0, -0.1, h) for t in range(4)))
    assert salida == [False, False, True, True]


def test_parado_solo_con_la_hora_quieta() -> None:
    """Parado, la física se repite sin pausa: hace falta que la hora no avance."""
    corre = [_fisica(t / 10, 0.0, 0.0, f"06.43.{t // 10:02d}") for t in range(40)]
    assert not any(_pausas(*corre))
    quieta = [_fisica(t / 10, 0.0, 0.0, "06.43.37") for t in range(20)]
    salida = _pausas(*quieta)
    assert not any(salida[: int(HORA_PAUSA_S * 10)]) and all(salida[int(HORA_PAUSA_S * 10) + 1 :])


def test_sin_hora_nunca_es_pausa() -> None:
    """Simulador, tests y logs de V2 repiten la física sin estar en pausa."""
    assert not any(_pausas(*(_fisica(t / 10, 5.0, 0.0, None) for t in range(50))))


def test_con_la_fisica_cambiando_no_es_pausa_aunque_la_hora_no_avance() -> None:
    salida = _pausas(*(_fisica(t / 10, 5.0 - t / 100, -0.1, "06.43.37") for t in range(30)))
    assert not any(salida)


def test_la_pausa_acaba_al_moverse_la_fisica() -> None:
    h = "06.43.37"
    salida = _pausas(
        *[_fisica(t / 10, 5.0, -0.1, h) for t in range(5)], _fisica(0.5, 4.99, -0.1, h)
    )
    assert salida[-2:] == [True, False]


def test_en_pausa_la_deceleracion_no_cambia() -> None:
    memoria = MemoriaMundo()
    antes = None
    for t in range(3):
        mundo, memoria = actualizar(_fisica(t / 10, 5.0, -0.4, "h"), memoria, PERFIL)
        antes = mundo.tren.decel_ms2
    mundo, _ = actualizar(_fisica(2.0, 5.0, -0.4, "h"), memoria, PERFIL)
    assert mundo.pausa and mundo.tren.decel_ms2 == antes


# ------------------------------------------------------------------ carteles por delante (0013)


def _con_lista(t: float, lista: object, sig: float = 20.0, dist_cm: float = 50000.0) -> Medidas:
    v = {
        "Function.HUD_GetSpeed.Speed (ms)": 25.0,
        "DriverAid.Data.NextSpeedLimit": sig,
        "DriverAid.Data.DistanceToNextSpeedLimit": dist_cm,
        "HUD.Ruta.GanchoCarteles": lista,
    }
    return normalizar(t, v, CAMPOS)


def _cartel(v_ms: float, dist_cm: float) -> dict[str, float]:
    return {"v_ms": v_ms, "dist": dist_cm}


def test_normaliza_la_lista_de_carteles_y_quita_lo_que_no_vale() -> None:
    m = _con_lista(0, [_cartel(9, 90000), _cartel(20, 50000), {"v_ms": 5}, _cartel(0, 10), "x"])
    assert m.carteles == (CartelVisto(20, 500), CartelVisto(9, 900))
    assert _con_lista(0, {}).carteles == ()  # la lista vacía de Lua
    assert _con_lista(0, None).carteles is None


def test_la_lista_se_pone_a_la_distancia_del_cartel_siguiente() -> None:
    """Llega una muestra tarde: 4 m menos en el siguiente son 4 m menos en todos."""
    m = _con_lista(0, [_cartel(20, 50400), _cartel(9, 90400)])
    mundo, _ = actualizar(m, MemoriaMundo(), PerfilMundo())
    assert [(c.v_ms, pytest.approx(c.dist_m)) for c in mundo.via.carteles] == [(20, 500), (9, 900)]


def test_recuerda_un_cartel_que_el_juego_pierde_y_lo_olvida_a_los_10_s() -> None:
    memoria = MemoriaMundo()
    dist: dict[float, list[float]] = {}
    for i in range(130):
        t = i / 10
        lista = [_cartel(20, 50000), _cartel(9, 90000 - 250 * i)]
        m = _con_lista(t, lista if i == 0 else lista[:1])
        mundo, memoria = actualizar(m, memoria, PerfilMundo())
        dist[t] = [c.dist_m for c in mundo.via.carteles if c.v_ms == 9]
    assert dist[8.0] == [pytest.approx(900 - 25 * 8)]
    assert dist[10.5] == []


def test_el_cartel_que_se_pasa_no_se_recuerda() -> None:
    _, memoria = actualizar(
        _con_lista(0, [_cartel(20, 200)], 20, 200), MemoriaMundo(), PerfilMundo()
    )
    mundo, _ = actualizar(_con_lista(0.1, {}, 30, 90000), memoria, PerfilMundo())
    assert mundo.via.carteles == ()


# ------------------------------------------------- el cartel del juego que no se mueve (sesión 26)


def _quieto(lista: object, n: int) -> EstadoMundo:
    """La sesión 20261220T165348Z: 45 mph siempre a 203,36 m con el tren en marcha."""
    memoria = MemoriaMundo()
    mundo = None
    for i in range(n):
        m = _con_lista(i / 10, lista, 20.1168, 20336.0)
        mundo, memoria = actualizar(m, memoria, PerfilMundo())
    assert mundo is not None
    return mundo


def test_un_cartel_que_no_se_acerca_al_avanzar_no_vale() -> None:
    assert _quieto(None, 4).via.limite_siguiente_ms == 20.1168  # 7,5 m: aún no se sabe
    via = _quieto(None, 10).via
    assert (via.limite_siguiente_ms, via.dist_limite_m) == (None, None)


def test_con_el_cartel_del_juego_quieto_vale_el_de_la_lista() -> None:
    via = _quieto([_cartel(20.1168, 450400)], 10).via
    assert via.limite_siguiente_ms == 20.1168
    assert via.dist_limite_m == pytest.approx(4504)


def test_parado_el_cartel_del_juego_vale_aunque_no_cambie() -> None:
    memoria = MemoriaMundo()
    for i in range(100):
        m = dataclasses.replace(_con_lista(i / 10, None), velocidad_ms=0.0)
        mundo, memoria = actualizar(m, memoria, PerfilMundo())
        assert mundo.via.limite_siguiente_ms == 20.0


def test_el_cartel_del_juego_vuelve_a_valer_en_cuanto_se_mueve() -> None:
    memoria = MemoriaMundo()
    for i in range(10):
        _, memoria = actualizar(_con_lista(i / 10, None), memoria, PerfilMundo())
    mundo, _ = actualizar(_con_lista(1.0, None, 20.0, 49750), memoria, PerfilMundo())
    assert mundo.via.dist_limite_m == pytest.approx(497.5)


def test_normaliza_la_lista_de_semaforos() -> None:
    v = {"HUD.Ruta.GanchoSemaforos": [{"aspecto": 2, "dist": 90000}, {"aspecto": 0, "dist": 100}]}
    assert normalizar(0, v, CAMPOS).semaforos == (SemaforoVisto(0, 1), SemaforoVisto(2, 900))
