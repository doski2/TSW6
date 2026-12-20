"""¿Para V3 bien ante un semáforo en rojo? Solo simulador (ADR 0014).

    python -m autopiloto.herramientas.semaforo_rojo [--tren m3a_mnr]

Cruza velocidad, pendiente, trenes que frenan un 15 % más o menos y desde dónde mide el juego (la
cabeza o el centro del primer coche). El conductor acelera siempre que V3 no frena. La política va
encendida aquí aunque ``frenado.para_en_rojo`` esté apagado. Sale con 1 si se pasa algún rojo.
"""

import argparse
import dataclasses
import itertools
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor

from autopiloto.config.capas import ConfigResuelta
from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.herramientas.consola import salida_utf8
from autopiloto.montaje import montar
from autopiloto.nucleo.medidas import MPH_A_MS
from autopiloto.nucleo.paso import Piezas
from autopiloto.politicas.senal import Senal
from autopiloto.simulador.bucle import Resultado, simular
from autopiloto.simulador.escenario import Escenario
from autopiloto.simulador.semaforo import Semaforo
from autopiloto.simulador.tren import FisicaSim

X_M = 2000.0
DESPUES_M = 300.0
PROCESOS = 4
VELOCIDADES_MPH = (10.0, 20.0, 30.0, 45.0, 60.0)
PENDIENTES_PCT = (-1.5, 0.0, 1.5)
FACTORES = (0.85, 1.0, 1.15)


def con_senal(config: ConfigResuelta, piezas: Piezas) -> Piezas:
    otras = [p for p in piezas.politicas if p.nombre != "senal"]
    return dataclasses.replace(piezas, politicas=[*otras, Senal.de_config(config)])


def escenario(mph: float, sem: Semaforo, pend: float = 0.0, factor: float = 1.0) -> Escenario:
    v = mph * MPH_A_MS
    return Escenario(
        f"rojo {mph:g} mph pend={pend:+g}% factor={factor:g} origen={sem.origen_m:g}",
        v0_ms=v - 0.3,
        limites=((0.0, v),),
        fin_m=sem.x_m + DESPUES_M,
        pendiente_pct=pend,
        factor_real=factor,
        semaforo=sem,
    )


def correr(tren: str, mph: float, sem: Semaforo) -> list[Resultado]:
    config = cargar(tren)
    piezas = con_senal(config, montar(config, cargar_muescas(tren)))
    fisica = FisicaSim.de_config(config)
    casos = itertools.product(PENDIENTES_PCT, FACTORES)
    return [simular(escenario(mph, sem, p, f), piezas, fisica, 0.05, 1) for p, f in casos]


def _linea(que: str, rs: Sequence[Resultado]) -> str:
    quedan = [r.queda_rojo_m for r in rs if r.queda_rojo_m is not None]
    margen = f"{min(quedan):5.1f} a {max(quedan):5.1f} m" if quedan else "no para"
    return (
        f"{que:<34} | {sum(r.rojo_rebasado for r in rs)}/{len(rs)} | {margen:>16} | "
        f"{max(r.decel_max_ms2 for r in rs):.2f} | "
        f"{sum(r.modos.get('emergencia', 0) > 0 for r in rs)}"
    )


def main(argv: list[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--tren", default="m3a_mnr")
    tren = ap.parse_args(argv).tren
    centro = cargar(tren).numero("tren.parada.centro_a_cabeza_m")
    casos = [
        (f"{mph:g} mph, mide desde {nombre}", mph, Semaforo(X_M, origen_m=origen))
        for mph in VELOCIDADES_MPH
        for origen, nombre in ((0.0, "cabeza"), (centro, "centro"))
    ]
    golpe = [
        (f"a {a_m:g} m", 45.0, Semaforo(X_M, rojo_a_m=a_m, origen_m=centro))
        for a_m in (800.0, 500.0, 400.0, 300.0, 200.0)
    ]
    todos = casos + golpe
    with ProcessPoolExecutor(max_workers=PROCESOS) as grupo:
        salida = list(
            grupo.map(correr, [tren] * len(todos), [c[1] for c in todos], [c[2] for c in todos])
        )
    print(f"{'caso':<34} | pasa | queda al parar   | decel máx | emergencias")
    for c, rs in zip(casos, salida, strict=False):
        print(_linea(c[0], rs))
    pasados = sum(r.rojo_rebasado for rs in salida[: len(casos)] for r in rs)
    print("\nSe pone en rojo de golpe (45 mph, el peor origen; aquí pasarse puede ser inevitable):")
    for c, rs in zip(golpe, salida[len(casos) :], strict=True):
        print(_linea(c[0], rs))
    print("\nCon el rojo visto a tiempo, no se pasa ninguno." if not pasados else "\nSE PASA.")
    return 1 if pasados else 0


if __name__ == "__main__":
    raise SystemExit(main())
