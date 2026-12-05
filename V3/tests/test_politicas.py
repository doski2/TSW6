"""Políticas cartel, zona y andén (arquitectura.md § 3.3), solas y con el árbitro."""

import pytest

from autopiloto.config.carga import cargar
from autopiloto.nucleo.arbitro import MemoriaArbitro, PerfilArbitro, decidir
from autopiloto.nucleo.medidas import Medidas
from autopiloto.nucleo.mundo import EstadoMundo, MemoriaMundo, PerfilMundo, actualizar
from autopiloto.nucleo.tipos import Modo, Seguridad
from autopiloto.politicas import construir
from autopiloto.politicas.anden import Anden
from autopiloto.politicas.cartel import Cartel
from autopiloto.politicas.zona import Zona

CONFIG = cargar("m3a_mnr")
CARTEL, ZONA, ANDEN = Cartel.de_config(CONFIG), Zona.de_config(CONFIG), Anden.de_config(CONFIG)


def _mundo(**medidas: object) -> EstadoMundo:
    m = Medidas(t_s=0.0, **medidas)  # type: ignore[arg-type]
    return actualizar(m, MemoriaMundo(), PerfilMundo())[0]


def test_construir_da_las_tres_con_los_margenes_por_defecto() -> None:
    assert [p.nombre for p in construir(CONFIG)] == ["cartel", "zona", "anden"]
    assert (CARTEL.margen_ms, CARTEL.margen_m) == (0.447, 10.0)
    assert (ZONA.margen_ms, ZONA.horizonte_s) == (0.22, 4.0)
    assert (ANDEN.margen_m, ANDEN.retener_m) == (1.0, 10.0)


# ------------------------------------------------------------------ cartel


def test_cartel_llega_al_limite_siguiente_menos_el_margen() -> None:
    p = CARTEL.proponer(_mundo(limite_ms=26.8, limite_siguiente_ms=17.9, dist_limite_m=800))
    (o,) = p.objetivos
    assert (o.v_obj_ms, o.distancia_m, o.margen_m) == pytest.approx((17.9 - 0.447, 800, 10))


def test_cartel_que_sube_o_sin_datos_no_propone() -> None:
    p = CARTEL.proponer(_mundo(limite_ms=17.9, limite_siguiente_ms=26.8, dist_limite_m=800))
    assert p.objetivos == () and p.nota == "el límite siguiente no baja"
    p = CARTEL.proponer(_mundo(limite_ms=26.8))
    assert p.objetivos == () and p.nota == "faltan dist_limite_m, limite_siguiente_ms"


# ------------------------------------------------------------------ zona


def test_zona_pide_volver_al_limite_en_el_horizonte() -> None:
    (o,) = ZONA.proponer(_mundo(limite_ms=20, velocidad_ms=22)).objetivos
    assert (o.v_obj_ms, o.distancia_m) == pytest.approx((20.22, 88))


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


# ------------------------------------------------------------------ con el árbitro

PERFIL = PerfilArbitro.de_config(CONFIG)
POLITICAS = construir(CONFIG)


def _decidir(mundo: EstadoMundo) -> Modo:
    assert mundo.tren.v_ms is not None
    propuestas = [p.proponer(mundo) for p in POLITICAS]
    d, _ = decidir(mundo.tren.v_ms, propuestas, Seguridad(), PERFIL, MemoriaArbitro())
    return d.modo


def test_acercandose_a_un_cartel_vigila_y_luego_frena() -> None:
    base = {"velocidad_ms": 26.0, "limite_ms": 26.8, "limite_siguiente_ms": 17.9}
    assert _decidir(_mundo(**base, dist_limite_m=2000)) is Modo.VIGILAR
    assert _decidir(_mundo(**base, dist_limite_m=300)) is Modo.FRENAR


def test_parado_en_el_anden_retiene_y_con_el_embarque_suelta() -> None:
    base = {"velocidad_ms": 0.0, "limite_ms": 13.4, "parar_aqui": True, "dist_parada_cabeza_m": 2.0}
    assert _decidir(_mundo(**base)) is Modo.PARADO
    assert _decidir(_mundo(**base, embarque_ok=True)) is Modo.LIBRE


def test_pasado_de_velocidad_en_la_zona_frena_y_muy_pasado_pide_el_maximo() -> None:
    # Con horizonte 4 s y retardo 1,45 s empieza a frenar hacia 1,4 m/s sobre el límite (deuda).
    assert _decidir(_mundo(velocidad_ms=21.0, limite_ms=20.0)) is Modo.VIGILAR
    assert _decidir(_mundo(velocidad_ms=21.6, limite_ms=20.0)) is Modo.FRENAR
    assert _decidir(_mundo(velocidad_ms=24.0, limite_ms=20.0)) is Modo.EMERGENCIA
