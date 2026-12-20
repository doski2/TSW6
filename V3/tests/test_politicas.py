"""Políticas cartel, zona y andén (arquitectura.md § 3.3), solas y con el árbitro."""

from typing import Any

import pytest

from autopiloto.config.carga import cargar
from autopiloto.nucleo.arbitro import MemoriaArbitro, PerfilArbitro, a_necesaria, decidir
from autopiloto.nucleo.medidas import CartelVisto, Medidas
from autopiloto.nucleo.mundo import EstadoMundo, MemoriaMundo, PerfilMundo, actualizar
from autopiloto.nucleo.tipos import Modo, Seguridad
from autopiloto.politicas import construir
from autopiloto.politicas.anden import Anden
from autopiloto.politicas.atc import PoliticaAtc
from autopiloto.politicas.cartel import Cartel
from autopiloto.politicas.zona import Zona

CONFIG = cargar("m3a_mnr")
CARTEL, ZONA, ANDEN = Cartel.de_config(CONFIG), Zona.de_config(CONFIG), Anden.de_config(CONFIG)


def _mundo(**medidas: object) -> EstadoMundo:
    m = Medidas(t_s=0.0, **medidas)  # type: ignore[arg-type]
    return actualizar(m, MemoriaMundo(), PerfilMundo())[0]


def test_construir_da_las_cuatro_con_los_margenes_por_defecto() -> None:
    assert [p.nombre for p in construir(CONFIG)] == ["cartel", "zona", "anden", "atc"]
    assert (CARTEL.margen_ms, CARTEL.margen_m) == (0.447, 10.0)
    assert (ZONA.margen_ms, ZONA.a_ms2) == (0.22, 0.447)
    assert (ANDEN.margen_m, ANDEN.retener_m) == (1.0, 10.0)


# ------------------------------------------------------------------ cartel


def test_cartel_llega_al_limite_siguiente_menos_el_margen() -> None:
    p = CARTEL.proponer(_mundo(limite_ms=26.8, limite_siguiente_ms=17.9, dist_limite_m=800))
    (o,) = p.objetivos
    assert (o.v_obj_ms, o.distancia_m, o.margen_m) == pytest.approx((17.9 - 0.447, 800, 10))
    assert o.holgura_ms == pytest.approx(0.447)


@pytest.mark.parametrize(("v", "mantener"), [(18.0, False), (17.9, True), (17.6, True)])
def test_cartel_ya_en_su_limite_alarga_la_frenada_pero_no_la_empieza(
    v: float, mantener: bool
) -> None:
    mundo = _mundo(velocidad_ms=v, limite_ms=26.8, limite_siguiente_ms=17.9, dist_limite_m=18)
    (o,) = CARTEL.proponer(mundo).objetivos
    assert o.mantener is mantener


def test_cartel_un_objetivo_por_cada_uno_que_baja_mas() -> None:
    lista = [(17.9, 800), (25.0, 900), (20.0, 950), (8.9, 1000), (8.9, 1100)]
    mundo = _mundo(
        limite_ms=26.8,
        limite_siguiente_ms=17.9,
        dist_limite_m=800,
        carteles=tuple(CartelVisto(v, d) for v, d in lista),
    )
    objetivos = CARTEL.proponer(mundo).objetivos
    assert [(o.v_obj_ms + o.holgura_ms, o.distancia_m) for o in objetivos] == [
        pytest.approx((17.9, 800)),
        pytest.approx((8.9, 1000)),
    ]


def test_cartel_detras_de_uno_que_sube_tambien_cuenta() -> None:
    lista = (CartelVisto(30.0, 300), CartelVisto(8.9, 400))
    mundo = _mundo(limite_ms=20.0, limite_siguiente_ms=30.0, dist_limite_m=300, carteles=lista)
    (o,) = CARTEL.proponer(mundo).objetivos
    assert o.distancia_m == 400


def test_cartel_que_sube_o_sin_datos_no_propone() -> None:
    p = CARTEL.proponer(_mundo(limite_ms=17.9, limite_siguiente_ms=26.8, dist_limite_m=800))
    assert p.objetivos == () and p.nota == "el límite siguiente no baja"
    p = CARTEL.proponer(_mundo(limite_ms=26.8))
    assert p.objetivos == () and p.nota == "faltan dist_limite_m, limite_siguiente_ms"


