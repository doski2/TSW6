"""Fase 5, paso 4: el jugador toma la palanca (contrato 3.2, ``antes``) y V3 le cede la frenada."""

from collections.abc import Mapping

import pytest

from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.montaje import montar
from autopiloto.nucleo.envio import EstadoEnvio, RespuestaOrden
from autopiloto.nucleo.jugador import MemoriaJugador, Tomada, ceder_al_jugador, movida
from autopiloto.nucleo.paso import Lectura, MemoriaNucleo, paso
from autopiloto.nucleo.tipos import Decision, Evaluado, Modo, Objetivo, Orden

PIEZAS = montar(cargar("m3a_mnr"), cargar_muescas("m3a_mnr"))
CAMPOS = {k: v for k, v in PIEZAS.campos.items() if isinstance(v, str)}


def _r(leido: float, antes: float | None = None, id_orden: int = 1) -> RespuestaOrden:
    return RespuestaOrden(
        id_orden, "aplicada", {"freno": leido}, None, {} if antes is None else {"freno": antes}
    )


# ---------------------------------------------------------------- detectar


@pytest.mark.parametrize(
    ("antes", "pedido", "previo_pedido", "esperado"),
    [
        (0.50, 0.50, None, None),  # quieta
        (0.505, 0.50, None, None),  # ruido
        (0.47, 0.45, None, None),  # la palanca acabando de bajar hacia lo pedido
        (0.47, 0.40, 0.45, None),  # acabando la orden anterior, la nueva va más allá
        (0.60, 0.45, None, ("freno", 0.60)),  # al revés de lo pedido: el jugador
        (0.40, 0.45, None, ("freno", 0.40)),  # se pasa de lo pedido: el jugador
        (0.90, 0.45, None, ("freno", 0.90)),  # a tracción
    ],
)
def test_movida(
    antes: float, pedido: float, previo_pedido: float | None, esperado: tuple[str, float] | None
) -> None:
    previos = {} if previo_pedido is None else {"freno": previo_pedido}
    assert movida(_r(pedido, antes), {"freno": pedido}, {"freno": 0.50}, previos) == esperado


def test_sin_antes_sin_lectura_previa_o_sin_pedir_no_hay_jugador() -> None:
    pedidos, previos = {"freno": 0.45}, {"freno": 0.50}
    assert movida(None, pedidos, previos) is None
    assert movida(_r(0.45), pedidos, previos) is None  # mod 3.1: no trae «antes»
    assert movida(_r(0.45, 0.9), pedidos, {}) is None  # tras un «suelto» no hay lectura previa
    assert movida(_r(0.45, 0.9), {}, previos) is None  # la palanca ya es del jugador


# ---------------------------------------------------------------- ceder


def _decision(modo: Modo, *evaluados: tuple[str, float, float]) -> Decision:
    ev = tuple(Evaluado(Objetivo(p, v, 300.0), a) for p, v, a in evaluados)
    return Decision(modo, 0.5 if modo is Modo.FRENAR else 0.0, "x", ev[0] if ev else None, ev)


def test_toma_cede_mientras_dura_su_frenada_y_devuelve() -> None:
    frenar = _decision(Modo.FRENAR, ("cartel", 10.0, 0.5), ("anden", 0.0, 0.1))
    m = MemoriaJugador({"freno": 0.50})
    d, m, aviso = ceder_al_jugador(frenar, _r(0.45, 0.60), {"freno": 0.45}, m)
    assert d.modo is Modo.CEDER and d.a_pedida_ms2 is None
    assert aviso.startswith("toma:") and m.tomada == Tomada("cartel", 10.0, "freno", 0.60)
    # sigue el mismo cartel: cede aunque ya no haya ejes pedidos
    d, m, aviso = ceder_al_jugador(frenar, None, {}, m)
    assert d.modo is Modo.CEDER and aviso == ""
    # el cartel ya no pide nada (pasado o por debajo); el andén lejano no la retiene
    vigilar = _decision(Modo.VIGILAR, ("cartel", 10.0, 0.0), ("anden", 0.0, 0.1))
    d, m, aviso = ceder_al_jugador(vigilar, None, {}, m)
    assert d is vigilar and m.tomada is None and aviso.startswith("devuelve:")


