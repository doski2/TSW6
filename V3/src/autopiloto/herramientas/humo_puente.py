"""Prueba de humo del puente (mod M2): saludo + ciclos + una orden confirmada.

Uso, desde V3/, con el juego abierto, el tren cargado y ``TSW6Bridge`` activo::

    .venv/Scripts/python -m autopiloto.herramientas.humo_puente --segundos 30
    .venv/Scripts/python -m autopiloto.herramientas.humo_puente --segundos 30 --freno 0.45

1. Espera el ``saludo``, saca el tren de su clase y manda su ``config`` (generación 1).
2. Escribe ``orden.json`` a 10 Hz (latido). Al cabo de ``--espera-orden`` s con la config
   aplicada manda **una orden** de freno y espera a verla confirmada (C4: reintenta con id nuevo).
   Sin ``--freno`` pide **el mismo valor que ya tiene la palanca**: prueba el canal sin mover nada.
   Con ``--freno`` la mueve y, al terminar, la devuelve a donde estaba.
3. Informe: ciclos y frecuencia, campos que fallan, descartes, eventos y si la orden se confirmó.

Sin juego, ``tests/test_humo_puente.py`` lo pasa contra el puente Lua con el UE falso.
"""

import argparse
import io
import sys
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from autopiloto.adaptadores.mod.contrato import Ciclo, Evento, Saludo, config_para, orden
from autopiloto.adaptadores.mod.ficheros import TransporteFicheros, carpeta_por_defecto
from autopiloto.config.carga import cargar
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.config.indice import tren_de_clase

GENERACION = 1


@dataclass
class Informe:
    saludo: Saludo | None = None
    tren: str | None = None
    ciclos: int = 0
    primer_ciclo_s: float | None = None
    ultimo_ciclo_s: float | None = None
    config_aplicada: bool = False
    motivos_rechazo: list[str] = field(default_factory=list[str])
    eventos: list[str] = field(default_factory=list[str])
    fallos_campos: Counter[str] = field(default_factory=Counter[str])
    intentos_orden: int = 0
    orden_confirmada: bool = False
    pedido: float | None = None
    leido: float | None = None
    motivo_orden: str | None = None
    restaurado: bool | None = None
    errores: list[str] = field(default_factory=list[str])

    @property
    def hz(self) -> float | None:
        if self.primer_ciclo_s is None or self.ultimo_ciclo_s is None or self.ciclos < 2:
            return None
        dur = self.ultimo_ciclo_s - self.primer_ciclo_s
        return (self.ciclos - 1) / dur if dur > 0 else None

    @property
    def ok(self) -> bool:
        return (
            self.saludo is not None
            and self.config_aplicada
            and self.orden_confirmada
            and self.restaurado is not False
            and not self.errores
        )


