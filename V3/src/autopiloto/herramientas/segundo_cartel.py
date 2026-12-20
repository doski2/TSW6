"""¿Cuánto mejora V3 al conocer el segundo cartel? Solo simulador (R-16, ADR 0013).

    python -m autopiloto.herramientas.segundo_cartel [--tren m3a_mnr] [--mph 60 45 20]

Compara V3 viendo solo el cartel siguiente (como antes de la 0013, o si el gancho del HUD falla) con
V3 viendo la lista entera, en la misma vía: varias separaciones entre los dos
carteles, pendientes y trenes que frenan un 15 % más o menos.
El conductor acelera siempre que V3 no frena: es lo peor.
"""

import argparse
import dataclasses
import itertools
from collections.abc import Sequence
from dataclasses import dataclass

from autopiloto.config.capas import ConfigResuelta
from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.herramientas.consola import salida_utf8
from autopiloto.montaje import montar
from autopiloto.nucleo.medidas import MPH_A_MS
from autopiloto.nucleo.paso import Piezas
from autopiloto.simulador.bucle import TOLERANCIA_CARTEL_MS, Resultado, simular
from autopiloto.simulador.escenario import Escenario
from autopiloto.simulador.tren import FisicaSim

PRIMERO_M = 1200.0
"""Dónde está el primer cartel: sobra sitio para verlo venir."""
DESPUES_M = 400.0
SEPARACIONES_M = (150.0, 200.0, 250.0, 300.0, 350.0, 400.0, 500.0, 600.0, 800.0)
PENDIENTES_PCT = (-1.5, 0.0, 1.5)
FACTORES = (0.85, 1.0, 1.15)


def escenario(mph: Sequence[float], sep_m: float, pend: float, factor: float) -> Escenario:
    """Sale al límite del primero; los demás carteles, cada ``sep_m``. Las velocidades bajan."""
    limites = [(0.0, mph[0] * MPH_A_MS)]
    limites += [(PRIMERO_M + i * sep_m, m * MPH_A_MS) for i, m in enumerate(mph[1:])]
    return Escenario(
        f"{'→'.join(f'{m:g}' for m in mph)} sep={sep_m:g} pend={pend:+g}% factor={factor:g}",
        v0_ms=limites[0][1] - 0.3,
        limites=tuple(limites),
        fin_m=limites[-1][0] + DESPUES_M,
        pendiente_pct=pend,
        factor_real=factor,
    )


def sin_lista(esc: Escenario) -> Escenario:
    return dataclasses.replace(esc, lista_carteles=False)


def sobre_el_ultimo(esc: Escenario, r: Resultado) -> float:
    """Cuánto pasa del límite del último cartel al cruzarlo (m/s; negativo: por debajo)."""
    x, lim = esc.limites[-1]
    return next((m.v_ms - lim for m in r.muestras if m.x_m >= x), float("inf"))


@dataclass(frozen=True, slots=True)
class Fila:
    sep_m: float
    casos: int
    pasados: int
    """Casos en que cruza el último cartel a más de 1 mph por encima."""
    sobre_max_ms: float
    decel_max_ms2: float
    emergencias: int
    tiempo_s: float
    """Media de lo que tarda en hacer el recorrido."""


def fila(sep_m: float, casos: Sequence[tuple[Escenario, Resultado]]) -> Fila:
    sobre = [sobre_el_ultimo(e, r) for e, r in casos]
    return Fila(
        sep_m,
        len(casos),
        sum(s > TOLERANCIA_CARTEL_MS for s in sobre),
        max(sobre),
        max(r.decel_max_ms2 for _, r in casos),
        sum(r.modos.get("emergencia", 0) > 0 for _, r in casos),
        sum(r.muestras[-1].t_s for _, r in casos) / len(casos),
    )


def comparar(
    config: ConfigResuelta,
    piezas: Piezas,
    mph: Sequence[float],
    separaciones: Sequence[float] = SEPARACIONES_M,
) -> list[tuple[Fila, Fila]]:
    """(solo el siguiente, la lista entera) por cada separación."""
    fisica = FisicaSim.de_config(config)
    filas: list[tuple[Fila, Fila]] = []
    for sep in separaciones:
        escs = [escenario(mph, sep, p, f) for p, f in itertools.product(PENDIENTES_PCT, FACTORES)]
        solo = [(e, simular(sin_lista(e), piezas, fisica)) for e in escs]
        con = [(e, simular(e, piezas, fisica)) for e in escs]
        filas.append((fila(sep, solo), fila(sep, con)))
    return filas


def _texto(f: Fila) -> str:
    return (
        f"{f.pasados:>3}/{f.casos:<3} {f.sobre_max_ms / MPH_A_MS:+6.1f} mph "
        f"{f.decel_max_ms2:5.2f} {f.emergencias:>3} {f.tiempo_s:6.1f} s"
    )


def main(argv: list[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--tren", default="m3a_mnr")
    ap.add_argument("--mph", nargs="+", type=float, default=[60.0, 45.0, 20.0])
    a = ap.parse_args(argv)
    if len(a.mph) < 3 or any(x <= y for x, y in itertools.pairwise(a.mph)):
        ap.error("--mph: al menos tres velocidades, cada una menor que la anterior")
    config = cargar(a.tren)
    piezas = montar(config, cargar_muescas(a.tren))
    print(f"{a.tren}, {' → '.join(f'{m:g}' for m in a.mph)} mph. En cada lado: casos que pasan el")
    print(
        "último cartel a más de +1 mph, el peor, deceleración máxima (m/s²), emergencias, tiempo."
    )
    print(f"{'separación':>10} | {'solo el siguiente':^38} | {'la lista entera':^38}")
    for solo, con in comparar(config, piezas, a.mph):
        print(f"{solo.sep_m:8.0f} m | {_texto(solo):<38} | {_texto(con):<38}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
