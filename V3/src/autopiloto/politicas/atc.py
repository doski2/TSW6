"""ATC: no pasar de la velocidad que pide la cabina y, si la baja, llegar a tiempo (ADR 0012).

Es aparte del cartel y de la zona: la señal cambia lo que permite la cabina al pasarla, sin aviso
previo en el HUD.

**Mantener**, sin exceso: como la zona con el cartel. Por encima de ``límite + margen`` (0,5 mph)
frena con la deceleración de confort hasta el límite, antes de que suene el aviso (M3A: a +1 mph).
Entre el límite y el margen sigue la frenada, pero no la empieza.

**Corregir**, con exceso: cuando el sistema dice que hay exceso, hay ``plazo_s`` para corregirlo.
Pide una deceleración (no un punto): la que hace falta para llegar a ``límite − bajar_ms`` en lo que
queda del plazo, entre la de confort y el máximo de servicio. Deja de proponer cuando el sistema
da el exceso por corregido (M3A: 1 mph por debajo); el árbitro sigue con el andén o el cartel.

No pulsa el reconocimiento (lo hace el jugador) y no para ante una señal en rojo.
"""

from dataclasses import dataclass

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.mundo import EstadoMundo
from autopiloto.nucleo.politica import faltan
from autopiloto.nucleo.tipos import Objetivo, Propuesta

RESERVA_S = 1.0
"""Se planea para corregir el exceso este tiempo antes del plazo."""
QUEDA_MIN_S = 0.5


@dataclass(frozen=True, slots=True)
class PoliticaAtc:
    plazo_s: float
    bajar_ms: float
    margen_ms: float
    """Cuánto se deja pasar del límite antes de frenar para mantenerlo: menos que el aviso."""
    a_min_ms2: float
    a_max_ms2: float
    retardo_s: float
    """El del freno desde suelto: ese tiempo del plazo no frena."""
    nombre: str = "atc"
    necesita: frozenset[str] = frozenset({"atc_limite_ms", "atc_exceso", "velocidad_ms"})

    @staticmethod
    def de_config(config: ConfigResuelta) -> "PoliticaAtc":
        return PoliticaAtc(
            plazo_s=config.numero("tren.atc.plazo_s"),
            bajar_ms=config.numero("tren.atc.bajar_ms"),
            margen_ms=config.numero("frenado.margen_zona_ms"),
            a_min_ms2=config.numero("fisica.decel_confort_juego_ms2"),
            a_max_ms2=config.numero("fisica.decel_max_servicio_ms2"),
            retardo_s=config.numero("fisica.tiempo_muerto_s") + config.numero("fisica.tau_s"),
        )

    def proponer(self, mundo: EstadoMundo) -> Propuesta:
        if f := faltan(self, mundo):
            return Propuesta(self.nombre, nota=f"faltan {', '.join(f)}")
        atc, v = mundo.atc, mundo.tren.v_ms
        if atc is None or v is None:
            return Propuesta(self.nombre, nota="sin velocidad de cabina")
        if not atc.exceso:
            return self._mantener(v, atc.limite_ms)
        v_obj = max(0.0, atc.limite_ms - self.bajar_ms)
        queda = self.plazo_s - RESERVA_S - max(atc.exceso_s, self.retardo_s)
        a = (v - v_obj) / max(queda, QUEDA_MIN_S)
        a = min(max(a, self.a_min_ms2), self.a_max_ms2)
        objetivo = Objetivo(
            self.nombre,
            v_obj_ms=v_obj,
            distancia_m=max(0.0, v * v - v_obj * v_obj) / (2 * a),
            motivo=f"la cabina pide {atc.limite_ms:.1f} m/s",
            holgura_ms=atc.limite_ms - v_obj,
            a_ms2=a,
        )
        return Propuesta(self.nombre, (objetivo,))

    def _mantener(self, v: float, limite: float) -> Propuesta:
        if v <= limite:
            return Propuesta(self.nombre, nota="dentro de lo que permite el ATC")
        objetivo = Objetivo(
            self.nombre,
            v_obj_ms=limite,
            distancia_m=(v * v - limite * limite) / (2 * self.a_min_ms2),
            motivo=f"mantener {limite:.1f} m/s de la cabina",
            a_ms2=self.a_min_ms2,
            mantener=v <= limite + self.margen_ms,
        )
        return Propuesta(self.nombre, (objetivo,))
