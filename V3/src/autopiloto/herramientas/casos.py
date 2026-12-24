"""Lo comprobado y lo pendiente de un tren, sacado de todos sus logs (ADR 0016).

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.casos              # la M3A
    .venv/Scripts/python -m autopiloto.herramientas.casos --tren m3a_mnr

Lee los logs de conducción (uno por segundo, y los eventos; el técnico, solo si a uno antiguo le
falta lo que pedía el ATC): los de V3 mandando
(``logs/``), los de probar (``logs/probar/``) y los de medir (``logs/medir/``). Un caso cuenta si
pasó con V3 al mando: desde «manda» hasta «suelta», y no mientras el jugador tenía la palanca.

- **Bien**, si salió como pide la A.5; **mal**, si no; **falta**, si aún no ha pasado.
- Los casos de seguridad (F8, mover la palanca, el vigilante) salen de los de medir y probar: son
  los que dan tracción.
"""

import argparse
import json
import sys
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from autopiloto.adaptadores.ficheros.sesion import ciclo
from autopiloto.config.carga import cargar
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.herramientas.consola import salida_utf8
from autopiloto.nucleo.medidas import MPH_A_MS

PRECISION_M = 2.0
"""A.5: parar a ±2 m."""
EXCESO_MS = MPH_A_MS
"""El juego y el ATC dan exceso a partir de 1 mph."""
AL_SOLTAR_S = 1.5
"""Hay un estado por segundo: la llegada puede verse solo en el primero tras soltar V3."""
SEGUIDOS_S = 90.0
DEPRISA_MS = 50 * MPH_A_MS
BAJADA_PCT = -1.0
ROJO_BIEN_M = (0.0, 40.0)
"""Parado ante un rojo, la cabeza a esta distancia (0014: 20 m, o 5; la M7A, 35)."""
ANTES_S = 30.0
"""Para saber si un cartel obligó a frenar: lo que iba 30 s antes."""
SIN_JUGADOR_S = 60.0
"""Una parada no es de V3 si el jugador tocó la palanca en este rato antes."""
LIMITE_ABSURDO_MS = 100.0
PLAZO_S, BAJAR_MS = 8.0, 0.894
"""Los del ATC de la M3A (``tren.json``, 0012), si el tren no dice otros."""
FRENA_V3 = ("frenar", "parado", "emergencia")
"""Los modos en que la frenada es de V3: en otro (``libre``, ``ceder``) la llevaba el jugador."""

Linea = Mapping[str, object]


@dataclass
class Caso:
    nombre: str
    bien: list[str] = field(default_factory=list[str])
    mal: list[str] = field(default_factory=list[str])

    @property
    def estado(self) -> str:
        return "MAL" if self.mal else "BIEN" if self.bien else "FALTA"

    def texto(self) -> str:
        if self.mal:
            mas = f" (y {len(self.bien)} bien)" if self.bien else ""
            return f"MAL    {self.nombre}: {len(self.mal)} mal{mas}; la última, {self.mal[-1]}"
        if self.bien:
            return f"BIEN   {self.nombre}: {len(self.bien)}; la última, {self.bien[-1]}"
        return f"FALTA  {self.nombre}"


NOMBRES = (
    "Parada en andén",
    "Cartel que baja",
    "Dos carteles seguidos que bajan",
    "Frenada desde más de 50 mph",
    "ATC: mantener lo que pide la cabina",
    "ATC: la cabina baja de golpe (corregir)",
    "Bajada de más del 1 %",
    "Parada en andén con lluvia o nieve",
    "V3 para ante un rojo",
    "Probar: el programa para ante un rojo y sigue",
    "F8 con tracción (medir o probar)",
    "Mover la palanca con tracción (medir o probar)",
    "Vigilante del mod",
)


def _f(x: Linea, clave: str) -> float | None:
    v = x.get(clave)
    return float(v) if isinstance(v, int | float) and not isinstance(v, bool) else None


def lineas(fichero: Path) -> Iterator[Linea]:
    """Las de un log; la última puede estar cortada si se cerró de golpe."""
    with fichero.open(encoding="utf-8") as f:
        for texto in f:
            try:
                d = json.loads(texto)
            except ValueError:
                continue
            if isinstance(d, dict):
                yield d  # pyright: ignore[reportUnknownVariableType]


