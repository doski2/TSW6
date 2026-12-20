"""``nucleo.paso()``: las etapas juntas con la M3A, la confirmación de la orden y la traza."""

import json
import math
from collections.abc import Mapping

import pytest

from autopiloto.adaptadores.mod.contrato import Ciclo, EjeOrden, EstadoOrden
from autopiloto.adaptadores.mod.lectura import lectura_de
from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.montaje import montar
from autopiloto.nucleo.envio import (
    CICLOS_CONFIRMAR,
    REINTENTOS,
    Envio,
    EstadoEnvio,
    RespuestaOrden,
    enviar,
)
from autopiloto.nucleo.paso import Lectura, MemoriaNucleo, paso
from autopiloto.nucleo.tipos import Modo, Orden
from autopiloto.nucleo.traza import Traza, a_json, linea

PIEZAS = montar(cargar("m3a_mnr"), cargar_muescas("m3a_mnr"))
CAMPOS = {k: v for k, v in PIEZAS.campos.items() if isinstance(v, str)}


def _valores(genericos: Mapping[str, float]) -> dict[str, object]:
    """Por nombre genérico → por nombre canónico (lo que manda el mod)."""
    return {CAMPOS[k]: v for k, v in genericos.items()}


def _vuelta(
    memoria: MemoriaNucleo,
    seq: int,
    genericos: Mapping[str, float],
    respuesta: RespuestaOrden | None = None,
) -> tuple[MemoriaNucleo, Orden, Traza]:
    return paso(memoria, Lectura(seq, seq * 0.1, _valores(genericos), {}, respuesta), PIEZAS)


EN_MARCHA = {"velocidad_ms": 20.0, "aceleracion_ms2": 0.0, "limite_ms": 26.8, "mando_freno": 0.72}


def test_montar_la_m3a() -> None:
    assert [p.nombre for p in PIEZAS.politicas] == ["cartel", "zona", "anden", "atc"]
    assert type(PIEZAS.mando).__name__ == "MandoCurva"


def test_sin_nada_que_frenar_no_toca_la_palanca() -> None:
    _, orden, traza = _vuelta(MemoriaNucleo(), 1, EN_MARCHA)
    assert traza.decision.modo is Modo.LIBRE
    assert dict(orden.ejes) == {} and traza.envio is EstadoEnvio.NADA


def test_la_orden_se_confirma_cuando_lo_leido_coincide() -> None:
    cartel = {**EN_MARCHA, "limite_siguiente_ms": 10.0, "dist_limite_cm": 30000}
    memoria, orden, traza = _vuelta(MemoriaNucleo(), 1, EN_MARCHA)
    estados: list[EstadoEnvio] = []
    for seq in range(2, 8):
        ok = RespuestaOrden(orden.id, "aplicada", {"freno": orden.ejes.get("freno", 0.72)})
        cartel["dist_limite_cm"] -= 1  # quieta del todo sería un cartel falso
        memoria, orden, traza = _vuelta(memoria, seq, cartel, ok)
        estados.append(traza.envio)
    assert estados[0] is EstadoEnvio.NUEVA and estados[-1] is EstadoEnvio.CONFIRMADA


def test_cartel_cerca_frena_y_la_palanca_baja_con_ritmo() -> None:
    cartel = {**EN_MARCHA, "limite_siguiente_ms": 10.0, "dist_limite_cm": 30000}
    memoria, _, _ = _vuelta(MemoriaNucleo(), 1, EN_MARCHA)  # en marcha, palanca en 0,72
    posiciones: list[float] = []
    orden = Orden()
    for seq in range(2, 7):
        memoria, orden, traza = _vuelta(memoria, seq, cartel)
        assert traza.decision.modo is Modo.FRENAR
        posiciones.append(orden.ejes["freno"])
    assert posiciones[:2] == pytest.approx([0.62, 0.52])  # 1,0/s × 0,1 s por ciclo
    assert 0.45 < posiciones[-1] < 0.52 and orden.id == len(set(posiciones))


