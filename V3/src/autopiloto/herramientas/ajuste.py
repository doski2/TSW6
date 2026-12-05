"""Ajustes pequeños en Python puro (sin numpy): mínimos cuadrados, error y medias."""

import math
from collections.abc import Iterable, Sequence


def lstsq(x: Sequence[Sequence[float]], y: Sequence[float]) -> list[float]:
    """Mínimos cuadrados por ecuaciones normales (pocas columnas): ``x·co ≈ y``."""
    n = len(x[0])
    m = [
        [sum(r[i] * r[j] for r in x) for j in range(n)]
        + [sum(r[i] * yy for r, yy in zip(x, y, strict=True))]
        for i in range(n)
    ]
    for i in range(n):
        p = max(range(i, n), key=lambda k: abs(m[k][i]))
        m[i], m[p] = m[p], m[i]
        for k in range(n):
            if k != i:
                f = m[k][i] / m[i][i]
                m[k] = [a - f * c for a, c in zip(m[k], m[i], strict=True)]
    return [m[i][n] / m[i][i] for i in range(n)]


def rmse(x: Sequence[Sequence[float]], y: Sequence[float], co: Sequence[float]) -> float:
    """Raíz del error cuadrático medio del ajuste ``co``."""
    errores = (
        (sum(a * b for a, b in zip(fila, co, strict=True)) - yy) ** 2
        for fila, yy in zip(x, y, strict=True)
    )
    return math.sqrt(sum(errores) / len(y))


def media(xs: Iterable[float | None]) -> float | None:
    """Media de lo que no es ``None``; ``None`` si no queda nada."""
    validos = [x for x in xs if x is not None]
    return sum(validos) / len(validos) if validos else None
