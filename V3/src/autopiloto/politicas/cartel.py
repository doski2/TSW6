"""Cartel: llegar a cada cartel que baja a su límite, menos un margen (arquitectura.md § 3.3).

Un objetivo por cada cartel más bajo que todos los de antes: el siguiente (del juego) y los de
detrás (``via.carteles``, ADR 0013). El árbitro elige el que más freno pide, así que con
60 → 45 → 20 empieza antes si el 20 está muy cerca del 45. Sin la lista, solo el
siguiente, como antes.

V2 llegaba a ``límite − 1 mph`` (``REGLAS_FRENOS_P1`` § 1). Solo propone si el límite siguiente es
más bajo que el vigente: si sube, no hay nada que frenar.

Con el tren ya al límite del cartel o por debajo, el objetivo es ``mantener``: sigue la frenada, no
la empieza. Al soltar, el freno aún quita ~1 mph; sin esto volvía a apretar a 18 m del cartel
(sesión 20261208T204210Z).

Un límite siguiente de 0 no es un cartel: el juego da 0 (y distancia 0) cuando no sabe cuál es el
siguiente, p. ej. parado al cargar el tren (Fase 5, paso 1, 2026-12-06).
Tampoco lo es uno que no se acerca al avanzar el tren: el mundo lo quita
(``mundo.CARTEL_QUIETO_M``).
"""

import math
from dataclasses import dataclass

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.medidas import CartelVisto
from autopiloto.nucleo.mundo import MISMA_V_MS, EstadoMundo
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
        if siguiente is None or dist is None:
            return Propuesta(self.nombre, nota="sin cartel siguiente (el del juego está quieto)")
        if siguiente <= 0:
            return Propuesta(self.nombre, nota="sin cartel siguiente (el juego da 0)")
        menor = math.inf if via.limite_ms is None else via.limite_ms
        objetivos: list[Objetivo] = []
        # El siguiente va primero: con la misma distancia que el de la lista, gana el del juego.
        todos = (CartelVisto(siguiente, dist), *via.carteles)
        for c in sorted(todos, key=lambda c: c.dist_m):
            if c.v_ms >= menor - (MISMA_V_MS if objetivos else 0.0):
                continue
            menor = c.v_ms
            objetivos.append(self._objetivo(c, mundo.tren.v_ms))
        if not objetivos:
            return Propuesta(self.nombre, nota="el límite siguiente no baja")
        return Propuesta(self.nombre, tuple(objetivos))

    def _objetivo(self, c: CartelVisto, v: float | None) -> Objetivo:
        v_obj = max(0.0, c.v_ms - self.margen_ms)
        return Objetivo(
            self.nombre,
            v_obj_ms=v_obj,
            distancia_m=c.dist_m,
            margen_m=self.margen_m,
            motivo=f"a {c.v_ms:.1f} m/s en {c.dist_m:.0f} m",
            holgura_ms=c.v_ms - v_obj,
            mantener=v is not None and v <= c.v_ms,
        )
