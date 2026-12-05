"""Línea base de V2: las métricas de A.5 sacadas de lo que V2 hizo en el juego (0008).

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.linea_base --tren m3a_mnr ../logs/v2/*.jsonl

Escribe ``trenes/<tren>/linea_base_v2.json`` y una tabla por sesión. Qué se mide (A.5):

- **Excesos**: velocidad por encima del límite vigente + tolerancia (el juego penaliza a partir de
  1 mph por encima, `REGLAS_FRENOS_P1` § 1). Se juntan las muestras seguidas en un exceso.
- **Deceleración**: la del HUD, suavizada (media de 1 s), con el tren a más de 1 m/s. Tiempo por
  encima del máximo de servicio (`fisica.json`): ahí es donde se arriesga el ACSES.
- **Huecos**: saltos de más de 1 s entre muestras (cuelgues, pausas o tirones).
- **Paradas**: dónde se paró el tren. Solo hay la distancia **según V2** (R-02): es lo que V2 creía,
  no una medida del juego.
"""

import argparse
import itertools
import json
import math
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import cast

from autopiloto.adaptadores.ficheros.log_v2 import (
    MuestraV2,
    como_dict,
    leer_cabecera,
    leer_log_v2,
)
from autopiloto.nucleo.medidas import MPH_A_MS, Medidas

V3 = Path(__file__).resolve().parents[3]

TOLERANCIA_EXCESO_MS = 1.0 * MPH_A_MS
VENTANA_DECEL_S = 1.0
V_MIN_DECEL_MS = 1.0
V_PARADO_MS = 0.1
PARADO_MIN_S = 1.0
V_EN_MARCHA_MS = 1.0
HUECO_S = 1.0
ANDEN_CERCA_M = 300.0
RETARDO_FRENO_S = 2.0
"""Tiempo muerto + τ del freno (0,55 + 0,9 s en la M3A, ``fisica.json``), redondeado."""
A_FISICA_MAX_MS2 = 5.0
"""Por encima no es una frenada (choque, reinicio del juego: R-02 § línea base); no se cuenta."""


@dataclass(frozen=True, slots=True)
class Exceso:
    t_s: float
    duracion_s: float
    limite_ms: float
    exceso_max_ms: float


@dataclass(frozen=True, slots=True)
class Parada:
    t_s: float
    estacion: str | None
    en_anden: bool
    dist_anden_v2_m: float | None
    dist_anden_bruta_m: float | None


@dataclass(frozen=True, slots=True)
class Hueco:
    t_s: float
    duracion_s: float


@dataclass(frozen=True, slots=True)
class Techo:
    """Máximo de servicio del tren (0006): más alto por debajo de ``v_refuerzo_ms``."""

    ms2: float
    v_refuerzo_ms: float = 0.0
    factor_refuerzo: float = 1.0

    def en(self, v_ms: float) -> float:
        return self.ms2 * (self.factor_refuerzo if v_ms < self.v_refuerzo_ms else 1.0)


@dataclass(frozen=True, slots=True)
class Deceleracion:
    max_ms2: float | None
    p95_ms2: float | None
    s_sobre_techo: float
    techo: Techo | None
    fuera_de_rango: int
    """Muestras con |aceleración| > ``A_FISICA_MAX_MS2``, que no entran en el cálculo."""


def excesos(
    muestras: Sequence[Medidas], tolerancia_ms: float = TOLERANCIA_EXCESO_MS
) -> list[Exceso]:
    """Tramos seguidos con la velocidad por encima del límite vigente + tolerancia."""
    salida: list[Exceso] = []
    inicio: Medidas | None = None
    ultimo: Medidas | None = None
    peor = 0.0
    for m in muestras:
        v, lim = m.velocidad_ms, m.limite_ms
        dentro = v is not None and lim is not None and v > lim + tolerancia_ms
        if dentro and v is not None and lim is not None:
            if inicio is None:
                inicio, peor = m, 0.0
            peor = max(peor, v - lim)
            ultimo = m
        elif inicio is not None and ultimo is not None:
            salida.append(_exceso(inicio, ultimo, peor))
            inicio = ultimo = None
    if inicio is not None and ultimo is not None:
        salida.append(_exceso(inicio, ultimo, peor))
    return salida


def _exceso(inicio: Medidas, fin: Medidas, peor: float) -> Exceso:
    return Exceso(inicio.t_s, fin.t_s - inicio.t_s, inicio.limite_ms or 0.0, peor)


