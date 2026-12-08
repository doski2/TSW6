"""Zona: no pasar del límite vigente, también en bajada (arquitectura.md § 3.3).

Si la velocidad pasa de ``límite + margen`` (V2: 0,5 mph; el juego penaliza a partir de 1 mph),
pide frenar con la deceleración de confort (``fisica.decel_confort_juego_ms2``) hasta volver **al
límite** (0010). Pide la deceleración, no un punto: con un punto, el retardo que sumaba la zona no
era el que descontaba el árbitro ya frenando, lo pedido caía al ciclo siguiente y la palanca
alternaba entre freno y neutro cada 0,1 s (sesión 224017Z).

Entre el límite y ``límite + margen`` el objetivo es ``mantener``: sigue la frenada, no la empieza.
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
    nombre: str = "zona"
    necesita: frozenset[str] = frozenset({"limite_ms", "velocidad_ms"})

    @staticmethod
    def de_config(config: ConfigResuelta) -> "Zona":
        return Zona(
            margen_ms=config.numero("frenado.margen_zona_ms"),
            a_ms2=config.numero("fisica.decel_confort_juego_ms2"),
        )

    def proponer(self, mundo: EstadoMundo) -> Propuesta:
        if f := faltan(self, mundo):
            return Propuesta(self.nombre, nota=f"faltan {', '.join(f)}")
        limite, v = mundo.via.limite_ms, mundo.tren.v_ms
        assert limite is not None and v is not None
        if v <= limite:
            return Propuesta(self.nombre, nota="dentro del límite")
        objetivo = Objetivo(
            self.nombre,
            v_obj_ms=limite,
            distancia_m=(v * v - limite * limite) / (2 * self.a_ms2),
            motivo=f"límite {limite:.1f} m/s",
            a_ms2=self.a_ms2,
            mantener=v <= limite + self.margen_ms,
        )
        return Propuesta(self.nombre, (objetivo,))