@dataclass
class _Cartel:
    t_s: float
    bien: bool
    deprisa: bool
    texto: str


@dataclass
class _Sesion:
    """Recorre una sesión de V3 (``mandar`` o ``probar``) y apunta en los casos."""

    nombre: str
    casos: Mapping[str, Caso]
    manda: bool = False
    jugador: bool = False
    jugador_t: float = -1e9
    mojado: bool = False
    modo: str = ""
    """El del último evento ``modo``: una parada es de V3 solo si estaba frenando."""
    previo: Linea | None = None
    historia: list[tuple[float, float]] = field(default_factory=list[tuple[float, float]])
    """(t, v) de los estados, para mirar lo que iba antes."""
    v_max_llegada: float = 0.0
    carteles: list[_Cartel] = field(default_factory=list[_Cartel])
    plazo_s: float = PLAZO_S
    bajar_ms: float = BAJAR_MS
    fichero: Path | None = None
    atc: list[tuple[float, float, float, str]] = field(
        default_factory=list[tuple[float, float, float, str]]
    )
    """(t, v, lo que pide, hora) del tramo con el ATC frenando."""

    def donde(self, x: Linea) -> str:
        return f"{self.nombre} {x.get('hora', '')}".strip()

    def apuntar(self, caso: str, bien: bool, x: Linea, detalle: str) -> None:
        c = self.casos[caso]
        (c.bien if bien else c.mal).append(f"{self.donde(x)}: {detalle}")

    def evento(self, x: Linea) -> None:
        e, t = x.get("evento"), _f(x, "t_s") or 0.0
        if e == "manda":
            self.manda = True
        elif e == "suelta":
            self.manda = False
        elif e == "tiempo":
            self.mojado = x.get("mojado") is True
        elif e == "modo":
            self.modo = str(x.get("modo", ""))
        elif e == "jugador":
            self.jugador = x.get("cambio") == "toma"
            self.jugador_t = t
        elif e == "parada" and self.manda and not self.jugador:
            if t - self.jugador_t < SIN_JUGADOR_S or self.modo not in FRENA_V3:
                return  # la frenó el jugador (sesión 20261220T222054Z, 00:05: V3 en «libre»)
            err = _f(x, "error_m") or 0.0
            bien = abs(err) <= PRECISION_M
            lado = "pasado" if err > 0 else "antes"
            detalle = f"{abs(err):.1f} m {lado}"
            self.apuntar("Parada en andén", bien, x, detalle)
            if self.mojado:
                self.apuntar("Parada en andén con lluvia o nieve", bien, x, detalle)
            if self.v_max_llegada > DEPRISA_MS:
                desde = f"parada desde {self.v_max_llegada / MPH_A_MS:.0f} mph, {detalle}"
                self.apuntar("Frenada desde más de 50 mph", bien, x, desde)

    def estado(self, x: Linea) -> None:
        t, v = _f(x, "t_s") or 0.0, abs(_f(x, "v_ms") or 0.0)
        self.historia.append((t, v))
        if v < 0.1:
            self.v_max_llegada = 0.0
        elif x.get("objetivo") == "anden":
            self.v_max_llegada = max(self.v_max_llegada, v)
        else:
            self.v_max_llegada = v
        p, self.previo = self.previo, x
        if not self.manda or self.jugador:
            self.atc = []
            return
        self._cartel(p, x, t, v)
        self._atc(x, t, v)
        self._bajada(x, v)
        self._rojo(p, x, v)

    def _cartel(self, p: Linea | None, x: Linea, t: float, v: float) -> None:
        antes, ahora = None if p is None else _f(p, "limite_ms"), _f(x, "limite_ms")
        if antes is None or ahora is None or not 0 < ahora < antes - 0.2 < LIMITE_ABSURDO_MS:
            return
        iba = max((w for s, w in self.historia if t - ANTES_S <= s <= t), default=v)
        if iba <= ahora + EXCESO_MS:
            return  # no hacía falta frenar
        exceso = v - ahora
        bien = exceso <= EXCESO_MS
        detalle = (
            f"de {antes / MPH_A_MS:.0f} a {ahora / MPH_A_MS:.0f} mph, entra a {v / MPH_A_MS:.1f}"
        )
        self.apuntar("Cartel que baja", bien, x, detalle)
        if iba > DEPRISA_MS:
            self.apuntar(
                "Frenada desde más de 50 mph", bien, x, f"cartel desde {iba / MPH_A_MS:.0f} mph"
            )
        este = _Cartel(t, bien, iba > DEPRISA_MS, detalle)
        if self.carteles and t - self.carteles[-1].t_s <= SEGUIDOS_S:
            otro = self.carteles[-1]
            juntos = f"{otro.texto}; {detalle}"
            self.apuntar("Dos carteles seguidos que bajan", otro.bien and bien, x, juntos)
        self.carteles.append(este)

    def _atc(self, x: Linea, t: float, v: float) -> None:
        """Mantener: sin pasar de lo que pide. Corregir (la cabina ha bajado y ya va por encima):
        V3 apunta ``bajar_ms`` por debajo y tiene ``plazo_s`` para quedar a menos de 1 mph."""
        pide = _f(x, "v_obj_ms")
        if x.get("objetivo") == "atc" and pide is not None:
            self.atc.append((t, v, pide, str(x.get("hora", ""))))
            return
        if not self.atc:
            return
        tramo, self.atc = self.atc, []
        t0, v0, pide0, hora = tramo[0]
        if v0 > pide0 + 2 * EXCESO_MS:
            cabina = pide0 + self.bajar_ms
            visto = [(s, w) for s, w, _, _ in tramo]
            if t - visto[-1][0] <= AL_SOLTAR_S:
                visto.append((t, v))
            sin_llegar = all(w > cabina + EXCESO_MS for _, w in visto)
            if sin_llegar and t - t0 <= self.plazo_s:
                ahora = self._pide_atc(x)
                if ahora is not None and ahora > cabina + EXCESO_MS:
                    return  # el ATC ha retirado la orden antes del plazo: ni bien ni mal
            a_tiempo = [s for s, w in visto if w <= cabina + EXCESO_MS]
            bien = bool(a_tiempo) and a_tiempo[0] - t0 <= self.plazo_s
            cuanto = f"en {a_tiempo[0] - t0:.0f} s" if a_tiempo else "sin llegar"
            detalle = (
                f"de {v0 / MPH_A_MS:.0f} a {cabina / MPH_A_MS:.0f} mph, {cuanto} "
                f"(plazo {self.plazo_s:g} s)"
            )
            self.apuntar("ATC: la cabina baja de golpe (corregir)", bien, {"hora": hora}, detalle)
            return
        vmax = max(w for _, w, _, _ in tramo)
        bien = vmax <= pide0 + EXCESO_MS
        detalle = f"pide {pide0 / MPH_A_MS:.0f} mph, llega a {vmax / MPH_A_MS:.1f}"
        self.apuntar("ATC: mantener lo que pide la cabina", bien, {"hora": hora}, detalle)

    def _pide_atc(self, x: Linea) -> float | None:
        """Lo que permite la cabina en ese estado. Los logs de antes del 2026-12-24 no lo
        llevan: sale del técnico, si sigue ahí."""
        if "atc_limite_ms" in x:
            return _f(x, "atc_limite_ms")
        seq = x.get("seq")
        c = ciclo(self.fichero, seq) if isinstance(seq, int) and self.fichero else None
        mundo = None if c is None else c.get("mundo")
        atc = cast("Linea", mundo).get("atc") if isinstance(mundo, dict) else None
        return _f(cast("Linea", atc), "limite_ms") if isinstance(atc, dict) else None

    def _bajada(self, x: Linea, v: float) -> None:
        pend, lim = _f(x, "pendiente_pct"), _f(x, "limite_ms")
        if pend is None or lim is None or pend > BAJADA_PCT or x.get("modo") != "frenar":
            return
        bien = v <= lim + EXCESO_MS
        self.apuntar("Bajada de más del 1 %", bien, x, f"{pend:+.1f} % a {v / MPH_A_MS:.0f} mph")

    def _rojo(self, p: Linea | None, x: Linea, v: float) -> None:
        if p is None or p.get("objetivo") != "senal" or v >= 0.1 or abs(_f(p, "v_ms") or 0) < 0.1:
            return
        d = _f(x, "dist_senal_m")
        if d is None:
            return
        bien = ROJO_BIEN_M[0] <= d <= ROJO_BIEN_M[1]
        self.apuntar("V3 para ante un rojo", bien, x, f"parado a {d:.0f} m del rojo")


