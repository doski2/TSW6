"""Mando por curva (arquitectura.md § 3.5) con los datos de la M3A."""

import dataclasses

import pytest

from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.mando.curva.mando import (
    CORRECCION_MAX,
    EJE,
    MemoriaCurva,
    PerfilCurva,
    con_mas_freno,
    mandar,
    posicion_directa,
)
from autopiloto.nucleo.medidas import Medidas
from autopiloto.nucleo.mundo import EstadoMundo, MemoriaMundo, PerfilMundo, actualizar
from autopiloto.nucleo.tipos import Accion, Decision, Modo, Seguridad

PERFIL = PerfilCurva.de_config(cargar("m3a_mnr"), cargar_muescas("m3a_mnr"))
SIN_MUESCAS = dataclasses.replace(PERFIL, muescas=None)


def _mundo(t: float = 0.0, v: float = 20.0, decel: float | None = None) -> EstadoMundo:
    m = Medidas(t_s=t, velocidad_ms=v, aceleracion_ms2=None if decel is None else -decel)
    mundo = actualizar(m, MemoriaMundo(t_s=t, decel_ms2=decel), PerfilMundo())[0]
    return mundo


def _frenar(a: float | None, modo: Modo = Modo.FRENAR) -> Decision:
    return Decision(modo, a, "prueba")


# ------------------------------------------------------------------ directo y muescas


def test_perfil_de_la_m3a() -> None:
    assert (PERFIL.neutro, PERFIL.fondo, PERFIL.a_max_ms2) == (0.72, 0.27, 0.91)
    assert PERFIL.puntos[0] == (0.72, 0.0) and PERFIL.muescas is not None
    assert PERFIL.retardo_s == pytest.approx(1.45) and PERFIL.ritmo_por_s == 1.0


@pytest.mark.parametrize(
    ("a", "x"), [(0.0, 0.72), (0.33, 0.64), (0.40, 0.59), (0.66, 0.45), (0.91, 0.27), (1.5, 0.27)]
)
def test_curva_al_reves_da_los_puntos_medidos(a: float, x: float) -> None:
    assert posicion_directa(a, 20.0, PERFIL) == pytest.approx(x)


def test_refuerzo_a_baja_velocidad_y_factor_de_formacion() -> None:
    assert posicion_directa(0.91 * 1.15, 3.0, PERFIL) == pytest.approx(0.27)
    menos = dataclasses.replace(PERFIL, factor_freno=0.9)  # p. ej. 8 coches cargados
    assert posicion_directa(0.594, 20.0, menos) == pytest.approx(0.45)


@pytest.mark.parametrize(("a", "x"), [(0.05, 0.64), (0.2, 0.64), (0.33, 0.64), (0.34, 0.63)])
def test_entre_muescas_elige_la_valida_con_mas_freno(a: float, x: float) -> None:
    directa = posicion_directa(a, 20.0, PERFIL)
    assert con_mas_freno(directa, PERFIL) == pytest.approx(x, abs=0.002)
    assert con_mas_freno(directa, SIN_MUESCAS) == directa


# ------------------------------------------------------------------ orden y modos


def test_libre_no_toca_la_palanca_del_jugador_y_emergencia_va_al_fondo() -> None:
    orden, memoria = mandar(_frenar(0.0, Modo.LIBRE), _mundo(), PERFIL, MemoriaCurva())
    assert dict(orden.ejes) == {} and memoria.posicion is None
    orden, _ = mandar(_frenar(0.91, Modo.EMERGENCIA), _mundo(v=2.0), PERFIL, MemoriaCurva())
    assert orden.ejes == {EJE: 0.27}


def test_ceder_no_manda_ejes_pero_pasan_las_acciones() -> None:
    reconocer = Accion("pulsar", "AWS", "aviso")
    d = Decision(Modo.CEDER, None, "ACSES", acciones=(reconocer,))
    orden, memoria = mandar(d, _mundo(), PERFIL, MemoriaCurva(0.0, 0.5))
    assert dict(orden.ejes) == {} and orden.acciones == (reconocer,)
    assert memoria.posicion is None  # paso 4: al volver se parte de lo leído (el jugador la movió)


