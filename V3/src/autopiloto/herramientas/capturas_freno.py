"""Capturas del lab para analizar el freno: filas con v, a y palanca y lo que se calcula encima.

Los nombres de los campos salen de ``trenes/<id>/campos.json`` (ADR 0005 I.7); ``CAMPOS`` solo
es el valor por defecto (M3A). Lo usa ``analisis_freno``.
"""

import bisect
import itertools
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from autopiloto.herramientas.tren import leer_captura, numero

CAMPOS = {
    "v": "Function.HUD_GetSpeed.Speed (ms)",
    "a": "Function.HUD_GetAcceleration.Acceleration (ms2)",
    "L": "MasterController.Property.CurrentInputValue",
    "g": "Simulation/Axle_1_1.TrackGradient_YOVERX",
    "bp": "Simulation/A-23 Braking Computer.BrakePos",
    "cil": "Simulation/BrakeCylinder_1.Pressure",
    "amps": "Function.HUD_GetAmmeter.Amps",
    "dyn": "Simulation/A-23 Braking Computer.FrontDynamicBrakeForce",
    "fric": "Simulation/Axle_1_1.FrictionForceAtWheel",
    "mot": "Simulation/Axle_1_1.PowertrainForceAtWheel",
    "masa": "Tren.MasaFormacion",
    "coches": "Tren.Coches",
}
GENERICOS = {
    "v": "velocidad_ms",
    "a": "aceleracion_ms2",
    "L": "mando_freno",
    "g": "pendiente_eje",
    "bp": "demanda_freno",
    "cil": "cilindro_pa",
    "amps": "amperios",
    "dyn": "freno_dinamico",
    "fric": "fuerza_aire_eje_n",
    "mot": "fuerza_motor_eje_n",
    "masa": "masa_kg",
    "coches": "coches",
}
"""Clave interna → nombre genérico de ``campos.json``."""
NEUTRO = 0.72
"""Palanca en neutro (M3A); ``fisica.json`` lo sustituye."""
FRENO_MAX = 0.66
"""Por debajo: zona de freno continuo."""
ACSES = -3.99
"""BrakePos ≤ esto = freno máximo: si la palanca no está a fondo, es ACSES."""
PALANCA_MAX = 0.29
"""Palanca a fondo (0,27 → BrakePos −4): ese −4 sí es de la palanca."""
VECINOS = 5
"""dv/dt centrada en ±5 muestras."""


@dataclass(slots=True)
class Fila:
    """Una muestra con v, a y palanca, más lo que se calcula sobre ella."""

    captura: str
    t: float
    v: float
    a: float
    L: float
    dv: float | None = None
    g: float | None = None
    bp: float | None = None
    cil: float | None = None
    """En bar."""
    amps: float | None = None
    dyn: float | None = None
    fric: float | None = None
    mot: float | None = None
    masa: float | None = None
    coches: float | None = None
    s: float = 0.0
    """Distancia recorrida desde el principio de la captura."""
    dt_palanca: float = 0.0
    """Tiempo desde el último cambio de palanca."""
    gm: float | None = 0.0
    """Pendiente media bajo el tren (``poner_media``)."""
    dec: float = 0.0
    """Deceleración con la deriva restada (``curva``)."""


@dataclass(frozen=True, slots=True)
class CapturaFreno:
    filas: list[Fila]
    tiene_g: bool


def cargar(ruta: Path, c: Mapping[str, str]) -> CapturaFreno:
    """Filas de una captura con dv/dt centrada, distancia recorrida y tiempo desde la palanca."""
    ms = leer_captura(ruta).muestras
    filas: list[Fila] = []
    for i, m in enumerate(ms):
        v, a, palanca = numero(m.v, c["v"]), numero(m.v, c["a"]), numero(m.v, c["L"])
        if v is None or a is None or palanca is None:
            continue
        dv = None
        if VECINOS <= i < len(ms) - VECINOS:
            antes, despues = ms[i - VECINOS], ms[i + VECINOS]
            v0, v1 = numero(antes.v, c["v"]), numero(despues.v, c["v"])
            dt = despues.t - antes.t
            if v0 is not None and v1 is not None and dt > 0:
                dv = (v1 - v0) / dt
        cil = numero(m.v, c["cil"])
        f = Fila(ruta.parent.name, m.t, v, a, palanca, dv)
        f.g, f.bp, f.cil = numero(m.v, c["g"]), numero(m.v, c["bp"]), cil and cil / 1e5
        f.amps, f.dyn = numero(m.v, c["amps"]), numero(m.v, c["dyn"])
        f.fric, f.mot = numero(m.v, c["fric"]), numero(m.v, c["mot"])
        f.masa, f.coches = numero(m.v, c["masa"]), numero(m.v, c["coches"])
        filas.append(f)
    s = 0.0
    for prev, f in itertools.pairwise(filas):
        s += abs(f.v) * (f.t - prev.t)
        f.s = s
    t_cambio, ultima = 0.0, None
    for f in filas:
        if ultima is None or abs(f.L - ultima) > 0.004:
            t_cambio, ultima = f.t, f.L
        f.dt_palanca = f.t - t_cambio
    return CapturaFreno(filas, any(f.g is not None for f in filas))


def poner_media(cap: CapturaFreno, largo: float) -> None:
    """Pendiente media sobre los últimos ``largo`` m recorridos (lo que ocupa el tren)."""
    filas = cap.filas
    if not cap.tiene_g:
        for f in filas:
            f.gm = 0.0  # sin pendiente en la captura: se supone llano (R-12, 1.ª captura)
        return
    s = [f.s for f in filas]
    acumulada = [0.0]
    for k in range(1, len(filas)):
        acumulada.append(acumulada[-1] + (filas[k].g or 0.0) * (s[k] - s[k - 1]))
    for k, f in enumerate(filas):
        if largo <= 0:
            f.gm = f.g or 0.0
            continue
        j = bisect.bisect_left(s, s[k] - largo)
        tramo = s[k] - s[j]
        f.gm = (acumulada[k] - acumulada[j]) / tramo if tramo > 0.9 * largo else None


def es_acses(f: Fila) -> bool:
    """Freno máximo que no pide la palanca: lo ha puesto ACSES (se excluye de la curva)."""
    return f.bp is not None and f.bp <= ACSES and f.L > PALANCA_MAX


def es_deriva(f: Fila, neutro: float) -> bool:
    return (
        abs(f.L - neutro) < 0.005
        and f.v > 3
        and f.dv is not None
        and (f.cil is None or f.cil < 1.1)
        and abs(f.amps or 0.0) < 5
    )
