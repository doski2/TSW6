"""Árbitro por deceleración necesaria (A1, arquitectura.md § 3.4)."""

import math

import pytest

from autopiloto.config.carga import cargar
from autopiloto.nucleo.arbitro import (
    D_MIN_M,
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


def test_a_necesaria_cero_si_ya_va_por_debajo_e_inf_si_ya_ha_llegado() -> None:
    assert a_necesaria(9, Objetivo("c", 10, 100), 1.45) == 0
    assert a_necesaria(20, Objetivo("c", 0, 0), 1.45) == math.inf
    assert a_necesaria(20, Objetivo("c", 0, 25), 1.45) == pytest.approx(400 / (2 * D_MIN_M))
    con_margen = Objetivo("anden", 0, 0.3, margen_m=1)  # margen consumido, punto a 0,3 m
    assert a_necesaria(1.0, con_margen, 0) == pytest.approx(1 / (2 * D_MIN_M))
    casi = Objetivo("cartel", 15.20, 5, margen_m=10)  # margen consumido, 0,01 m/s de más
    assert a_necesaria(15.21, casi, 0.9) < 0.2
    con_holgura = Objetivo("cartel", 17.43, 25, margen_m=10, holgura_ms=0.447)
    assert a_necesaria(17.8, con_holgura, 1.45) > 0.91  # el plan ya no llega…
    assert a_necesaria(17.8, con_holgura, 1.45, al_limite=True) == 0  # …pero el límite sí
    assert a_necesaria(18.2, con_holgura, 1.45, al_limite=True) > 0.91  # pasaría del límite


def test_con_el_freno_aplicado_cuenta_lo_que_frena_durante_el_retardo() -> None:
    o = Objetivo("anden", 0, 100, margen_m=1)
    sin, con = a_necesaria(10, o, 0.9), a_necesaria(10, o, 0.9, a_actual_ms2=0.5)
    assert con < sin
    v = 10 - 0.5 * 0.9
    assert con == pytest.approx(v**2 / (2 * (99 - (10 + v) / 2 * 0.9)))


def test_margen_consumido_frena_sin_emergencia_y_pasar_del_limite_si_la_da() -> None:
    o = Objetivo("cartel", 17.43, 15, margen_m=10, holgura_ms=0.447)
    d, _ = decidir(17.8, [_p(o)], Seguridad(), M3A, NADA)
    assert d.modo is Modo.FRENAR and d.a_pedida_ms2 == pytest.approx(M3A.a_inicio_ms2)
    d, _ = decidir(18.5, [_p(o)], Seguridad(), M3A, NADA)
    assert d.modo is Modo.EMERGENCIA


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


# ------------------------------------------------------------------ sostener hasta parar


def _anden(d: float) -> Propuesta:
    return _p(Objetivo("anden", 0.0, d, margen_m=1.0, motivo="Botanic"), politica="anden")


def test_frenando_no_suelta_en_los_ultimos_metros() -> None:
    """La primera frenada en el juego (sesión 103235Z, ciclo 19596): a 1,04 m/s y 2,25 m del punto,
    contando con los 0,41 m/s² de ahora, soltaba; el freno se iba y llegaba al punto a 0,58 m/s."""
    d, _ = decidir(1.036, [_anden(2.25)], Seguridad(), M3A, FRENANDO, 0.41)
    assert d.modo is Modo.FRENAR and "sostiene hasta parar" in d.motivo
    assert d.a_pedida_ms2 == pytest.approx(1.036**2 / (2 * 1.25))


def test_suelto_vuelve_a_frenar_si_no_para_solo() -> None:
    """Rodando a 0,9 m/s, el plan pide menos de ``a_inicio`` hasta pasarse: no volvía a frenar."""
    d, m = decidir(0.9, [_anden(2.25)], Seguridad(), M3A, NADA, 0.03)
    assert d.modo is Modo.FRENAR and "vuelve a frenar" in d.motivo and m.frenando
    lejos, _ = decidir(0.9, [_anden(10.0)], Seguridad(), M3A, NADA, 0.03)
    assert lejos.modo is Modo.VIGILAR


def test_si_el_jugador_ya_lo_para_no_le_quita_la_palanca() -> None:
    d, _ = decidir(0.9, [_anden(2.25)], Seguridad(), M3A, NADA, 0.5)
    assert d.modo is not Modo.FRENAR


def test_suelta_si_aun_sobra_distancia_o_va_rapido() -> None:
    lejos, _ = decidir(1.0, [_anden(30.0)], Seguridad(), M3A, FRENANDO, 0.41)
    assert lejos.modo is Modo.VIGILAR
    con_cartel = _p(Objetivo("cartel", 5.0, 3.0, margen_m=1.0))
    rapido, _ = decidir(5.5, [con_cartel], Seguridad(), M3A, FRENANDO, 0.6)
    assert rapido.modo is not Modo.FRENAR or "sostiene" not in rapido.motivo


def test_en_subida_la_pendiente_frena_y_se_puede_soltar() -> None:
    """Con 1 m/s y 2,2 m útiles hace falta 0,23 m/s²: en llano se sostiene; con un 1,5 % de subida
    la gravedad pone 0,15 y el freno mínimo pararía el tren antes."""
    llano, _ = decidir(1.0, [_anden(3.2)], Seguridad(), M3A, FRENANDO, 0.41, 0.0)
    subida, _ = decidir(1.0, [_anden(3.2)], Seguridad(), M3A, FRENANDO, 0.41, 1.5)
    assert llano.modo is Modo.FRENAR and subida.modo is Modo.VIGILAR


def test_dentro_del_margen_sostiene_siempre_hasta_parar() -> None:
    d, _ = decidir(0.3, [_anden(1.5)], Seguridad(), M3A, FRENANDO, 0.4, 1.5)
    assert d.modo is Modo.FRENAR and d.a_pedida_ms2 == pytest.approx(M3A.a_soltar_ms2)
    parado, _ = decidir(0.05, [_anden(1.5)], Seguridad(), M3A, FRENANDO, 0.4)
    assert parado.modo is not Modo.FRENAR
