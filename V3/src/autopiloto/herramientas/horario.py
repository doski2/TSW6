"""Paradas de un servicio según ``tsw_hud.db`` (base de datos de V2, solo lectura).

El laboratorio lee el número de servicio del juego (``HUD.Objetivo.Servicio``, p. ej. «508») y el
texto del objetivo («North White Plains, vía 3 - 06:36:00»). Esta herramienta da el horario
completo: paradas, vía, hora de llegada, hora de salida (fin de LOAD PASSENGERS) y tiempo de parada.

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.horario 508
    .venv/Scripts/python -m autopiloto.herramientas.horario 508 --estacion "North White Plains"
    .venv/Scripts/python -m autopiloto.herramientas.horario 508 --json

``--estacion`` separa los servicios con el mismo número en rutas distintas. La base de datos es la
de V2, al lado de ``V3/`` (``--db`` para otra).
"""

import argparse
import json
import sqlite3
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.herramientas.consola import salida_utf8

DB = RAIZ_V3.parent / "tsw_hud.db"


@dataclass(slots=True)
class Parada:
    estacion: str | None
    via: str | None
    llegada: str | None
    salida: str | None = None
    """Fin de la carga o descarga de viajeros."""
    pasajeros: str | None = None
    """``carga`` o ``descarga``."""
    espera: str | None = None
    """Tiempo de parada, «hh:mm:ss»."""


@dataclass(slots=True)
class Servicio:
    id: int
    servicio: str | None
    nombre: str | None
    ruta: str | None
    inicio: str | None
    sentido: str | None
    paradas: list[Parada] = field(default_factory=list[Parada])


def _texto(x: object) -> str | None:
    return None if x is None else str(x)


def servicios(c: sqlite3.Connection, nombre: str, estacion: str | None = None) -> list[Servicio]:
    """Los horarios con ese nombre de servicio; con ``estacion``, solo los que paran en ella."""
    filas: list[tuple[object, ...]] = c.execute(
        """select t.id, t.service_name, t.current_service_name, r.name, t.start_time, t.bound
           from timetables t left join routes r on r.id = t.route_id
           where t.service_name = ? or t.current_service_name = ?""",
        (nombre, nombre),
    ).fetchall()
    if estacion:
        filas = [
            f
            for f in filas
            if c.execute(
                """select 1 from timetable_entries e join locations l on l.id = e.location_id
                   where e.timetable_id = ? and l.name like ? limit 1""",
                (f[0], f"%{estacion}%"),
            ).fetchone()
        ]
    return [
        Servicio(
            int(str(f[0])), _texto(f[1]), _texto(f[2]), _texto(f[3]), _texto(f[4]), _texto(f[5])
        )
        for f in filas
    ]


def paradas(c: sqlite3.Connection, timetable_id: int) -> list[Parada]:
    """Junta cada STOP AT LOCATION con la acción de viajeros que le sigue."""
    out: list[Parada] = []
    entradas: list[tuple[object, ...]] = c.execute(
        """select a.name, l.name, e.structure_number, e.time1, e.waiting_time
           from timetable_entries e left join timetable_actions a on a.id = e.action_id
           left join locations l on l.id = e.location_id
           where e.timetable_id = ? order by e.sort_order""",
        (timetable_id,),
    ).fetchall()
    for accion, lugar, via, hora, espera in entradas:
        if accion == "STOP AT LOCATION":
            out.append(Parada(_texto(lugar), _texto(via), _texto(hora)))
        elif accion in ("LOAD PASSENGERS", "UNLOAD PASSENGERS") and out:
            ultima = out[-1]
            ultima.pasajeros = "carga" if accion == "LOAD PASSENGERS" else "descarga"
            ultima.salida, ultima.espera = _texto(hora), _texto(espera)
    return out


def horario(db: Path, nombre: str, estacion: str | None = None) -> list[Servicio]:
    c = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        res = servicios(c, nombre, estacion)
        for s in res:
            s.paradas = paradas(c, s.id)
        return res
    finally:
        c.close()


def texto(res: Sequence[Servicio]) -> list[str]:
    lineas: list[str] = []
    for s in res:
        lineas.append(f"{s.servicio} · {s.nombre} · {s.ruta} · inicio {s.inicio} ({s.sentido})")
        for p in s.paradas:
            lineas.append(
                f"  {p.estacion or '-':<24} vía {p.via or '-':<3} llega {p.llegada or '-':<8} "
                f"sale {p.salida or '-':<8} {p.pasajeros or '':<8} {p.espera or ''}".rstrip()
            )
    return lineas


def main(argv: Sequence[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else None)
    ap.add_argument("servicio")
    ap.add_argument("--estacion")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--db", type=Path, default=DB)
    a = ap.parse_args(argv)
    db: Path = a.db
    if not db.exists():
        print(f"No está {db}.", file=sys.stderr)
        return 1
    res = horario(db, a.servicio, a.estacion)
    if not res:
        print(f"No hay servicio {a.servicio} en {db}.", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps([asdict(s) for s in res], ensure_ascii=False, indent=2))
    else:
        print("\n".join(texto(res)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
