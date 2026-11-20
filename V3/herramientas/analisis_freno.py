"""Análisis del freno de un tren a partir de capturas del lab (R-12, R-14).

Uso:
    python -I analisis_freno.py <captura.jsonl> [<captura.jsonl> ...]
    python -I analisis_freno.py --tren m3a_mnr          # todas las capturas del tren
    python -I analisis_freno.py --tren m3a_mnr --largo 260

Tres análisis, en Python puro (sin numpy):

1. Deriva (palanca en neutro, sin tracción ni freno): a = c0 + c2·v² + k·pendiente media bajo el
   tren. Prueba varias longitudes para la media y dice cuál ajusta mejor (la longitud del tren
   «vista» por el juego).
2. Curva palanca → deceleración en régimen (palanca quieta ≥ 2 s), restando la deriva. También
   frente a `A-23 Braking Computer.BrakePos` (M3A) si está en la captura.
3. Respuesta a cambios de palanca: tiempo muerto (10 %) y constante de tiempo (63 %).

Los nombres de los campos salen de `trenes/<id>/campos.json` (ADR 0005 I.7; el tren se saca de
`--tren` o de la ruta de la captura). CAMPOS solo es el valor por defecto (M3A). El neutro de la
palanca sale de `trenes/<id>/fisica.json` (`curva_freno.neutro`) si existe.
"""
import bisect
import json
import math
import pathlib
import sys
from collections import defaultdict

AQUI = pathlib.Path(__file__).resolve().parent
V3 = AQUI.parent

CAMPOS = {
    "v": "Function.HUD_GetSpeed.Speed (ms)",
    "a": "Function.HUD_GetAcceleration.Acceleration (ms2)",
    "L": "MasterController.Property.CurrentInputValue",
    "g": "Simulation/Axle_1_1.TrackGradient_YOVERX",
    "bp": "Simulation/A-23 Braking Computer.BrakePos",
    "cil": "Simulation/BrakeCylinder_1.Pressure",
    "amps": "Function.HUD_GetAmmeter.Amps",
}
# Clave interna → nombre genérico de campos.json.
GENERICOS = {"v": "velocidad_ms", "a": "aceleracion_ms2", "L": "mando_freno", "g": "pendiente_eje",
             "bp": "demanda_freno", "cil": "cilindro_pa", "amps": "amperios"}
NEUTRO = 0.72          # palanca en neutro (M3A; fisica.json lo sustituye)
FRENO_MAX = 0.66       # por debajo: zona de freno continuo
ACSES = -3.99          # BrakePos ≤ esto = freno máximo (ACSES o palanca a fondo): se excluye
LARGOS = [0, 52, 104, 156, 208, 260, 312, 416]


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


