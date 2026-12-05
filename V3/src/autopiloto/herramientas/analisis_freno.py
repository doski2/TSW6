"""Análisis del freno de un tren a partir de capturas del lab (R-12, R-14).

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.analisis_freno <captura.jsonl> [...]
    .venv/Scripts/python -m autopiloto.herramientas.analisis_freno --tren m3a_mnr
    .venv/Scripts/python -m autopiloto.herramientas.analisis_freno --tren m3a_mnr <captura.jsonl>
    .venv/Scripts/python -m autopiloto.herramientas.analisis_freno --tren m3a_mnr --largo 260

Con ``--tren`` y sin capturas, todas las del tren. Cinco análisis, en Python puro (sin numpy):

1. Deriva (palanca en neutro, sin tracción ni freno): a = c0 + c2·v² + k·pendiente media bajo el
   tren. Prueba varias longitudes para la media y dice cuál ajusta mejor (la longitud del tren
   «vista» por el juego).
2. Curva palanca → deceleración en régimen (palanca quieta ≥ 2 s), restando la deriva. También
   frente a ``A-23 Braking Computer.BrakePos`` (M3A) si está en la captura.
3. Respuesta a cambios de palanca: tiempo muerto (10 %) y constante de tiempo (63 %).
4. Freno combinado (M3A): reparto entre freno eléctrico (motores, ``PowertrainForceAtWheel``) y de
   aire (``FrictionForceAtWheel``) por palanca y velocidad, y a qué velocidad se apaga el eléctrico.
5. Curva palanca → deceleración por formación (nº de coches y masa con viajeros): ¿frena igual
   un tren más pesado con la misma palanca?

Los nombres de los campos salen de ``trenes/<id>/campos.json`` (ADR 0005 I.7; el tren se saca de
``--tren`` o de la ruta de la captura); ``CAMPOS`` solo es el valor por defecto (M3A). El neutro de
la palanca sale de ``trenes/<id>/fisica.json`` (``curva_freno.neutro``) si existe.
"""

import argparse
import itertools
import sys
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.herramientas.ajuste import lstsq, media, rmse
from autopiloto.herramientas.capturas_freno import (
    CAMPOS,
    FRENO_MAX,
    GENERICOS,
    NEUTRO,
    CapturaFreno,
    Fila,
    cargar,
    es_acses,
    es_deriva,
    poner_media,
)
from autopiloto.herramientas.consola import salida_utf8
from autopiloto.herramientas.tren import curva_del_tren, tren_de_ruta, usar_campos

TRAMOS_V = (0, 1, 2, 3, 4, 6, 8, 10, 15, 20, 25, 35)
"""m/s, para el freno combinado."""
LARGOS = (0, 52, 104, 156, 208, 260, 312, 416)
"""Largos (m) para la pendiente media que se prueban en la deriva."""


@dataclass(frozen=True, slots=True)
class Deriva:
    rmse: float
    largo: float
    co: tuple[float, float, float]
    """c0, c2, k."""


def deriva(
    capturas: Sequence[CapturaFreno], largos: Sequence[float], neutro: float
) -> Deriva | None:
    print("\n== 1. Deriva: a = c0 + c2·v² + k·pendiente media (largo m) ==")
    mejor: Deriva | None = None
    for largo in largos:
        x: list[list[float]] = []
        y: list[float] = []
        for cap in capturas:
            if not cap.tiene_g:
                continue
            poner_media(cap, largo)
            for f in cap.filas:
                if es_deriva(f, neutro) and f.gm is not None and f.dv is not None:
                    x.append([1.0, f.v**2, f.gm])
                    y.append(f.dv)
        if len(y) < 50:
            continue
        co = lstsq(x, y)
        e = rmse(x, y, co)
        print(
            f"  largo {largo:4.0f} m  n {len(y):5d}"
            f"  a = {co[0]:+.4f} {co[1]:+.6f}·v² {co[2]:+.3f}·g  rmse {e:.4f}"
        )
        if mejor is None or e < mejor.rmse:
            mejor = Deriva(e, largo, (co[0], co[1], co[2]))
    if mejor:
        print(f"  → mejor: {mejor.largo:.0f} m (rmse {mejor.rmse:.4f})")
    return mejor