def decel_suavizada(muestras: Sequence[Medidas]) -> list[float | None]:
    """Deceleración (positiva al frenar), media móvil de ``VENTANA_DECEL_S``, muestra a muestra.

    ``None`` con el tren por debajo de ``V_MIN_DECEL_MS`` o sin aceleración. Los valores no físicos
    (``A_FISICA_MAX_MS2``) no entran en la media.
    """
    salida: list[float | None] = []
    suma, n, ini = 0.0, 0, 0
    acel = [_fisica(m.aceleracion_ms2) for m in muestras]
    for i, m in enumerate(muestras):
        a = acel[i]
        if a is not None:
            suma, n = suma + a, n + 1
        while muestras[ini].t_s < m.t_s - VENTANA_DECEL_S:
            b = acel[ini]
            if b is not None:
                suma, n = suma - b, n - 1
            ini += 1
        v = m.velocidad_ms
        salida.append(None if a is None or v is None or v < V_MIN_DECEL_MS or n == 0 else -suma / n)
    return salida


def deceleracion(muestras: Sequence[Medidas], techo: Techo | None) -> Deceleracion:
    """Máximo, p95 y tiempo por encima del techo de la deceleración suavizada."""
    fuera = sum(
        1
        for m in muestras
        if m.aceleracion_ms2 is not None and abs(m.aceleracion_ms2) > A_FISICA_MAX_MS2
    )
    serie = decel_suavizada(muestras)
    valores = [d for d in serie if d is not None]
    if not valores:
        return Deceleracion(None, None, 0.0, techo, fuera)
    sobre = 0.0
    for i in range(1, len(muestras)):
        d, v = serie[i], muestras[i].velocidad_ms
        if techo is not None and d is not None and v is not None and d > techo.en(v):
            sobre += muestras[i].t_s - muestras[i - 1].t_s
    orden = sorted(valores)
    p95 = orden[min(len(orden) - 1, math.ceil(0.95 * len(orden)) - 1)]
    return Deceleracion(orden[-1], p95, sobre, techo, fuera)


@dataclass(frozen=True, slots=True)
class CurvaFreno:
    """Curva de mando de ``fisica.json`` (0005 I.1): posición → deceleración en marcha."""

    neutro: float
    puntos: tuple[tuple[float, float], ...]
    """(posición, deceleración), ordenados de más cerca del neutro a más lejos."""

    def decel(self, pos: float) -> float:
        """Lo que pide la palanca. 0 en neutro o tracción; el máximo más allá del último punto."""
        if pos >= self.neutro:
            return 0.0
        anterior = (self.neutro, 0.0)
        for punto in self.puntos:
            if pos >= punto[0]:
                (p0, d0), (p1, d1) = anterior, punto
                return d0 + (d1 - d0) * (p0 - pos) / (p0 - p1)
            anterior = punto
        return anterior[1]


@dataclass(frozen=True, slots=True)
class Tramo:
    t_s: float
    duracion_s: float
    v_max_ms: float
    decel_max_ms2: float
    mando_min: float | None
    mando_max: float | None


