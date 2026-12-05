"""Lo que el núcleo espera de una política (arquitectura.md § 3.3).

Cada política mira el mundo y propone objetivos (y, si hace falta, acciones). No sabe que existen
las demás: el árbitro elige. Los parámetros (márgenes…) los toma de la configuración al construirse,
así ``proponer`` solo depende del mundo.
"""

from typing import Protocol

from autopiloto.nucleo.mundo import EstadoMundo
from autopiloto.nucleo.tipos import Propuesta


class Politica(Protocol):
    @property
    def nombre(self) -> str: ...

    @property
    def necesita(self) -> frozenset[str]:
        """Nombres genéricos sin los que no propone nada (si el tren no los tiene, no se activa)."""
        ...

    def proponer(self, mundo: EstadoMundo) -> Propuesta: ...


def faltan(politica: Politica, mundo: EstadoMundo) -> list[str]:
    """Los campos que ``politica`` necesita y no llegan en este ciclo."""
    return sorted(n for n in politica.necesita if mundo.medidas.valor(n) is None)
