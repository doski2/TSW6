"""Paradas de una captura del lab: distancia, nota del juego, puertas, embarque y salida (R-14).

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.analisis_parada [captura.jsonl]

Sin captura, la más reciente de ``trenes/*/investigacion/``. Por cada parada (HasReachedLocation
pasa a true) dice:

- la distancia al punto según cada medida: recta desde el centro del coche (DistanciaParada),
  longitudinal con signo, desde la cabeza (Cabeza) y la precisión/puntuación del juego;
- la secuencia: llegada, puertas (lado), embarque terminado (Carga.bIsConditionMet), cambio de
  objetivo, arranque; con la hora del juego;
- los datos de la formación (longitud, masa, coches) la primera vez que aparecen.

Además compara la distancia de frenado del juego (Tren.DistanciaFrenado) con v²/(2·a) medida.
Los campos que no estén en la captura (builds antiguos) salen como «—». Los que tienen nombre
genérico salen de ``trenes/<id>/campos.json`` (ADR 0005 I.7); el resto son nombres propios del lab.
"""

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from autopiloto.herramientas.consola import salida_utf8
from autopiloto.herramientas.tren import (
    Muestra,
    leer_captura,
    numero,
    tren_de_ruta,
    ultima_captura,
    usar_campos,
)

CAMPOS = {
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
GENERICOS = {
    "v": "velocidad_ms",
    "a": "aceleracion_ms2",
    "hora": "hora",
    "llegado": "parado_ok",
    "recta": "dist_parada_m",
    "cabeza": "dist_parada_cabeza_m",
    "embarque": "embarque_ok",
    "lado_desb": "puertas_lado",
    "masa": "masa_kg",
    "lf": "longitud_m",
}
LADO = {0: "ninguno", 1: "izquierda", 2: "derecha", 3: "ambos"}
V_ARRANCA_MS = 0.5


def fmt(x: object, d: int = 1) -> str:
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "sí" if x else "no"
    if isinstance(x, int | float):
        return f"{x:.{d}f}"
    return str(x)


def hora(v: Mapping[str, object], c: Mapping[str, str]) -> str:
    """``Juego.Hora`` (``AAAA.MM.DD-hh.mm.ss``) → ``hh:mm:ss``."""
    h = v.get(c["hora"])
    return h.split("-")[-1].replace(".", ":") if isinstance(h, str) else "—"


def formacion(ms: Sequence[Muestra], c: Mapping[str, str]) -> list[str]:
    for m in ms:
        v = m.v
        if c["lf"] in v or c["masa"] in v:
            return [
                "Formación: "
                f"longitud coche {fmt(v.get(c['longitud']))} · formación {fmt(v.get(c['lf']))}"
                f" · masa {fmt(v.get(c['masa']), 0)} kg · coches {fmt(v.get(c['coches']), 0)}"
                f" · cabina nº {fmt(v.get(c['cabina']), 0)}"
                f" · confort {fmt(v.get(c['confort']), 3)} m/s²"
                f" · lluvia {fmt(v.get(c['lluvia']), 2)} · humedad {fmt(v.get(c['humedad']), 2)}",
                "  (longitudes en m: confirmado en 20261205, 25,5 m por coche)",
            ]
    return ["Formación: — (captura anterior a 20261120a)"]


def llegadas(ms: Sequence[Muestra], c: Mapping[str, str]) -> list[int]:
    """Índices en los que HasReachedLocation pasa a true."""
    return [
        i
        for i in range(1, len(ms))
        if ms[i].v.get(c["llegado"]) is True and ms[i - 1].v.get(c["llegado"]) is not True
    ]


def eventos(ms: Sequence[Muestra], i: int, c: Mapping[str, str]) -> list[tuple[Muestra, str]]:
    """Lo que pasa después de la llegada ``i``, hasta que el tren arranca."""
    sucesos: list[tuple[Muestra, str]] = []
    prev = ms[i].v
    for m in ms[i + 1 :]:
        x = m.v
        for campo, nombre in (("puerta_fl", "puerta FL"), ("puerta_fr", "puerta FR")):
            a, b = numero(prev, c[campo]), numero(x, c[campo])
            if a is not None and b is not None:
                if a < 0.05 <= b:
                    sucesos.append((m, f"{nombre} se abre"))
                if a > 0.95 >= b:
                    sucesos.append((m, f"{nombre} se cierra"))
        for campo, nombre in (
            ("lado_desb", "lado desbloqueado"),
            ("anden_lado", "andén"),
            ("carga_lado", "lado del paso de carga"),
        ):
            valor = x.get(c[campo])
            if valor is not None and valor != prev.get(c[campo]):
                lado = LADO.get(valor, valor) if isinstance(valor, int) else valor
                sucesos.append((m, f"{nombre} = {lado}"))
        if x.get(c["embarque"]) is True and prev.get(c["embarque"]) is not True:
            sucesos.append((m, "EMBARQUE TERMINADO (bIsConditionMet)"))
        desc = x.get(c["desc"])
        if desc and desc != prev.get(c["desc"]):
            sucesos.append((m, f"objetivo → {desc}"))
        if (numero(x, c["v"]) or 0.0) > V_ARRANCA_MS >= (numero(prev, c["v"]) or 0.0):
            sucesos.append((m, "arranca"))
            break
        prev = x
    return sucesos


def paradas(ms: Sequence[Muestra], c: Mapping[str, str]) -> list[str]:
    indices = llegadas(ms, c)
    if not indices:
        return ["", "Sin paradas (HasReachedLocation nunca pasa a true)."]
    lineas: list[str] = []
    for n, i in enumerate(indices, 1):
        m = ms[i]
        # Última muestra con el objetivo de parada todavía presente (al llegar cambia de paso).
        j = i
        while j > 0 and c["recta"] not in ms[j].v:
            j -= 1
        v = ms[j].v
        lineas += [
            "",
            f"== Parada {n}: t = {m.t:.1f} s, hora {hora(m.v, c)} — {fmt(v.get(c['desc']))} ==",
            f"  Al llegar: recta (centro) {fmt(v.get(c['recta']))} m"
            f" · longitudinal {fmt(v.get(c['long']))} m · lateral {fmt(v.get(c['lat']))} m"
            f" · CABEZA {fmt(v.get(c['cabeza']))} m",
            f"  Nota del juego: precisión {fmt(v.get(c['prec']))}"
            f" · puntuación {fmt(v.get(c['punt']))} % · rango {fmt(v.get(c['rango']))}"
            f" · longitud formación (objetivo) {fmt(v.get(c['lf_obj']))}",
        ]
        for x, texto in eventos(ms, i, c):
            lineas.append(
                f"  t {x.t:7.1f}  {hora(x.v, c)}  {texto}"
                f"  (pasajeros {fmt(x.v.get(c['pasajeros']), 0)})"
            )
    return lineas


def frenado(ms: Sequence[Muestra], c: Mapping[str, str]) -> list[str]:
    """Distancia de frenado del juego frente a v²/(2·a) con la deceleración medida entonces."""
    filas = [m.v for m in ms if c["frenado_juego"] in m.v and (numero(m.v, c["v"]) or 0.0) > 3]
    if not filas:
        return ["", "Distancia de frenado del juego: — (captura anterior a 20261120a)"]
    lineas = [
        "",
        "== Distancia de frenado del juego (GetStoppingDisplacement) ==",
        "  v (m/s)  juego     v²/(2·a) con a medida   a (m/s²)",
    ]
    paso = max(1, len(filas) // 15)
    for v in filas[::paso]:
        vel = numero(v, c["v"]) or 0.0
        a = numero(v, c["a"])
        propia = vel * vel / (2 * -a) if a is not None and a < -0.05 else None
        lineas.append(
            f"  {vel:6.1f}   {fmt(v.get(c['frenado_juego']))}    {fmt(propia)}    {fmt(a, 2)}"
        )
    lineas.append(
        "  (en m; confirmado en 20261205: «juego» = v²/(2·|DecelConfort|),"
        " la distancia a la deceleración de confort)"
    )
    return lineas


def informe(ruta: Path) -> list[str]:
    c = usar_campos(tren_de_ruta(ruta), CAMPOS, GENERICOS)
    captura = leer_captura(ruta)
    ms = captura.muestras
    build = captura.inicio.get("build", "?")
    return [
        f"Captura {ruta.parent.name}/{ruta.name}: build {build}, {len(ms)} muestras",
        *formacion(ms, c),
        *paradas(ms, c),
        *frenado(ms, c),
    ]


def main(argv: Sequence[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else None)
    ap.add_argument("captura", nargs="?", type=Path, help="captura_*.jsonl; sin ella, la última")
    a = ap.parse_args(argv)
    ruta: Path | None = a.captura.resolve() if a.captura else ultima_captura()
    if ruta is None:
        print("No hay capturas en V3/trenes/*/investigacion/.", file=sys.stderr)
        return 1
    print("\n".join(informe(ruta)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
