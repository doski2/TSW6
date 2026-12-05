"""Monta las piezas del núcleo con la configuración resuelta (arquitectura.md § 2).

Es el único sitio que conoce a la vez el núcleo, las políticas y las familias de mando: el núcleo
las recibe construidas y no las importa. Una familia nueva se añade en ``FAMILIAS``.
"""

from collections.abc import Callable, Mapping

from autopiloto import politicas
from autopiloto.config.capas import ConfigResuelta
from autopiloto.config.muescas import Muescas
from autopiloto.mando.curva import MandoCurva, PerfilCurva
from autopiloto.nucleo.arbitro import PerfilArbitro
from autopiloto.nucleo.mundo import PerfilMundo, campos_de
from autopiloto.nucleo.paso import FamiliaMando, Piezas

type Fabrica = Callable[[ConfigResuelta, Mapping[str, Muescas]], FamiliaMando]

FAMILIAS: Mapping[str, Fabrica] = {
    "curva": lambda config, muescas: MandoCurva(PerfilCurva.de_config(config, muescas)),
}


def montar(config: ConfigResuelta, muescas: Mapping[str, Muescas]) -> Piezas:
    familia = config.texto("tren.familias.mando")
    if familia not in FAMILIAS:
        raise ValueError(f"familia de mando sin montar: {familia}")
    return Piezas(
        campos=campos_de(config),
        perfil_mundo=PerfilMundo.de_config(config),
        politicas=politicas.construir(config),
        perfil_arbitro=PerfilArbitro.de_config(config),
        mando=FAMILIAS[familia](config, muescas),
    )
