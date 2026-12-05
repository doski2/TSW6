"""Árbitro por deceleración necesaria (A1, arquitectura.md § 3.4)."""

import math

import pytest

from autopiloto.config.carga import cargar
from autopiloto.nucleo.arbitro import (
    MemoriaArbitro,
    PerfilArbitro,
    a_necesaria,
    decidir,
)
from autopiloto.nucleo.tipos import Accion, Modo, Objetivo, Propuesta, Seguridad

# La M3A (fisica.json): 0,55 + 0,9 s de respuesta, máximo 0,91, confort 0,447
M3A = PerfilArbitro(
    tiempo_muerto_s=0.55, tau_s=0.9, a_max_ms2=0.91, a_inicio_ms2=0.447, a_parado_ms2=0.447
)
NADA = MemoriaArbitro()
FRENANDO = MemoriaArbitro(frenando=True)


def _p(*objetivos: Objetivo, politica: str = "prueba") -> Propuesta:
    return Propuesta(politica, objetivos)


def test_el_perfil_sale_de_la_config_de_la_m3a() -> None:
    assert PerfilArbitro.de_config(cargar("m3a_mnr")) == M3A


# ------------------------------------------------------------------ a_necesaria


def test_a_necesaria_con_el_retardo_descontado() -> None:
    o = Objetivo("cartel", v_obj_ms=10, distancia_m=500, margen_m=20)
    # 20 m/s: en 1,45 s recorre 29 m → quedan 451 m para bajar 300 m²/s²
    assert a_necesaria(20, o, 1.45) == pytest.approx((400 - 100) / (2 * 451))
    assert a_necesaria(20, o, 0) == pytest.approx(300 / 960)


def test_a_necesaria_cero_si_ya_va_por_debajo_e_inf_si_no_queda_distancia() -> None:
    assert a_necesaria(9, Objetivo("c", 10, 100), 1.45) == 0
    assert a_necesaria(20, Objetivo("c", 0, 25), 1.45) == math.inf


# ------------------------------------------------------------------ decidir


def test_sin_objetivos_libre() -> None:
    d, m = decidir(20, [], Seguridad(), M3A, NADA)
    assert (d.modo, d.a_pedida_ms2, m) == (Modo.LIBRE, 0.0, NADA)


def test_gana_el_objetivo_que_mas_pide() -> None:
    lejos = Objetivo("cartel", 15, 2000, motivo="a 15")
    cerca = Objetivo("anden", 0, 600, motivo="North White Plains")
    d, _ = decidir(20, [_p(lejos), _p(cerca)], Seguridad(), M3A, NADA)
    assert d.ganador is not None and d.ganador.objetivo is cerca
    assert [e.objetivo for e in d.evaluados] == [cerca, lejos]
    assert d.modo is Modo.VIGILAR  # 400/(2·571) = 0,35 < 0,447


def test_entra_a_frenar_en_el_umbral_y_pide_lo_necesario() -> None:
    o = Objetivo("anden", 0, 450)
    d, m = decidir(20, [_p(o)], Seguridad(), M3A, NADA)
    a = 400 / (2 * (450 - 20 * 1.45))
    assert d.modo is Modo.FRENAR and d.a_pedida_ms2 == pytest.approx(a)
    assert m.frenando


def test_histeresis_sigue_frenando_por_debajo_del_umbral_de_inicio() -> None:
    o = Objetivo("anden", 0, 600)  # pide ~0,35 con el retardo de en marcha
    d, _ = decidir(20, [_p(o)], Seguridad(), M3A, NADA)
    assert d.modo is Modo.VIGILAR
    d, m = decidir(20, [_p(o)], Seguridad(), M3A, FRENANDO)
    assert d.modo is Modo.FRENAR and m.frenando
    suelta = Objetivo("anden", 0, 3000)  # ~0,07: por debajo de 0,22
    d, m = decidir(20, [_p(suelta)], Seguridad(), M3A, FRENANDO)
    assert d.modo is Modo.VIGILAR and not m.frenando


def test_techo_y_emergencia() -> None:
    justo = Objetivo("cartel", 0, 400 / (2 * 0.92) + 20 * 0.9)
    d, _ = decidir(20, [_p(justo)], Seguridad(), M3A, FRENANDO)
    assert d.modo is Modo.FRENAR and d.a_pedida_ms2 == 0.91  # 0,92: dentro de la tolerancia
    imposible = Objetivo("senal", 0, 100, motivo="roja")
    d, m = decidir(20, [_p(imposible)], Seguridad(), M3A, FRENANDO)
    assert d.modo is Modo.EMERGENCIA and d.a_pedida_ms2 == 0.91
    assert "no llega" in d.motivo and m.frenando


def test_un_sistema_de_seguridad_frenando_hace_ceder() -> None:
    o = Objetivo("anden", 0, 450)
    seg = Seguridad(frozenset({"ATC", "ACSES"}))
    d, m = decidir(20, [_p(o)], seg, M3A, FRENANDO)
    assert (d.modo, d.a_pedida_ms2, d.motivo) == (Modo.CEDER, None, "frena ACSES, ATC")
    assert not m.frenando  # al volver, el retardo es el de empezar a frenar


def test_retener_parado_en_el_anden() -> None:
    o = Objetivo("anden", 0, 0.5, retener=True, motivo="embarque")
    d, m = decidir(0.0, [_p(o)], Seguridad(), M3A, FRENANDO)
    assert (d.modo, d.a_pedida_ms2) == (Modo.PARADO, 0.447)
    assert d.motivo == "retener: anden embarque"
    assert m.frenando


def test_las_acciones_pasan_aunque_ceda() -> None:
    reconocer = Accion("pulsar", "reconocer_aws", "bocina")
    p = Propuesta("aws", (), (reconocer,))
    d, _ = decidir(20, [p], Seguridad(frozenset({"AWS"})), M3A, NADA)
    assert d.acciones == (reconocer,)
    d, _ = decidir(20, [p], Seguridad(), M3A, NADA)
    assert d.acciones == (reconocer,) and d.modo is Modo.LIBRE
