"""Informe de una sesión del agente (Fase 5, paso 2).

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.informe                    # la última de la M3A
    .venv/Scripts/python -m autopiloto.herramientas.informe trenes/m3a_mnr/logs/20261206T003926Z
    .venv/Scripts/python -m autopiloto.herramientas.informe <sesión> --tren m3a_mnr --json x.json

Por cada **parada**: dónde quedó quien conducía (el error en metros), dónde empezó a frenar y lo más
que frenó; dónde habría empezado a frenar el agente y con qué palanca, y **cómo habría parado él**:
desde ese ciclo, el simulador (``fisica.json``) con el agente al mando (``contrafactual``).

Por cada **cartel que baja**: a qué velocidad se entra (exceso sobre el límite) y dónde habría
empezado a frenar el agente.

Al final, los campos que han fallado y el **replay**: la sesión vuelta a pasar por ``paso()`` con lo
que guardó el log técnico; tiene que salir igual.
"""

import argparse
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import cast

from autopiloto.adaptadores.ficheros.sesion import Linea, SesionLeida, leer, ultima
from autopiloto.agente.replay import ErrorDeReplay, piezas_de, repetir
from autopiloto.config.capas import ConfigResuelta
from autopiloto.config.carga import cargar
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.config.muescas import cargar_muescas
from autopiloto.herramientas.consola import salida_utf8
from autopiloto.montaje import montar
from autopiloto.nucleo.medidas import MPH_A_MS
from autopiloto.nucleo.paso import Piezas
from autopiloto.simulador.bucle import PASADO_FIN_M, simular
from autopiloto.simulador.escenario import Escenario, Parada
from autopiloto.simulador.tren import FisicaSim

FRENA_DESDE = 0.01
"""La palanca está frenando si está por debajo del neutro más de esto."""
HUECO_CICLOS = 50
"""Una suelta de hasta 5 s en medio de una frenada no la parte en dos."""


@dataclass(frozen=True, slots=True)
class Simulado:
    error_m: float | None
    """Positivo: se pasa del punto. ``None``: no llegó a parar."""
    decel_max_ms2: float
    emergencia: bool


@dataclass(frozen=True, slots=True)
class InformeParada:
    seq: int
    hora: str
    estacion: str | None
    error_m: float
    """El de quien conducía. Positivo: pasado del punto."""
    frena_desde_m: float | None
    frena_desde_ms: float | None
    decel_max_ms2: float | None
    agente_desde_m: float | None = None
    agente_desde_ms: float | None = None
    agente_pide_ms2: float | None = None
    simulado: Simulado | None = None


@dataclass(frozen=True, slots=True)
class InformeCartel:
    seq: int
    hora: str | None
    limite_ms: float
    v_ms: float
    agente_desde_m: float | None = None

    @property
    def exceso_ms(self) -> float:
        return self.v_ms - self.limite_ms


@dataclass
class Informe:
    sesion: str
    cabecera: Linea
    ciclos: int
    duracion_s: float | None
    paradas: list[InformeParada] = field(default_factory=list[InformeParada])
    carteles: list[InformeCartel] = field(default_factory=list[InformeCartel])
    fallos: dict[str, int] = field(default_factory=dict[str, int])
    replay: str = "—"


# ---------------------------------------------------------------- lectura de un ciclo


def _f(d: object, *ruta: str) -> float | None:
    for k in ruta:
        if not isinstance(d, Mapping):
            return None
        d = cast("Mapping[str, object]", d).get(k)
    return float(d) if isinstance(d, int | float) and not isinstance(d, bool) else None


def _s(d: object, *ruta: str) -> str | None:
    for k in ruta:
        if not isinstance(d, Mapping):
            return None
        d = cast("Mapping[str, object]", d).get(k)
    return d if isinstance(d, str) else None


def _seq(x: Linea) -> int:
    """Un aviso de antes del primer ciclo (``solo_mirar``) lleva ``seq`` a null: cuenta como 0."""
    return int(cast("int", x.get("seq") or 0))