def test_sin_velocidad_no_manda_nada() -> None:
    memoria, orden, traza = _vuelta(MemoriaNucleo(), 1, {"limite_ms": 26.8})
    assert traza.decision.modo is Modo.SIN_DATOS and dict(orden.ejes) == {}
    assert traza.envio is EstadoEnvio.NADA and memoria.envio.id == 0


def test_acses_frenando_cede() -> None:
    acses = {**EN_MARCHA, "demanda_freno": -4.0}
    _, orden, traza = _vuelta(MemoriaNucleo(), 1, acses)
    assert traza.decision.modo is Modo.CEDER and dict(orden.ejes) == {}


# ------------------------------------------------------------------ confirmación


def test_reenvia_si_no_se_confirma_y_al_final_deja_de_conducir() -> None:
    ejes = {"freno": 0.45}
    envio, estado, _ = enviar(ejes, None, Envio())
    assert (envio.id, estado) == (1, EstadoEnvio.NUEVA)
    vistos: list[EstadoEnvio] = []
    motivo = ""
    for _ in range((CICLOS_CONFIRMAR) * (REINTENTOS + 1)):
        envio, estado, motivo = enviar(ejes, None, envio)
        vistos.append(estado)
    assert vistos.count(EstadoEnvio.REENVIADA) == REINTENTOS
    assert estado is EstadoEnvio.PERDIDA and "sin confirmar" in motivo
    assert envio.id == 1 + REINTENTOS
    assert enviar({"freno": 0.3}, None, envio)[1] is EstadoEnvio.PERDIDA


def test_rechazada_reenvia_y_otro_id_no_confirma() -> None:
    ejes = {"freno": 0.45}
    envio, _, _ = enviar(ejes, None, Envio())
    vieja = RespuestaOrden(0, "aplicada", {"freno": 0.45})
    assert enviar(ejes, vieja, envio)[1] is EstadoEnvio.ESPERA
    mal = RespuestaOrden(1, "rechazada", {}, "fuera de rango")
    envio, estado, motivo = enviar(ejes, mal, envio)
    assert (envio.id, estado) == (2, EstadoEnvio.REENVIADA) and "fuera de rango" in motivo


def test_leido_lejos_de_lo_pedido_no_confirma() -> None:
    envio, _, _ = enviar({"freno": 0.45}, None, Envio())
    parada = RespuestaOrden(1, "aplicada", {"freno": 0.64})  # una muesca la paró
    assert enviar({"freno": 0.45}, parada, envio)[1] is EstadoEnvio.ESPERA


def test_al_soltar_manda_una_vez_la_orden_suelto_y_se_confirma() -> None:
    envio, _, _ = enviar({"freno": 0.72}, None, Envio())
    envio, estado, _ = enviar({}, None, envio)
    assert (envio.id, estado, dict(envio.ejes)) == (2, EstadoEnvio.SUELTA, {})
    envio, estado, _ = enviar({}, RespuestaOrden(2, "aplicada"), envio)
    assert (envio.id, estado) == (2, EstadoEnvio.CONFIRMADA)
    assert enviar({}, None, Envio())[1] is EstadoEnvio.NADA  # id 0: nada que pedir


def test_en_el_paso_tras_frenar_y_soltar_sale_el_suelto() -> None:
    cartel = {**EN_MARCHA, "limite_siguiente_ms": 10.0, "dist_limite_cm": 30000}
    memoria, orden, _ = _vuelta(MemoriaNucleo(), 1, cartel)
    estados: list[EstadoEnvio] = []
    for seq in range(2, 15):
        memoria, orden, traza = _vuelta(memoria, seq, EN_MARCHA)  # el cartel ya no está
        estados.append(traza.envio)
    assert EstadoEnvio.SUELTA in estados and dict(orden.ejes) == {}