def _media0(xs: Sequence[float | None]) -> float:
    return media(xs) or 0.0


def curva(capturas: Sequence[CapturaFreno], d: Deriva) -> list[Fila]:
    print(
        "\n== 2. Palanca → deceleración en régimen"
        f" (deriva restada, media sobre {d.largo:.0f} m) =="
    )
    c0, c2, k = d.co
    seg: list[Fila] = []
    for cap in capturas:
        poner_media(cap, d.largo)
        for f in cap.filas:
            if (
                0.2 < f.L < FRENO_MAX
                and f.v > 0.3
                and f.dv is not None
                and f.dt_palanca >= 2.0
                and f.gm is not None
                and not es_acses(f)
            ):
                f.dec = -(f.dv - (c0 + c2 * f.v**2 + k * f.gm))
                seg.append(f)
    if not seg:
        print("  sin tramos de freno en régimen")
        return []
    grupos: defaultdict[float, list[Fila]] = defaultdict(list)
    for f in seg:
        grupos[round(f.L, 2)].append(f)
    print("  palanca    n  decel   v (m/s)     cil (bar)  BrakePos")
    for palanca in sorted(grupos):
        g = grupos[palanca]
        if len(g) < 5:
            continue
        print(
            f"  {palanca:.2f}   {len(g):4d}  {_media0([x.dec for x in g]):.3f}"
            f"   {min(x.v for x in g):4.1f}-{max(x.v for x in g):4.1f}"
            f"   {_media0([x.cil for x in g]):.2f}       {_media0([x.bp for x in g]):+.2f}"
        )
    if len({f.L for f in seg}) < 2:
        print("  una sola posición de palanca: sin recta")
        return seg
    x = [[1.0, f.L] for f in seg]
    y = [f.dec for f in seg]
    co = lstsq(x, y)
    cero = f"{-co[0] / co[1]:.3f}" if co[1] else "—"
    print(
        f"  decel = {co[0]:.3f} {co[1]:+.3f}·palanca  (rmse {rmse(x, y, co):.3f}; cero en {cero})"
    )
    con_bp = [(f, f.bp) for f in seg if f.bp is not None]
    if len(con_bp) > 20 and len({bp for _, bp in con_bp}) > 1:
        c_bp = lstsq([[1.0, f.L] for f, _ in con_bp], [bp for _, bp in con_bp])
        c_dec = lstsq([[1.0, bp] for _, bp in con_bp], [f.dec for f, _ in con_bp])
        print(
            f"  BrakePos = {c_bp[0]:.3f} {c_bp[1]:+.3f}·palanca"
            f"  (−1 en {(-1 - c_bp[0]) / c_bp[1]:.3f}, −4 en {(-4 - c_bp[0]) / c_bp[1]:.3f})"
        )
        print(
            f"  decel = {c_dec[0]:+.3f} {c_dec[1]:+.3f}·BrakePos"
            f"  (−4 → {c_dec[0] - 4 * c_dec[1]:.2f} m/s²)"
        )
    return seg


def tramo_v(v: float) -> tuple[int, int]:
    """El tramo de ``TRAMOS_V`` en el que cae ``v`` (el último si se sale)."""
    for lo, hi in itertools.pairwise(TRAMOS_V):
        if lo <= v < hi:
            return lo, hi
    return TRAMOS_V[-2], TRAMOS_V[-1]


def _paso_005(palanca: float) -> float:
    return round(palanca * 20) / 20