# ---------------------------------------------------------------- contrafactual


def contrafactual(ciclo: Linea, piezas: Piezas, fisica: FisicaSim) -> Simulado | None:
    """Desde este ciclo, el agente al mando en el simulador hasta la parada."""
    v = _f(ciclo, "mundo", "tren", "v_ms")
    dist = _f(ciclo, "mundo", "parada", "dist_m")
    if v is None or dist is None or dist <= 0:
        return None
    lim = _f(ciclo, "mundo", "via", "limite_ms") or v + 5.0
    limites = [(0.0, max(lim, v))]
    sig, dl = (
        _f(ciclo, "mundo", "via", "limite_siguiente_ms"),
        _f(ciclo, "mundo", "via", "dist_limite_m"),
    )
    if sig is not None and dl is not None and 0 < sig < limites[0][1] and 0 < dl < dist:
        limites.append((dl, sig))
    palanca = _f(ciclo, "mundo", "tren", "mando_freno")
    esc = Escenario(
        nombre=f"contrafactual {_seq(ciclo)}",
        v0_ms=v,
        limites=tuple(limites),
        fin_m=dist + PASADO_FIN_M + 10.0,
        parada=Parada(dist),
        pendiente_pct=_f(ciclo, "mundo", "via", "pendiente_pct") or 0.0,
        palanca0=palanca if palanca is not None else 0.72,
    )
    r = simular(esc, piezas, fisica)
    return Simulado(r.error_parada_m, r.decel_max_ms2, r.modos.get("emergencia", 0) > 0)


# ---------------------------------------------------------------- paradas y carteles


def _tramos(ciclos: Sequence[Linea], seqs: Sequence[int]) -> list[list[Linea]]:
    """Los ciclos de cada llegada: desde la parada anterior (o el principio) hasta esta."""
    tramos: list[list[Linea]] = []
    inicio = 0
    for s in seqs:
        fin = next((i for i, x in enumerate(ciclos) if _seq(x) >= s), len(ciclos))
        tramos.append(list(ciclos[inicio : fin + 1]))
        inicio = fin + 1
    return tramos


def _inicio(tramo: Sequence[Linea], frena: Callable[[Linea], bool]) -> Linea | None:
    """El primer ciclo de la última frenada antes del final, sin partirla por sueltas cortas."""
    primero, hueco = None, 0
    for x in reversed(tramo):
        if frena(x):
            primero, hueco = x, 0
        elif primero is not None:
            hueco += 1
            if hueco > HUECO_CICLOS:
                break
    return primero


def _usuario_frena(tramo: Sequence[Linea], neutro: float) -> Linea | None:
    def frena(x: Linea) -> bool:
        palanca = _f(x, "mundo", "tren", "mando_freno")
        return palanca is not None and palanca < neutro - FRENA_DESDE

    return _inicio(tramo, frena)


def _agente_frena(tramo: Sequence[Linea], politica: str) -> Linea | None:
    """El primer ciclo en que el agente frenaría por ``politica``."""

    def frena(x: Linea) -> bool:
        modo = _s(x, "decision", "modo")
        quien = _s(x, "decision", "ganador", "objetivo", "politica")
        return modo in ("frenar", "emergencia") and quien == politica

    return _inicio(tramo, frena)


