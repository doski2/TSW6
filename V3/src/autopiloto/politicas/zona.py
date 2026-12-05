"""Zona: no pasar del límite vigente, también en bajada (arquitectura.md § 3.3).

Si la velocidad pasa de ``límite + margen`` (V2: 0,5 mph; el juego penaliza a partir de 1 mph),
pide volver por debajo en ``horizonte_s`` segundos de marcha. Por debajo no pide nada: el objetivo
existe, pero su deceleración necesaria es 0.
"""

from dataclasses import dataclass

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.mundo import EstadoMundo
from autopiloto.nucleo.politica import faltan
from autopiloto.nucleo.tipos import Objetivo, Propuesta

DISTANCIA_MIN_M = 1.0


@dataclass(frozen=True, slots=True)
class Zona:
    margen_ms: float
    horizonte_s: float
    nombre: str = "zona"
    necesita: frozenset[str] = frozenset({"limite_ms", "velocidad_ms"})

    @staticmethod
    def de_config(config: ConfigResuelta) -> "Zona":
        return Zona(
            margen_ms=config.numero("frenado.margen_zona_ms"),
            horizonte_s=config.numero("frenado.horizonte_zona_s"),
        )

    def proponer(self, mundo: EstadoMundo) -> Propuesta:
        if f := faltan(self, mundo):
            return Propuesta(self.nombre, nota=f"faltan {', '.join(f)}")
        limite, v = mundo.via.limite_ms, mundo.tren.v_ms
        assert limite is not None and v is not None
        objetivo = Objetivo(
            self.nombre,
            v_obj_ms=limite + self.margen_ms,
            distancia_m=max(DISTANCIA_MIN_M, v * self.horizonte_s),
            motivo=f"límite {limite:.1f} m/s",
        )
        return Propuesta(self.nombre, (objetivo,))
