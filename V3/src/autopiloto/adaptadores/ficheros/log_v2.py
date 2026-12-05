"""Lectura de los logs JSONL de V2 (`logs/v2/*.jsonl`) para el arnés de 0008.

Cada tick de V2 se convierte en `Medidas` (arquitectura.md A4) más lo que solo tiene sentido en V2
(`DatosV2`): su propia distancia al andén, su estado de andén y lo que decidió. Significado de los
campos de V2 (R-02 y `V2/scripts/replay_jsonl.py`):

- ``spd_mph``: velocidad. ``eff_mph``: límite vigente del juego (si falta, V2 pone el del cartel
  siguiente o 125 mph). ``lim_mph`` y ``lim_dist_m``: cartel siguiente y su distancia.
- ``stn_dist_m``: distancia al andén **según el plan de V2**; al parar vale ~0 aunque
  ``raw_stn_dist_m`` diga 15–200 m (R-02). No es `DistanciaParada` del juego: por eso no va a
  ``Medidas.dist_parada_m``.
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from autopiloto.nucleo.medidas import MPH_A_MS, Medidas


@dataclass(frozen=True, slots=True)
class DatosV2:
    """Lo que el tick de V2 tiene y no es una medida del juego."""

    seq: int | None
    dist_anden_v2_m: float | None
    dist_anden_bruta_m: float | None
    estado_anden: str | None
    """``STOPPED`` o ``DEPARTING`` (``stn_fsm``); ``None`` fuera del andén."""
    orden: str | None
    """``APPLY``, ``RELEASE``… (``p1.cmd``); ``None`` si no mandó nada."""
    motivo: str | None


@dataclass(frozen=True, slots=True)
class MuestraV2:
    medidas: Medidas
    v2: DatosV2


@dataclass(frozen=True, slots=True)
class CabeceraV2:
    vehiculo: str | None
    ruta: str | None
    servicio: str | None
    commit: str | None
    inicio_utc: str | None


def _num(x: object) -> float | None:
    if isinstance(x, bool) or not isinstance(x, int | float):
        return None
    return float(x)


def _texto(x: object) -> str | None:
    return x if isinstance(x, str) and x else None


def como_dict(x: object) -> dict[str, object] | None:
    """Un objeto JSON como diccionario con claves de texto; ``None`` si no lo es."""
    if not isinstance(x, dict):
        return None
    return {str(k): v for k, v in cast("dict[object, object]", x).items()}


def _mph(x: object) -> float | None:
    v = _num(x)
    return None if v is None else v * MPH_A_MS


def muestra_desde_tick(t: dict[str, object]) -> MuestraV2:
    """Convierte un tick de V2 (``type == "tick"``) en una muestra."""
    t_ms = _num(t.get("t_ms")) or 0.0
    roja = t.get("signal_red")
    medidas = Medidas(
        t_s=t_ms / 1000.0,
        velocidad_ms=_mph(t.get("spd_mph")),
        aceleracion_ms2=_num(t.get("accel_ms2")),
        pendiente_pct=_num(t.get("grad_pct")),
        mando_freno=_num(t.get("mc_input")),
        limite_ms=_mph(t.get("eff_mph")),
        limite_siguiente_ms=_mph(t.get("lim_mph")),
        dist_limite_m=_num(t.get("lim_dist_m")),
        senal_roja=roja if isinstance(roja, bool) else None,
        dist_senal_m=_num(t.get("signal_dist_m")),
        dist_parada_m=None,
        estacion=_texto(t.get("station_name")),
    )
    p1d = como_dict(t.get("p1")) or {}
    seq = _num(t.get("seq"))
    datos = DatosV2(
        seq=None if seq is None else int(seq),
        dist_anden_v2_m=_num(t.get("stn_dist_m")),
        dist_anden_bruta_m=_num(t.get("raw_stn_dist_m")),
        estado_anden=_texto(t.get("stn_fsm")),
        orden=_texto(p1d.get("cmd")),
        motivo=_texto(p1d.get("reason")),
    )
    return MuestraV2(medidas, datos)


def leer_filas(ruta: Path) -> Iterator[dict[str, object]]:
    """Las líneas JSON del log tal cual (sesión, ticks…). Se salta las líneas a medias."""
    with ruta.open(encoding="utf-8", errors="replace") as f:
        for linea in f:
            if not linea.strip():
                continue
            try:
                fila: object = json.loads(linea)
            except json.JSONDecodeError:
                continue  # línea a medias (sesión cortada)
            d = como_dict(fila)
            if d is not None:
                yield d


def leer_cabecera(ruta: Path) -> CabeceraV2:
    """Cabecera de la sesión; lo que falta se deduce del primer tick (logs antiguos)."""
    sesion: dict[str, object] = {}
    servicio: str | None = None
    vehiculo: str | None = None
    for fila in leer_filas(ruta):
        tipo = fila.get("type")
        if tipo == "session":
            sesion = fila
        elif tipo == "session_detect":
            servicio = servicio or _texto(fila.get("service_name"))
        elif tipo == "tick":
            vehiculo = _texto(fila.get("vehicle"))
            servicio = servicio or _texto(fila.get("service_name"))
            break
    return CabeceraV2(
        vehiculo=vehiculo,
        ruta=_texto(sesion.get("route")),
        servicio=servicio,
        commit=_texto(sesion.get("git")),
        inicio_utc=_texto(sesion.get("ts")),
    )


def leer_log_v2(ruta: Path) -> Iterator[MuestraV2]:
    """Las muestras de un log de V2, en orden. Se salta lo que no es tick."""
    for fila in leer_filas(ruta):
        if fila.get("type") == "tick":
            yield muestra_desde_tick(fila)
