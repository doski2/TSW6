"""El primer semáforo en rojo por delante (ADR 0014), con memoria.

Sale del semáforo siguiente del juego (DriverAid) y de la lista del HUD (``Medidas.semaforos``), que
ve también los de detrás. Como con los carteles:

- una distancia que no cambia aunque el tren avance no es de fiar (el juego lo hace a veces);
- un rojo que desaparece sin que se vea ese semáforo en otro color se recuerda
  ``RECUERDO_ROJO_S``, descontando lo que avanza el tren. Si se ve que ya no está en rojo, se olvida
  al momento.
"""

from dataclasses import dataclass

from autopiloto.nucleo.medidas import ASPECTO_PARADA, Medidas

RECUERDO_ROJO_S = 10.0
"""INFERENCE: lo mismo que los carteles (``mundo.RECUERDO_CARTEL_S``)."""
MISMO_SEMAFORO_M = 30.0
"""A menos de esto, el del juego y el de la lista son el mismo (la lista llega algo tarde)."""
QUIETO_M = 10.0
"""Avanzar esto sin que cambie nada la distancia: está quieta (``mundo.CARTEL_QUIETO_M``)."""


@dataclass(frozen=True, slots=True)
class MemoriaRojo:
    dist_juego_m: float | None = None
    avanzado_m: float = 0.0
    """Lo avanzado sin que cambie ``dist_juego_m``."""
    rojo_m: float | None = None
    t_visto_s: float = 0.0


def seguir_rojo(m: Medidas, avance_m: float, previo: MemoriaRojo) -> MemoriaRojo:
    """``rojo_m`` de la salida: metros al primer rojo, como los da el juego; ``None`` si no hay."""
    d = m.dist_senal_m
    igual = d is not None and d == previo.dist_juego_m
    avanzado = previo.avanzado_m + avance_m if igual else 0.0
    vistos: list[tuple[float, bool]] = []
    """Cada semáforo: (distancia, si está en rojo)."""
    siguiente = None if avanzado > QUIETO_M or m.senal_roja is None else d
    if siguiente is not None:
        vistos.append((siguiente, m.senal_roja is True))
    for s in m.semaforos or ():
        # El del juego es de ahora y la lista, de hace un momento: si son el mismo, vale el primero.
        if siguiente is None or abs(s.dist_m - siguiente) > MISMO_SEMAFORO_M:
            vistos.append((s.dist_m, s.aspecto == ASPECTO_PARADA))
    rojos = [x for x, rojo in vistos if rojo]
    if rojos:
        return MemoriaRojo(d, avanzado, min(rojos), m.t_s)
    if previo.rojo_m is None:
        return MemoriaRojo(d, avanzado)
    estimado = previo.rojo_m - avance_m
    ya_no = any(abs(x - estimado) <= MISMO_SEMAFORO_M for x, _ in vistos)
    if ya_no or estimado <= 0 or m.t_s - previo.t_visto_s > RECUERDO_ROJO_S:
        return MemoriaRojo(d, avanzado)
    return MemoriaRojo(d, avanzado, estimado, previo.t_visto_s)