def _tramos(
    muestras: Sequence[Medidas], dentro: Sequence[bool], decel: Sequence[float | None]
) -> list[Tramo]:
    salida: list[Tramo] = []
    i = 0
    while i < len(muestras):
        if not dentro[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(muestras) and dentro[j + 1]:
            j += 1
        trozo = muestras[i : j + 1]
        mandos = [m.mando_freno for m in trozo if m.mando_freno is not None]
        salida.append(
            Tramo(
                t_s=trozo[0].t_s,
                duracion_s=trozo[-1].t_s - trozo[0].t_s,
                v_max_ms=max(m.velocidad_ms or 0.0 for m in trozo),
                decel_max_ms2=max(d for d in decel[i : j + 1] if d is not None),
                mando_min=min(mandos) if mandos else None,
                mando_max=max(mandos) if mandos else None,
            )
        )
        i = j + 1
    return salida


def frenadas_del_tren(muestras: Sequence[Medidas], techo: Techo, curva: CurvaFreno) -> list[Tramo]:
    """El tren frena por encima del techo con una palanca que pide menos de la mitad.

    INFERENCE: lo hace un sistema del tren (ACSES, penalización), no el agente. Es la forma de ver
    el ACSES en logs sin ``BrakePos`` (R-02, línea base).
    """
    decel = decel_suavizada(muestras)
    pedida = [None if m.mando_freno is None else curva.decel(m.mando_freno) for m in muestras]
    dentro: list[bool] = []
    ini = 0
    for i, (m, d) in enumerate(zip(muestras, decel, strict=True)):
        while muestras[ini].t_s < m.t_s - RETARDO_FRENO_S:
            ini += 1
        # Lo más que ha pedido la palanca en los últimos segundos: el aire tarda en vaciarse.
        recientes = [x for x in pedida[ini : i + 1] if x is not None]
        v = m.velocidad_ms
        dentro.append(
            d is not None
            and v is not None
            and bool(recientes)
            and d > techo.en(v)
            and max(recientes) < 0.5 * techo.en(v)
        )
    return _tramos(muestras, dentro, decel)


def emergencias_v2(muestras: Sequence[MuestraV2]) -> list[Tramo]:
    """Tramos en los que V2 frenó con motivo ``emergency`` (llegaba tarde a un objetivo)."""
    medidas = [mu.medidas for mu in muestras]
    dentro = [mu.v2.motivo == "emergency" for mu in muestras]
    decel = [d if d is not None else 0.0 for d in decel_suavizada(medidas)]
    return _tramos(medidas, dentro, decel)


def _fisica(a: float | None) -> float | None:
    return None if a is None or abs(a) > A_FISICA_MAX_MS2 else a


def margen_max(muestras: Sequence[Medidas]) -> float | None:
    """Lo más que se ha ido por encima del límite vigente (negativo si nunca lo pasó)."""
    difs = [
        m.velocidad_ms - m.limite_ms
        for m in muestras
        if m.velocidad_ms is not None and m.limite_ms is not None
    ]
    return max(difs) if difs else None


def paradas(muestras: Sequence[MuestraV2]) -> list[Parada]:
    """Cada vez que el tren, después de ir en marcha, se queda parado al menos ``PARADO_MIN_S``."""
    salida: list[Parada] = []
    en_marcha = False
    desde: MuestraV2 | None = None
    for mu in muestras:
        v = mu.medidas.velocidad_ms
        if v is None:
            continue
        if v > V_EN_MARCHA_MS:
            en_marcha, desde = True, None
        elif v < V_PARADO_MS and en_marcha:
            if desde is None:
                desde = mu
            elif mu.medidas.t_s - desde.medidas.t_s >= PARADO_MIN_S:
                d = desde.v2.dist_anden_v2_m
                salida.append(
                    Parada(
                        t_s=desde.medidas.t_s,
                        estacion=desde.medidas.estacion,
                        en_anden=d is not None and d < ANDEN_CERCA_M,
                        dist_anden_v2_m=d,
                        dist_anden_bruta_m=desde.v2.dist_anden_bruta_m,
                    )
                )
                en_marcha, desde = False, None
    return salida


def huecos(muestras: Sequence[Medidas], minimo_s: float = HUECO_S) -> list[Hueco]:
    return [
        Hueco(a.t_s, b.t_s - a.t_s)
        for a, b in itertools.pairwise(muestras)
        if b.t_s - a.t_s > minimo_s
    ]


# ------------------------------------------------------------------ línea de comandos


def tren_de_clase(clase: str | None) -> str | None:
    """Id del tren con ``trenes/indice.txt`` (gana el prefijo más largo)."""
    if not clase:
        return None
    mejor: tuple[int, str] | None = None
    for linea in (V3 / "trenes" / "indice.txt").read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "|" not in linea:
            continue
        prefijo, tren = (p.strip() for p in linea.split("|", 1))
        if clase.startswith(prefijo) and (mejor is None or len(prefijo) > mejor[0]):
            mejor = (len(prefijo), tren)
    return mejor[1] if mejor else None


def _fisica_tren(tren: str) -> dict[str, object]:
    ruta = V3 / "trenes" / tren / "fisica.json"
    if not ruta.exists():
        return {}
    return como_dict(json.loads(ruta.read_text(encoding="utf-8"))) or {}


def curva_del_tren(tren: str) -> CurvaFreno | None:
    """``fisica.json`` → ``curva_freno`` (``neutro`` y ``puntos``)."""
    curva = como_dict(_fisica_tren(tren).get("curva_freno")) or {}
    neutro, puntos = curva.get("neutro"), curva.get("puntos")
    if not isinstance(neutro, int | float) or not isinstance(puntos, list):
        return None
    pares: list[tuple[float, float]] = []
    for punto in cast("list[object]", puntos):
        if isinstance(punto, list):
            par = cast("list[object]", punto)
            if (
                len(par) == 2
                and isinstance(par[0], int | float)
                and isinstance(par[1], int | float)
            ):
                pares.append((float(par[0]), float(par[1])))
    pares.sort(reverse=True)
    return CurvaFreno(float(neutro), tuple(pares))


def techo_del_tren(tren: str) -> Techo | None:
    """``fisica.json``: ``decel_max_servicio_ms2`` y ``curva_freno.refuerzo_baja_v`` (0006)."""
    datos = _fisica_tren(tren)
    valor = datos.get("decel_max_servicio_ms2")
    if not isinstance(valor, int | float):
        return None
    curva = como_dict(datos.get("curva_freno")) or {}
    refuerzo = como_dict(curva.get("refuerzo_baja_v")) or {}
    v, f = refuerzo.get("v_ms"), refuerzo.get("factor")
    if isinstance(v, int | float) and isinstance(f, int | float):
        return Techo(float(valor), float(v), float(f))
    return Techo(float(valor))


@dataclass(frozen=True, slots=True)
class ResumenSesion:
    log: str
    servicio: str | None
    commit: str | None
    duracion_s: float
    muestras: int
    excesos: list[Exceso]
    margen_max_ms: float | None
    deceleracion: Deceleracion
    frenadas_del_tren: list[Tramo]
    emergencias_v2: list[Tramo]
    huecos: list[Hueco]
    paradas: list[Parada]


def sesion(ruta: Path, techo: Techo | None, curva: CurvaFreno | None) -> ResumenSesion:
    muestras = list(leer_log_v2(ruta))
    medidas = [m.medidas for m in muestras]
    cab = leer_cabecera(ruta)
    return ResumenSesion(
        log=ruta.name,
        servicio=cab.servicio,
        commit=cab.commit,
        duracion_s=round(medidas[-1].t_s - medidas[0].t_s, 1) if medidas else 0.0,
        muestras=len(medidas),
        excesos=excesos(medidas),
        margen_max_ms=margen_max(medidas),
        deceleracion=deceleracion(medidas, techo),
        frenadas_del_tren=[]
        if techo is None or curva is None
        else frenadas_del_tren(medidas, techo, curva),
        emergencias_v2=emergencias_v2(muestras),
        huecos=huecos(medidas),
        paradas=paradas(muestras),
    )


def _en_mph(x: float | None) -> float | None:
    return None if x is None else x / MPH_A_MS


def _fmt(x: float | None, nd: int = 2) -> str:
    return "—" if x is None else f"{x:.{nd}f}"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--tren", required=True, help="id del tren (trenes/<id>/)")
    ap.add_argument("--salida", type=Path, help="JSON de salida (por defecto, el del tren)")
    ap.add_argument("logs", nargs="+", type=Path)
    a = ap.parse_args(argv)
    tren: str = a.tren
    techo = techo_del_tren(tren)
    curva = curva_del_tren(tren)
    sesiones: list[ResumenSesion] = []
    for ruta in sorted(Path(x) for x in a.logs):
        if tren_de_clase(leer_cabecera(ruta).vehiculo) != tren:
            continue
        s = sesion(ruta, techo, curva)
        if s.duracion_s < 30:
            continue
        sesiones.append(s)
        d = s.deceleracion
        print(
            f"{ruta.name[:16]}  {s.duracion_s:5.0f} s  excesos {len(s.excesos):3d}  "
            f"margen máx {_fmt(_en_mph(s.margen_max_ms))} mph  "
            f"decel máx {_fmt(d.max_ms2)} p95 {_fmt(d.p95_ms2)}  "
            f"sobre techo {d.s_sobre_techo:5.1f} s  tren solo {len(s.frenadas_del_tren):2d}  "
            f"emerg. V2 {len(s.emergencias_v2):2d}  huecos {len(s.huecos):3d}  "
            f"paradas {len(s.paradas):2d}  fuera de rango {d.fuera_de_rango}"
        )
    salida: Path = a.salida or V3 / "trenes" / tren / "linea_base_v2.json"
    resultado = {
        "tren": tren,
        "curva": None if curva is None else asdict(curva),
        "techo": None if techo is None else asdict(techo),
        "fuente": "0008, R-02",
        "sesiones": [asdict(s) for s in sesiones],
    }
    texto = json.dumps(resultado, ensure_ascii=False, indent=1)
    salida.write_text(texto + "\n", encoding="utf-8")
    print(f"{len(sesiones)} sesiones -> {salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