# ------------------------------------------------------------------ ritmo


def test_ritmo_salta_el_hueco_de_las_muescas_y_luego_baja_poco_a_poco() -> None:
    memoria = MemoriaCurva(t_s=0.0, posicion=0.72)
    vistas: list[float] = []
    for i in range(1, 12):
        orden, memoria = mandar(_frenar(0.91), _mundo(t=i * 0.05), PERFIL, memoria)
        vistas.append(orden.ejes[EJE])
    assert vistas[0] == 0.64  # 0,72 − 0,05 = 0,67 no es válida: la siguiente camino del fondo
    assert vistas[1:4] == pytest.approx([0.59, 0.54, 0.49])
    assert all(PERFIL.muescas is not None and PERFIL.muescas.valida(x) for x in vistas)
    assert vistas[-1] == 0.27


def test_soltar_lleva_ritmo_y_en_el_neutro_devuelve_la_palanca() -> None:
    memoria = MemoriaCurva(t_s=0.0, posicion=0.27)
    orden, memoria = mandar(_frenar(0.0, Modo.LIBRE), _mundo(t=0.05), PERFIL, memoria)
    assert orden.ejes[EJE] == pytest.approx(0.32) and memoria.posicion == pytest.approx(0.32)
    memoria = MemoriaCurva(t_s=0.0, posicion=0.64)
    orden, memoria = mandar(_frenar(0.0, Modo.VIGILAR), _mundo(t=0.1), PERFIL, memoria)
    assert orden.ejes[EJE] == 0.72 and memoria.posicion is None  # 0,64 → 0,72: suelta del todo
    orden, _ = mandar(_frenar(0.0, Modo.LIBRE), _mundo(t=0.2), PERFIL, memoria)
    assert dict(orden.ejes) == {}


def _con_palanca(t: float, palanca: float) -> EstadoMundo:
    m = Medidas(t_s=t, velocidad_ms=25.0, mando_freno=palanca)
    return actualizar(m, MemoriaMundo(), PerfilMundo())[0]


def test_no_devuelve_la_palanca_hasta_leerla_en_el_neutro() -> None:
    """Sesión 172702Z: pedía 0,72 un solo ciclo y la palanca se quedaba en 0,64, frenando."""
    soltar = _frenar(0.0, Modo.VIGILAR)
    memoria = MemoriaCurva(t_s=0.0, posicion=0.64)
    for t, leida in ((0.1, 0.63), (0.2, 0.64), (0.3, 0.72)):
        orden, memoria = mandar(soltar, _con_palanca(t, leida), PERFIL, memoria)
        assert orden.ejes == {EJE: 0.72}
    orden, _ = mandar(soltar, _con_palanca(0.4, 0.72), PERFIL, memoria)
    assert dict(orden.ejes) == {}


def test_si_la_palanca_no_llega_al_neutro_la_devuelve_a_los_2_s() -> None:
    memoria = MemoriaCurva(t_s=0.0, posicion=0.64)
    ultimo = 0.0
    for i in range(1, 40):
        orden, memoria = mandar(
            _frenar(0.0, Modo.LIBRE), _con_palanca(i * 0.1, 0.64), PERFIL, memoria
        )
        ultimo = i * 0.1 if orden.ejes else ultimo
    assert 2.0 <= ultimo <= 2.3 and memoria.posicion is None


def test_si_vuelve_a_frenar_mientras_suelta_frena() -> None:
    memoria = MemoriaCurva(0.0, 0.72, neutro_desde_s=0.0)
    orden, memoria = mandar(_frenar(0.45), _con_palanca(0.1, 0.64), PERFIL, memoria)
    assert orden.ejes[EJE] < 0.72 and memoria.neutro_desde_s is None


