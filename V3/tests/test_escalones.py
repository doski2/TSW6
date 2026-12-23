"""La palanca con muescas sueltas (Class 323, ADR 0018): qué muesca, cuándo y sin alternar."""

from collections.abc import Sequence
from dataclasses import replace

import pytest

from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.mando.curva import escalones
from autopiloto.mando.curva.mando import EJE, MemoriaCurva, PerfilCurva, mandar
from autopiloto.medir.palanca import palanca_de
from autopiloto.montaje import montar
from autopiloto.nucleo.medidas import Medidas
from autopiloto.nucleo.mundo import EstadoMundo, MemoriaMundo, PerfilMundo, actualizar
from autopiloto.nucleo.tipos import Decision, Evaluado, Modo, Objetivo
from autopiloto.simulador.bucle import Resultado, simular
from autopiloto.simulador.escenario import Escenario, Parada
from autopiloto.simulador.tren import FisicaSim

CFG = cargar("class_323")
MUESCAS = cargar_muescas("class_323")
FICHA = PerfilCurva.de_config(CFG, MUESCAS)
FUERZAS = (0.52, 0.82, 1.07)
"""Inventadas a partir de la ficha vieja: las reglas se prueban aparte de lo que mida el tren."""
PERFIL = replace(
    FICHA,
    puntos=((0.0, 0.0), *zip((-0.2, -0.4, -0.6), FUERZAS, strict=True)),
    refuerzo_factor=1.0,
    k_pendiente_ms2=9.66,
)


def _mundo(t: float, v: float = 15.0, decel: float = 0.0, pendiente: float = 0.0) -> EstadoMundo:
    m = Medidas(t_s=t, velocidad_ms=v, aceleracion_ms2=-decel, pendiente_pct=pendiente)
    return actualizar(m, MemoriaMundo(t_s=t, decel_ms2=decel), PerfilMundo())[0]


def _frenar(a: float, sin_punto: bool = False, modo: Modo = Modo.FRENAR) -> Decision:
    o = Objetivo("prueba", 0.0, 100.0, a_ms2=a if sin_punto else None)
    return Decision(modo, a, "prueba", Evaluado(o, a))


def _seguido(decisiones: Sequence[Decision], v: float = 15.0) -> list[float | None]:
    memoria, salida = MemoriaCurva(), list[float | None]()
    for i, d in enumerate(decisiones):
        orden, memoria = mandar(d, _mundo(i / 10, v), PERFIL, memoria)
        salida.append(orden.ejes.get(EJE))
    return salida


def test_ficha_de_la_323() -> None:
    assert not FICHA.continua
    assert (FICHA.neutro, FICHA.fondo) == (0.0, -0.6)
    assert [a for _, a in FICHA.puntos] == [0.0, 0.36, 0.68, 0.94]  # Medir, 20261223T223939Z
    p = palanca_de(CFG, MUESCAS)
    assert p.frenos == (-0.6, -0.4, -0.2) and p.tracciones == (0.25, 0.5, 0.75, 1.0)


def test_las_continuas_no_cambian() -> None:
    for tren in ("m3a_mnr", "m7a_mnr"):
        assert PerfilCurva.de_config(cargar(tren), cargar_muescas(tren)).continua


@pytest.mark.parametrize(
    ("a", "actual", "muesca"),
    [
        (0.45, 0, 0),  # espera: la más suave ya da 0,52
        (0.49, 0, 1),
        (0.55, 1, 1),  # un poco más de lo que da: todavía no sube
        (0.60, 1, 2),
        (0.52, 2, 2),  # la de debajo no sobra: no baja
        (0.49, 2, 1),
        (0.30, 1, 1),  # ante un cartel no suelta: lo dice el árbitro
        (2.00, 1, 3),
    ],
)
def test_que_muesca_toca(a: float, actual: int, muesca: int) -> None:
    assert escalones.elegir(a, FUERZAS, 0.0, actual, espera=True) == muesca


@pytest.mark.parametrize(
    ("a", "actual", "muesca"),
    [
        (0.30, 0, 0),
        (0.32, 0, 1),  # pasa de 0,6 · 0,52
        (0.30, 1, 1),  # ya frenando, aguanta hasta 0,5 · 0,52
        (0.25, 1, 0),
        (0.69, 1, 1),
        (0.71, 1, 2),  # 0,52 + 0,6 · 0,30
        (0.68, 2, 2),
        (0.66, 2, 1),
        (2.00, 0, 3),
        (0.10, 3, 0),
    ],
)
def test_alternar_entre_dos_vecinas(a: float, actual: int, muesca: int) -> None:
    assert escalones.alternar(a, FUERZAS, 0.0, actual) == muesca


