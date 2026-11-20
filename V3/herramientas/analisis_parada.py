"""Paradas de una captura del lab: distancia, nota del juego, puertas, embarque y salida (R-14).

Uso:
    python -I analisis_parada.py <captura.jsonl>
    python -I analisis_parada.py                 # la captura más reciente de V3/trenes/*/investigacion

Por cada parada (HasReachedLocation pasa a true) imprime:
  - la distancia al punto según cada medida: recta desde el centro del coche (DistanciaParada),
    longitudinal con signo, desde la cabeza (Cabeza) y la precisión/puntuación del juego;
  - la secuencia: llegada, puertas (lado), embarque terminado (Carga.bIsConditionMet), cambio de
    objetivo, arranque; con la hora del juego;
  - datos de la formación (longitud, masa, coches) la primera vez que aparecen.
Además compara la distancia de frenado del juego (Tren.DistanciaFrenado) con v²/(2·a) medida.

Los campos que no estén en la captura (builds antiguos) salen como «—». Los que tienen nombre genérico
salen de `trenes/<id>/campos.json` (ADR 0005 I.7); el resto son nombres propios del lab.
"""
import json
import pathlib
import sys

AQUI = pathlib.Path(__file__).resolve().parent
V3 = AQUI.parent

C = {
    "v": "Function.HUD_GetSpeed.Speed (ms)",
    "a": "Function.HUD_GetAcceleration.Acceleration (ms2)",
    "hora": "Juego.Hora",
    "llegado": "HUD.Objetivo.Property.HasReachedLocation",
    "zona": "HUD.Objetivo.Property.bIsWithinToleranceRange",
    "desc": "HUD.Objetivo.Descripcion",
    "clase": "HUD.Objetivo.Clase",
    "recta": "HUD.Objetivo.DistanciaParada",
    "long": "HUD.Objetivo.Longitudinal",
    "lat": "HUD.Objetivo.Lateral",
    "cabeza": "HUD.Objetivo.Cabeza",
    "prec": "HUD.Objetivo.Precision",
    "punt": "HUD.Objetivo.Puntuacion",
    "rango": "HUD.Objetivo.RangoPrecision",
    "lf_obj": "HUD.Objetivo.LongitudFormacion",
    "embarque": "HUD.Objetivo.Carga.Property.bIsConditionMet",
    "carga_lado": "HUD.Objetivo.Carga.Property.DoorSide",
    "lado_desb": "Tren.LadoDesbloqueado",
    "anden_lado": "Tren.AndenLado",
    "puerta_fl": "PassengerDoor_FL.Property.CurrentInputValue",
    "puerta_fr": "PassengerDoor_FR.Property.CurrentInputValue",
    "pasajeros": "Carga.Pasajeros",
    "frenado_juego": "Tren.DistanciaFrenado",
    "vel_adelante": "Tren.VelocidadAdelante",
    "longitud": "Tren.Longitud",
    "lf": "Tren.LongitudFormacion",
    "masa": "Tren.MasaFormacion",
    "coches": "Tren.Coches",
    "cabina": "Tren.IndiceCabina",
    "confort": "Tren.DecelConfort",
    "lluvia": "Clima.Lluvia",
    "humedad": "Clima.Humedad",
}
GENERICOS = {"v": "velocidad_ms", "a": "aceleracion_ms2", "hora": "hora", "llegado": "parado_ok",
             "recta": "dist_parada_centro_m", "cabeza": "dist_parada_m", "embarque": "embarque_ok",
             "lado_desb": "puertas_lado", "masa": "masa_kg", "lf": "longitud_cm"}
LADO = {0: "ninguno", 1: "izquierda", 2: "derecha", 3: "ambos"}


def tren_de(ruta):
    """Id del tren a partir de la ruta V3/trenes/<id>/investigacion/<sesión>/captura_*.jsonl."""
    p = pathlib.Path(ruta).resolve().parts
    if "trenes" in p and p.index("trenes") + 1 < len(p):
        return p[p.index("trenes") + 1]
    return None


def usar_campos(tren, campos, genericos):
    """Sustituye en `campos` los nombres canónicos por los de trenes/<tren>/campos.json (0005 I.7).
    `genericos`: clave interna → nombre genérico. Lo que el tren no tenga se queda como está."""
    if not tren:
        return None
    ruta = V3 / "trenes" / tren / "campos.json"
    if not ruta.exists():
        return None
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    for clave, generico in genericos.items():
        if generico in datos:
            campos[clave] = datos[generico]
    return ruta


def fmt(x, d=1):
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "sí" if x else "no"
    if isinstance(x, (int, float)):
        return f"{x:.{d}f}"
    return str(x)


def hora(v):
    h = v.get(C["hora"])
    return h.split("-")[-1].replace(".", ":") if isinstance(h, str) else "—"


def cargar(ruta):
    ms = [json.loads(l) for l in open(ruta, encoding="utf-8")]
    inicio = next((m for m in ms if m.get("tipo") == "inicio"), {})
    return inicio, [m for m in ms if m.get("tipo") == "muestra"]