def test_frenar_desde_traccion_pasa_por_el_neutro() -> None:
    memoria = MemoriaCurva(t_s=0.0)  # el jugador tiene la palanca en 0,85 (tracción)
    m = Medidas(t_s=0.1, velocidad_ms=20.0, mando_freno=0.85)
    mundo = actualizar(m, MemoriaMundo(), PerfilMundo())[0]
    orden, _ = mandar(_frenar(0.66), mundo, PERFIL, memoria)
    assert orden.ejes[EJE] == 0.72  # 0,85 − 0,1 = 0,75 no es válida


def test_sin_memoria_va_directo_al_objetivo() -> None:
    orden, memoria = mandar(_frenar(0.66), _mundo(), PERFIL, MemoriaCurva())
    assert orden.ejes[EJE] == pytest.approx(0.45) and memoria.frenando_desde_s == 0.0


# ------------------------------------------------------------------ corrección


def _frenada(medida: float, segundos: float, v: float = 20.0) -> MemoriaCurva:
    memoria = MemoriaCurva()
    for i in range(int(segundos / 0.05) + 1):
        t = i * 0.05
        _, memoria = mandar(_frenar(0.66), _mundo(t=t, v=v, decel=medida), PERFIL, memoria)
    return memoria


def test_no_corrige_antes_del_retardo() -> None:
    assert _frenada(0.3, 1.4).correccion == 1.0


def test_frena_menos_de_lo_pedido_y_pide_mas() -> None:
    memoria = _frenada(0.50, 4.0)
    assert 1.05 < memoria.correccion < CORRECCION_MAX
    assert memoria.posicion is not None and memoria.posicion < 0.45


def test_frena_mas_de_lo_pedido_y_pide_menos() -> None:
    assert _frenada(0.80, 4.0).correccion < 0.95


def test_la_correccion_tiene_tope_y_se_olvida_al_soltar() -> None:
    memoria = _frenada(0.1, 60.0)
    assert memoria.correccion == CORRECCION_MAX
    _, memoria = mandar(_frenar(0.0, Modo.LIBRE), _mundo(t=61.0), PERFIL, memoria)
    assert memoria.correccion == 1.0 and memoria.frenando_desde_s is None


def test_no_corrige_a_baja_velocidad_ni_parado() -> None:
    assert _frenada(0.3, 4.0, v=3.0).correccion == 1.0
    memoria = MemoriaCurva(0.0, 0.6, 1.0, 0.0)
    _, memoria = mandar(
        _frenar(0.447, Modo.PARADO), _mundo(t=5.0, v=0.0, decel=0.0), PERFIL, memoria
    )
    assert memoria.correccion == 1.0


# ------------------------------------------------------------------ tras frenar un sistema del tren


def _cede_y_vuelve(palanca: float, v: float = 20.0, seguridad: bool = True) -> dict[str, float]:
    """V3 frena en 0,57, un sistema frena (o la toma el jugador) y después nada pide frenar."""
    cede = Decision(Modo.CEDER, None, "frena")
    activos = Seguridad(frozenset({"ATC"}) if seguridad else frozenset())
    mundo = dataclasses.replace(_con_palanca(1.0, 0.57), seguridad=activos)
    _, memoria = mandar(cede, mundo, PERFIL, MemoriaCurva(0.9, 0.57))
    _, memoria = mandar(cede, dataclasses.replace(mundo, t_s=1.1), PERFIL, memoria)
    m = _con_palanca(1.2, palanca)
    m = dataclasses.replace(m, tren=dataclasses.replace(m.tren, v_ms=v))
    orden, _ = mandar(_frenar(0.0, Modo.VIGILAR), m, PERFIL, memoria)
    return dict(orden.ejes)


def test_cuando_el_sistema_suelta_v3_quita_el_freno_que_dejo() -> None:
    assert _cede_y_vuelve(0.57)[EJE] > 0.57
    assert _cede_y_vuelve(0.50) == {}  # la ha movido el jugador: es suya
    assert _cede_y_vuelve(0.57, v=0.0) == {}  # parado: no se le quita el freno
    assert _cede_y_vuelve(0.57, seguridad=False) == {}  # la llevaba el jugador
