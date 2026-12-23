"""Políticas: cada una propone objetivos (cartel, zona, andén, ATC y semáforo en rojo).

No leen ficheros ni mandan mandos (arquitectura.md § 3.3). El núcleo no las importa: las recibe
ya construidas (``construir``).
"""

from autopiloto.config.capas import ConfigResuelta
from autopiloto.config.senal import para_en_rojo
from autopiloto.nucleo.politica import Politica
from autopiloto.politicas.anden import Anden
from autopiloto.politicas.atc import PoliticaAtc
from autopiloto.politicas.cartel import Cartel
from autopiloto.politicas.senal import Senal
from autopiloto.politicas.zona import Zona


def construir(config: ConfigResuelta) -> list[Politica]:
    """Las políticas de la v1 con los parámetros de la configuración (ATC, si lo hay; el
    semáforo en rojo, si está activado para ese tren)."""
    lista: list[Politica] = [
        Cartel.de_config(config),
        Zona.de_config(config),
        Anden.de_config(config),
    ]
    if config.tiene("tren.atc"):
        lista.append(PoliticaAtc.de_config(config))
    if para_en_rojo(config):
        lista.append(Senal.de_config(config))
    return lista
