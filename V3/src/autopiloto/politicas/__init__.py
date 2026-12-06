"""Políticas: cada una propone objetivos (cartel, zona, andén y ATC; la señal, más adelante).

No leen ficheros ni mandan mandos (arquitectura.md § 3.3). El núcleo no las importa: las recibe
ya construidas (``construir``).
"""

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.politica import Politica
from autopiloto.politicas.anden import Anden
from autopiloto.politicas.atc import PoliticaAtc
from autopiloto.politicas.cartel import Cartel
from autopiloto.politicas.zona import Zona


def construir(config: ConfigResuelta) -> list[Politica]:
    """Las políticas de la v1 con los parámetros de la configuración (ATC, si lo hay)."""
    lista: list[Politica] = [
        Cartel.de_config(config),
        Zona.de_config(config),
        Anden.de_config(config),
    ]
    if config.tiene("tren.atc"):
        lista.append(PoliticaAtc.de_config(config))
    return lista
