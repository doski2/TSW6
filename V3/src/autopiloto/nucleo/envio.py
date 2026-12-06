"""Confirmación de la orden con lo que contesta el mod (contrato-mod.md § 7.3, C4).

Una orden está **confirmada** cuando el mod dice ``aplicada`` con ese ``id`` y lo leído de cada eje
coincide con lo pedido. El ``id`` sube cuando cambia lo pedido o cuando se reenvía. Si en
``CICLOS_CONFIRMAR`` ciclos no se confirma, o el mod la rechaza, se reenvía con un ``id`` nuevo;
tras ``REINTENTOS`` reenvíos, Python deja de conducir (``perdida``) y la traza lo dice.

Sin ejes que mandar (la palanca vuelve al jugador, ``ceder``, ``sin_datos``) se manda una vez la
orden «suelto» (``ejes`` vacíos, ``id`` nuevo; contrato 3.1) para que el mod deje de reaplicar la
anterior; se confirma igual, con ``aplicada`` y sin ejes.

Los ciclos dan tiempo a que el mod reaplique (5 veces como mucho, § 7.2): con menos, se reenviaría
mientras el mod todavía está cruzando una muesca.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

TOLERANCIA = 0.005
"""La misma que la del mod al reaplicar (``puente_config.lua``)."""
CICLOS_CONFIRMAR = 8
"""INFERENCE: 5 reaplicaciones + margen; a 9–10 Hz, menos de 1 s."""
REINTENTOS = 3
"""Como V2 (``AsyncCommandWriter``)."""


@dataclass(frozen=True, slots=True)
class RespuestaOrden:
    """``ciclo.orden`` sin lo que el núcleo no usa."""

    id: int
    estado: str
    leidos: Mapping[str, float | None] = field(default_factory=dict[str, float | None])
    motivo: str | None = None
    antes: Mapping[str, float | None] = field(default_factory=dict[str, float | None])
    """Contrato 3.2: cada eje al empezar el ciclo del mod, antes de escribir (ver ``jugador``)."""


class EstadoEnvio(StrEnum):
    NADA = "nada"
    """Todavía no se ha mandado nada (``orden.id`` 0, contrato § 7.1)."""
    NUEVA = "nueva"
    SUELTA = "suelta"
    """Orden «suelto»: ``ejes`` vacíos con ``id`` nuevo; el mod deja de reaplicar (contrato 3.1)."""
    ESPERA = "espera"
    CONFIRMADA = "confirmada"
    REENVIADA = "reenviada"
    PERDIDA = "perdida"
    """Ni con los reintentos: Python deja de conducir."""


@dataclass(frozen=True, slots=True)
class Envio:
    id: int = 0
    ejes: Mapping[str, float] = field(default_factory=dict[str, float])
    ciclos: int = 0
    reintentos: int = 0
    confirmada: bool = False
    perdida: bool = False


def iguales(a: Mapping[str, float], b: Mapping[str, float | None]) -> bool:
    return a.keys() == b.keys() and all(
        (x := b[k]) is not None and abs(a[k] - x) <= TOLERANCIA for k in a
    )


def _reenviar(envio: Envio, motivo: str) -> tuple[Envio, EstadoEnvio, str]:
    if envio.reintentos >= REINTENTOS:
        perdida = Envio(envio.id, envio.ejes, envio.ciclos, envio.reintentos, perdida=True)
        return perdida, EstadoEnvio.PERDIDA, f"{motivo}; sin confirmar tras {REINTENTOS} reenvíos"
    nueva = Envio(envio.id + 1, envio.ejes, reintentos=envio.reintentos + 1)
    return nueva, EstadoEnvio.REENVIADA, motivo


def enviar(
    ejes: Mapping[str, float], respuesta: RespuestaOrden | None, envio: Envio
) -> tuple[Envio, EstadoEnvio, str]:
    """El envío de este ciclo (su ``id`` es el de la orden), cómo va y por qué."""
    if envio.perdida:
        return envio, EstadoEnvio.PERDIDA, "orden perdida: Python no conduce"
    if not ejes and envio.id == 0:
        return envio, EstadoEnvio.NADA, ""
    if not iguales(ejes, envio.ejes):
        nueva = EstadoEnvio.NUEVA if ejes else EstadoEnvio.SUELTA
        return Envio(envio.id + 1, dict(ejes)), nueva, ""
    if envio.confirmada:
        return envio, EstadoEnvio.CONFIRMADA, ""
    if respuesta is not None and respuesta.id == envio.id:
        if respuesta.estado in ("rechazada", "fallo"):
            return _reenviar(envio, f"{respuesta.estado}: {respuesta.motivo or '?'}")
        if respuesta.estado == "aplicada" and iguales(envio.ejes, respuesta.leidos):
            hecho = Envio(envio.id, envio.ejes, envio.ciclos, envio.reintentos, confirmada=True)
            return hecho, EstadoEnvio.CONFIRMADA, ""
    ciclos = envio.ciclos + 1
    if ciclos >= CICLOS_CONFIRMAR:
        return _reenviar(envio, f"sin confirmar en {CICLOS_CONFIRMAR} ciclos")
    espera = Envio(envio.id, envio.ejes, ciclos, envio.reintentos)
    return espera, EstadoEnvio.ESPERA, ""
