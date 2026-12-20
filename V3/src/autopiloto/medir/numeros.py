"""De lo grabado al medir, los números del tren (los de ``fisica.json``). No escribe en ``trenes/``.

1. **Deriva**: en neutro, ``deceleración = c0 + c2·v² + k·pendiente/100``, con la pendiente media
   bajo el tren. Si no ha habido cuestas o velocidades distintas, esa parte no se ajusta.
2. **Curva**: con la palanca quieta y el freno ya del todo, lo que frena sin contar la deriva. Cada
   frenada cuenta una vez, dure lo que dure.
3. **Tiempos** de apretar y soltar: del cambio de palanca al 28 % y al 63 % del freno (método de los
   dos puntos para un retardo más un primer orden).
4. **Tracción**: lo que acelera cada posición, por velocidades.

Lo que se enseña lo escribe ``medidas_texto``.
"""

import gzip
import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from statistics import median

from autopiloto.config.esquemas import como_dict
from autopiloto.herramientas.ajuste import lstsq, media, rmse
from autopiloto.medir.plan import Hecha

REPOSO_S = 5.0
"""Desde que se mueve la palanca hasta que lo medido vale."""
ALTA_MS = 8.0
"""La curva se mide por encima (``fisica.json``); por debajo de ``BAJA_MS``, el refuerzo."""
BAJA_MS, MINIMA_MS = 3.5, 0.8
VENTANA_S, VENTANA_RAPIDA_S = 0.5, 0.2
"""Media ventana para sacar la deceleración de la velocidad: en régimen y en los cambios."""
MIN_PUNTOS = 10
"""Con menos (1 s), una frenada no da un número."""
DESPUES_S = 7.0
"""Lo que se mira tras un cambio de palanca para sacar los tiempos."""
FRENO_IDO_S = 4.0
"""Al arrancar, hasta aquí todavía queda freno: no cuenta como tracción."""
K_TEORICA = 9.81 * 0.93
"""INFERENCE: la gravedad, menos lo que se llevan las ruedas al girar. Solo sin cuestas medidas."""
TRAMOS_V = (0, 5, 10, 15, 20, 25, 45)
EN_SITIO = 0.003


@dataclass(frozen=True, slots=True)
class Punto:
    t_s: float
    v_ms: float
    palanca: float
    """La leída."""
    pendiente_pct: float
    prueba: int
    """El número de la prueba dentro de la sesión; 0, entre dos."""


@dataclass(frozen=True, slots=True)
class Viaje:
    """Una sesión de medir."""

    nombre: str
    puntos: tuple[Punto, ...]
    hechas: tuple[Hecha, ...]
    coches: float | None = None
    masa_kg: float | None = None
    largo_m: float = 0.0
    mojado: bool = False


@dataclass(frozen=True, slots=True)
class Deriva:
    c0: float
    c2: float
    k: float
    rmse: float
    con_cuestas: bool

    def __call__(self, v_ms: float, pendiente_pct: float) -> float:
        return self.c0 + self.c2 * v_ms**2 + self.k * pendiente_pct / 100


@dataclass(frozen=True, slots=True)
class Curva:
    posicion: float
    decel_ms2: float
    minimo: float
    maximo: float
    frenadas: int
    baja_ms2: float | None
    """Por debajo de ``BAJA_MS``."""


@dataclass(frozen=True, slots=True)
class Tiempos:
    muerto_s: float
    tau_s: float
    veces: int


@dataclass(frozen=True, slots=True)
class Medicion:
    deriva: Deriva | None
    curva: tuple[Curva, ...] = ()
    """De más a menos freno."""
    apretar: Tiempos | None = None
    soltar: Tiempos | None = None
    traccion: Mapping[float, Mapping[int, float]] = field(
        default_factory=dict[float, Mapping[int, float]]
    )
    """Posición → velocidad de la que parte el tramo → aceleración."""


# ---------------------------------------------------------------- leer


def leer(ruta: Path) -> Viaje | None:
    """Una sesión de ``trenes/<id>/logs/medir``; ``None`` si no se entiende.

    Si se cerró la ventana de golpe está sin comprimir y la última línea puede estar a medias.
    """
    abrir = gzip.open if ruta.suffix == ".gz" else open
    puntos: list[Punto] = []
    hechas: list[Hecha] = []
    tren: dict[str, object] = {}
    try:
        with abrir(ruta, "rt", encoding="utf-8") as f:
            for linea in f:
                if not linea.endswith("\n"):
                    break
                d = como_dict(json.loads(linea)) or {}
                tipo, v, leida = d.get("tipo"), d.get("v"), d.get("leida")
                if tipo == "formacion":
                    tren = d
                elif tipo == "hecha":
                    hechas.append(Hecha(_f(d["freno"]), _f(v), d.get("suelta") is True))
                elif tipo == "medir" and v is not None and leida is not None:
                    donde = round(_f(leida), 3)
                    n = int(_f(d.get("prueba")))
                    puntos.append(Punto(_f(d.get("t")), abs(_f(v)), donde, _f(d.get("pend")), n))
    except (OSError, ValueError, KeyError, EOFError):
        return None
    coches, masa = tren.get("coches"), tren.get("masa_kg")
    return Viaje(
        ruta.name.split("_")[0],
        tuple(puntos),
        tuple(hechas),
        None if coches is None else _f(coches),
        None if masa is None else _f(masa),
        _f(tren.get("largo_m")),
        tren.get("mojado") is True,
    )