def ultima_captura():
    capturas = sorted(V3.glob("trenes/*/investigacion/*/captura_*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not capturas:
        sys.exit("No hay capturas en V3/trenes/*/investigacion/.")
    return capturas[-1]


def formacion(ms):
    for m in ms:
        v = m["v"]
        if C["lf"] in v or C["masa"] in v:
            print("Formación:", f"longitud coche {fmt(v.get(C['longitud']))}", f"· formación {fmt(v.get(C['lf']))}",
                  f"· masa {fmt(v.get(C['masa']), 0)} kg · coches {fmt(v.get(C['coches']), 0)}",
                  f"· cabina nº {fmt(v.get(C['cabina']), 0)} · confort {fmt(v.get(C['confort']), 3)} m/s²",
                  f"· lluvia {fmt(v.get(C['lluvia']), 2)} · humedad {fmt(v.get(C['humedad']), 2)}")
            print("  (INFERENCE: longitudes en cm; si «longitud coche» ≈ 2600, el coche mide ≈ 26 m)")
            return
    print("Formación: — (captura anterior a 20261120a)")


def paradas(ms):
    llegadas = [i for i in range(1, len(ms))
                if ms[i]["v"].get(C["llegado"]) is True and ms[i - 1]["v"].get(C["llegado"]) is not True]
    if not llegadas:
        print("\nSin paradas (HasReachedLocation nunca pasa a true).")
        return
    for n, i in enumerate(llegadas, 1):
        m = ms[i]
        # Última muestra con el objetivo de parada todavía presente (al llegar cambia de paso).
        j = i
        while j > 0 and C["recta"] not in ms[j]["v"]:
            j -= 1
        v = ms[j]["v"]
        print(f"\n== Parada {n}: t = {m['t']:.1f} s, hora {hora(m['v'])} — {fmt(ms[j]['v'].get(C['desc']))} ==")
        print(f"  Al llegar: recta (centro) {fmt(v.get(C['recta']))} m · longitudinal {fmt(v.get(C['long']))} m"
              f" · lateral {fmt(v.get(C['lat']))} m · CABEZA {fmt(v.get(C['cabeza']))} m")
        print(f"  Nota del juego: precisión {fmt(v.get(C['prec']))} · puntuación {fmt(v.get(C['punt']))} %"
              f" · rango {fmt(v.get(C['rango']))} · longitud formación (objetivo) {fmt(v.get(C['lf_obj']))}")
        # Secuencia hasta el arranque
        eventos = []
        prev = m["v"]
        for k in range(i + 1, len(ms)):
            x = ms[k]["v"]
            t = ms[k]["t"]
            for campo, nombre in (("puerta_fl", "puerta FL"), ("puerta_fr", "puerta FR")):
                a, b = prev.get(C[campo]), x.get(C[campo])
                if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                    if a < 0.05 <= b:
                        eventos.append((t, x, f"{nombre} se abre"))
                    if a > 0.95 >= b:
                        eventos.append((t, x, f"{nombre} se cierra"))
            for campo, nombre in (("lado_desb", "lado desbloqueado"), ("anden_lado", "andén"),
                                  ("carga_lado", "lado del paso de carga")):
                if x.get(C[campo]) != prev.get(C[campo]) and x.get(C[campo]) is not None:
                    eventos.append((t, x, f"{nombre} = {LADO.get(x.get(C[campo]), x.get(C[campo]))}"))
            if x.get(C["embarque"]) is True and prev.get(C["embarque"]) is not True:
                eventos.append((t, x, "EMBARQUE TERMINADO (bIsConditionMet)"))
            if x.get(C["desc"]) != prev.get(C["desc"]) and x.get(C["desc"]):
                eventos.append((t, x, f"objetivo → {x.get(C['desc'])}"))
            if (x.get(C["v"]) or 0) > 0.5 and (prev.get(C["v"]) or 0) <= 0.5:
                eventos.append((t, x, "arranca"))
                prev = x
                break
            prev = x
        for t, x, texto in eventos:
            print(f"  t {t:7.1f}  {hora(x)}  {texto}  (pasajeros {fmt(x.get(C['pasajeros']), 0)})")


def frenado(ms):
    """Distancia de frenado del juego frente a v²/(2·a) con la deceleración medida en ese momento."""
    filas = [m["v"] for m in ms if C["frenado_juego"] in m["v"] and (m["v"].get(C["v"]) or 0) > 3]
    if not filas:
        print("\nDistancia de frenado del juego: — (captura anterior a 20261120a)")
        return
    print("\n== Distancia de frenado del juego (GetStoppingDisplacement) ==")
    print("  v (m/s)  juego     v²/(2·a) con a medida   a (m/s²)")
    paso = max(1, len(filas) // 15)
    for v in filas[::paso]:
        vel, a, d = v.get(C["v"]), v.get(C["a"]), v.get(C["frenado_juego"])
        propia = vel * vel / (2 * -a) if isinstance(a, (int, float)) and a < -0.05 else None
        print(f"  {vel:6.1f}   {fmt(d)}    {fmt(propia)}    {fmt(a, 2)}")
    print("  (INFERENCE: si «juego» ≈ v²/(2·0,45) es la distancia de confort; unidades por confirmar)")


def main(args):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    ruta = pathlib.Path(args[0]).resolve() if args else ultima_captura()
    usar_campos(tren_de(ruta), C, GENERICOS)
    inicio, ms = cargar(ruta)
    print(f"Captura {ruta.parent.name}/{ruta.name}: build {inicio.get('build', '?')}, {len(ms)} muestras")
    formacion(ms)
    paradas(ms)
    frenado(ms)


if __name__ == "__main__":
    main(sys.argv[1:])