class Humo:
    def __init__(
        self,
        transporte: TransporteFicheros,
        freno: float | None = None,
        espera_orden_s: float = 5.0,
        tolerancia: float = 0.01,
        ciclos_confirmar: int = 5,
        reintentos: int = 3,
        raiz: Path = RAIZ_V3,
        reloj: Callable[[], float] = time.monotonic,
    ) -> None:
        self.t = transporte
        self.freno = freno
        self.espera_orden_s = espera_orden_s
        self.tolerancia = tolerancia
        self.ciclos_confirmar = ciclos_confirmar
        self.reintentos = reintentos
        self.raiz = raiz
        self.reloj = reloj
        self.informe = Informe()
        self.latido = 0
        self.id = 0
        self.ejes: dict[str, float] = {}
        self.mando: str | None = None  # nombre canónico de la palanca del freno
        self.neutro: float | None = None
        self.previo: float | None = None
        self.t_config: float | None = None
        self.ciclos_desde_orden = 0
        self.restaurando = False

    # ---------------------------------------------------------------- mensajes

    def _configurar(self, s: Saludo) -> None:
        self.informe.saludo = s
        tren = tren_de_clase(s.clase, self.raiz)
        self.informe.tren = tren
        if tren is None:
            self.informe.errores.append(f"la clase {s.clase} no está en trenes/indice.txt")
            return
        cfg = cargar(tren, raiz=self.raiz)
        mensaje = config_para(cfg, GENERACION)
        freno = cast("dict[str, dict[str, object]]", mensaje["mandos"])["freno"]
        self.mando = f"{freno['componente']}.Property.CurrentInputValue"
        self.neutro = cfg.numero("tren.mandos.freno.neutro")
        self.t.escribir_config(mensaje)
        self.id, self.ejes, self.t_config = 0, {}, None

    def _evento(self, e: Evento) -> None:
        self.informe.eventos.append(e.evento)
        if e.evento == "config_aplicada":
            self.informe.config_aplicada = True
        elif e.evento == "config_rechazada":
            motivos = cast("list[str]", e.datos.get("motivos") or [])
            self.informe.motivos_rechazo.extend(motivos)
            self.informe.errores.append("el mod rechazó la config")

    def _pedir(self, valor: float) -> None:
        self.id += 1
        self.ejes = {"freno": valor}
        self.ciclos_desde_orden = 0
        self.informe.intentos_orden += 1

    def _ciclo(self, c: Ciclo, ahora: float) -> None:
        inf = self.informe
        inf.ciclos += 1
        inf.primer_ciclo_s = inf.primer_ciclo_s if inf.primer_ciclo_s is not None else ahora
        inf.ultimo_ciclo_s = ahora
        inf.fallos_campos.update(c.fallos)
        if c.config != GENERACION:
            return
        if self.t_config is None:
            self.t_config = ahora
        actual = c.v.get(self.mando or "")
        if self.id == 0 and ahora - self.t_config >= self.espera_orden_s:
            self.previo = float(actual) if isinstance(actual, int | float) else self.neutro
            if self.previo is None:
                inf.errores.append("no sé dónde está la palanca del freno")
                return
            self._pedir(self.freno if self.freno is not None else self.previo)
            inf.pedido = self.ejes["freno"]
            return
        if self.id == 0 or inf.motivo_orden:
            return
        o = c.orden
        if o is not None and o.id == self.id:
            if o.estado in ("rechazada", "fallo"):
                inf.motivo_orden = f"{o.estado}: {o.motivo}"
                inf.errores.append(f"orden {inf.motivo_orden}")
                return
            eje = o.ejes.get("freno")
            leido = eje.leido if eje else None
            pedido = self.ejes["freno"]
            if leido is not None and abs(leido - pedido) <= self.tolerancia:
                if self.restaurando:
                    self.informe.restaurado = True
                else:
                    inf.orden_confirmada, inf.leido = True, leido
                return
        self.ciclos_desde_orden += 1
        if self.ciclos_desde_orden > self.ciclos_confirmar:
            if self.informe.intentos_orden >= 1 + self.reintentos:
                inf.errores.append(f"la orden no se confirma tras {self.reintentos} reintentos")
                inf.motivo_orden = "sin confirmar"
            else:
                self._pedir(self.ejes["freno"])

    # ---------------------------------------------------------------- bucle

    def paso(self) -> None:
        ahora = self.reloj()
        for m in self.t.mensajes_nuevos():
            if isinstance(m, Saludo):
                self._configurar(m)
            elif isinstance(m, Evento):
                self._evento(m)
        c = self.t.leer_ciclo()
        if c is not None:
            self._ciclo(c, ahora)
        if self.informe.saludo is not None and self.informe.tren is not None:
            self.latido += 1
            self.t.escribir_orden(orden(self.latido, GENERACION, self.id, self.ejes))

    def restaurar(self) -> None:
        """Si se movió la palanca, se pide el valor de antes."""
        if not self.informe.orden_confirmada or self.previo is None:
            return
        if self.ejes.get("freno") == self.previo:
            return
        self.restaurando = True
        self.informe.restaurado = False
        self.informe.motivo_orden = None
        self._pedir(self.previo)

    def correr(self, segundos: float, periodo_s: float = 0.1) -> Informe:
        fin = self.reloj() + segundos
        while self.reloj() < fin:
            self.paso()
            time.sleep(periodo_s)
        self.restaurar()
        fin = self.reloj() + 2.0
        while self.restaurando and not self.informe.restaurado and self.reloj() < fin:
            self.paso()
            time.sleep(periodo_s)
        return self.informe


def texto_informe(inf: Informe) -> str:
    s = inf.saludo
    hz = f"{inf.hz:.1f} Hz" if inf.hz else "—"
    lineas = [
        f"saludo: {s.clase} (contrato {s.contrato}, build {s.build})" if s else "saludo: NO",
        f"tren: {inf.tren}",
        f"config: {'aplicada' if inf.config_aplicada else 'NO aplicada'} "
        f"{inf.motivos_rechazo or ''}",
        f"ciclos: {inf.ciclos} ({hz})",
        f"orden: pedido {inf.pedido}, leído {inf.leido}, intentos {inf.intentos_orden}, "
        f"{'CONFIRMADA' if inf.orden_confirmada else 'sin confirmar'} {inf.motivo_orden or ''}",
        f"palanca devuelta: {inf.restaurado}",
        f"eventos: {', '.join(inf.eventos) or '—'}",
    ]
    for nombre, n in inf.fallos_campos.most_common(10):
        lineas.append(f"  falla {n}×: {nombre}")
    lineas += [f"ERROR: {e}" for e in inf.errores]
    lineas.append("HUMO OK" if inf.ok else "HUMO FALLA")
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--carpeta", type=Path, default=carpeta_por_defecto())
    ap.add_argument("--segundos", type=float, default=30.0)
    ap.add_argument("--freno", type=float, default=None, help="posición de la palanca a pedir")
    ap.add_argument("--espera-orden", type=float, default=5.0)
    a = ap.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")  # pyright: ignore[reportUnknownMemberType]
    humo = Humo(TransporteFicheros(a.carpeta), freno=a.freno, espera_orden_s=a.espera_orden)
    print(f"esperando al mod en {a.carpeta} durante {a.segundos:g} s…")
    inf = humo.correr(a.segundos)
    print(texto_informe(inf))
    print(f"descartes: {humo.t.recuento}")
    return 0 if inf.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