def _f(x: object) -> float:
    return float(x) if isinstance(x, int | float) else 0.0


def misma_formacion(a: Viaje, b: Viaje) -> bool:
    """Los mismos coches y una masa parecida (los viajeros la cambian)."""
    if a.coches != b.coches:
        return False
    return a.masa_kg is None or b.masa_kg is None or abs(a.masa_kg / b.masa_kg - 1) < 0.1


# ---------------------------------------------------------------- preparar


@dataclass(slots=True)
class _Fila:
    t: float
    v: float
    fuerza: float
    """De la palanca: positiva, freno; negativa, tracción; 0, neutro."""
    palanca: float
    lleva: float
    """Cuánto hace que la palanca no se mueve."""
    pend: float
    """Media bajo el tren."""
    decel: float | None
    rapida: float | None
    prueba: int


def _ritmo(ps: Sequence[Punto], i: int, media_s: float) -> float | None:
    """Deceleración alrededor de ``i``: la recta de las velocidades de ``±media_s``."""
    t0 = ps[i].t_s
    a = b = i
    while a > 0 and t0 - ps[a - 1].t_s <= media_s + 1e-6:
        a -= 1
    while b < len(ps) - 1 and ps[b + 1].t_s - t0 <= media_s + 1e-6:
        b += 1
    if b - a < 2:
        return None
    x = [p.t_s - t0 for p in ps[a : b + 1]]
    y = [p.v_ms for p in ps[a : b + 1]]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    den = sum((xx - mx) ** 2 for xx in x)
    return -sum((xx - mx) * (yy - my) for xx, yy in zip(x, y, strict=True)) / den if den else None


def _filas(viaje: Viaje, neutro: float, lado: float) -> list[_Fila]:
    ps = viaje.puntos
    filas: list[_Fila] = []
    x = 0.0
    cambio = ps[0].t_s if ps else 0.0
    bajo: list[tuple[float, float]] = []
    """(x, pendiente) de la vía que tiene el tren debajo."""
    for i, p in enumerate(ps):
        if i > 0:
            x += p.v_ms * min(max(p.t_s - ps[i - 1].t_s, 0.0), 1.0)
            if abs(p.palanca - ps[i - 1].palanca) > EN_SITIO:
                cambio = p.t_s
        bajo.append((x, p.pendiente_pct))
        while bajo[0][0] < x - viaje.largo_m:
            bajo.pop(0)
        fuerza = (p.palanca - neutro) * lado
        filas.append(
            _Fila(
                p.t_s,
                p.v_ms,
                0.0 if abs(fuerza) <= EN_SITIO else fuerza,
                round(p.palanca, 2),
                p.t_s - cambio,
                _media_por_metros(bajo),
                _ritmo(ps, i, VENTANA_S),
                _ritmo(ps, i, VENTANA_RAPIDA_S),
                p.prueba,
            )
        )
    return filas


def _media_por_metros(bajo: Sequence[tuple[float, float]]) -> float:
    metros = bajo[-1][0] - bajo[0][0]
    if metros < 1.0:
        return bajo[-1][1]
    return sum((x1 - x0) * p1 for (x0, _), (x1, p1) in pairwise(bajo)) / metros


# ---------------------------------------------------------------- los números


def _deriva(filas: Sequence[_Fila]) -> Deriva | None:
    rueda = [
        (f.v, f.pend, f.decel)
        for f in filas
        if f.fuerza == 0 and f.lleva >= REPOSO_S and f.v > 1 and f.decel is not None
    ]
    if len(rueda) < 50:
        return None
    con_v = max(v for v, _, _ in rueda) - min(v for v, _, _ in rueda) > 6
    con_g = max(g for _, g, _ in rueda) - min(g for _, g, _ in rueda) > 0.3
    x = [[1.0, *([v**2] if con_v else []), *([g / 100] if con_g else [])] for v, g, _ in rueda]
    y = [a - (0.0 if con_g else K_TEORICA * g / 100) for _, g, a in rueda]
    co = lstsq(x, y)
    error = rmse(x, y, co)
    c0 = co.pop(0)
    c2 = co.pop(0) if con_v else 0.0
    return Deriva(c0, c2, co.pop(0) if con_g else K_TEORICA, error, con_g)


