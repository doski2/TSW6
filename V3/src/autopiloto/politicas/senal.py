"""Señal: parar antes de un semáforo en rojo y no salir hasta que cambie (ADR 0014).

- Frena para ``v = 0`` a ``margen_m`` del primer rojo; a ``MARGEN_MINIMO_M`` si el punto de parada
  está justo detrás del semáforo (``ANDEN_DETRAS_M``), para no quedarse lejos del andén.
  Al cambiar a otro color, deja de proponer: V3 suelta y arrancar es cosa del maquinista.
- Parado cerca del rojo, **retiene**. Parado lejos, no: se puede avanzar hasta él.
- Con un punto de parada antes del semáforo manda el andén (``anden``) hasta que termine el
  embarque: el margen del semáforo no deja el tren corto en el andén.

No se sabe si el juego mide desde la cabeza o desde el centro del primer coche, ``sin_medir_m``
detrás (``tren.senal.sin_medir_m``): ni en el peor caso se para a menos de ``MARGEN_MINIMO_M``.
Solo se activa con ``frenado.para_en_rojo``.
"""

from dataclasses import dataclass

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.arbitro import V_PARADO_MS
from autopiloto.nucleo.mundo import EstadoMundo, Parada
from autopiloto.nucleo.tipos import Objetivo, Propuesta

MARGEN_MINIMO_M = 5.0
"""Usuario (2026-12-20): como en TSC."""
ANDEN_DETRAS_M = 100.0
"""El punto de parada está «justo detrás» del semáforo a menos de esto."""


@dataclass(frozen=True, slots=True)
class Senal:
    margen_m: float
    retener_m: float
    """Parado a menos de esto de donde tocaba parar, se retiene."""
    sin_medir_m: float = 0.0
    nombre: str = "senal"
    necesita: frozenset[str] = frozenset({"senal_roja", "dist_senal_m", "velocidad_ms"})

    @staticmethod
    def de_config(config: ConfigResuelta) -> "Senal":
        clave = "tren.senal.sin_medir_m"
        return Senal(
            margen_m=config.numero("frenado.margen_senal_m"),
            retener_m=config.numero("frenado.retener_m"),
            sin_medir_m=config.numero(clave) if config.tiene(clave) else 0.0,
        )

    def proponer(self, mundo: EstadoMundo) -> Propuesta:
        dist, v = mundo.via.dist_rojo_m, mundo.tren.v_ms
        if dist is None or v is None:
            return Propuesta(self.nombre, nota="ningún semáforo en rojo a la vista")
        if _anden_antes(mundo.parada, dist):
            return Propuesta(self.nombre, nota="el andén está antes del rojo")
        motivo = f"semáforo rojo a {dist:.0f} m"
        margen = self.margen_m
        if _anden_justo_detras(mundo.parada, dist):
            margen = min(margen, MARGEN_MINIMO_M)
        margen = max(margen, MARGEN_MINIMO_M + self.sin_medir_m)
        if abs(v) < V_PARADO_MS and dist <= margen + self.retener_m:
            objetivo = Objetivo(self.nombre, 0.0, dist, retener=True, motivo=motivo)
        else:
            objetivo = Objetivo(self.nombre, 0.0, dist, margen_m=margen, motivo=motivo)
        return Propuesta(self.nombre, (objetivo,))


def _pendiente(p: Parada) -> float | None:
    """Metros al punto donde hay que parar y aún no se ha hecho el embarque."""
    return p.dist_m if p.parar_aqui is True and p.embarque_ok is not True else None


def _anden_antes(p: Parada, rojo_m: float) -> bool:
    d = _pendiente(p)
    return d is not None and 0.0 <= d <= rojo_m


def _anden_justo_detras(p: Parada, rojo_m: float) -> bool:
    d = _pendiente(p)
    return d is not None and rojo_m < d <= rojo_m + ANDEN_DETRAS_M
