"""Zona: no pasar del límite vigente, también en bajada (arquitectura.md § 3.3).

Si la velocidad pasa de ``límite + margen`` (V2: 0,5 mph; el juego penaliza a partir de 1 mph),
pide volver **al límite** con la deceleración de confort (``fisica.decel_confort_juego_ms2``). La
distancia del objetivo se calcula para que el árbitro, tras descontar el retardo del freno, pida
justo eso. Por debajo de ``límite + margen`` no propone nada: el freno se suelta.

Antes (paso 3) pedía volver en un horizonte de 4 s; en el simulador (paso 6) dejaba ir 1,5 m/s por
encima del límite en bajada, porque la deceleración crecía con Δv/horizonte y no llegaba al umbral.
"""

from dataclasses import dataclass

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.mundo import EstadoMundo
from autopiloto.nucleo.politica import faltan
from autopiloto.nucleo.tipos import Objetivo, Propuesta


@dataclass(frozen=True, slots=True)
class Zona:
    margen_ms: float
    a_ms2: float
    """Con qué deceleración se vuelve al límite."""
    retardo_s: float
    """El del freno desde suelto (``tiempo_muerto_s + tau_s``): el árbitro lo descuenta."""
    nombre: str = "zona"
    necesita: frozenset[str] = frozenset({"limite_ms", "velocidad_ms"})

    @staticmethod
    def de_config(config: ConfigResuelta) -> "Zona":
        return Zona(
            margen_ms=config.numero("frenado.margen_zona_ms"),
            a_ms2=config.numero("fisica.decel_confort_juego_ms2"),
            retardo_s=config.numero("fisica.tiempo_muerto_s") + config.numero("fisica.tau_s"),
        )

    def proponer(self, mundo: EstadoMundo) -> Propuesta:
        if f := faltan(self, mundo):
            return Propuesta(self.nombre, nota=f"faltan {', '.join(f)}")
        limite, v = mundo.via.limite_ms, mundo.tren.v_ms
        assert limite is not None and v is not None
        if v <= limite + self.margen_ms:
            return Propuesta(self.nombre, nota="dentro del límite")
        frenada = (v * v - limite * limite) / (2 * self.a_ms2)
        objetivo = Objetivo(
            self.nombre,
            v_obj_ms=limite,
            distancia_m=frenada + v * self.retardo_s,
            motivo=f"límite {limite:.1f} m/s",
        )
        return Propuesta(self.nombre, (objetivo,))
