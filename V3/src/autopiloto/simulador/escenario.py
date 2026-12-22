"""Escenarios: una ruta sintética y de dónde sale el tren (arquitectura.md § 7).

Un escenario son tramos de límite, una parada opcional y la pendiente. ``desde_episodio`` lo saca de
un episodio de V2 (0008): la velocidad, el límite vigente, el cartel siguiente y su distancia de la
primera muestra.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from autopiloto.nucleo.medidas import Medidas
from autopiloto.simulador.semaforo import Semaforo

DESPUES_DEL_CARTEL_M = 400.0
"""Hasta dónde sigue la ruta tras el último cartel: lo bastante para ver si se pasa."""
VISTA_M = 1700.0
"""Hasta dónde llega la lista de carteles: lo menos que dio en el juego (R-16)."""
V_SIN_DISTANCIA_MS = 0.1
"""Como el juego (NOTAS de la M3A, Fase 5 paso 1): por debajo deja de dar la distancia a la parada
y ``parar_aqui``."""


@dataclass(frozen=True, slots=True)
class Parada:
    x_m: float
    estacion: str = "Andén"
    embarque_s: float = 20.0
    """Lo que tarda el embarque una vez parado cerca del punto."""


@dataclass(frozen=True, slots=True)
class Escenario:
    nombre: str
    v0_ms: float
    limites: tuple[tuple[float, float], ...]
    """(desde x en m, límite en m/s), ordenados; el primero desde 0."""
    fin_m: float
    parada: Parada | None = None
    pendiente_pct: float = 0.0
    factor_real: float = 1.0
    palanca0: float = 0.72
    motor0: float = 0.0
    """La parte de la tracción que da el motor al empezar (``TrenSim.motor``)."""
    duracion_max_s: float = 600.0
    jugador: tuple[float, float] | None = None
    """(x en m, posición): ahí el jugador pone la palanca en esa posición y no la suelta (paso 4).
    Desde ese momento el conductor del simulador no acelera."""

    lista_carteles: bool = True
    """El HUD da también los carteles de detrás del siguiente (R-16); ``False``: como antes."""

    atc: tuple[tuple[float, float], ...] = ()
    """(desde x en m, lo que permite el ATC en m/s), el primero desde 0; vacío: sin ATC."""
    semaforo: Semaforo | None = None
    adherencia_ms2: float | None = None
    """Lo más que deja frenar el carril (``TrenSim``); ``None``: todo."""

    def limite(self, x_m: float) -> float:
        actual = self.limites[0][1]
        for desde, lim in self.limites:
            if x_m >= desde:
                actual = lim
        return actual

    def siguiente(self, x_m: float) -> tuple[float, float] | None:
        """(distancia, límite) del próximo cambio de límite por delante."""
        actual = self.limite(x_m)
        for desde, lim in self.limites:
            if desde > x_m and lim != actual:
                return desde - x_m, lim
        return None

    def por_delante(self, x_m: float) -> list[dict[str, float]]:
        """La lista del gancho del HUD (contrato 3.3): cambios de límite, ``dist`` en cm."""
        salida: list[dict[str, float]] = []
        actual = self.limite(x_m)
        for desde, lim in self.limites:
            if x_m < desde <= x_m + VISTA_M and lim != actual:
                salida.append({"v_ms": lim, "dist": (desde - x_m) * 100})
                actual = lim
        return salida

    def cartel_que_baja(self) -> tuple[float, float] | None:
        """(x, límite) del primer cambio que baja: donde se mide si se pasa."""
        for (_, a), (x, b) in zip(self.limites, self.limites[1:], strict=False):
            if b < a:
                return x, b
        return None


def desde_episodio(nombre: str, primera: Medidas) -> Escenario | None:
    """El escenario de un episodio de V2; ``None`` si la primera muestra no trae lo necesario."""
    v, lim, sig, dist = (
        primera.velocidad_ms,
        primera.limite_ms,
        primera.limite_siguiente_ms,
        primera.dist_limite_m,
    )
    if v is None or lim is None or sig is None or dist is None:
        return None
    return Escenario(
        nombre=nombre,
        v0_ms=v,
        limites=((0.0, lim), (dist, sig)),
        fin_m=dist + DESPUES_DEL_CARTEL_M,
        pendiente_pct=primera.pendiente_pct or 0.0,
        palanca0=primera.mando_freno if primera.mando_freno is not None else 0.72,
    )


def genericos(
    esc: Escenario,
    x_m: float,
    v_ms: float,
    a_ms2: float,
    palanca: float,
    embarque_ok: bool,
    rueda_ms: float | None = None,
) -> Mapping[str, object]:
    """Lo que el HUD daría en ``x_m``, por nombre genérico en SI.

    ``v_ms`` es la del tren (la caja); ``rueda_ms``, la de la rueda, que es la que da el juego como
    velocidad (igual salvo patinando).
    """
    d: dict[str, object] = {
        "velocidad_ms": v_ms if rueda_ms is None else rueda_ms,
        "velocidad_caja_ms": v_ms,
        "aceleracion_ms2": a_ms2,
        "mando_freno": palanca,
        "limite_ms": esc.limite(x_m),
        "pendiente_pct": esc.pendiente_pct,
    }
    sig = esc.siguiente(x_m)
    if sig is not None:
        d["dist_limite_m"], d["limite_siguiente_ms"] = sig
    if esc.lista_carteles:
        d["carteles"] = esc.por_delante(x_m)
    if esc.parada is not None:
        d |= {"embarque_ok": embarque_ok, "estacion": esc.parada.estacion}
        if v_ms >= V_SIN_DISTANCIA_MS:
            dist = esc.parada.x_m - x_m
            d |= {"dist_parada_m": dist, "dist_parada_cabeza_m": dist, "parar_aqui": True}
    return d
