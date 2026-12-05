"""Episodios de V2: tramos de sus logs que se guardan como tests de V3 (0008).

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.episodios --tren m3a_mnr ../logs/v2/*.jsonl

Escribe ``trenes/<tren>/tests/episodios_v2/`` (un JSONL por episodio + ``indice.json``). Cada
recorte es un log de V2 válido (``leer_log_v2`` lo lee): una línea ``episodio`` con los datos y los
ticks de la ventana, a 10 Hz, solo con los campos que usa el lector y sin los vacíos.

Clases (decididas el 2026-12-05; las llegadas al andén no, porque la distancia de V2 no es la del
juego, R-02):

- ``cartel``: el límite vigente baja (≥ 5 mph). Ventana: 40 s antes y 10 s después.
- ``emergencia_v2``: V2 frena con motivo ``emergency``.
- ``tren_solo``: el tren frena por encima del techo con la palanca suelta (INFERENCE: ACSES).
"""

import argparse
import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from autopiloto.adaptadores.ficheros.log_v2 import (
    como_dict,
    leer_cabecera,
    leer_filas,
    muestra_desde_tick,
)
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.config.indice import tren_de_clase
from autopiloto.herramientas.consola import salida_utf8
from autopiloto.herramientas.linea_base import Tramo, emergencias_v2, frenadas_del_tren
from autopiloto.herramientas.tren import CurvaFreno, Techo, curva_del_tren, techo_del_tren
from autopiloto.nucleo.medidas import MPH_A_MS, Medidas

BAJADA_MIN_MS = 5 * MPH_A_MS - 0.01
ANTES_S = 40.0
DESPUES_S = 10.0
ANTES_FRENADA_S = 30.0
PERIODO_S = 0.1
CLAVES = (
    "type",
    "t_ms",
    "seq",
    "spd_mph",
    "eff_mph",
    "lim_mph",
    "lim_dist_m",
    "accel_ms2",
    "grad_pct",
    "mc_input",
    "signal_red",
    "signal_dist_m",
    "stn_dist_m",
    "raw_stn_dist_m",
    "stn_fsm",
    "station_name",
    "vehicle",
)


@dataclass(frozen=True, slots=True)
class Bajada:
    t_s: float
    limite_antes_ms: float
    limite_despues_ms: float
    v_al_pasar_ms: float
    v_max_despues_ms: float
    """Velocidad máxima en los ``DESPUES_S`` siguientes: no debe pasar del límite + 1 mph."""


@dataclass(frozen=True, slots=True)
class Episodio:
    clase: str
    sesion: str
    t_evento_s: float
    t_inicio_s: float
    t_fin_s: float
    datos: Bajada | Tramo

    @property
    def nombre(self) -> str:
        return f"{self.sesion}_{self.clase}_{self.t_evento_s:06.1f}s"


def bajadas_de_limite(muestras: Sequence[Medidas]) -> list[Bajada]:
    """Cada vez que el límite vigente baja al menos 5 mph (se acaba de pasar un cartel)."""
    salida: list[Bajada] = []
    for i in range(1, len(muestras)):
        a, b = muestras[i - 1], muestras[i]
        if a.limite_ms is None or b.limite_ms is None:
            continue
        if a.limite_ms - b.limite_ms < BAJADA_MIN_MS:
            continue
        despues = [
            m.velocidad_ms
            for m in muestras[i:]
            if m.t_s <= b.t_s + DESPUES_S and m.velocidad_ms is not None
        ]
        salida.append(
            Bajada(
                t_s=b.t_s,
                limite_antes_ms=a.limite_ms,
                limite_despues_ms=b.limite_ms,
                v_al_pasar_ms=b.velocidad_ms or 0.0,
                v_max_despues_ms=max(despues, default=0.0),
            )
        )
    return salida


