"""El primer semáforo en rojo por delante (ADR 0014), con memoria.

Sale del semáforo siguiente del juego (DriverAid) y de la lista del HUD (``Medidas.semaforos``), que
ve también los de detrás. Como con los carteles:

- una distancia que no cambia aunque el tren avance no es de fiar (el juego lo hace a veces);
- un rojo que desaparece sin que se vea ese semáforo en otro color se recuerda
  ``RECUERDO_ROJO_S``, descontando lo que avanza el tren. Si se ve que ya no está en rojo, se olvida
  al momento;
- uno nuevo no cuenta hasta verlo ``CICLOS_SEGUIDOS`` veces: un dato suelto no frena el tren.
"""

from dataclasses import dataclass

from autopiloto.nucleo.medidas import ASPECTO_PARADA, Medidas

RECUERDO_ROJO_S = 10.0
"""INFERENCE: lo mismo que los carteles (``mundo.RECUERDO_CARTEL_S``)."""
MISMO_SEMAFORO_M = 30.0
"""A menos de esto, el del juego y el de la lista son el mismo (la lista llega algo tarde)."""
QUIETO_M = 10.0
"""Avanzar esto sin que cambie nada la distancia: está quieta (``mundo.CARTEL_QUIETO_M``)."""
CICLOS_SEGUIDOS = 3
"""Como en TSC (Nexus V5). Son unos 0,3 s."""


@dataclass(frozen=True, slots=True)
class RojoVisto:
    dist_m: float
    veces: int
    t_visto_s: float

    @property
    def confirmado(self) -> bool:
        return self.veces >= CICLOS_SEGUIDOS


@dataclass(frozen=True, slots=True)
class MemoriaRojo:
    dist_juego_m: float | None = None
    avanzado_m: float = 0.0
    """Lo avanzado sin que cambie ``dist_juego_m``."""
    rojos: tuple[RojoVisto, ...] = ()
    """De cerca a lejos."""

    @property
    def rojo_m(self) -> float | None:
        """Metros al primer rojo confirmado, como los da el juego; ``None`` si no hay."""
        return next((r.dist_m for r in self.rojos if r.confirmado), None)


def seguir_rojo(m: Medidas, avance_m: float, previo: MemoriaRojo) -> MemoriaRojo:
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
    antes = [RojoVisto(r.dist_m - avance_m, r.veces, r.t_visto_s) for r in previo.rojos]
    ahora: list[RojoVisto] = []
    for x, rojo in vistos:
        if rojo:
            veces = max((r.veces for r in antes if _mismo(r.dist_m, x)), default=0)
            ahora.append(RojoVisto(x, veces + 1, m.t_s))
    for r in antes:
        sin_ver = not any(_mismo(r.dist_m, x) for x, _ in vistos)
        if r.confirmado and sin_ver and r.dist_m > 0 and m.t_s - r.t_visto_s <= RECUERDO_ROJO_S:
            ahora.append(r)
    return MemoriaRojo(d, avanzado, tuple(sorted(ahora, key=lambda r: r.dist_m)))


def _mismo(a_m: float, b_m: float) -> bool:
    return abs(a_m - b_m) <= MISMO_SEMAFORO_M
