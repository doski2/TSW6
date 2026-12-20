"""Qué pruebas hacen falta para saber cuánto frena un tren, y cuáles faltan ya."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from autopiloto.medir.palanca import Palanca
from autopiloto.nucleo.medidas import MPH_A_MS

LENTA_MS, MEDIA_MS = 20 * MPH_A_MS, 40 * MPH_A_MS
BASTA = 0.7
"""Una prueba vale si se ha frenado al menos desde esta parte de su velocidad."""


DEPRISA_MS = 1.15 * MEDIA_MS
"""Una prueba «deprisa» tiene que pasar de esto (46 mph): si no, es otra de las de 40."""


@dataclass(frozen=True, slots=True)
class Prueba:
    freno: float
    """Posición de la palanca."""
    v_ms: float
    """A qué velocidad llegar antes de frenar; infinito, la que deje el límite."""
    traccion: int
    """Con qué posición se empieza a acelerar (índice de ``Palanca.tracciones``)."""
    suelta: bool = False
    """A mitad de la frenada se suelta unos segundos: mide lo que tarda el freno en irse."""

    def texto(self) -> str:
        v = "lo que deje el límite" if math.isinf(self.v_ms) else f"{self.v_ms / MPH_A_MS:.0f} mph"
        return f"freno {self.freno:g} desde {v}" + (", soltando a mitad" if self.suelta else "")


@dataclass(frozen=True, slots=True)
class Hecha:
    """Una frenada buena ya grabada."""

    freno: float
    v_ms: float
    suelta: bool = False


def plan_curva(p: Palanca) -> list[Prueba]:
    """Cada posición, despacio, a media velocidad y deprisa.

    De más a menos freno, para conocer antes el que sirve de salvavidas. La tracción va rotando para
    que entre todas se usen todas. Soltar, desde el freno máximo y desde uno medio.
    """
    sueltas = {p.frenos[0], p.frenos[len(p.frenos) // 2]}
    casos = [(f, v) for v in (LENTA_MS, MEDIA_MS, math.inf) for f in p.frenos]
    n = len(p.tracciones)
    return [
        Prueba(f, v, (n // 2 + i) % n, suelta=v == MEDIA_MS and f in sueltas)
        for i, (f, v) in enumerate(casos)
    ]


def que_falta(pruebas: Sequence[Prueba], hechas: Sequence[Hecha], v_max_ms: float) -> list[Prueba]:
    """Las que no repiten lo grabado. Cada frenada vale por una sola prueba: así quedan varias de
    cada posición."""

    def basta(p: Prueba) -> float:
        if math.isinf(p.v_ms):
            return min(DEPRISA_MS, BASTA * v_max_ms)
        return BASTA * min(p.v_ms, v_max_ms)

    quedan = sorted(hechas, key=lambda h: h.v_ms)
    cubiertas: set[int] = set()
    # Primero las más exigentes, para que una frenada rápida no se gaste en una prueba lenta.
    for i in sorted(range(len(pruebas)), key=lambda i: (not pruebas[i].suelta, -pruebas[i].v_ms)):
        p = pruebas[i]
        sirve = [
            h
            for h in quedan
            if abs(h.freno - p.freno) < 0.01 and h.v_ms >= basta(p) and (h.suelta or not p.suelta)
        ]
        if sirve:
            quedan.remove(sirve[0])  # la más lenta que sirve
            cubiertas.add(i)
    return [p for i, p in enumerate(pruebas) if i not in cubiertas]
