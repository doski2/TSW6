"""Medidas: lo que se sabe del tren en un instante, con nombres genéricos y en unidades SI.

Es la salida de la etapa «normalizar» (arquitectura.md § 3.1). Da igual de dónde venga (el mod o un
log de V2): a partir de aquí el núcleo no sabe de unidades ni de nombres del juego. Un dato que la
fuente no tiene vale ``None``.
"""

from dataclasses import dataclass

MPH_A_MS = 0.44704
"""Una milla por hora en metros por segundo (exacto)."""


@dataclass(frozen=True, slots=True)
class Medidas:
    """Una muestra normalizada. Distancias en m, velocidades en m/s, aceleraciones en m/s²."""

    t_s: float
    """Segundos desde el inicio de la sesión."""
    velocidad_ms: float | None = None
    aceleracion_ms2: float | None = None
    """Negativa al frenar."""
    pendiente_pct: float | None = None
    """Positiva en subida."""
    mando_freno: float | None = None
    """Posición del mando de freno tal como la da el juego (crudo, sin traducir)."""
    limite_ms: float | None = None
    """Límite vigente."""
    limite_siguiente_ms: float | None = None
    dist_limite_m: float | None = None
    """Distancia al cartel siguiente."""
    senal_roja: bool | None = None
    dist_senal_m: float | None = None
    dist_parada_m: float | None = None
    """Distancia al punto de parada según el juego (0006). ``None`` si la fuente no la da."""
    estacion: str | None = None
    """Nombre de la siguiente parada, como lo da el objetivo del HUD."""
