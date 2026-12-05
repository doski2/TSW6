"""Análisis del freno de un tren a partir de capturas del lab (R-12, R-14).

Uso:
    python -I analisis_freno.py <captura.jsonl> [<captura.jsonl> ...]
    python -I analisis_freno.py --tren m3a_mnr          # todas las capturas del tren
    python -I analisis_freno.py --tren m3a_mnr <captura.jsonl> ...  # solo esas, con los campos del tren
    python -I analisis_freno.py --tren m3a_mnr --largo 260

Tres análisis, en Python puro (sin numpy):

1. Deriva (palanca en neutro, sin tracción ni freno): a = c0 + c2·v² + k·pendiente media bajo el
   tren. Prueba varias longitudes para la media y dice cuál ajusta mejor (la longitud del tren
   «vista» por el juego).
2. Curva palanca → deceleración en régimen (palanca quieta ≥ 2 s), restando la deriva. También
   frente a `A-23 Braking Computer.BrakePos` (M3A) si está en la captura.
3. Respuesta a cambios de palanca: tiempo muerto (10 %) y constante de tiempo (63 %).
4. Freno combinado (M3A): reparto entre freno eléctrico (motores, `PowertrainForceAtWheel`) y de
   aire (`FrictionForceAtWheel`) por palanca y velocidad, y a qué velocidad se apaga el eléctrico.
5. Curva palanca → deceleración por formación (nº de coches y masa con viajeros): ¿frena igual
   un tren más pesado con la misma palanca?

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
    "dyn": "Simulation/A-23 Braking Computer.FrontDynamicBrakeForce",
    "fric": "Simulation/Axle_1_1.FrictionForceAtWheel",
    "mot": "Simulation/Axle_1_1.PowertrainForceAtWheel",
    "masa": "Tren.MasaFormacion",
    "coches": "Tren.Coches",
}
# Clave interna → nombre genérico de campos.json.
GENERICOS = {"v": "velocidad_ms", "a": "aceleracion_ms2", "L": "mando_freno", "g": "pendiente_eje",
             "bp": "demanda_freno", "cil": "cilindro_pa", "amps": "amperios",
             "dyn": "freno_dinamico", "fric": "fuerza_aire_eje_n", "mot": "fuerza_motor_eje_n",
             "masa": "masa_kg", "coches": "coches"}
TRAMOS_V = [0, 1, 2, 3, 4, 6, 8, 10, 15, 20, 25, 35]  # m/s, para el freno combinado
NEUTRO = 0.72          # palanca en neutro (M3A; fisica.json lo sustituye)
FRENO_MAX = 0.66       # por debajo: zona de freno continuo
ACSES = -3.99          # BrakePos ≤ esto = freno máximo: si la palanca no está a fondo, es ACSES
PALANCA_MAX = 0.29     # palanca a fondo (0,27 → BrakePos −4): ese −4 sí es de la palanca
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
    ms = []
    for linea in open(ruta, encoding="utf-8"):
        try:
            ms.append(json.loads(linea))
        except json.JSONDecodeError:
            pass  # línea a medias: captura en curso o cortada al cerrar el juego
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


def es_acses(f):
    """Freno máximo que no pide la palanca: lo ha puesto ACSES (se excluye de la curva)."""
    return f["bp"] is not None and f["bp"] <= ACSES and f["L"] > PALANCA_MAX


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
                    and f["gm"] is not None and not es_acses(f)):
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
    return seg


def media(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def tramo_v(v):
    for lo, hi in zip(TRAMOS_V, TRAMOS_V[1:]):
        if lo <= v < hi:
            return lo, hi
    return TRAMOS_V[-2], TRAMOS_V[-1]


def combinado(seg):
    """Reparto eléctrico/aire en régimen (las muestras de la sección 2), por palanca y velocidad."""
    print("\n== 4. Freno combinado: eléctrico (motores) + aire, por palanca y velocidad ==")
    seg = [f for f in seg if f.get("fric") is not None and f.get("mot") is not None]
    if not seg:
        print("  sin datos de fuerzas en rueda (captura anterior o tren sin esos campos)")
        return
    print("  Fuerzas del eje 1 del coche de cabina, en kN. % eléctrico = |motor| / (aire + |motor|).")
    grupos = defaultdict(list)
    for f in seg:
        grupos[round(f["L"] * 20) / 20].append(f)  # palanca en pasos de 0,05
    apagado = []
    for L in sorted(grupos):
        g = grupos[L]
        if len(g) < 20:
            continue
        print(f"\n  palanca ≈ {L:.2f} ({len(g)} muestras)")
        print("    v (m/s)    n  decel  cil(bar)  aire  motor  %eléc  dinámico")
        por_v = defaultdict(list)
        for f in g:
            por_v[tramo_v(f["v"])].append(f)
        filas = []
        for (lo, hi) in sorted(por_v):
            h = por_v[(lo, hi)]
            if len(h) < 3:
                continue
            aire = media([f["fric"] for f in h]) / 1000
            mot = abs(media([f["mot"] for f in h])) / 1000
            pct = 100 * mot / (aire + mot) if aire + mot > 0 else 0
            filas.append((lo, hi, pct))
            print(f"    {lo:4.0f}-{hi:<4.0f} {len(h):4d}  {media([f['dec'] for f in h]):.2f}   {media([f['cil'] for f in h]) or 0:5.2f}"
                  f"   {aire:5.1f}  {mot:5.1f}  {pct:4.0f} %  {media([f['dyn'] for f in h]) or 0:8.1f}")
        maxpct = max((p for _, _, p in filas), default=0)
        if maxpct > 5:
            bajo = [hi for lo, hi, p in filas if p < 0.25 * maxpct and hi <= 6]
            if bajo:
                apagado.append((L, max(bajo), maxpct))
    for L, v, p in apagado:
        print(f"  → palanca {L:.2f}: el eléctrico (hasta {p:.0f} %) baja de una cuarta parte por debajo de ~{v} m/s")
    print("  (INFERENCE: un solo eje del coche de cabina; los otros coches pueden repartir distinto)")


def por_formacion(seg):
    """Misma curva de la sección 2 separada por formación (coches y masa con viajeros)."""
    print("\n== 5. Palanca → deceleración por formación ==")
    seg = [f for f in seg if f.get("masa") is not None]
    if not seg:
        print("  sin masa en las capturas (anteriores a 20261120a)")
        return
    form = defaultdict(lambda: defaultdict(list))
    for f in seg:
        clave = (int(f["coches"] or 0), round(f["masa"] / 10000) * 10)  # masa en t, de 10 en 10
        form[clave][round(f["L"] * 20) / 20].append(f["dec"])
    palancas = sorted({L for d in form.values() for L in d})
    print("  coches  masa(t)  " + "  ".join(f"{L:.2f}" for L in palancas))
    for (c, t) in sorted(form):
        d = form[(c, t)]
        celdas = [f"{media(d[L]):.2f}" if len(d.get(L, [])) >= 10 else "  — " for L in palancas]
        print(f"  {c:6d}  {t:7d}  " + "  ".join(celdas))
    print("  (decel en m/s² con la deriva restada; «—» = menos de 10 muestras)")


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
            bp_ok = all(not es_acses(f) for f in filas[max(0, k - 5):fin])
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
        if not args:  # sin ficheros: todas las capturas del tren; con ficheros, solo esos
            args = [str(p) for p in sorted(V3.glob(f"trenes/{tren}/investigacion/*/captura_*.jsonl"))]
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
    seg = curva(capturas, mejor[1], mejor[2]) or []
    respuesta(capturas)
    combinado(seg)
    por_formacion(seg)


if __name__ == "__main__":
    main(sys.argv[1:])