def test_cartel_con_limite_siguiente_0_no_es_un_cartel() -> None:
    """El juego da 0 y 0 m cuando no sabe cuál es el siguiente (parado al cargar el tren)."""
    p = CARTEL.proponer(_mundo(limite_ms=4.47, limite_siguiente_ms=0.0, dist_limite_m=0.0))
    assert p.objetivos == () and p.nota == "sin cartel siguiente (el juego da 0)"


# ------------------------------------------------------------------ zona


def test_zona_pide_volver_al_limite_con_la_deceleracion_de_confort() -> None:
    (o,) = ZONA.proponer(_mundo(limite_ms=20, velocidad_ms=22)).objetivos
    assert o.v_obj_ms == 20
    assert not o.mantener
    for retardo in (1.45, 0.9):  # suelto y ya frenando: pide lo mismo (sesión 224017Z)
        assert a_necesaria(22, o, retardo) == pytest.approx(0.447)


def test_zona_dentro_del_margen_solo_mantiene_y_en_el_limite_no_propone() -> None:
    (o,) = ZONA.proponer(_mundo(limite_ms=20, velocidad_ms=20.2)).objetivos
    assert o.mantener
    p = ZONA.proponer(_mundo(limite_ms=20, velocidad_ms=20.0))
    assert p.objetivos == () and p.nota == "dentro del límite"


def test_zona_sin_velocidad_no_propone() -> None:
    assert ZONA.proponer(_mundo(limite_ms=20)).nota == "faltan velocidad_ms"


# ------------------------------------------------------------------ andén


def test_anden_frena_para_parar_en_el_punto() -> None:
    m = _mundo(velocidad_ms=15, parar_aqui=True, dist_parada_m=400, estacion="Scarsdale")
    (o,) = ANDEN.proponer(m).objetivos
    assert (o.v_obj_ms, o.distancia_m, o.margen_m, o.retener) == (0.0, 400, 1.0, False)
    assert o.motivo == "Scarsdale a 400 m (lejos)"


def test_anden_no_propone_si_no_hay_que_parar() -> None:
    p = ANDEN.proponer(_mundo(velocidad_ms=15, parar_aqui=False, dist_parada_m=400))
    assert p.objetivos == () and p.nota == "el objetivo no es parar aquí"


@pytest.mark.parametrize("dist", [3.0, 0.0, -4.0])
def test_anden_retiene_parado_cerca_o_pasado_hasta_el_embarque(dist: float) -> None:
    m = _mundo(velocidad_ms=0.0, parar_aqui=True, dist_parada_m=dist, dist_parada_cabeza_m=dist)
    (o,) = ANDEN.proponer(m).objetivos
    assert o.retener
    hecho = _mundo(velocidad_ms=0.0, parar_aqui=True, dist_parada_cabeza_m=dist, embarque_ok=True)
    assert ANDEN.proponer(hecho).objetivos == ()


def test_anden_parado_lejos_del_punto_no_retiene() -> None:
    m = _mundo(velocidad_ms=0.0, parar_aqui=True, dist_parada_m=60)
    (o,) = ANDEN.proponer(m).objetivos
    assert not o.retener


# ------------------------------------------------------------------ ATC

ATC = PoliticaAtc.de_config(CONFIG)


def _atc(v: float, limite: float = 20.0, exceso: bool = True, **medidas: object) -> EstadoMundo:
    otros = {"atc_limite_ms": limite, "atc_exceso": exceso}
    return _mundo(velocidad_ms=v, otros=otros, **medidas)


def test_atc_sin_exceso_mantiene_la_velocidad_de_la_cabina() -> None:
    assert ATC.proponer(_atc(20.0, exceso=False)).objetivos == ()
    (o,) = ATC.proponer(_atc(20.1, exceso=False)).objetivos
    assert o.mantener  # dentro del margen: alarga la frenada, no la empieza
    (o,) = ATC.proponer(_atc(20.3, exceso=False)).objetivos
    assert (o.v_obj_ms, o.a_ms2, o.mantener) == (20.0, pytest.approx(0.447), False)
    sin_cabina = _mundo(velocidad_ms=20.3, otros={"atc_limite_ms": -1.0, "atc_exceso": False})
    assert ATC.proponer(sin_cabina).objetivos == ()


