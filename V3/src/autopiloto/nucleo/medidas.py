"""Medidas: lo que se sabe del tren en un instante, con nombres genéricos y en unidades SI.

Es la salida de la etapa «normalizar» (arquitectura.md § 3.1). Da igual de dónde venga (el mod o un
log de V2): a partir de aquí el núcleo no sabe de unidades ni de nombres del juego. Un dato que la
fuente no tiene vale ``None``.

Los campos con nombre propio son los que usa el núcleo de la v1. Cualquier otro campo genérico de
``campos.json`` (el freno dinámico, los de un sistema de seguridad nuevo…) va a ``otros``, ya en SI:
un tren nuevo no obliga a cambiar este tipo. ``valor(nombre)`` busca en los dos sitios.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field, fields

MPH_A_MS = 0.44704
"""Una milla por hora en metros por segundo (exacto)."""

ASPECTO_PARADA = 2
"""``ESignalAspectClass`` del juego: 0 = vía libre, 1 = anuncio, 2 = parada (R-14)."""

type Valor = float | bool | str


@dataclass(frozen=True, slots=True)
class CartelVisto:
    """Un cartel por delante: su límite y a qué distancia está."""

    v_ms: float
    dist_m: float


@dataclass(frozen=True, slots=True)
class SemaforoVisto:
    """Un semáforo por delante: su aspecto (``ASPECTO_PARADA`` = rojo) y a qué distancia está."""

    aspecto: int
    dist_m: float


@dataclass(frozen=True, slots=True)
class Medidas:
    """Una muestra normalizada. Distancias en m, velocidades en m/s, aceleraciones en m/s²."""

    t_s: float
    """Segundos desde el inicio de la sesión."""
    velocidad_ms: float | None = None
    aceleracion_ms2: float | None = None
    """Negativa al frenar."""
    pendiente_pct: float | None = None
    """Positiva en subida."""
    mando_freno: float | None = None
    """Posición del mando de freno tal como la da el juego (crudo, sin traducir)."""
    demanda_freno: float | None = None
    """Lo que pide el freno del tren (M3A: ``BrakePos``, −4 = máximo de servicio o ACSES)."""
    limite_ms: float | None = None
    """Límite vigente."""
    limite_siguiente_ms: float | None = None
    dist_limite_m: float | None = None
    """Distancia al cartel siguiente."""
    carteles: tuple[CartelVisto, ...] | None = None
    """Los próximos cambios de límite, de cerca a lejos (R-16); ``None`` si no llegan."""
    semaforos: tuple[SemaforoVisto, ...] | None = None
    """Los semáforos por delante, de cerca a lejos (R-16); ``None`` si no llegan. Solo informan."""
    aspecto_senal: int | None = None
    """``ASPECTO_PARADA`` = roja."""
    senal_roja: bool | None = None
    dist_senal_m: float | None = None
    dist_parada_m: float | None = None
    """Distancia al punto de parada según el juego, válida desde lejos (0006)."""
    dist_parada_cabeza_m: float | None = None
    """Desde la cabeza del tren, negativa si se ha pasado; solo vale cerca de la parada (0006)."""
    parar_aqui: bool | None = None
    embarque_ok: bool | None = None
    estacion: str | None = None
    """Nombre de la siguiente parada, como lo da el objetivo del HUD."""
    masa_kg: float | None = None
    longitud_m: float | None = None
    otros: Mapping[str, Valor] = field(default_factory=dict[str, Valor])
    """Los demás campos genéricos, por nombre (ya en SI)."""

    def valor(self, nombre: str) -> Valor | None:
        """El campo genérico ``nombre``, tenga nombre propio o esté en ``otros``."""
        if nombre in _PROPIOS:
            v: object = getattr(self, nombre)
            return v if isinstance(v, float | int | bool | str) else None
        return self.otros.get(nombre)


_PROPIOS = frozenset(f.name for f in fields(Medidas)) - {"t_s", "otros"}
NOMBRES_PROPIOS = _PROPIOS
"""Los campos de ``Medidas`` con nombre propio (sin ``t_s`` ni ``otros``)."""