def test_alternar_cuenta_con_la_cuesta() -> None:
    # −2 %: el neutro acelera 0,19, y las dos primeras muescas dan 0,33 y 0,63.
    assert escalones.alternar(0.45, FUERZAS, -0.193, 0) == 1
    assert escalones.alternar(0.52, FUERZAS, -0.193, 1) == 2
    assert escalones.alternar(0.45, FUERZAS, -0.193, 2) == 1


def test_sin_punto_donde_llegar_no_espera() -> None:
    # La zona pide siempre lo mismo (0,447): esperando, no frenaría nunca.
    assert escalones.elegir(0.447, FUERZAS, 0.0, 0, espera=False) == 1
    assert _seguido([_frenar(0.447, sin_punto=True)])[0] == -0.2
    assert _seguido([_frenar(0.30)])[0] == 0.0  # para parar, sí


def test_junto_a_un_cartel_no_espera() -> None:
    def cartel(distancia_m: float) -> Decision:
        o = Objetivo("cartel", 14.0, distancia_m)
        return Decision(Modo.FRENAR, 0.45, "cartel", Evaluado(o, 0.45))

    assert _seguido([cartel(200.0)])[0] == 0.0
    assert _seguido([cartel(30.0)])[0] == -0.2  # a 15 m/s quedan 2 s


def test_a_paso_de_hombre_no_alterna() -> None:
    assert _seguido([_frenar(0.2)] * 3, v=0.8) == [-0.2] * 3
    assert _seguido([_frenar(0.2)] * 3, v=1.2) == [0.0] * 3


def test_cuesta_abajo_cuenta_con_menos_freno() -> None:
    # −2 %: entre 0,33 y 0,63, a partir de 0,51 toca la segunda.
    orden, m = mandar(_frenar(0.55), _mundo(0.0, pendiente=-2.0), PERFIL, MemoriaCurva())
    assert orden.ejes[EJE] == -0.4 and m.sesgo == pytest.approx(-0.193, abs=0.001)


def test_aprende_lo_que_frena_de_verdad() -> None:
    sesgo = 0.0
    for _ in range(50):
        sesgo = escalones.aprender(sesgo, 0.60, 0.52, 0.1)
    assert sesgo == pytest.approx(0.08, abs=0.001)
    assert escalones.aprender(0.0, 9.0, 0.52, 10.0) == escalones.SESGO_MAX_MS2


def test_emergencia_va_a_fondo_y_nunca_a_la_emergencia_del_tren() -> None:
    ejes = _seguido([_frenar(1.07, modo=Modo.EMERGENCIA)] * 5)
    assert ejes[-1] == -0.6 and min(x for x in ejes if x is not None) == -0.6


def test_pasa_por_las_muescas_de_una_en_una() -> None:
    # V2 nunca saltaba peldaños en este tren (R-10).
    ejes = [x for x in _seguido([_frenar(0.30), *[_frenar(1.07)] * 4]) if x is not None]
    assert ejes[:4] == [0.0, -0.2, -0.4, -0.6]


# ------------------------------------------------------------------ en el simulador


def _llegar(v0: float, pendiente: float, factor: float) -> Resultado:
    esc = Escenario(
        "andén",
        v0,
        ((0.0, 22.35),),
        3000.0,
        Parada(1000.0),
        pendiente_pct=pendiente,
        factor_real=factor,
    )
    return simular(esc, montar(CFG, MUESCAS), FisicaSim.de_config(CFG), 0.05, semilla=1)


@pytest.mark.parametrize("v0", [10.0, 20.0])
@pytest.mark.parametrize("pendiente", [-1.5, 0.0, 1.5])
@pytest.mark.parametrize("factor", [0.85, 1.0, 1.15])
def test_para_en_el_anden_sin_frenazo(v0: float, pendiente: float, factor: float) -> None:
    r = _llegar(v0, pendiente, factor)
    assert r.error_parada_m is not None and -2.0 <= r.error_parada_m <= 0.5
    assert not r.frenazo and r.modos.get("emergencia", 0) == 0
    validas = {-0.6, -0.4, -0.2, 0.0}
    assert {m.palanca for m in r.muestras if m.palanca <= 0} <= validas
