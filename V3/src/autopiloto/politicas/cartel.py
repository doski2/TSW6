"""Cartel: llegar al cartel siguiente a su límite, menos un margen (arquitectura.md § 3.3).

V2 llegaba a ``límite − 1 mph`` (``REGLAS_FRENOS_P1`` § 1). Solo propone si el límite siguiente es
más bajo que el vigente: si sube, no hay nada que frenar.
"""

from dataclasses import dataclass

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.mundo import EstadoMundo
from autopiloto.nucleo.politica import faltan
from autopiloto.nucleo.tipos import Objetivo, Propuesta


@dataclass(frozen=True, slots=True)
class Cartel:
    margen_ms: float
    margen_m: float
    nombre: str = "cartel"
    necesita: frozenset[str] = frozenset({"limite_siguiente_ms", "dist_limite_m"})

    @staticmethod
    def de_config(config: ConfigResuelta) -> "Cartel":
        return Cartel(
            margen_ms=config.numero("frenado.margen_cartel_ms"),
            margen_m=config.numero("frenado.margen_cartel_m"),
        )

    def proponer(self, mundo: EstadoMundo) -> Propuesta:
        if f := faltan(self, mundo):
            return Propuesta(self.nombre, nota=f"faltan {', '.join(f)}")
        via = mundo.via
        siguiente, dist = via.limite_siguiente_ms, via.dist_limite_m
        assert siguiente is not None and dist is not None
        if via.limite_ms is not None and siguiente >= via.limite_ms:
            return Propuesta(self.nombre, nota="el límite siguiente no baja")
        objetivo = Objetivo(
            self.nombre,
            v_obj_ms=max(0.0, siguiente - self.margen_ms),
            distancia_m=dist,
            margen_m=self.margen_m,
            motivo=f"a {siguiente:.1f} m/s en {dist:.0f} m",
            holgura_ms=siguiente - max(0.0, siguiente - self.margen_ms),
        )
        return Propuesta(self.nombre, (objetivo,))
