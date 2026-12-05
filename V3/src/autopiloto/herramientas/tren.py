"""Lo que las herramientas leen de ``trenes/<id>/``: física (curva, techo), campos y capturas.

Lectura directa de los JSON, sin resolver capas: las herramientas analizan datos de un tren concreto
y les basta con lo medido (``fisica.json``) y los nombres (``campos.json``, ADR 0005 I.7).
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from autopiloto.config.esquemas import RAIZ_V3, como_dict

Valores = dict[str, object]
"""Una muestra de captura del lab: nombre canónico del campo → valor."""


@dataclass(frozen=True, slots=True)
class Techo:
    """Máximo de servicio del tren (0006): más alto por debajo de ``v_refuerzo_ms``."""

    ms2: float
    v_refuerzo_ms: float = 0.0
    factor_refuerzo: float = 1.0

    def en(self, v_ms: float) -> float:
        return self.ms2 * (self.factor_refuerzo if v_ms < self.v_refuerzo_ms else 1.0)


@dataclass(frozen=True, slots=True)
class CurvaFreno:
    """Curva de mando de ``fisica.json`` (0005 I.1): posición → deceleración en marcha."""

    neutro: float
    puntos: tuple[tuple[float, float], ...]
    """(posición, deceleración), ordenados de más cerca del neutro a más lejos."""

    def decel(self, pos: float) -> float:
        """Lo que pide la palanca. 0 en neutro o tracción; el máximo más allá del último punto."""
        if pos >= self.neutro:
            return 0.0
        anterior = (self.neutro, 0.0)
        for punto in self.puntos:
            if pos >= punto[0]:
                (p0, d0), (p1, d1) = anterior, punto
                return d0 + (d1 - d0) * (p0 - pos) / (p0 - p1)
            anterior = punto
        return anterior[1]


def _json_del_tren(tren: str, nombre: str, raiz: Path) -> dict[str, object]:
    ruta = raiz / "trenes" / tren / nombre
    if not ruta.exists():
        return {}
    return como_dict(json.loads(ruta.read_text(encoding="utf-8"))) or {}


def fisica_del_tren(tren: str, raiz: Path = RAIZ_V3) -> dict[str, object]:
    """``trenes/<tren>/fisica.json`` tal cual; vacío si no hay."""
    return _json_del_tren(tren, "fisica.json", raiz)


def curva_del_tren(tren: str, raiz: Path = RAIZ_V3) -> CurvaFreno | None:
    """``fisica.json`` → ``curva_freno`` (``neutro`` y ``puntos``)."""
    curva = como_dict(fisica_del_tren(tren, raiz).get("curva_freno")) or {}
    neutro, puntos = curva.get("neutro"), curva.get("puntos")
    if not isinstance(neutro, int | float) or not isinstance(puntos, list):
        return None
    pares: list[tuple[float, float]] = []
    for punto in cast("list[object]", puntos):
        if isinstance(punto, list):
            par = cast("list[object]", punto)
            if (
                len(par) == 2
                and isinstance(par[0], int | float)
                and isinstance(par[1], int | float)
            ):
                pares.append((float(par[0]), float(par[1])))
    pares.sort(reverse=True)
    return CurvaFreno(float(neutro), tuple(pares))


def techo_del_tren(tren: str, raiz: Path = RAIZ_V3) -> Techo | None:
    """``fisica.json``: ``decel_max_servicio_ms2`` y ``curva_freno.refuerzo_baja_v`` (0006)."""
    datos = fisica_del_tren(tren, raiz)
    valor = datos.get("decel_max_servicio_ms2")
    if not isinstance(valor, int | float):
        return None
    curva = como_dict(datos.get("curva_freno")) or {}
    refuerzo = como_dict(curva.get("refuerzo_baja_v")) or {}
    v, f = refuerzo.get("v_ms"), refuerzo.get("factor")
    if isinstance(v, int | float) and isinstance(f, int | float):
        return Techo(float(valor), float(v), float(f))
    return Techo(float(valor))


def tren_de_ruta(ruta: Path) -> str | None:
    """Id del tren a partir de ``…/trenes/<id>/…`` (p. ej. una captura en ``investigacion/``)."""
    partes = ruta.resolve().parts
    if "trenes" in partes:
        i = partes.index("trenes")
        if i + 1 < len(partes):
            return partes[i + 1]
    return None


def usar_campos(
    tren: str | None,
    campos: Mapping[str, str],
    genericos: Mapping[str, str],
    raiz: Path = RAIZ_V3,
) -> dict[str, str]:
    """``campos`` (clave interna → nombre canónico) con los nombres de ``campos.json`` del tren.

    ``genericos``: clave interna → nombre genérico (0005 I.7). Lo que el tren no tenga, o si no hay
    tren, se queda como en ``campos``.
    """
    resultado = dict(campos)
    if tren is None:
        return resultado
    datos = _json_del_tren(tren, "campos.json", raiz)
    for clave, generico in genericos.items():
        nombre = datos.get(generico)
        if isinstance(nombre, str):
            resultado[clave] = nombre
    return resultado


def ultima_captura(raiz: Path = RAIZ_V3) -> Path | None:
    """La captura del lab más reciente de ``trenes/*/investigacion/*/captura_*.jsonl``."""
    capturas = sorted(
        raiz.glob("trenes/*/investigacion/*/captura_*.jsonl"), key=lambda p: p.stat().st_mtime
    )
    return capturas[-1] if capturas else None


@dataclass(frozen=True, slots=True)
class Muestra:
    t: float
    v: Valores


@dataclass(frozen=True, slots=True)
class Captura:
    """Una captura del lab (``captura_*.jsonl``): la línea de inicio y las muestras."""

    inicio: dict[str, object]
    muestras: list[Muestra]


def leer_captura(ruta: Path) -> Captura:
    """Las líneas ``tipo: inicio`` y ``tipo: muestra`` (``t`` en s, ``v`` los valores).

    Las líneas que no son JSON (la última, si la captura se cortó) no cuentan.
    """
    inicio: dict[str, object] = {}
    muestras: list[Muestra] = []
    with ruta.open(encoding="utf-8") as f:
        for linea in f:
            try:
                m = como_dict(json.loads(linea)) or {}
            except json.JSONDecodeError:
                continue  # línea a medias: captura en curso o cortada al cerrar el juego
            if m.get("tipo") == "inicio" and not inicio:
                inicio = m
            elif m.get("tipo") == "muestra":
                t, v = m.get("t"), como_dict(m.get("v"))
                if isinstance(t, int | float) and v is not None:
                    muestras.append(Muestra(float(t), v))
    return Captura(inicio, muestras)


def numero(v: Mapping[str, object], campo: str) -> float | None:
    """El valor numérico de ``campo`` (no booleano), o ``None``."""
    x = v.get(campo)
    if isinstance(x, bool) or not isinstance(x, int | float):
        return None
    return float(x)