def lstsq(X, y):
    """Mínimos cuadrados por ecuaciones normales (pocas columnas)."""
    n = len(X[0])
    M = [[sum(r[i] * r[j] for r in X) for j in range(n)] + [sum(r[i] * yy for r, yy in zip(X, y))]
         for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda k: abs(M[k][i]))
        M[i], M[p] = M[p], M[i]
        for k in range(n):
            if k != i:
                f = M[k][i] / M[i][i]
                M[k] = [a - f * c for a, c in zip(M[k], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]


def rmse(X, y, co):
    return math.sqrt(sum((sum(a * b for a, b in zip(x, co)) - yy) ** 2 for x, yy in zip(X, y)) / len(y))


def cargar(ruta):
    """Muestras de una captura con dv/dt centrada (±5 muestras), distancia recorrida y tiempo
    desde el último cambio de palanca."""
    ms = [json.loads(l) for l in open(ruta, encoding="utf-8")]
    ms = [m for m in ms if m.get("tipo") == "muestra"]
    filas = []
    for i, m in enumerate(ms):
        v = m["v"]
        if not all(CAMPOS[k] in v for k in ("v", "a", "L")):
            continue
        dv = None
        if 5 <= i < len(ms) - 5 and CAMPOS["v"] in ms[i - 5]["v"] and CAMPOS["v"] in ms[i + 5]["v"]:
            dt = ms[i + 5]["t"] - ms[i - 5]["t"]
            if dt > 0:
                dv = (ms[i + 5]["v"][CAMPOS["v"]] - ms[i - 5]["v"][CAMPOS["v"]]) / dt
        f = {k: v.get(c) for k, c in CAMPOS.items()}
        f.update(t=m["t"], dv=dv, captura=pathlib.Path(ruta).parent.name)
        if f["cil"] is not None:
            f["cil"] /= 1e5
        filas.append(f)
    s, prev = 0.0, None
    for f in filas:
        if prev:
            s += abs(f["v"]) * (f["t"] - prev["t"])
        f["s"], prev = s, f
    tl, Lp = None, None
    for f in filas:
        if Lp is None or abs(f["L"] - Lp) > 0.004:
            tl, Lp = f["t"], f["L"]
        f["dt_L"] = f["t"] - tl
    f0_tiene_g = any(f["g"] is not None for f in filas)
    return filas, f0_tiene_g


def poner_media(filas, tiene_g, largo):
    """Pendiente media sobre los últimos `largo` m recorridos (lo que ocupa el tren)."""
    if not tiene_g:
        for f in filas:
            f["gm"] = 0.0  # sin pendiente en la captura: se supone llano (R-12, 1.ª captura)
        return
    S = [f["s"] for f in filas]
    C = [0.0]
    for k in range(1, len(filas)):
        C.append(C[-1] + (filas[k]["g"] or 0) * (S[k] - S[k - 1]))
    for k, f in enumerate(filas):
        if largo <= 0:
            f["gm"] = f["g"] or 0
            continue
        j = bisect.bisect_left(S, S[k] - largo)
        f["gm"] = (C[k] - C[j]) / (S[k] - S[j]) if S[k] - S[j] > 0.9 * largo else None


def es_deriva(f):
    return (abs(f["L"] - NEUTRO) < 0.005 and f["v"] > 3 and f["dv"] is not None
            and (f["cil"] is None or f["cil"] < 1.1) and abs(f["amps"] or 0) < 5)


def deriva(capturas, largos):
    print("\n== 1. Deriva: a = c0 + c2·v² + k·pendiente media (largo m) ==")
    mejor = None
    for largo in largos:
        X, y = [], []
        for filas, tiene_g in capturas:
            if not tiene_g:
                continue
            poner_media(filas, tiene_g, largo)
            for f in filas:
                if es_deriva(f) and f["gm"] is not None:
                    X.append([1, f["v"] ** 2, f["gm"]])
                    y.append(f["dv"])
        if len(y) < 50:
            continue
        co = lstsq(X, y)
        e = rmse(X, y, co)
        print(f"  largo {largo:4d} m  n {len(y):5d}  a = {co[0]:+.4f} {co[1]:+.6f}·v² {co[2]:+.3f}·g  rmse {e:.4f}")
        if mejor is None or e < mejor[0]:
            mejor = (e, largo, co)
    if mejor:
        print(f"  → mejor: {mejor[1]} m (rmse {mejor[0]:.4f})")
    return mejor


def curva(capturas, largo, co):
    print(f"\n== 2. Palanca → deceleración en régimen (deriva restada, media sobre {largo} m) ==")
    seg = []
    for filas, tiene_g in capturas:
        poner_media(filas, tiene_g, largo)
        for f in filas:
            if (0.2 < f["L"] < FRENO_MAX and f["v"] > 0.3 and f["dv"] is not None and f["dt_L"] >= 2.0
                    and f["gm"] is not None and (f["bp"] is None or f["bp"] > ACSES)):
                f["dec"] = -(f["dv"] - (co[0] + co[1] * f["v"] ** 2 + co[2] * f["gm"]))
                seg.append(f)
    if not seg:
        print("  sin tramos de freno en régimen")
        return
    grupos = defaultdict(list)
    for f in seg:
        grupos[round(f["L"], 2)].append(f)
    print("  palanca    n  decel   v (m/s)     cil (bar)  BrakePos")
    for L in sorted(grupos):
        g = grupos[L]
        if len(g) < 5:
            continue
        med = lambda k: sum(x[k] for x in g if x[k] is not None) / max(1, sum(1 for x in g if x[k] is not None))
        print(f"  {L:.2f}   {len(g):4d}  {med('dec'):.3f}   {min(x['v'] for x in g):4.1f}-{max(x['v'] for x in g):4.1f}"
              f"   {med('cil'):.2f}       {med('bp'):+.2f}")
    X = [[1, f["L"]] for f in seg]
    y = [f["dec"] for f in seg]
    c = lstsq(X, y)
    print(f"  decel = {c[0]:.3f} {c[1]:+.3f}·palanca  (rmse {rmse(X, y, c):.3f}; cero en {-c[0] / c[1]:.3f})")
    con_bp = [f for f in seg if f["bp"] is not None]
    if len(con_bp) > 20:
        X = [[1, f["L"]] for f in con_bp]
        c2 = lstsq(X, [f["bp"] for f in con_bp])
        X3 = [[1, f["bp"]] for f in con_bp]
        c3 = lstsq(X3, [f["dec"] for f in con_bp])
        print(f"  BrakePos = {c2[0]:.3f} {c2[1]:+.3f}·palanca  (−1 en {(-1 - c2[0]) / c2[1]:.3f}, −4 en {(-4 - c2[0]) / c2[1]:.3f})")
        print(f"  decel = {c3[0]:+.3f} {c3[1]:+.3f}·BrakePos  (−4 → {c3[0] - 4 * c3[1]:.2f} m/s²)")


def respuesta(capturas):
    print("\n== 3. Respuesta a cambios de palanca (t desde que se mueve la palanca) ==")
    print("  captura           t      de → a        dec0  dec1   t10%  t63%")
    for filas, _ in capturas:
        k = 1
        while k < len(filas) - 40:
            L0 = filas[k - 1]["L"]
            if not (abs(filas[k]["L"] - L0) > 0.004 and filas[k]["v"] > 2):
                k += 1
                continue
            j = k
            while j < len(filas) - 1 and abs(filas[j + 1]["L"] - filas[j]["L"]) > 0.002:
                j += 1
            L1 = filas[j]["L"]
            fin = j
            while fin < len(filas) - 1 and abs(filas[fin + 1]["L"] - L1) < 0.004 and filas[fin + 1]["t"] - filas[j]["t"] < 4:
                fin += 1
            bp_ok = all(f["bp"] is None or f["bp"] > ACSES for f in filas[max(0, k - 5):fin])
            if (filas[fin]["t"] - filas[j]["t"] >= 3 and abs(L1 - L0) >= 0.03 and min(L0, L1) < FRENO_MAX
                    and bp_ok and filas[fin]["v"] > 1):
                antes = filas[max(0, k - 10):k]
                a0 = sum(-f["a"] for f in antes) / len(antes)
                a1 = sum(-f["a"] for f in filas[fin - 8:fin + 1]) / 9
                t10 = t63 = None
                if abs(a1 - a0) > 0.05:
                    for f in filas[k:fin + 1]:
                        fr = (-f["a"] - a0) / (a1 - a0)
                        if t10 is None and fr >= 0.1:
                            t10 = f["t"] - filas[k]["t"]
                        if fr >= 0.63:
                            t63 = f["t"] - filas[k]["t"]
                            break
                fmt = lambda x: f"{x:.2f}" if x is not None else "  — "
                print(f"  {filas[k]['captura']}  {filas[k]['t']:6.1f}  {L0:.3f} → {L1:.3f}  {a0:.2f}  {a1:.2f}   {fmt(t10)}  {fmt(t63)}")
            k = fin + 1


def main(args):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    largo_fijo, tren = None, None
    if "--largo" in args:
        i = args.index("--largo")
        largo_fijo = float(args[i + 1])
        del args[i:i + 2]
    if "--tren" in args:
        i = args.index("--tren")
        tren = args[i + 1]
        del args[i:i + 2]
        args += [str(p) for p in sorted(V3.glob(f"trenes/{tren}/investigacion/*/captura_*.jsonl"))]
    if not args:
        sys.exit(__doc__)
    global NEUTRO
    tren_id = tren or tren_de(args[0])
    ruta_campos = usar_campos(tren_id, CAMPOS, GENERICOS)
    fisica = V3 / "trenes" / str(tren_id) / "fisica.json"
    if fisica.exists():
        NEUTRO = json.loads(fisica.read_text(encoding="utf-8")).get("curva_freno", {}).get("neutro", NEUTRO)
    print(f"Tren {tren_id}: campos de {ruta_campos.name if ruta_campos else 'CAMPOS por defecto (M3A)'}, neutro {NEUTRO}")
    capturas = [cargar(a) for a in args]
    print("Capturas:", ", ".join(f"{pathlib.Path(a).parent.name} ({len(c[0])} muestras)" for a, c in zip(args, capturas)))
    mejor = deriva(capturas, [largo_fijo] if largo_fijo is not None else LARGOS)
    if not mejor:
        print("  sin tramos de deriva con pendiente: se usa deriva 0")
        mejor = (0, 0, [0, 0, 0])
    curva(capturas, mejor[1], mejor[2])
    respuesta(capturas)


if __name__ == "__main__":
    main(sys.argv[1:])