def combinado(seg: Sequence[Fila]) -> None:
    """Reparto eléctrico/aire en régimen (las muestras de la sección 2), por palanca y velocidad."""
    print("\n== 4. Freno combinado: eléctrico (motores) + aire, por palanca y velocidad ==")
    con_fuerzas = [f for f in seg if f.fric is not None and f.mot is not None]
    if not con_fuerzas:
        print("  sin datos de fuerzas en rueda (captura anterior o tren sin esos campos)")
        return
    print(
        "  Fuerzas del eje 1 del coche de cabina, en kN. % eléctrico = |motor| / (aire + |motor|)."
    )
    grupos: defaultdict[float, list[Fila]] = defaultdict(list)
    for f in con_fuerzas:
        grupos[_paso_005(f.L)].append(f)
    apagado: list[tuple[float, int, float]] = []
    for palanca in sorted(grupos):
        g = grupos[palanca]
        if len(g) < 20:
            continue
        print(f"\n  palanca ≈ {palanca:.2f} ({len(g)} muestras)")
        print("    v (m/s)    n  decel  cil(bar)  aire  motor  %eléc  dinámico")
        por_v: defaultdict[tuple[int, int], list[Fila]] = defaultdict(list)
        for f in g:
            por_v[tramo_v(f.v)].append(f)
        filas: list[tuple[int, int, float]] = []
        for lo, hi in sorted(por_v):
            h = por_v[(lo, hi)]
            if len(h) < 3:
                continue
            aire = _media0([f.fric for f in h]) / 1000
            mot = abs(_media0([f.mot for f in h])) / 1000
            pct = 100 * mot / (aire + mot) if aire + mot > 0 else 0.0
            filas.append((lo, hi, pct))
            print(
                f"    {lo:4.0f}-{hi:<4.0f} {len(h):4d}  {_media0([f.dec for f in h]):.2f}"
                f"   {_media0([f.cil for f in h]):5.2f}   {aire:5.1f}  {mot:5.1f}  {pct:4.0f} %"
                f"  {_media0([f.dyn for f in h]):8.1f}"
            )
        maxpct = max((p for _, _, p in filas), default=0.0)
        if maxpct > 5:
            bajo = [hi for _, hi, p in filas if p < 0.25 * maxpct and hi <= 6]
            if bajo:
                apagado.append((palanca, max(bajo), maxpct))
    for palanca, v, p in apagado:
        print(
            f"  → palanca {palanca:.2f}: el eléctrico (hasta {p:.0f} %) baja de una cuarta parte"
            f" por debajo de ~{v} m/s"
        )
    print(
        "  (INFERENCE: un solo eje del coche de cabina; los otros coches pueden repartir distinto)"
    )


