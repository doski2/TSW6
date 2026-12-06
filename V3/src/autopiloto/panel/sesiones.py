"""Comparar sesiones (0007): un resumen de cada log de conducción de ``trenes/<tren>/logs/``.

Solo lee el log de conducción (el técnico no hace falta y está comprimido). Por sesión: cuándo,
cuánto duró y anduvo, si el agente miraba o mandaba, cada parada con su error y **quién la hizo**,
y lo que conviene contar (emergencias, tomas del jugador, sueltas, órdenes perdidas, errores).

Quién hizo una parada:

- ``jugador``: el agente solo miraba (``mirar``, o ya había soltado) o el jugador tenía la palanca.
- ``agente``: el agente mandaba y el jugador no la tocó desde la parada anterior.
- ``los_dos``: el agente mandaba, pero el jugador tomó la palanca en la llegada y la devolvió.

El resumen de cada fichero se guarda mientras no cambie (fecha y tamaño): el de la sesión en curso
se rehace cada vez que el panel lo pide (cada pocos segundos, no en cada ciclo).
"""

import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path

from autopiloto.adaptadores.ficheros.sesion import (
    SUFIJOS,
    ErrorDeSesion,
    Linea,
    SesionLeida,
    leer_conduccion,
)
from autopiloto.simulador.bateria import PRECISION_PARADA_M

MAX_SESIONES = 30
TOLERANCIA_JUEGO_M = 10.0
"""La del juego (R-14): dentro de ±10 m la parada vale."""
EN_CURSO_S = 10.0
"""Un log escrito hace menos es el de la sesión en curso (el agente escribe cada segundo)."""
HUECO_S = 5.0
"""Entre dos estados más separados que esto no se suma recorrido (el agente estaba parado)."""

QUIEN = ("agente", "jugador", "los_dos")


def _num(x: object) -> float | None:
    return float(x) if isinstance(x, int | float) and not isinstance(x, bool) else None


def errores(lista: Sequence[float]) -> dict[str, object]:
    """Cuántas, error medio y peor (en valor absoluto) y cuántas dentro de ±2 m y de ±10 m."""
    a = [abs(e) for e in lista]
    return {
        "n": len(a),
        "media_abs_m": sum(a) / len(a) if a else None,
        "max_abs_m": max(a) if a else None,
        "dentro_precision": sum(1 for e in a if e <= PRECISION_PARADA_M),
        "dentro_juego": sum(1 for e in a if e <= TOLERANCIA_JUEGO_M),
    }


def resumir(s: SesionLeida) -> dict[str, object]:
    cab = s.cabecera
    modo = "mandar" if cab.get("modo_agente") == "mandar" else "mirar"
    mandando = tomada = toco = False
    estacion: str | None = None
    previo: tuple[float, float] | None = None  # (t_s, v_ms) del estado anterior
    recorrido_m = 0.0
    t_min = t_max = None
    cuentas = dict.fromkeys(("emergencias", "tomas", "sueltas", "perdidas", "errores"), 0)
    paradas: list[dict[str, object]] = []

    for x in s.conduccion:
        t = _num(x.get("t_s"))
        if t is not None:
            t_min = t if t_min is None else min(t_min, t)
            t_max = t if t_max is None else max(t_max, t)
        tipo = x.get("tipo")
        if tipo == "estado":
            est = x.get("estacion")
            if isinstance(est, str) and est:
                estacion = est
            v = _num(x.get("v_ms"))
            if t is not None and v is not None:
                if previo is not None and 0 < t - previo[0] <= HUECO_S:
                    recorrido_m += (abs(v) + abs(previo[1])) / 2 * (t - previo[0])
                previo = (t, v)
            continue
        if tipo != "evento":
            continue
        ev = x.get("evento")
        if ev == "manda":
            mandando = True
        elif ev == "suelta":
            mandando, toco = (
                False,
                True,
            )  # si vuelve a mandar, la parada es de los dos
            cuentas["sueltas"] += 1
        elif ev == "orden_perdida":
            mandando = False
            cuentas["perdidas"] += 1
        elif ev == "error":
            cuentas["errores"] += 1
        elif ev == "jugador":
            if x.get("cambio") == "toma":
                tomada = toco = True
                cuentas["tomas"] += 1
            elif x.get("cambio") == "devuelve":
                tomada = False
        elif ev == "modo" and x.get("modo") == "emergencia":
            cuentas["emergencias"] += 1
        elif ev in ("parada", "parado"):
            error = _num(x.get("error_m"))
            if ev == "parada" and error is not None:
                if modo == "mirar" or not mandando or tomada:
                    quien = "jugador"
                else:
                    quien = "los_dos" if toco else "agente"
                paradas.append(
                    {
                        "hora": x.get("hora"),
                        "t_s": t,
                        "error_m": error,
                        "estacion": estacion,
                        "quien": quien,
                    }
                )
            toco, estacion = tomada, None

    return {
        "nombre": s.nombre,
        "inicio_utc": cab.get("inicio_utc"),
        "inicio_local": cab.get("inicio_local"),
        "modo_agente": modo,
        "build": cab.get("build"),
        "contrato": cab.get("contrato"),
        "duracion_s": None if t_min is None or t_max is None else t_max - t_min,
        "recorrido_km": recorrido_m / 1000,
        "paradas": paradas,
        "errores_parada": errores([_error(p) for p in paradas]),
        **cuentas,
    }


def _error(p: Linea) -> float:
    e = p["error_m"]
    assert isinstance(e, float)
    return e


class Sesiones:
    """Los resúmenes de una carpeta de logs, guardados mientras el fichero no cambie."""

    def __init__(self, maximo: int = MAX_SESIONES, reloj: Callable[[], float] = time.time) -> None:
        self.maximo = maximo
        self._reloj = reloj
        self._candado = threading.Lock()
        self._guardados: dict[Path, tuple[tuple[int, int], dict[str, object]]] = {}

    def _resumen(self, f: Path) -> dict[str, object] | None:
        try:
            st = f.stat()
            clave = (st.st_mtime_ns, st.st_size)
            guardado = self._guardados.get(f)
            if guardado is not None and guardado[0] == clave:
                r = guardado[1]
            else:
                r = resumir(leer_conduccion(f))
                self._guardados[f] = (clave, r)
        except (OSError, ErrorDeSesion, UnicodeDecodeError):
            return None
        return {**r, "en_curso": self._reloj() - st.st_mtime < EN_CURSO_S}

    def foto(self, carpeta: Path | None) -> dict[str, object]:
        """Las últimas sesiones (la más reciente primero) y los errores por quién paró."""
        vacia: dict[str, object] = {
            "carpeta": None if carpeta is None else str(carpeta),
            "precision_m": PRECISION_PARADA_M,
            "tolerancia_juego_m": TOLERANCIA_JUEGO_M,
            "sesiones": [],
            "por_quien": {},
        }
        if carpeta is None or not carpeta.is_dir():
            return vacia
        ficheros = sorted(carpeta.glob(f"*{SUFIJOS[0]}"), reverse=True)[: self.maximo]
        with self._candado:
            resumenes = [r for f in ficheros if (r := self._resumen(f)) is not None]
            self._guardados = {f: g for f, g in self._guardados.items() if f in set(ficheros)}
        por_quien = {
            q: errores([_error(p) for r in resumenes for p in _paradas(r) if p["quien"] == q])
            for q in QUIEN
        }
        return {**vacia, "sesiones": resumenes, "por_quien": por_quien}


def _paradas(r: dict[str, object]) -> list[Linea]:
    p = r["paradas"]
    assert isinstance(p, list)
    return p  # type: ignore[return-value]