def episodios(
    muestras: Sequence[Medidas],
    sesion: str,
    techo: Techo | None,
    curva: CurvaFreno | None,
    emergencias: Sequence[Tramo],
) -> list[Episodio]:
    """Los episodios de una sesión, ordenados por tiempo."""
    eps = [
        Episodio("cartel", sesion, b.t_s, b.t_s - ANTES_S, b.t_s + DESPUES_S, b)
        for b in bajadas_de_limite(muestras)
    ]
    frenadas = [] if techo is None or curva is None else frenadas_del_tren(muestras, techo, curva)
    for clase, tramos in (("emergencia_v2", emergencias), ("tren_solo", frenadas)):
        eps += [
            Episodio(
                clase, sesion, t.t_s, t.t_s - ANTES_FRENADA_S, t.t_s + t.duracion_s + DESPUES_S, t
            )
            for t in tramos
        ]
    return sorted(eps, key=lambda e: e.t_evento_s)


def recortar(
    filas: Sequence[dict[str, object]], t0_s: float, t1_s: float
) -> list[dict[str, object]]:
    """Ticks de la ventana, uno cada ``PERIODO_S`` (10 Hz), con ``CLAVES`` y sin vacíos."""
    salida: list[dict[str, object]] = []
    ultimo = -1e9
    for f in filas:
        if f.get("type") != "tick":
            continue
        t_ms = f.get("t_ms")
        if not isinstance(t_ms, int | float):
            continue
        t = float(t_ms) / 1000.0
        if t < t0_s or t > t1_s or t - ultimo < PERIODO_S - 1e-6:
            continue
        ultimo = t
        fila: dict[str, object] = {k: f[k] for k in CLAVES if f.get(k) is not None}
        p1 = como_dict(f.get("p1")) or {}
        resumen = {k: p1[k] for k in ("cmd", "reason") if p1.get(k) is not None}
        if resumen:
            fila["p1"] = resumen
        salida.append(fila)
    return salida


def main(argv: Sequence[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--tren", required=True)
    ap.add_argument("logs", nargs="+", type=Path)
    a = ap.parse_args(argv)
    tren: str = a.tren
    techo, curva = techo_del_tren(tren), curva_del_tren(tren)
    destino = RAIZ_V3 / "trenes" / tren / "tests" / "episodios_v2"
    destino.mkdir(parents=True, exist_ok=True)
    for viejo in destino.glob("*.jsonl"):
        viejo.unlink()
    indice: list[dict[str, object]] = []
    for ruta in sorted(Path(x) for x in a.logs):
        if tren_de_clase(leer_cabecera(ruta).vehiculo) != tren:
            continue
        filas = list(leer_filas(ruta))
        ticks = [muestra_desde_tick(f) for f in filas if f.get("type") == "tick"]
        medidas = [m.medidas for m in ticks]
        sesion = ruta.name[:16]
        for ep in episodios(medidas, sesion, techo, curva, emergencias_v2(ticks)):
            cabecera = {"type": "episodio", "log": ruta.name, **asdict(ep), "clase": ep.clase}
            recorte = recortar(filas, ep.t_inicio_s, ep.t_fin_s)
            lineas = [json.dumps(cabecera, ensure_ascii=False)]
            lineas += [json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in recorte]
            (destino / f"{ep.nombre}.jsonl").write_text("\n".join(lineas) + "\n", encoding="utf-8")
            indice.append(
                {"fichero": f"{ep.nombre}.jsonl", "clase": ep.clase, "ticks": len(recorte)}
            )
    (destino / "indice.json").write_text(
        json.dumps({"tren": tren, "fuente": "0008, R-02", "episodios": indice}, indent=1) + "\n",
        encoding="utf-8",
    )
    total = sum(f.stat().st_size for f in destino.glob("*.jsonl"))
    por_clase: dict[str, int] = {}
    for e in indice:
        por_clase[str(e["clase"])] = por_clase.get(str(e["clase"]), 0) + 1
    print(f"{len(indice)} episodios {por_clase}, {total / 1e6:.1f} MB -> {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