def _curva(viajes: Sequence[Sequence[_Fila]], d: Deriva) -> list[Curva]:
    alta: defaultdict[float, list[float]] = defaultdict(list)
    baja: defaultdict[float, list[float]] = defaultdict(list)
    fuerzas: dict[float, float] = {}
    for viaje in viajes:
        grupos: defaultdict[tuple[int, float, bool], list[float]] = defaultdict(list)
        for f in viaje:
            if not f.prueba or f.fuerza <= 0 or f.lleva < REPOSO_S or f.decel is None:
                continue
            if f.v > ALTA_MS or MINIMA_MS < f.v < BAJA_MS:
                fuerzas[f.palanca] = f.fuerza
                grupos[f.prueba, f.palanca, f.v > ALTA_MS].append(f.decel - d(f.v, f.pend))
        for (_, pos, rapido), xs in grupos.items():
            if len(xs) >= MIN_PUNTOS:
                (alta if rapido else baja)[pos].append(sum(xs) / len(xs))
    return [
        Curva(pos, sum(xs) / len(xs), min(xs), max(xs), len(xs), media(baja.get(pos, [])))
        for pos, xs in sorted(alta.items(), key=lambda y: -fuerzas[y[0]])
    ]


def _cruce(tramo: Sequence[tuple[float, float]], nivel: float) -> float | None:
    """Cuándo pasa por ``nivel`` (0–1) para quedarse: se mira desde el final."""
    for (t0, y0), (t1, y1) in reversed(list(pairwise(tramo))):
        if y0 < nivel <= y1:
            return t0 + (t1 - t0) * (nivel - y0) / (y1 - y0)
    return None


def _cambio(viaje: Sequence[_Fila], i: int, d: Deriva, soltar: bool) -> tuple[float, float] | None:
    """(retardo, tau) si en ``i`` la palanca sale de neutro a freno (o al revés) y se ve entero."""
    previa, f = viaje[i - 1], viaje[i]
    if previa.lleva < REPOSO_S or f.lleva > 0 or previa.decel is None or not f.prueba:
        return None  # ``i`` es donde se empieza a mover; puede pararse un ciclo en una muesca
    if (previa.fuerza > 0) is not soltar or previa.fuerza < 0:
        return None
    sigue = [g for g in viaje[i:] if g.t - f.t <= DESPUES_S]
    fin = sigue[-1]
    if fin.t - f.t < DESPUES_S - 0.5 or fin.lleva < REPOSO_S or fin.v < 1.0:
        return None
    if fin.fuerza < 0 or (fin.fuerza == 0) is not soltar:
        return None
    nivel = [(g.t - f.t, g.rapida - d(g.v, g.pend)) for g in sigue if g.rapida is not None]
    antes = previa.decel - d(previa.v, previa.pend)
    final = media(a for _, a in nivel[-15:])
    if final is None or abs(final - antes) < 0.15:
        return None
    tramo = [(t, (a - antes) / (final - antes)) for t, a in nivel]
    t28, t63 = _cruce(tramo, 0.283), _cruce(tramo, 0.632)
    if t28 is None or t63 is None:
        return None
    tau = 1.5 * (t63 - t28)
    return max(t63 - tau, 0.0), tau


def _tiempos(viajes: Sequence[Sequence[_Fila]], d: Deriva, soltar: bool) -> Tiempos | None:
    """La mediana de todos los cambios."""
    vistos = [c for v in viajes for i in range(1, len(v)) if (c := _cambio(v, i, d, soltar))]
    if not vistos:
        return None
    return Tiempos(median(m for m, _ in vistos), median(t for _, t in vistos), len(vistos))


def _traccion(filas: Sequence[_Fila], d: Deriva) -> dict[float, dict[int, float]]:
    grupos: defaultdict[tuple[float, int], list[float]] = defaultdict(list)
    for f in filas:
        if f.fuerza < 0 and f.lleva >= FRENO_IDO_S and f.decel is not None and f.v > 0.5:
            tramo = max(v for v in TRAMOS_V if v <= f.v)
            grupos[f.palanca, tramo].append(d(f.v, f.pend) - f.decel)
    salida: defaultdict[float, dict[int, float]] = defaultdict(dict)
    for (pos, tramo), xs in sorted(grupos.items()):
        if len(xs) >= MIN_PUNTOS:
            salida[pos][tramo] = sum(xs) / len(xs)
    return dict(salida)


def medir(viajes: Sequence[Viaje], neutro: float, seguro: float) -> Medicion:
    """``neutro`` y ``seguro`` (el freno máximo) dicen hacia qué lado se frena."""
    lado = 1.0 if seguro > neutro else -1.0
    filas = [_filas(v, neutro, lado) for v in viajes]
    todas = [f for fs in filas for f in fs]
    d = _deriva(todas)
    if d is None:
        return Medicion(None)
    return Medicion(
        d,
        tuple(_curva(filas, d)),
        _tiempos(filas, d, soltar=False),
        _tiempos(filas, d, soltar=True),
        _traccion(todas, d),
    )
