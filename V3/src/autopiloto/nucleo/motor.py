"""Lo que el motor sigue empujando después de quitar la tracción (ADR 0017).

En la M7A el motor no se corta al mover la palanca: baja a cero en línea recta en ~2,15 s, y hasta
entonces no entra el freno aunque la palanca ya esté en él (32 cortes medidos, sesiones del
2026-12-21, igual a 9 que a 71 mph). Yendo a tope, V3 llegaba a los carteles hasta 2,9 mph por
encima.

``seguir_motor`` estima qué parte de la tracción lleva el motor (0–1) a partir de la palanca leída:
sube y baja a ``1 / corte_s`` por segundo. ``prever`` dice qué velocidad gana el tren y cuánto
avanza hasta que el motor llega a cero. Lo que acelera sale de lo medido, no de la ficha: depende de
la velocidad, la carga y los coches.

Sin ``fisica.traccion`` en la ficha no cambia nada (M3A: el motor se corta casi al pasar por el
neutro, y su ``tiempo_muerto_s`` ya cubre lo que queda).
"""

from dataclasses import dataclass

from autopiloto.config.capas import ConfigResuelta

G_MS2 = 9.81
TOLERANCIA_NEUTRO = 0.01
"""La palanca leída no da el neutro exacto."""


@dataclass(frozen=True, slots=True)
class PerfilMotor:
    """``fisica.json`` → ``traccion``."""

    corte_s: float
    """De toda la tracción a cero."""
    neutro: float
    tope: float
    """La posición de la palanca con toda la tracción."""

    @staticmethod
    def de_config(config: ConfigResuelta) -> "PerfilMotor | None":
        if not config.tiene("fisica.traccion"):
            return None
        return PerfilMotor(
            corte_s=config.numero("fisica.traccion.corte_s"),
            neutro=config.numero("fisica.curva_freno.neutro"),
            tope=config.numero("fisica.traccion.tope"),
        )

    def parte(self, palanca: float) -> float:
        """La parte de la tracción que pide la palanca: 0 en neutro o freno, 1 a tope."""
        if abs(palanca - self.neutro) <= TOLERANCIA_NEUTRO:
            return 0.0
        return min(max((palanca - self.neutro) / (self.tope - self.neutro), 0.0), 1.0)


def seguir_motor(
    palanca: float | None, previa: float | None, dt_s: float | None, perfil: PerfilMotor | None
) -> float:
    """La parte de la tracción que lleva el motor ahora. Sin ciclo anterior, la que pide la palanca;
    sin palanca leída, la de antes."""
    if perfil is None:
        return 0.0
    if palanca is None:
        return previa or 0.0
    pide = perfil.parte(palanca)
    if previa is None or perfil.corte_s <= 0:
        return pide
    paso = max(dt_s or 0.0, 0.0) / perfil.corte_s
    return max(pide, previa - paso) if pide < previa else min(pide, previa + paso)


@dataclass(frozen=True, slots=True)
class Empuje:
    """Lo que pasa desde ahora hasta que el motor llega a cero, si se quita ya la tracción."""

    gana_ms: float
    avanza_m: float


def prever(
    v_ms: float, motor_s: float, decel_ms2: float | None, pendiente_pct: float | None
) -> Empuje | None:
    """``None`` si el motor no empuja. ``motor_s``: lo que le queda hasta cero.

    El motor da ahora lo que el tren acelera más lo que le quita la cuesta, y baja en línea recta;
    la cuesta sigue. Sin contar el rozamiento (~0,03 m/s²): sale un poco de más. En una subida
    fuerte el tren puede perder velocidad: ``gana_ms`` es entonces negativa.
    """
    if motor_s <= 0:
        return None
    cuesta = G_MS2 * (pendiente_pct or 0.0) / 100
    motor = max(0.0, cuesta - (decel_ms2 or 0.0))
    return Empuje(
        gana_ms=motor * motor_s / 2 - cuesta * motor_s,
        avanza_m=v_ms * motor_s + motor * motor_s**2 / 3 - cuesta * motor_s**2 / 2,
    )
