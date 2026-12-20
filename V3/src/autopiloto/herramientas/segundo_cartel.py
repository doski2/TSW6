"""¿Cuánto mejora V3 si conoce el segundo cartel? Solo simulador (R-16): V3 no cambia.

    python -m autopiloto.herramientas.segundo_cartel [--tren m3a_mnr] [--mph 60 45 20]

Compara el V3 de hoy, que solo ve el cartel siguiente, con una política de prueba que ve también los
de detrás, en la misma vía: varias separaciones entre los dos carteles, pendientes y trenes que
frenan un 15 % más o menos. El conductor acelera siempre que V3 no frena: es lo peor.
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
from autopiloto.nucleo.mundo import EstadoMundo
from autopiloto.nucleo.paso import Piezas
from autopiloto.nucleo.tipos import Objetivo, Propuesta
from autopiloto.simulador.bucle import TOLERANCIA_CARTEL_MS, Resultado, simular
from autopiloto.simulador.escenario import Escenario
from autopiloto.simulador.tren import FisicaSim

PRIMERO_M = 1200.0
"""Dónde está el primer cartel: sobra sitio para verlo venir."""
DESPUES_M = 400.0
VISTA_M = 1500.0
"""Lo que enseña la barra de ruta del HUD (``MaximumDistanceShown``, R-16)."""
SEPARACIONES_M = (150.0, 200.0, 250.0, 300.0, 350.0, 400.0, 500.0, 600.0, 800.0)
PENDIENTES_PCT = (-1.5, 0.0, 1.5)
FACTORES = (0.85, 1.0, 1.15)


@dataclass(frozen=True, slots=True)
class CartelesDetras:
    """Un objetivo por cada cartel que baja detrás del siguiente, con los márgenes del cartel.

    La vía sale del escenario (en el juego saldría del HUD): se sitúa con el cartel siguiente.
    """

    limites: tuple[tuple[float, float], ...]
    margen_ms: float
    margen_m: float
    nombre: str = "cartel_detras"
    necesita: frozenset[str] = frozenset({"limite_siguiente_ms", "dist_limite_m"})

    def proponer(self, mundo: EstadoMundo) -> Propuesta:
        sig, dist, v = mundo.via.limite_siguiente_ms, mundo.via.dist_limite_m, mundo.tren.v_ms
        if sig is None or dist is None:
            return Propuesta(self.nombre, nota="sin cartel siguiente")
        x_sig = next((x for x, lim in self.limites if abs(lim - sig) < 0.01), None)
        if x_sig is None:
            return Propuesta(self.nombre, nota="el cartel siguiente no es de esta vía")
        objetivos: list[Objetivo] = []
        menor = sig
        for x, lim in self.limites:
            d = x - x_sig + dist
            if x <= x_sig or lim >= menor or d > VISTA_M:
                continue
            menor = lim
            objetivos.append(
                Objetivo(
                    self.nombre,
                    v_obj_ms=max(0.0, lim - self.margen_ms),
                    distancia_m=d,
                    margen_m=self.margen_m,
                    motivo=f"a {lim:.1f} m/s en {d:.0f} m",
                    holgura_ms=min(lim, self.margen_ms),
                    mantener=v is not None and v <= lim,
                )
            )
        return Propuesta(self.nombre, tuple(objetivos))


def con_segundo(piezas: Piezas, esc: Escenario, config: ConfigResuelta) -> Piezas:
    extra = CartelesDetras(
        esc.limites,
        margen_ms=config.numero("frenado.margen_cartel_ms"),
        margen_m=config.numero("frenado.margen_cartel_m"),
    )
    return dataclasses.replace(piezas, politicas=(*piezas.politicas, extra))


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
    """(hoy, con el segundo cartel) por cada separación."""
    fisica = FisicaSim.de_config(config)
    filas: list[tuple[Fila, Fila]] = []
    for sep in separaciones:
        escs = [escenario(mph, sep, p, f) for p, f in itertools.product(PENDIENTES_PCT, FACTORES)]
        hoy = [(e, simular(e, piezas, fisica)) for e in escs]
        con = [(e, simular(e, con_segundo(piezas, e, config), fisica)) for e in escs]
        filas.append((fila(sep, hoy), fila(sep, con)))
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
    print(f"{'separación':>10} | {'hoy':^38} | {'con el segundo cartel':^38}")
    for hoy, con in comparar(config, piezas, a.mph):
        print(f"{hoy.sep_m:8.0f} m | {_texto(hoy):<38} | {_texto(con):<38}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
