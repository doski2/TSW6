"""Paradas de un servicio según tsw_hud.db (base de datos de V2, solo lectura).

El laboratorio lee el número de servicio del juego (HUD.Objetivo.Servicio, p. ej. «508») y el texto
del objetivo («North White Plains, vía 3 - 06:36:00»). Esta herramienta da el horario completo:
paradas, vía, hora de llegada, hora de salida (fin de LOAD PASSENGERS) y tiempo de parada.

Uso:
    python -I servicio.py 508
    python -I servicio.py 508 --estacion "North White Plains"    # si hay varios 508 en distintas rutas
    python -I servicio.py 508 --json
"""
import argparse
import json
import pathlib
import sqlite3
import sys

DB = pathlib.Path(__file__).resolve().parents[2] / "tsw_hud.db"


def servicios(c, nombre, estacion=None):
    filas = c.execute(
        """select t.id, t.service_name, t.current_service_name, r.name, t.start_time, t.bound
           from timetables t left join routes r on r.id = t.route_id
           where t.service_name = ? or t.current_service_name = ?""", (nombre, nombre)).fetchall()
    if estacion:
        filas = [f for f in filas if c.execute(
            """select 1 from timetable_entries e join locations l on l.id = e.location_id
               where e.timetable_id = ? and l.name like ? limit 1""", (f[0], f"%{estacion}%")).fetchone()]
    return filas


def paradas(c, timetable_id):
    """Junta cada STOP AT LOCATION con la acción de pasajeros que le sigue."""
    out = []
    for orden, accion, lugar, via, llegada, salida, espera in c.execute(
            """select e.sort_order, a.name, l.name, e.structure_number, e.time1, e.time2, e.waiting_time
               from timetable_entries e left join timetable_actions a on a.id = e.action_id
               left join locations l on l.id = e.location_id
               where e.timetable_id = ? order by e.sort_order""", (timetable_id,)):
        if accion == "STOP AT LOCATION":
            out.append({"estacion": lugar, "via": via, "llegada": llegada, "salida": None,
                        "pasajeros": None, "espera": None})
        elif accion in ("LOAD PASSENGERS", "UNLOAD PASSENGERS") and out:
            out[-1].update({"pasajeros": "carga" if accion.startswith("LOAD") else "descarga",
                            "salida": llegada, "espera": espera})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("servicio")
    ap.add_argument("--estacion")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    filas = servicios(c, a.servicio, a.estacion)
    if not filas:
        sys.exit(f"No hay servicio {a.servicio} en {DB}.")
    res = [{"id": f[0], "servicio": f[1], "nombre": f[2], "ruta": f[3], "inicio": f[4], "sentido": f[5],
            "paradas": paradas(c, f[0])} for f in filas]
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return
    for s in res:
        print(f"{s['servicio']} · {s['nombre']} · {s['ruta']} · inicio {s['inicio']} ({s['sentido']})")
        for p in s["paradas"]:
            print(f"  {p['estacion']:<24} vía {p['via'] or '-':<3} llega {p['llegada'] or '-':<8} "
                  f"sale {p['salida'] or '-':<8} {p['pasajeros'] or '':<8} {p['espera'] or ''}")


if __name__ == "__main__":
    main()
