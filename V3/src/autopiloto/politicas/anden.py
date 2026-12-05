"""Andén: parar en el punto y no salir hasta que termine el embarque (arquitectura.md § 3.3).

- Solo si el objetivo del HUD dice que hay que parar (``parar_aqui``).
- Frena para ``v = 0`` en la distancia a la parada (el mundo ya eligió cuál, 0006), menos
  ``margen_parada_m``.
- Parado a menos de ``retener_m`` del punto (la tolerancia del juego es ±10 m) o pasado, **retiene**
  hasta ``embarque_ok``. Con el embarque hecho deja de retener; arrancar es cosa del maquinista
  (la v1 solo frena).
"""

from dataclasses import dataclass

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.arbitro import V_PARADO_MS
from autopiloto.nucleo.mundo import EstadoMundo
from autopiloto.nucleo.tipos import Objetivo, Propuesta


@dataclass(frozen=True, slots=True)
class Anden:
    margen_m: float
    retener_m: float
    nombre: str = "anden"
    necesita: frozenset[str] = frozenset({"parar_aqui", "velocidad_ms"})

    @staticmethod
    def de_config(config: ConfigResuelta) -> "Anden":
        return Anden(
            margen_m=config.numero("frenado.margen_parada_m"),
            retener_m=config.numero("frenado.retener_m"),
        )

    def proponer(self, mundo: EstadoMundo) -> Propuesta:
        p, v = mundo.parada, mundo.tren.v_ms
        if p.parar_aqui is not True:
            return Propuesta(self.nombre, nota="el objetivo no es parar aquí")
        if p.dist_m is None or v is None:
            return Propuesta(self.nombre, nota="sin distancia a la parada")
        donde = p.estacion or "parada"
        parado = abs(v) < V_PARADO_MS
        if parado and p.dist_m <= self.retener_m:
            if p.embarque_ok is True:
                return Propuesta(self.nombre, nota=f"{donde}: embarque hecho, puede salir")
            objetivo = Objetivo(self.nombre, 0.0, max(p.dist_m, 0.0), retener=True, motivo=donde)
            return Propuesta(self.nombre, (objetivo,))
        objetivo = Objetivo(
            self.nombre,
            v_obj_ms=0.0,
            distancia_m=p.dist_m,
            margen_m=self.margen_m,
            motivo=f"{donde} a {p.dist_m:.0f} m ({p.fuente})",
        )
        return Propuesta(self.nombre, (objetivo,))
