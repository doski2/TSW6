"""Los números medidos, para leerlos y para pasarlos a ``fisica.json`` a mano."""

import json
import re
from collections.abc import Mapping, Sequence
from itertools import pairwise
from statistics import median

from autopiloto.medir.numeros import TRAMOS_V, Medicion, Tiempos, Viaje


def propuesta(m: Medicion) -> dict[str, object]:
    """Con la forma de ``fisica.json``; solo lo medido."""
    if m.deriva is None:
        return {}
    deriva = {"c0_ms2": round(m.deriva.c0, 4), "c2_s2_m": round(m.deriva.c2, 6)}
    if m.deriva.con_cuestas:
        deriva["k_pendiente_ms2"] = round(m.deriva.k, 1)
    d: dict[str, object] = {}
    if m.curva:
        curva: dict[str, object] = {
            "puntos": [[c.posicion, round(c.decel_ms2, 2)] for c in reversed(m.curva)]
        }
        factores = [c.baja_ms2 / c.decel_ms2 for c in m.curva if c.baja_ms2 is not None]
        if factores:
            curva["refuerzo_baja_v"] = {"factor": round(median(factores), 2)}
        d["curva_freno"] = curva
    if m.apretar is not None:
        d |= _tiempos(m.apretar)
    if m.soltar is not None:
        d["soltar"] = _tiempos(m.soltar)
    return d | {"deriva": deriva}


def _tiempos(t: Tiempos) -> dict[str, object]:
    return {"tiempo_muerto_s": round(t.muerto_s, 2), "tau_s": round(t.tau_s, 2)}


def _curva(m: Medicion, ahora: Mapping[float, float]) -> list[str]:
    lineas = [
        "| Palanca | Frena (m/s²) | Entre | Frenadas | Por debajo de 8 mph | `fisica.json` |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for c in m.curva:
        baja = "—" if c.baja_ms2 is None else f"{c.baja_ms2:.2f}"
        ya = next((a for x, a in ahora.items() if abs(x - c.posicion) < 0.01), None)
        dif = "—" if ya is None else f"{ya:.2f} ({(c.decel_ms2 / ya - 1) * 100:+.0f} %)"
        entre = f"{c.minimo:.2f}–{c.maximo:.2f}"
        lineas.append(
            f"| {c.posicion:.2f} | {c.decel_ms2:.2f} | {entre} | {c.frenadas} | {baja} | {dif} |"
        )
    return lineas


def _traccion(m: Medicion) -> list[str]:
    if not m.traccion:
        return []
    tramos = " | ".join(f"{a}–{b} m/s" for a, b in pairwise(TRAMOS_V))
    lineas = ["", f"| Tracción (m/s²) | {tramos} |", "| --- |" + " --- |" * (len(TRAMOS_V) - 1)]
    for pos, por_v in m.traccion.items():
        celdas = (f"{por_v[v]:.2f}" if v in por_v else "—" for v in TRAMOS_V[:-1])
        lineas.append(f"| {pos:.2f} | {' | '.join(celdas)} |")
    return lineas


def _json(d: Mapping[str, object]) -> str:
    """Cada punto de la curva en una línea, como en ``fisica.json``."""
    s = json.dumps(d, ensure_ascii=False, indent=2)
    return re.sub(r"\[\s+([\d.]+),\s+([\d.]+)\s+\]", r"[\1, \2]", s)


def texto(viajes: Sequence[Viaje], m: Medicion, ahora: Mapping[float, float]) -> str:
    """``ahora``: los puntos de ``fisica.json``, para comparar."""
    u = viajes[-1]
    masa = "" if u.masa_kg is None else f", {u.masa_kg / 1000:.0f} t"
    tren = "" if u.coches is None else f" Tren de {u.coches:.0f} coches{masa}."
    veces = "1 sesión" if len(viajes) == 1 else f"{len(viajes)} sesiones"
    lineas = [f"# Medidas de {veces}", "", f"La última, {u.nombre}.{tren}", ""]
    if any(v.mojado for v in viajes):
        lineas += ["**Con lluvia o nieve**: puede frenar menos que en seco.", ""]
    if m.deriva is None:
        return "\n".join([*lineas, "Todavía no hay bastante rato en neutro para dar números."])
    lineas += [*_curva(m, ahora), ""]
    for nombre, x in (("Apretar", m.apretar), ("Soltar", m.soltar)):
        dice = "sin medir"
        if x is not None:
            dice = f"{x.muerto_s:.2f} s de retardo y tau {x.tau_s:.2f} s ({x.veces} veces)"
        lineas.append(f"- {nombre}: {dice}.")
    d = m.deriva
    cuesta = f"{d.k:.1f}" if d.con_cuestas else f"sin medir, no ha habido (uso {d.k:.1f})"
    lineas.append(
        f"- En neutro: c0 {d.c0:.4f}, c2 {d.c2:.6f}, cuesta {cuesta}; error {d.rmse:.3f} m/s²."
    )
    return "\n".join(
        [
            *lineas,
            *_traccion(m),
            "",
            "Propuesta para `fisica.json` (no se ha cambiado nada):",
            "",
            "```json",
            _json(propuesta(m)),
            "```",
        ]
    )