def por_formacion(seg: Sequence[Fila]) -> None:
    """Misma curva de la sección 2 separada por formación (coches y masa con viajeros)."""
    print("\n== 5. Palanca → deceleración por formación ==")
    con_masa = [(f, f.masa) for f in seg if f.masa is not None]
    if not con_masa:
        print("  sin masa en las capturas (anteriores a 20261120a)")
        return
    form: defaultdict[tuple[int, int], defaultdict[float, list[float]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for f, masa in con_masa:
        clave = (int(f.coches or 0), round(masa / 10000) * 10)  # masa en t, de 10 en 10
        form[clave][_paso_005(f.L)].append(f.dec)
    palancas = sorted({p for d in form.values() for p in d})
    print("  coches  masa(t)  " + "  ".join(f"{p:.2f}" for p in palancas))
    for coches, t in sorted(form):
        d = form[(coches, t)]
        celdas = [f"{_media0(d[p]):.2f}" if len(d.get(p, [])) >= 10 else "  — " for p in palancas]
        print(f"  {coches:6d}  {t:7d}  " + "  ".join(celdas))
    print("  (decel en m/s² con la deriva restada; «—» = menos de 10 muestras)")


def _fmt(x: float | None) -> str:
    return f"{x:.2f}" if x is not None else "  — "


def respuesta(capturas: Sequence[CapturaFreno]) -> None:
    print("\n== 3. Respuesta a cambios de palanca (t desde que se mueve la palanca) ==")
    print("  captura           t      de → a        dec0  dec1   t10%  t63%")
    for cap in capturas:
        filas = cap.filas
        k = 1
        while k < len(filas) - 40:
            l0 = filas[k - 1].L
            if not (abs(filas[k].L - l0) > 0.004 and filas[k].v > 2):
                k += 1
                continue
            j = k
            while j < len(filas) - 1 and abs(filas[j + 1].L - filas[j].L) > 0.002:
                j += 1
            l1 = filas[j].L
            fin = j
            while (
                fin < len(filas) - 1
                and abs(filas[fin + 1].L - l1) < 0.004
                and filas[fin + 1].t - filas[j].t < 4
            ):
                fin += 1
            sin_acses = all(not es_acses(f) for f in filas[max(0, k - 5) : fin])
            if (
                filas[fin].t - filas[j].t >= 3
                and abs(l1 - l0) >= 0.03
                and min(l0, l1) < FRENO_MAX
                and sin_acses
                and filas[fin].v > 1
            ):
                antes = filas[max(0, k - 10) : k]
                a0 = sum(-f.a for f in antes) / len(antes)
                a1 = sum(-f.a for f in filas[fin - 8 : fin + 1]) / 9
                t10 = t63 = None
                if abs(a1 - a0) > 0.05:
                    for f in filas[k : fin + 1]:
                        fr = (-f.a - a0) / (a1 - a0)
                        if t10 is None and fr >= 0.1:
                            t10 = f.t - filas[k].t
                        if fr >= 0.63:
                            t63 = f.t - filas[k].t
                            break
                print(
                    f"  {filas[k].captura}  {filas[k].t:6.1f}  {l0:.3f} → {l1:.3f}"
                    f"  {a0:.2f}  {a1:.2f}   {_fmt(t10)}  {_fmt(t63)}"
                )
            k = fin + 1


def main(argv: Sequence[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else None)
    ap.add_argument("capturas", nargs="*", type=Path, help="captura_*.jsonl")
    ap.add_argument("--tren", help="id del tren; sin capturas, todas las suyas")
    ap.add_argument("--largo", type=float, help="largo fijo (m) para la pendiente media")
    a = ap.parse_args(argv)
    raiz = RAIZ_V3
    rutas: list[Path] = list(a.capturas)
    if a.tren and not rutas:
        rutas = sorted(raiz.glob(f"trenes/{a.tren}/investigacion/*/captura_*.jsonl"))
    if not rutas:
        ap.print_usage(sys.stderr)
        print("Hace falta una captura o --tren.", file=sys.stderr)
        return 2
    tren: str | None = a.tren or tren_de_ruta(rutas[0])
    c = usar_campos(tren, CAMPOS, GENERICOS, raiz)
    curva_tren = curva_del_tren(tren, raiz) if tren else None
    neutro = curva_tren.neutro if curva_tren else NEUTRO
    hay_campos = tren is not None and (raiz / "trenes" / tren / "campos.json").exists()
    origen = "campos.json" if hay_campos else "CAMPOS por defecto (M3A)"
    print(f"Tren {tren}: campos de {origen}, neutro {neutro}")
    capturas = [cargar(r, c) for r in rutas]
    leidas = zip(rutas, capturas, strict=True)
    print("Capturas:", ", ".join(f"{r.parent.name} ({len(c.filas)} muestras)" for r, c in leidas))
    largos: Sequence[float] = [a.largo] if a.largo is not None else LARGOS
    mejor = deriva(capturas, largos, neutro)
    if not mejor:
        print("  sin tramos de deriva con pendiente: se usa deriva 0")
        mejor = Deriva(0.0, 0.0, (0.0, 0.0, 0.0))
    seg = curva(capturas, mejor)
    respuesta(capturas)
    combinado(seg)
    por_formacion(seg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