def paradas(
    s: SesionLeida, neutro: float, piezas: Piezas | None, fisica: FisicaSim | None
) -> list[InformeParada]:
    eventos = [e for e in s.eventos if e.get("evento") == "parada"]
    ciclos = s.ciclos
    salida: list[InformeParada] = []
    for e, tramo in zip(eventos, _tramos(ciclos, [_seq(e) for e in eventos]), strict=True):
        cerca = [x for x in tramo if (_f(x, "mundo", "parada", "dist_m") or 1e9) < 5000]
        u = _usuario_frena(cerca, neutro)
        a = _agente_frena(cerca, "anden")
        decels = [d for x in cerca if (d := _f(x, "mundo", "tren", "decel_ms2")) is not None]
        sim = None
        if a is not None and piezas is not None and fisica is not None:
            sim = contrafactual(a, piezas, fisica)
        salida.append(
            InformeParada(
                seq=_seq(e),
                hora=str(e.get("hora", "")),
                estacion=_s(e, "estacion"),
                error_m=float(cast("float", e.get("error_m", 0.0))),
                frena_desde_m=None if u is None else _f(u, "mundo", "parada", "dist_m"),
                frena_desde_ms=None if u is None else _f(u, "mundo", "tren", "v_ms"),
                decel_max_ms2=max(decels, default=None),
                agente_desde_m=None if a is None else _f(a, "mundo", "parada", "dist_m"),
                agente_desde_ms=None if a is None else _f(a, "mundo", "tren", "v_ms"),
                agente_pide_ms2=None if a is None else _f(a, "decision", "a_pedida_ms2"),
                simulado=sim,
            )
        )
    return salida


def carteles(s: SesionLeida) -> list[InformeCartel]:
    """Cada vez que el límite vigente baja: la velocidad de entrada y dónde frenaría el agente."""
    ciclos = s.ciclos
    horas = {_seq(x): str(x.get("hora")) for x in s.conduccion if "hora" in x}
    salida: list[InformeCartel] = []
    previo: float | None = None
    inicio = 0
    for i, x in enumerate(ciclos):
        lim = _f(x, "mundo", "via", "limite_ms")
        v = _f(x, "mundo", "tren", "v_ms")
        if lim is not None and previo is not None and lim < previo - 0.01 and v is not None:
            a = _agente_frena(ciclos[inicio:i], "cartel")
            hora = next((h for q, h in sorted(horas.items()) if q >= _seq(x)), None)
            desde = None if a is None else _f(a, "mundo", "via", "dist_limite_m")
            salida.append(InformeCartel(_seq(x), hora, lim, v, desde))
            inicio = i
        if lim is not None:
            previo = lim
    return salida


# ---------------------------------------------------------------- informe


def _piezas_y_fisica(s: SesionLeida, tren: str, raiz: Path) -> tuple[Piezas, FisicaSim]:
    c = s.config
    if c is not None and "muescas" in c:
        valores = cast("Mapping[str, object]", c["valores"])
        return piezas_de(c), FisicaSim.de_config(ConfigResuelta(valores, {}))
    config = cargar(tren, raiz=raiz)  # logs de antes del paso 2: la config de hoy
    return montar(config, cargar_muescas(tren, raiz)), FisicaSim.de_config(config)


def informar(s: SesionLeida, tren: str, raiz: Path = RAIZ_V3) -> Informe:
    piezas, fisica = _piezas_y_fisica(s, tren, raiz)
    neutro = ConfigResuelta(cast("Mapping[str, object]", (s.config or {}).get("valores") or {}), {})
    n = neutro.numero("tren.mandos.freno.neutro") if neutro.tiene("tren.mandos") else 0.72
    ciclos = s.ciclos
    t0, t1 = (_f(ciclos[0], "t_s"), _f(ciclos[-1], "t_s")) if ciclos else (None, None)
    inf = Informe(
        sesion=s.nombre,
        cabecera=s.cabecera,
        ciclos=len(ciclos),
        duracion_s=None if t0 is None or t1 is None else t1 - t0,
        paradas=paradas(s, n, piezas, fisica),
        carteles=carteles(s),
    )
    for x in ciclos:
        for nombre in cast("Mapping[str, str]", x.get("fallos") or {}):
            inf.fallos[nombre] = inf.fallos.get(nombre, 0) + 1
    try:
        r = repetir(s)
        inf.replay = (
            f"igual en {r.ciclos} ciclos"
            if r.igual
            else f"{len(r.diferencias)} diferencias; la primera en el ciclo "
            f"{r.diferencias[0].seq} ({r.diferencias[0].campo})"
            if r.diferencias
            else "sin ciclos"
        )
    except ErrorDeReplay as e:
        inf.replay = f"no se puede: {e}"
    return inf