def test_atc_con_exceso_apunta_por_debajo() -> None:
    assert ATC.proponer(_mundo(velocidad_ms=25)).nota == "faltan atc_exceso, atc_limite_ms"
    (o,) = ATC.proponer(_atc(20.5)).objetivos
    assert o.v_obj_ms == pytest.approx(20 - 0.894) and o.a_ms2 == pytest.approx(0.447)


def test_atc_frena_mas_cuanto_mas_exceso_sin_pasar_del_maximo() -> None:
    a = [ATC.proponer(_atc(v)).objetivos[0].a_ms2 or 0.0 for v in (20.5, 22.5, 27.0)]
    assert a == sorted(a) and a[0] < a[1] < a[2] == pytest.approx(0.91)


def test_atc_y_anden_gana_el_que_mas_frena_y_al_corregir_sigue_el_anden() -> None:
    perfil, politicas = PerfilArbitro.de_config(CONFIG), construir(CONFIG)
    anden: dict[str, Any] = {"parar_aqui": True, "dist_parada_m": 380.0}

    def decide(mundo: EstadoMundo, frenando: bool) -> tuple[Modo, str]:
        propuestas = [p.proponer(mundo) for p in politicas]
        assert mundo.tren.v_ms is not None
        memoria = MemoriaArbitro(frenando)
        d, _ = decidir(mundo.tren.v_ms, propuestas, Seguridad(), perfil, memoria)
        return d.modo, "" if d.ganador is None else d.ganador.objetivo.politica

    assert decide(_atc(22.0, 18.0, **anden), False) == (Modo.FRENAR, "atc")
    assert decide(_atc(17.4, 18.0, exceso=False, **anden), True) == (Modo.FRENAR, "anden")
    assert decide(_atc(17.4, 18.0, exceso=False), True)[0] is Modo.LIBRE


# ------------------------------------------------------------------ con el árbitro

PERFIL = PerfilArbitro.de_config(CONFIG)
POLITICAS = construir(CONFIG)


def _decidir(mundo: EstadoMundo, frenando: bool = False, cedida: bool = False) -> Modo:
    assert mundo.tren.v_ms is not None
    propuestas = [p.proponer(mundo) for p in POLITICAS]
    memoria = MemoriaArbitro(frenando)
    d, _ = decidir(mundo.tren.v_ms, propuestas, Seguridad(), PERFIL, memoria, cedida=cedida)
    return d.modo


def test_acercandose_a_un_cartel_vigila_y_luego_frena() -> None:
    base = {"velocidad_ms": 26.0, "limite_ms": 26.8, "limite_siguiente_ms": 17.9}
    assert _decidir(_mundo(**base, dist_limite_m=2000)) is Modo.VIGILAR
    assert _decidir(_mundo(**base, dist_limite_m=300)) is Modo.FRENAR


def test_parado_en_el_anden_retiene_y_con_el_embarque_suelta() -> None:
    base = {"velocidad_ms": 0.0, "limite_ms": 13.4, "parar_aqui": True, "dist_parada_cabeza_m": 2.0}
    assert _decidir(_mundo(**base)) is Modo.PARADO
    assert _decidir(_mundo(**base, embarque_ok=True)) is Modo.LIBRE


def test_pasado_de_velocidad_en_la_zona_frena_en_cuanto_sale_del_margen() -> None:
    assert _decidir(_mundo(velocidad_ms=20.2, limite_ms=20.0)) is Modo.LIBRE
    assert _decidir(_mundo(velocidad_ms=20.3, limite_ms=20.0)) is Modo.FRENAR
    assert _decidir(_mundo(velocidad_ms=24.0, limite_ms=20.0)) is Modo.FRENAR


def test_la_zona_ya_frenando_sigue_hasta_el_limite_salvo_si_la_lleva_el_jugador() -> None:
    dentro = _mundo(velocidad_ms=20.1, limite_ms=20.0)
    assert _decidir(dentro, frenando=True) is Modo.FRENAR
    assert _decidir(dentro, frenando=True, cedida=True) is Modo.LIBRE
    assert _decidir(_mundo(velocidad_ms=20.0, limite_ms=20.0), frenando=True) is Modo.LIBRE