def test_otro_cartel_con_otra_velocidad_ya_es_de_v3() -> None:
    m = MemoriaJugador(tomada=Tomada("cartel", 10.0, "freno", 0.6))
    otro = _decision(Modo.FRENAR, ("cartel", 15.0, 0.5))
    d, m, _ = ceder_al_jugador(otro, None, {}, m)
    assert d.modo is Modo.FRENAR and m.tomada is None


def test_en_el_anden_cede_hasta_que_deja_de_retener() -> None:
    retener = Decision(
        Modo.PARADO,
        0.4,
        "retener",
        None,
        (Evaluado(Objetivo("anden", 0.0, 0.0, retener=True), 0.0),),
    )
    m = MemoriaJugador(tomada=Tomada("anden", 0.0, "freno", 0.5))
    d, m, _ = ceder_al_jugador(retener, None, {}, m)
    assert d.modo is Modo.CEDER
    libre = _decision(Modo.LIBRE)
    d, m, aviso = ceder_al_jugador(libre, None, {}, m)  # embarque hecho
    assert d.modo is Modo.LIBRE and aviso.startswith("devuelve:")


def test_si_v3_estaba_soltando_no_hay_frenada_que_tomar() -> None:
    """Con el andén lejos, tomarla como suya haría que V3 no frenase hasta pasar ese andén."""
    vigilar = _decision(Modo.VIGILAR, ("anden", 0.0, 0.01))
    memoria = MemoriaJugador({"freno": 0.64}, {"freno": 0.72})
    d, m, aviso = ceder_al_jugador(vigilar, _r(0.55, 0.55), {"freno": 0.72}, memoria)
    assert d.modo is Modo.CEDER and m.tomada is None and aviso == ""


def test_sin_objetivo_al_tomarla_vuelve_cuando_no_hay_que_frenar() -> None:
    m = MemoriaJugador(tomada=Tomada(None, None, "freno", 0.9))
    d, m, _ = ceder_al_jugador(_decision(Modo.LIBRE), None, {}, m)
    assert d.modo is Modo.LIBRE and m.tomada is None


# ---------------------------------------------------------------- con paso() y la M3A


def _lectura(seq: int, palanca: float, respuesta: RespuestaOrden | None) -> Lectura:
    gen: Mapping[str, object] = {
        "velocidad_ms": 20.0,
        "aceleracion_ms2": -0.3,
        "limite_ms": 26.8,
        "limite_siguiente_ms": 10.0,
        "dist_limite_cm": 30000 - seq * 200,
        "mando_freno": palanca,
    }
    return Lectura(seq, seq * 0.1, {CAMPOS[k]: v for k, v in gen.items()}, {}, respuesta)


def test_paso_cede_y_suelta_cuando_el_jugador_mueve_la_palanca() -> None:
    memoria, palanca, respuesta = MemoriaNucleo(), 0.72, None
    orden, modo = Orden(), None
    for seq in range(1, 30):  # V3 frena hacia el cartel; el mod obedece
        memoria, orden, traza = paso(memoria, _lectura(seq, palanca, respuesta), PIEZAS)
        antes = palanca
        palanca = orden.ejes.get("freno", palanca)
        respuesta = RespuestaOrden(orden.id, "aplicada", {"freno": palanca}, None, {"freno": antes})
        modo = traza.decision.modo
        assert modo is not Modo.CEDER
    assert palanca < 0.72 and modo is Modo.FRENAR
    # el jugador la lleva a 0,45 entre dos ciclos; el mod escribe aún la orden de V3 encima
    respuesta = RespuestaOrden(orden.id, "aplicada", {"freno": palanca}, None, {"freno": 0.45})
    memoria, orden, traza = paso(memoria, _lectura(30, palanca, respuesta), PIEZAS)
    assert traza.decision.modo is Modo.CEDER and traza.jugador.startswith("toma:")
    assert dict(orden.ejes) == {} and traza.envio is EstadoEnvio.SUELTA
    respuesta = RespuestaOrden(orden.id, "aplicada", {}, None, {})
    for seq in range(31, 40):  # el jugador frena; V3 no vuelve a escribir
        memoria, orden, traza = paso(memoria, _lectura(seq, 0.45, respuesta), PIEZAS)
        assert traza.decision.modo is Modo.CEDER and dict(orden.ejes) == {}
