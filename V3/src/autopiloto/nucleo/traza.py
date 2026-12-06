"""La traza: una línea por ciclo con lo que el núcleo ha visto y decidido (arquitectura.md § 4).

La escribe un adaptador (log JSONL); la leen el panel, el replay y las herramientas de métricas.
``a_json`` la deja en tipos de JSON: dataclasses → objetos, enums → texto, ``inf`` → ``"inf"``,
conjuntos → listas ordenadas.
"""

import dataclasses
import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum

from autopiloto.nucleo.envio import EstadoEnvio
from autopiloto.nucleo.mundo import EstadoMundo
from autopiloto.nucleo.tipos import Decision, Orden, Propuesta

VERSION = 1


@dataclass(frozen=True, slots=True)
class Traza:
    seq: int
    t_s: float
    mundo: EstadoMundo
    propuestas: tuple[Propuesta, ...]
    decision: Decision
    orden: Orden
    envio: EstadoEnvio
    motivo_envio: str = ""
    fallos: Mapping[str, str] = dataclasses.field(default_factory=dict[str, str])
    """Los campos que el mod no pudo leer este ciclo (``ciclo.fallos``)."""
    jugador: str = ""
    """``toma: …`` o ``devuelve: …`` el ciclo en que el jugador toma o devuelve la palanca."""


def a_json(x: object) -> object:
    if isinstance(x, Enum):
        return x.value
    if isinstance(x, float):
        return x if math.isfinite(x) else ("inf" if x > 0 else "-inf" if x < 0 else None)
    if x is None or isinstance(x, str | int | bool):
        return x
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        return {f.name: a_json(getattr(x, f.name)) for f in dataclasses.fields(x)}
    if isinstance(x, Mapping):
        return {str(k): a_json(v) for k, v in x.items()}  # type: ignore[misc]
    if isinstance(x, frozenset | set):
        return sorted(str(v) for v in x)  # type: ignore[misc]
    if isinstance(x, tuple | list):
        return [a_json(v) for v in x]  # type: ignore[misc]
    return str(x)


def linea(traza: Traza) -> dict[str, object]:
    """La línea del log: ``{"version": 1, ...}``."""
    d = a_json(traza)
    assert isinstance(d, dict)
    return {"version": VERSION, **d}  # type: ignore[dict-item]
