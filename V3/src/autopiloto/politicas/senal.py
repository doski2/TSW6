"""Señal: parar antes de un semáforo en rojo y no salir hasta que cambie (ADR 0014).

- Frena para ``v = 0`` a ``margen_m`` del primer rojo. Al cambiar a otro color, deja de proponer: V3
  suelta y arrancar es cosa del maquinista.
- Parado cerca del rojo, **retiene**. Parado lejos, no: se puede avanzar hasta él.
- Con un punto de parada antes del semáforo manda el andén (``anden``) hasta que termine el
  embarque: el margen del semáforo no deja el tren corto en el andén.

``sin_medir_m`` se suma al margen: no se sabe si el juego mide desde la cabeza o desde el centro del
primer coche (``tren.senal.centro_a_cabeza_m``). Solo se activa con ``frenado.para_en_rojo``.
"""

from dataclasses import dataclass

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.arbitro import V_PARADO_MS
from autopiloto.nucleo.mundo import EstadoMundo, Parada
from autopiloto.nucleo.tipos import Objetivo, Propuesta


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
        clave = "tren.senal.centro_a_cabeza_m"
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
        margen = self.margen_m + self.sin_medir_m
        if abs(v) < V_PARADO_MS and dist <= margen + self.retener_m:
            objetivo = Objetivo(self.nombre, 0.0, dist, retener=True, motivo=motivo)
        else:
            objetivo = Objetivo(self.nombre, 0.0, dist, margen_m=margen, motivo=motivo)
        return Propuesta(self.nombre, (objetivo,))


def _anden_antes(p: Parada, rojo_m: float) -> bool:
    if p.parar_aqui is not True or p.embarque_ok is True or p.dist_m is None:
        return False
    return 0.0 <= p.dist_m <= rojo_m
