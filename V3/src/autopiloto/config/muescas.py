"""Muescas de una palanca: dónde puede quedarse y dónde se para al cruzar (ADR 0009).

Salen del juego: el catálogo del mod lee ``Notches`` de cada ``UIrregularLeverComponent``
(contrato § 4.2) y la herramienta ``autopiloto.herramientas.muescas`` las guarda en
``trenes/<id>/muescas.json``. Una muesca con mínimo < máximo es una **zona** continua; con
mínimo = máximo, un **punto**. Entre muescas la palanca no se queda: el juego la lleva al extremo
más cercano. ``bloqueo`` (``bBlocker``) = la palanca se para en ella al cruzarla; el mod lo
resuelve reaplicando la orden.

Ejemplo, la M3A (``trenes/m3a_mnr/NOTAS.md`` § Mando)::

    m = Muescas.de_catalogo(catalogo, "MasterController")
    m.valida(0.45), m.valida(0.68)   # True, False
    m.ajustar(0.68)                   # 0.72
    m.bloqueos_entre(0.72, 0.27)      # (0.64,)
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from autopiloto.config.errores import ErrorDeConfig
from autopiloto.config.esquemas import RAIZ_V3, como_dict, leer_json

TOLERANCIA = 0.001
"""Las muescas llegan en float32 (0,63 = 0.6299999952): por debajo de esto es la misma posición."""


@dataclass(frozen=True, slots=True)
class Muesca:
    minimo: float
    maximo: float
    bloqueo: bool = False

    @property
    def es_zona(self) -> bool:
        return self.maximo - self.minimo > TOLERANCIA

    def contiene(self, x: float, tol: float = TOLERANCIA) -> bool:
        return self.minimo - tol <= x <= self.maximo + tol


@dataclass(frozen=True, slots=True)
class Muescas:
    """Las muescas de una palanca, ordenadas de menor a mayor entrada."""

    lista: tuple[Muesca, ...]

    def __post_init__(self) -> None:
        if not self.lista:
            raise ValueError("una palanca sin muescas")

    @staticmethod
    def de_lista(filas: Sequence[Mapping[str, object]]) -> "Muescas":
        """Filas del catálogo (``MinimumInputValue``…) o de ``muescas.json`` (``min``…)."""
        muescas: list[Muesca] = []
        for f in filas:
            lo = f.get("min", f.get("MinimumInputValue"))
            hi = f.get("max", f.get("MaximumInputValue"))
            if not isinstance(lo, int | float) or not isinstance(hi, int | float):
                raise ValueError(f"muesca sin mínimo o máximo: {dict(f)}")
            bloqueo = f.get("bloqueo", f.get("bBlocker"))
            muescas.append(Muesca(round(float(lo), 4), round(float(hi), 4), bloqueo is True))
        return Muescas(tuple(sorted(muescas, key=lambda m: m.minimo)))

    @staticmethod
    def de_catalogo(catalogo: Mapping[str, object], componente: str) -> "Muescas | None":
        """Las del mando ``componente`` en un ``catalogo.json``; ``None`` si no las trae."""
        for x in cast("list[object]", catalogo.get("mandos") or []):
            m = como_dict(x) or {}
            if m.get("nombre") == componente:
                filas = m.get("muescas")
                if isinstance(filas, list) and filas:
                    return Muescas.de_lista(cast("list[Mapping[str, object]]", filas))
                return None
        return None

    def valida(self, x: float) -> bool:
        """Si la palanca puede quedarse en ``x``."""
        return any(m.contiene(x) for m in self.lista)

    def ajustar(self, x: float) -> float:
        """``x`` si es válida (dentro de su zona); si no, el extremo de muesca más cercano."""
        for m in self.lista:
            if m.contiene(x):
                return min(max(x, m.minimo), m.maximo)
        extremos = [v for m in self.lista for v in (m.minimo, m.maximo)]
        return min(extremos, key=lambda v: abs(v - x))

    def bloqueos_entre(self, desde: float, hasta: float) -> tuple[float, ...]:
        """Muescas con bloqueo que la palanca cruza de ``desde`` a ``hasta`` (sin los extremos)."""
        lo, hi = sorted((desde, hasta))
        return tuple(
            m.minimo
            for m in self.lista
            if m.bloqueo and lo + TOLERANCIA < m.minimo and m.maximo < hi - TOLERANCIA
        )

    def a_json(self) -> list[dict[str, object]]:
        return [{"min": m.minimo, "max": m.maximo, "bloqueo": m.bloqueo} for m in self.lista]

    def iguales(self, otro: "Muescas") -> bool:
        """Las mismas muescas, salvo el ruido de float32."""
        return len(self.lista) == len(otro.lista) and all(
            a.bloqueo == b.bloqueo
            and abs(a.minimo - b.minimo) <= TOLERANCIA
            and abs(a.maximo - b.maximo) <= TOLERANCIA
            for a, b in zip(self.lista, otro.lista, strict=True)
        )


def fichero(tren: str, raiz: Path = RAIZ_V3) -> Path:
    return raiz / "trenes" / tren / "muescas.json"


def cargar_muescas(tren: str, raiz: Path = RAIZ_V3) -> dict[str, Muescas]:
    """Las muescas guardadas del tren, por componente; vacío si no tiene ``muescas.json``."""
    f = fichero(tren, raiz)
    if not f.exists():
        return {}
    d = leer_json(f, raiz)
    salida: dict[str, Muescas] = {}
    for nombre, x in (como_dict(d.get("mandos")) or {}).items():
        filas = (como_dict(x) or {}).get("muescas")
        try:
            salida[nombre] = Muescas.de_lista(cast("list[Mapping[str, object]]", filas))
        except ValueError as e:
            raise ErrorDeConfig(f, f"mandos.{nombre}.muescas", str(e)) from e
    return salida
