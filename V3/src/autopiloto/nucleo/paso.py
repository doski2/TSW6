"""Una vuelta del bucle: ``paso(memoria, lectura, piezas) → (memoria', orden, traza)`` (§ 3).

Con el juego en pausa (``EstadoMundo.pausa``) no se decide nada: ni políticas, ni árbitro, ni
mando, ni jugador; su memoria no cambia y la orden sigue siendo la última (``Modo.PAUSA``).

Función pura (D.2): no lee ficheros ni mira el reloj. Las políticas y la familia de mando llegan ya
construidas en ``Piezas`` (las monta ``autopiloto.montaje`` con la configuración resuelta): el
núcleo no las importa.
"""

import dataclasses
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from autopiloto.nucleo.arbitro import MemoriaArbitro, PerfilArbitro, decidir
from autopiloto.nucleo.envio import Envio, EstadoEnvio, RespuestaOrden, enviar
from autopiloto.nucleo.jugador import MemoriaJugador, ceder_al_jugador
from autopiloto.nucleo.mundo import EstadoMundo, MemoriaMundo, PerfilMundo, actualizar
from autopiloto.nucleo.normalizar import normalizar
from autopiloto.nucleo.politica import Politica
from autopiloto.nucleo.tipos import Decision, Modo, Orden
from autopiloto.nucleo.traza import Traza


class FamiliaMando(Protocol):
    """``Decision`` → ``Orden`` (arquitectura.md § 3.5). La memoria es suya: el núcleo la guarda."""

    def mandar(
        self, decision: Decision, mundo: EstadoMundo, memoria: object
    ) -> tuple[Orden, object]: ...


@dataclass(frozen=True, slots=True)
class Lectura:
    """Lo que trae un ciclo del mod (contrato § 6), ya sin el formato del fichero."""

    seq: int
    t_s: float
    valores: Mapping[str, object]
    """Por nombre canónico."""
    fallos: Mapping[str, str] = field(default_factory=dict[str, str])
    orden: RespuestaOrden | None = None
    retoma: int | None = None
    """El agente vuelve a mandar tras soltar: el ``id`` del «suelto» (el último que vio el mod)."""


@dataclass(frozen=True, slots=True)
class Piezas:
    campos: Mapping[str, object]
    perfil_mundo: PerfilMundo
    politicas: Sequence[Politica]
    perfil_arbitro: PerfilArbitro
    mando: FamiliaMando


@dataclass(frozen=True, slots=True)
class MemoriaNucleo:
    mundo: MemoriaMundo = field(default_factory=MemoriaMundo)
    arbitro: MemoriaArbitro = field(default_factory=MemoriaArbitro)
    mando: object = None
    """La de la familia de mando: el núcleo la guarda sin mirarla."""
    envio: Envio = field(default_factory=Envio)
    jugador: MemoriaJugador = field(default_factory=MemoriaJugador)


def paso(
    memoria: MemoriaNucleo, lectura: Lectura, piezas: Piezas
) -> tuple[MemoriaNucleo, Orden, Traza]:
    if lectura.retoma is not None:
        # Mientras solo miraba creía que sus órdenes se aplicaban: solo vale lo que vio del mundo.
        envio = Envio(id=lectura.retoma, confirmada=True)
        memoria = MemoriaNucleo(mundo=memoria.mundo, envio=envio)
    medidas = normalizar(lectura.t_s, lectura.valores, piezas.campos)
    mundo, m_mundo = actualizar(medidas, memoria.mundo, piezas.perfil_mundo)
    if mundo.pausa:
        return _en_pausa(memoria, m_mundo, mundo, lectura)
    propuestas = tuple(p.proponer(mundo) for p in piezas.politicas)

    if mundo.tren.v_ms is None:
        acciones = tuple(a for p in propuestas for a in p.acciones)
        decision = Decision(Modo.SIN_DATOS, None, "falta velocidad_ms", acciones=acciones)
        m_arbitro = memoria.arbitro
    else:
        decision, m_arbitro = decidir(
            mundo.tren.v_ms,
            propuestas,
            mundo.seguridad,
            piezas.perfil_arbitro,
            memoria.arbitro,
            mundo.tren.decel_ms2,
            mundo.via.pendiente_pct,
            cedida=memoria.jugador.tomada is not None,
            motor_s=mundo.tren.motor_s,
        )

    decision, m_jugador, aviso = ceder_al_jugador(
        decision, lectura.orden, memoria.envio.ejes, memoria.jugador
    )
    orden, m_mando = piezas.mando.mandar(decision, mundo, memoria.mando)
    envio, estado, motivo = enviar(orden.ejes, lectura.orden, memoria.envio)
    if estado is EstadoEnvio.PERDIDA:
        orden = Orden(id=envio.id, acciones=orden.acciones)
    else:
        orden = dataclasses.replace(orden, id=envio.id)

    traza = Traza(
        lectura.seq,
        lectura.t_s,
        mundo,
        propuestas,
        decision,
        orden,
        estado,
        motivo,
        lectura.fallos,
        aviso,
    )
    return MemoriaNucleo(m_mundo, m_arbitro, m_mando, envio, m_jugador), orden, traza


def _en_pausa(
    memoria: MemoriaNucleo, m_mundo: MemoriaMundo, mundo: EstadoMundo, lectura: Lectura
) -> tuple[MemoriaNucleo, Orden, Traza]:
    """La misma orden de antes; el envío sigue confirmándola (el mod aplica también en pausa)."""
    decision = Decision(Modo.PAUSA, None, "el juego está en pausa")
    envio, estado, motivo = enviar(memoria.envio.ejes, lectura.orden, memoria.envio)
    orden = Orden(id=envio.id, ejes=dict(envio.ejes) if not envio.perdida else {})
    traza = Traza(
        lectura.seq, lectura.t_s, mundo, (), decision, orden, estado, motivo, lectura.fallos, ""
    )
    return dataclasses.replace(memoria, mundo=m_mundo, envio=envio), orden, traza