def _seguridad(fichero: Path, casos: Mapping[str, Caso]) -> None:
    """Lo que dicen los de medir y probar (``tipo: texto``) de las pruebas de seguridad."""
    nombre = fichero.name.split("_")[0]
    rojo = False
    for x in lineas(fichero):
        if x.get("tipo") != "texto":
            continue
        texto = str(x.get("texto", ""))
        donde = f"{nombre}: {texto}"
        if "parado por ti" in texto and "F8" in texto:
            casos["F8 con tracción (medir o probar)"].bien.append(donde)
        elif "has movido tú la palanca" in texto and "con tracción" in texto:
            casos["Mover la palanca con tracción (medir o probar)"].bien.append(donde)
        elif "ha frenado el mod" in texto:
            casos["Vigilante del mod"].bien.append(donde)
        elif texto.startswith("freno yo: rojo"):
            rojo = True
        elif (rojo and texto.startswith("se ha abierto")) or (rojo and texto == "salgo"):
            casos["Probar: el programa para ante un rojo y sigue"].bien.append(donde)
            rojo = False
        elif rojo and "no se abre" in texto:
            casos["Probar: el programa para ante un rojo y sigue"].mal.append(donde)
            rojo = False


def ficheros(carpeta: Path) -> list[Path]:
    """Los logs de conducción del tren, por orden de hora (el nombre es la hora)."""
    todos = [*carpeta.glob("*_conduccion.jsonl")]
    for sub in ("probar", "medir"):
        todos += (carpeta / sub).glob("*_conduccion.jsonl")
    return sorted(todos, key=lambda f: f.name)


