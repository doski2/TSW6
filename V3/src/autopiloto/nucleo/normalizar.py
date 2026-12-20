"""Normalizar: valores del mod (nombres canónicos) → ``Medidas`` (arquitectura.md § 3.1).

``campos.json`` dice qué nombre canónico tiene cada nombre genérico. Las unidades van en el nombre
genérico (0005 I.2): ``_cm`` se pasa a metros y cambia de nombre (``dist_senal_cm`` →
``dist_senal_m``); ``_ms``, ``_ms2``, ``_m``, ``_kg``, ``_pa``… ya están en SI. Es la única
etapa que sabe de unidades del juego.

``carteles`` (``[{v_ms, dist}]``) y ``semaforos`` (``[{aspecto, dist}]``) son las únicas listas, con
``dist`` en cm, como las dan los ganchos del HUD (contrato 3.3, R-16).

El normalizador de los logs de V2 está en ``adaptadores/ficheros/log_v2.py`` (otras claves, mismas
``Medidas``).
"""

import math
from collections.abc import Mapping, Sequence
from typing import cast

from autopiloto.nucleo.medidas import (
    ASPECTO_PARADA,
    NOMBRES_PROPIOS,
    CartelVisto,
    Medidas,
    SemaforoVisto,
    Valor,
)

_CONVERSIONES: dict[str, tuple[str, float]] = {"_cm": ("_m", 0.01)}
"""Sufijo del juego → (sufijo en SI, factor)."""

_BOOLEANOS = frozenset({"parar_aqui", "embarque_ok"})
_ENTEROS = frozenset({"aspecto_senal"})
_TEXTOS = frozenset({"estacion"})


def _limpio(v: object) -> Valor | None:
    """Número finito, booleano o texto; lo demás (tablas, ``NaN``) no es un dato."""
    if isinstance(v, bool | str):
        return v
    if isinstance(v, int | float):
        return float(v) if math.isfinite(v) else None
    return None


def en_si(nombre: str, v: Valor) -> tuple[str, Valor]:
    """El nombre y el valor en SI según el sufijo del nombre genérico."""
    for sufijo, (nuevo, factor) in _CONVERSIONES.items():
        if nombre.endswith(sufijo) and isinstance(v, float):
            return nombre[: -len(sufijo)] + nuevo, v * factor
    return nombre, v


def _tipado(nombre: str, v: Valor) -> Valor | None:
    if nombre in _BOOLEANOS:
        return v if isinstance(v, bool) else None
    if nombre in _TEXTOS:
        return v if isinstance(v, str) else None
    if nombre in _ENTEROS:
        return int(v) if isinstance(v, float) else None
    return v if isinstance(v, float) else None


def _lista(v: object, clave: str) -> list[tuple[float, float]] | None:
    """La lista del mod como (``clave``, metros), de cerca a lejos y sin los elementos a medias.

    Vacía llega como ``{}``."""
    if not isinstance(v, Sequence) or isinstance(v, str):
        return [] if isinstance(v, Mapping) else None
    salida: list[tuple[float, float]] = []
    for x in cast("Sequence[object]", v):
        if not isinstance(x, Mapping):
            continue
        e = cast("Mapping[str, object]", x)
        valor, dist = _limpio(e.get(clave)), _limpio(e.get("dist"))
        if isinstance(valor, float) and isinstance(dist, float) and dist > 0:
            salida.append((valor, dist * 0.01))
    return sorted(salida, key=lambda x: x[1])


def _carteles(v: object) -> tuple[CartelVisto, ...] | None:
    lista = _lista(v, "v_ms")
    return None if lista is None else tuple(CartelVisto(x, d) for x, d in lista if x > 0)


def _semaforos(v: object) -> tuple[SemaforoVisto, ...] | None:
    lista = _lista(v, "aspecto")
    return None if lista is None else tuple(SemaforoVisto(int(x), d) for x, d in lista)


def normalizar(t_s: float, valores: Mapping[str, object], campos: Mapping[str, object]) -> Medidas:
    """``valores``: por nombre canónico (``ciclo.v``). ``campos``: genérico → canónico."""
    propios: dict[str, object] = {}
    otros: dict[str, Valor] = {}
    for generico, canonico in campos.items():
        if generico.startswith("_") or not isinstance(canonico, str):
            continue
        if generico == "carteles":
            propios[generico] = _carteles(valores.get(canonico))
            continue
        if generico == "semaforos":
            propios[generico] = _semaforos(valores.get(canonico))
            continue
        crudo = _limpio(valores.get(canonico))
        if crudo is None:
            continue
        nombre, v = en_si(generico, crudo)
        if nombre in NOMBRES_PROPIOS:
            t = _tipado(nombre, v)
            if t is not None:
                propios[nombre] = t
        else:
            otros[nombre] = v
    aspecto = propios.get("aspecto_senal")
    if isinstance(aspecto, int):
        propios["senal_roja"] = aspecto == ASPECTO_PARADA
    return Medidas(t_s=t_s, otros=otros, **cast("dict[str, object]", propios))  # type: ignore[arg-type]