def _mph(v: float | None) -> str:
    return "—" if v is None else f"{v / MPH_A_MS:.1f} mph"


def _m(d: float | None) -> str:
    return "—" if d is None else f"{d:.0f} m"


def _error(e: float | None) -> str:
    if e is None:
        return "no para"
    return f"{abs(e):.1f} m {'pasado' if e > 0 else 'antes'}"


def texto(inf: Informe) -> str:
    c = inf.cabecera
    dur = "—" if inf.duracion_s is None else f"{inf.duracion_s / 60:.1f} min"
    lineas = [
        f"Sesión {inf.sesion} · {c.get('tren')} · {c.get('modo_agente')} · "
        f"inicio {str(c.get('inicio_local', '—'))[11:19]} · {dur} · {inf.ciclos} ciclos",
        "",
        "Paradas",
    ]
    for p in inf.paradas:
        donde = f" {p.estacion}" if p.estacion else ""
        decel = "—" if p.decel_max_ms2 is None else f"{p.decel_max_ms2:.2f} m/s²"
        lineas.append(
            f"  {p.hora}{donde}: {_error(p.error_m)} · empieza a frenar a {_m(p.frena_desde_m)} "
            f"({_mph(p.frena_desde_ms)}) · máx {decel}"
        )
        if p.agente_desde_m is None:
            lineas.append("      agente: no habría frenado por el andén")
            continue
        pide = "—" if p.agente_pide_ms2 is None else f"{p.agente_pide_ms2:.2f} m/s²"
        sim = p.simulado
        simulado = (
            "—"
            if sim is None
            else f"{_error(sim.error_m)}, máx {sim.decel_max_ms2:.2f} m/s²"
            + (", EMERGENCIA" if sim.emergencia else "")
        )
        lineas.append(
            f"      agente: frenaría desde {_m(p.agente_desde_m)} ({_mph(p.agente_desde_ms)}), "
            f"pide {pide} → simulado: {simulado}"
        )
    if not inf.paradas:
        lineas.append("  —")
    lineas += ["", "Carteles que bajan"]
    for k in inf.carteles:
        exceso = k.exceso_ms / MPH_A_MS
        agente = "—" if k.agente_desde_m is None else f"desde {_m(k.agente_desde_m)}"
        lineas.append(
            f"  {k.hora or '—'} {_mph(k.limite_ms)}: entra a {_mph(k.v_ms)} ({exceso:+.1f} mph)"
            f" · agente frenaría {agente}"
        )
    if not inf.carteles:
        lineas.append("  —")
    lineas += ["", "Campos que fallan (ciclos)"]
    lineas += [f"  {n}: {k}" for n, k in sorted(inf.fallos.items(), key=lambda x: -x[1])] or ["  —"]
    lineas += ["", f"Replay: {inf.replay}"]
    return "\n".join(lineas)


def main(argv: Sequence[str] | None = None, raiz: Path = RAIZ_V3) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else None)
    ap.add_argument("sesion", nargs="?", type=Path, help="un fichero de la sesión o su prefijo")
    ap.add_argument("--tren", default="m3a_mnr")
    ap.add_argument("--json", type=Path, help="guardar el informe en este fichero")
    a = ap.parse_args(argv)
    ruta = cast("Path | None", a.sesion) or ultima(raiz / "trenes" / a.tren / "logs")
    if ruta is None:
        print(f"no hay sesiones en trenes/{a.tren}/logs/")
        return 1
    inf = informar(leer(ruta), a.tren, raiz)
    print(texto(inf))
    if a.json is not None:
        datos = {
            **asdict(inf),
            "carteles": [{**asdict(k), "exceso_ms": k.exceso_ms} for k in inf.carteles],
        }
        cast("Path", a.json).write_text(
            json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
