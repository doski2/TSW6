"""``Ciclo`` del contrato → ``Lectura`` del núcleo (arquitectura.md § 3, etapa 1)."""

from autopiloto.adaptadores.mod.contrato import Ciclo
from autopiloto.nucleo.envio import RespuestaOrden
from autopiloto.nucleo.paso import Lectura


def lectura_de(ciclo: Ciclo) -> Lectura:
    o = ciclo.orden
    respuesta = (
        None
        if o is None
        else RespuestaOrden(o.id, o.estado, {k: e.leido for k, e in o.ejes.items()}, o.motivo)
    )
    return Lectura(ciclo.seq, ciclo.t, ciclo.v, ciclo.fallos, respuesta)