def casos(logs: Sequence[Path], plazo_s: float = PLAZO_S, bajar_ms: float = BAJAR_MS) -> list[Caso]:
    salida = {n: Caso(n) for n in NOMBRES}
    for f in logs:
        it = lineas(f)
        cab = next(it, None)
        modo = None if cab is None else cab.get("modo_agente")
        if modo in ("medir", "probar"):
            _seguridad(f, salida)
        if modo not in ("mandar", "probar"):
            continue
        s = _Sesion(
            f.name.split("_")[0],
            salida,
            modo == "probar",
            plazo_s=plazo_s,
            bajar_ms=bajar_ms,
            fichero=f,
        )
        for x in it:
            if x.get("tipo") == "evento":
                s.evento(x)
            elif x.get("tipo") == "estado":
                s.estado(x)
            elif x.get("tipo") == "texto" and "el tren es tuyo" in str(x.get("texto")):
                s.manda = False
    return list(salida.values())


def atc_de(tren: str, raiz: Path = RAIZ_V3) -> tuple[float, float]:
    """El plazo y lo que baja el ATC del tren (``tren.json``)."""
    cfg = cargar(tren, raiz=raiz)
    if not cfg.tiene("tren.atc"):
        return PLAZO_S, BAJAR_MS
    return cfg.numero("tren.atc.plazo_s"), cfg.numero("tren.atc.bajar_ms")


def texto(lista: Sequence[Caso], n_sesiones: int) -> str:
    hechos = sum(1 for c in lista if c.estado == "BIEN")
    lineas_ = [f"Lo comprobado y lo pendiente ({n_sesiones} logs; {hechos} de {len(lista)} bien):"]
    lineas_ += [f"  {c.texto()}" for c in lista]
    return "\n".join(lineas_)


def main(argv: Sequence[str] | None = None, raiz: Path = RAIZ_V3) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else None)
    ap.add_argument("--tren", default="m3a_mnr")
    a = ap.parse_args(argv)
    tren = str(a.tren)
    logs = ficheros(raiz / "trenes" / tren / "logs")
    print(texto(casos(logs, *atc_de(tren, raiz)), len(logs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