def test_orden_perdida_en_el_paso_no_lleva_ejes() -> None:
    perdida = MemoriaNucleo(envio=Envio(3, {"freno": 0.72}, perdida=True))
    _, orden, traza = _vuelta(perdida, 1, EN_MARCHA)
    assert traza.envio is EstadoEnvio.PERDIDA and dict(orden.ejes) == {} and orden.id == 3


# ------------------------------------------------------------------ adaptador y traza


def test_lectura_desde_el_ciclo_del_mod() -> None:
    estado = EstadoOrden(7, "aplicada", {"freno": EjeOrden(0.45, 0.4501, 2)})
    ciclo = Ciclo(5, 1.5, 1, {"a": 1}, {"b": "ausente"}, orden=estado)
    lec = lectura_de(ciclo)
    assert (lec.seq, lec.t_s, dict(lec.valores), dict(lec.fallos)) == (
        5,
        1.5,
        {"a": 1},
        {"b": "ausente"},
    )
    assert lec.orden == RespuestaOrden(7, "aplicada", {"freno": 0.4501}, None)


def test_la_traza_es_json() -> None:
    cartel = {**EN_MARCHA, "limite_siguiente_ms": 10.0, "dist_limite_cm": 1000}
    _, _, traza = _vuelta(MemoriaNucleo(), 1, cartel)
    d = linea(traza)
    texto = json.dumps(d, allow_nan=False)
    assert d["version"] == 1 and json.loads(texto)["decision"]["modo"] == traza.decision.modo.value
    assert a_json(math.inf) == "inf" and a_json(frozenset({"b", "a"})) == ["a", "b"]


# ---------------------------------------------------------------- pausa del juego


def _con_hora(seq: int, v: float, hora: str, respuesta: RespuestaOrden | None) -> Lectura:
    valores: dict[str, object] = _valores(
        {"velocidad_ms": v, "aceleracion_ms2": -0.3, "limite_ms": 26.8, "mando_freno": 0.45}
    )
    valores[CAMPOS["hora"]] = hora
    valores[CAMPOS["dist_parada_cabeza_m"]] = 60.0
    valores[CAMPOS["dist_parada_m"]] = 60.0
    valores[CAMPOS["parar_aqui"]] = True
    return Lectura(seq, seq * 0.1, valores, {}, respuesta)


def test_en_pausa_no_se_decide_nada_y_la_orden_sigue() -> None:
    """Frenando hacia el andén, el juego se pausa: la orden se queda y no cambia ninguna memoria
    salvo la del mundo; al volver la física, se decide otra vez."""
    memoria = MemoriaNucleo()
    orden = Orden()
    hecha: RespuestaOrden | None = None
    modos: list[Modo] = []
    for seq, v in ((1, 8.0), (2, 7.9), (3, 7.8), (4, 7.8)):  # el 3 y el 4, ya iguales
        memoria, orden, traza = paso(memoria, _con_hora(seq, v, "06.43.37", hecha), PIEZAS)
        hecha = RespuestaOrden(orden.id, "aplicada", dict(orden.ejes))
        modos.append(traza.decision.modo)
    assert modos == [Modo.FRENAR] * 4 and orden.ejes
    pedida, antes = dict(orden.ejes), memoria
    for seq in (5, 6, 7):
        memoria, orden, traza = paso(memoria, _con_hora(seq, 7.8, "06.43.37", hecha), PIEZAS)
        assert traza.decision.modo is Modo.PAUSA and traza.propuestas == ()
        assert dict(orden.ejes) == pedida and orden.id == antes.envio.id
    assert traza.envio is EstadoEnvio.CONFIRMADA
    assert (memoria.arbitro, memoria.mando, memoria.jugador) == (
        antes.arbitro,
        antes.mando,
        antes.jugador,
    )
    memoria, orden, traza = paso(memoria, _con_hora(8, 7.7, "06.43.37", hecha), PIEZAS)
    assert traza.decision.modo is Modo.FRENAR
