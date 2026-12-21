"""Dónde puede ir la palanca al medir el tren: sale de ``muescas.json`` y ``tren.json``."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

from autopiloto.config.capas import ConfigResuelta
from autopiloto.config.muescas import Muescas

PARTES = (0.0, 1 / 3, 2 / 3, 1.0)
"""Una zona continua de freno, en un tren del que no se sabe nada, se prueba en estas partes."""
CASI_IGUAL = 0.02
"""Dos posiciones más cerca que esto frenan casi lo mismo (M3A: 0,63 y 0,64): basta una."""


class NoSirve(Exception):
    """Este tren no se puede medir así. El texto dice por qué."""


@dataclass(frozen=True, slots=True)
class Palanca:
    """Una palanca con el freno a un lado del neutro y la tracción al otro (M3A, M7A)."""

    control: str
    neutro: float
    frenos: tuple[float, ...]
    """Las que se prueban, de más a menos freno. La primera es el máximo de servicio: la emergencia
    no está nunca."""
    tracciones: tuple[float, ...]
    """De menos a más."""

    @property
    def seguro(self) -> float:
        """Lo que se pone ante cualquier duda."""
        return self.frenos[0]

    @property
    def tope(self) -> float:
        """Hasta dónde se le pide al mod que deje mover la palanca."""
        return self.tracciones[-1]

    def fuerza(self, posicion: float) -> float:
        return abs(posicion - self.neutro)


def puntos_de_freno(cfg: ConfigResuelta) -> dict[float, float]:
    """Lo que ya dice ``fisica.json``: posición → deceleración; vacío si el tren no está medido."""
    if not cfg.tiene("fisica.curva_freno.puntos"):
        return {}
    crudos = cast("Sequence[Sequence[float]]", cfg.valor("fisica.curva_freno.puntos"))
    return {float(p[0]): float(p[1]) for p in crudos}


def palanca_de(cfg: ConfigResuelta, muescas: Mapping[str, Muescas]) -> Palanca:
    """``NoSirve`` si la tracción va en otra palanca o falta algún dato."""
    familia = cfg.valor("tren.familias.mando")
    if familia != "curva":
        raise NoSirve(f"su freno es de la familia «{familia}» y solo hay pruebas para «curva»")
    control = str(cfg.valor("tren.mandos.freno.control"))
    neutro = cfg.numero("tren.mandos.freno.neutro")
    fondo = cfg.numero("tren.mandos.freno.fondo")
    m = muescas.get(control)
    if m is None:
        raise NoSirve(f"{control} no está en muescas.json")
    lado = 1.0 if fondo > neutro else -1.0

    def de_freno(x: float) -> bool:
        return 1e-3 < (x - neutro) * lado <= abs(fondo - neutro) + 1e-3

    frenos = {x for x in puntos_de_freno(cfg) if de_freno(x) and m.valida(x)} or {
        round(z.minimo + (z.maximo - z.minimo) * p, 2)
        for z in m.lista
        for p in (PARTES if z.es_zona else (0.0,))
        if de_freno(z.minimo) and de_freno(z.maximo)
    }
    sueltos: list[float] = []
    for x in sorted(frenos | {fondo}, key=lambda x: -abs(x - neutro)):
        if not sueltos or abs(x - sueltos[-1]) >= CASI_IGUAL:
            sueltos.append(x)
    # Una zona continua de tracción (M7A: 0,6–1) da varias posiciones, como la de freno: si no, la
    # única sería el tope, y al acercarse al límite no habría con qué ir suave.
    tracciones = sorted(
        {
            round(z.minimo + (z.maximo - z.minimo) * p, 2) if z.es_zona else z.maximo
            for z in m.lista
            if (z.maximo - neutro) * lado < -1e-3
            for p in (PARTES[1:] if z.es_zona else (1.0,))
        },
        key=lambda x: abs(x - neutro),
    )
    if not tracciones:
        raise NoSirve(f"{control} no tiene tracción: con dos palancas, todavía no sé medirlo")
    return Palanca(control, neutro, tuple(sueltos), tuple(tracciones))
