"""Prueba de humo del puente (mod M2): saludo + ciclos + una orden confirmada.

Uso, desde V3/, con el juego abierto, el tren cargado y ``TSW6Bridge`` activo::

    .venv/Scripts/python -m autopiloto.herramientas.humo_puente --segundos 30
    .venv/Scripts/python -m autopiloto.herramientas.humo_puente --segundos 30 --freno 0.45
    .venv/Scripts/python -m autopiloto.herramientas.humo_puente --segundos 40 --freno 0.45 --suelto

1. Espera el ``saludo``, saca el tren de su clase y manda su ``config`` (generación nueva).
2. Escribe ``orden.json`` a 10 Hz (latido). Al cabo de ``--espera-orden`` s con la config
   aplicada manda **una orden** de freno y espera a verla confirmada (C4: reintenta con id nuevo).
   Sin ``--freno`` pide **el mismo valor que ya tiene la palanca**: prueba el canal sin mover nada.
   Con ``--freno`` la mueve y, al terminar, la devuelve a donde estaba.
   Con ``--suelto`` (contrato 3.1), tras confirmarla manda la orden «suelto» (``ejes`` vacíos,
   ``id`` nuevo), espera a verla ``aplicada`` sin ejes y vigila la palanca hasta el final: muévela a
   mano y el mod no debe devolverla a lo pedido. La palanca no se devuelve al final: es del jugador.
3. Informe: ciclos y frecuencia, campos que fallan, descartes, eventos y si la orden se confirmó.

Sin juego, ``tests/test_humo_puente.py`` lo pasa contra el puente Lua con el UE falso.
"""

import argparse
import statistics
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from autopiloto.adaptadores.mod.contrato import (
    Ciclo,
    Evento,
    Saludo,
    config_para,
    generacion_nueva,
    id_al_mod,
    orden,
)
from autopiloto.adaptadores.mod.ficheros import TransporteFicheros, carpeta_por_defecto
from autopiloto.config.carga import cargar
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.config.indice import tren_de_clase
from autopiloto.config.muescas import Muescas, cargar_muescas
from autopiloto.herramientas.consola import salida_utf8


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
    motivos_fallo: dict[str, str] = field(default_factory=dict[str, str])
    ms: list[float] = field(default_factory=list[float])
    edad_latido_max_s: float | None = None
    t_mod_primero: float | None = None
    t_mod_ultimo: float | None = None
    intentos_orden: int = 0
    orden_confirmada: bool = False
    pedido: float | None = None
    leido: float | None = None
    reaplicada: int = 0
    motivo_orden: str | None = None
    restaurado: bool | None = None
    suelto_pedido: bool = False
    suelto_confirmado: bool = False
    palanca_tras_suelto: list[float] = field(default_factory=list[float])
    """Posiciones distintas de la palanca después del «suelto», en orden."""
    avisos: list[str] = field(default_factory=list[str])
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
            and self.suelto_confirmado == self.suelto_pedido
            and not self.errores
        )


class Humo:
    def __init__(
        self,
        transporte: TransporteFicheros,
        freno: float | None = None,
        espera_orden_s: float = 5.0,
        suelto: bool = False,
        tolerancia: float = 0.01,
        ciclos_confirmar: int = 5,
        reintentos: int = 3,
        raiz: Path = RAIZ_V3,
        reloj: Callable[[], float] = time.monotonic,
    ) -> None:
        self.t = transporte
        self.freno = freno
        self.suelto = suelto
        self.espera_orden_s = espera_orden_s
        self.tolerancia = tolerancia
        self.ciclos_confirmar = ciclos_confirmar
        self.reintentos = reintentos
        self.raiz = raiz
        self.reloj = reloj
        self.informe = Informe()
        self.latido = 0
        self.generacion = 0
        self.id = 0
        self.ejes: dict[str, float] = {}
        self.mando: str | None = None  # nombre canónico de la palanca del freno
        self.neutro: float | None = None
        self.fondo: float | None = None
        self.rango: tuple[float, float] | None = None
        self.componente: str | None = None
        self.muescas: Muescas | None = None  # las guardadas en trenes/<id>/muescas.json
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
        self.generacion = generacion_nueva(self.generacion)
        mensaje = config_para(cfg, self.generacion)
        freno = cast("dict[str, dict[str, object]]", mensaje["mandos"])["freno"]
        self.componente = str(freno["componente"])
        self.mando = f"{self.componente}.Property.CurrentInputValue"
        self.neutro = cfg.numero("tren.mandos.freno.neutro")
        self.fondo = cfg.numero("tren.mandos.freno.fondo")
        lo, hi = cast("list[float]", freno["rango"])
        self.rango = (float(lo), float(hi))
        self.muescas = cargar_muescas(tren, self.raiz).get(self.componente)
        self.t.escribir_config(mensaje)
        self.id, self.ejes, self.t_config = 0, {}, None

    def _evento(self, e: Evento) -> None:
        if e.evento.startswith("config_") and e.datos.get("generacion") != self.generacion:
            return  # de otra prueba: ``mod.jsonl`` se lee desde el principio
        self.informe.eventos.append(e.evento)
        if e.evento == "catalogo":
            self._comparar_muescas()
        elif e.evento == "config_aplicada":
            self.informe.config_aplicada = True
        elif e.evento == "config_rechazada":
            motivos = cast("list[str]", e.datos.get("motivos") or [])
            self.informe.motivos_rechazo.extend(motivos)
            self.informe.errores.append("el mod rechazó la config")

    def _comparar_muescas(self) -> None:
        """Las muescas del juego (catálogo) frente a las guardadas: si cambian, regenerar."""
        if self.componente is None:
            return
        vivas = Muescas.de_catalogo(self.t.leer_catalogo() or {}, self.componente)
        if vivas is None or self.muescas is None:
            return
        if not vivas.iguales(self.muescas):
            self.informe.avisos.append(
                f"las muescas de {self.componente} en el juego no son las de muescas.json: "
                f"{vivas.a_json()} (herramientas.muescas --escribir)"
            )

    def _posicion_previa(self, actual: object) -> float | None:
        """Dónde está la palanca, para pedirlo sin moverla y devolverla al final.

        La palanca es float32 (0.72 se lee 0.7200000286): más de 4 decimales es ruido y el mod
        rechazaría el valor por pasarse del rango por 3e-8. Fuera del rango del freno (p. ej. en
        emergencia, 0, como queda al cargar la M3A) se pide el fondo: frena, no suelta.
        """
        if not isinstance(actual, int | float):
            return self.neutro
        x = round(float(actual), 4)
        if self.rango is not None and not self.rango[0] <= x <= self.rango[1]:
            self.informe.avisos.append(
                f"la palanca está en {x}, fuera del rango del freno {list(self.rango)}: "
                f"se pide el fondo ({self.fondo}) y ahí se queda"
            )
            return self.fondo
        return x

    def _valor_pedido(self) -> float | None:
        """``--freno`` (o la posición previa), llevado a una posición válida si hay muescas."""
        v = self.freno if self.freno is not None else self.previo
        if v is not None and self.muescas is not None and not self.muescas.valida(v):
            ajustado = self.muescas.ajustar(v)
            self.informe.avisos.append(
                f"{v} no es una posición de {self.componente}: se pide {ajustado}"
            )
            return ajustado
        return v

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
        inf.fallos_campos.update(c.fallos.keys())
        inf.motivos_fallo.update(c.fallos)
        if c.ms is not None:
            inf.ms.append(c.ms)
        inf.t_mod_primero = inf.t_mod_primero if inf.t_mod_primero is not None else c.t
        inf.t_mod_ultimo = c.t
        # El mod guarda el latido de la prueba anterior: se cuenta desde que ve uno de esta prueba
        # (con nuestra generación y edad casi nula).
        if c.latido_edad_s is not None and c.config == self.generacion:
            if inf.edad_latido_max_s is None and c.latido_edad_s < 1.0:
                inf.edad_latido_max_s = 0.0
            if inf.edad_latido_max_s is not None:
                inf.edad_latido_max_s = max(inf.edad_latido_max_s, c.latido_edad_s)
        if c.config != self.generacion:
            return
        if self.t_config is None:
            self.t_config = ahora
        actual = c.v.get(self.mando or "")
        if self.id == 0 and ahora - self.t_config >= self.espera_orden_s:
            self.previo = self._posicion_previa(actual)
            valor = self._valor_pedido()
            if self.previo is None or valor is None:
                inf.errores.append("no sé dónde está la palanca del freno")
                return
            self._pedir(valor)
            inf.pedido = self.ejes["freno"]
            return
        if self.id == 0 or inf.motivo_orden:
            return
        if inf.suelto_pedido:
            self._tras_suelto(c, actual)
            return
        o = c.orden
        if o is not None and o.id == id_al_mod(self.id, self.generacion):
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
                    inf.reaplicada = eje.reaplicada if eje else 0
                    if self.suelto:
                        self._pedir_suelto()
                return
        self.ciclos_desde_orden += 1
        if self.ciclos_desde_orden > self.ciclos_confirmar:
            if self.informe.intentos_orden >= 1 + self.reintentos:
                inf.errores.append(f"la orden no se confirma tras {self.reintentos} reintentos")
                inf.motivo_orden = "sin confirmar"
            else:
                self._pedir(self.ejes["freno"])

    def _pedir_suelto(self) -> None:
        self.id += 1
        self.ejes = {}
        self.ciclos_desde_orden = 0
        self.informe.suelto_pedido = True

    def _tras_suelto(self, c: Ciclo, actual: object) -> None:
        inf = self.informe
        if not inf.suelto_confirmado:
            o = c.orden
            if o is not None and o.id == id_al_mod(self.id, self.generacion):
                if o.estado == "aplicada" and not o.ejes:
                    inf.suelto_confirmado = True
                else:
                    inf.motivo_orden = f"suelto: {o.estado} {o.motivo or ''}".strip()
                    inf.errores.append(f"el mod contesta al «suelto» con {inf.motivo_orden}")
                    return
            else:
                self.ciclos_desde_orden += 1
                if self.ciclos_desde_orden > self.ciclos_confirmar * 2:
                    inf.motivo_orden = "suelto sin confirmar"
                    inf.errores.append(
                        "el mod no confirma el «suelto» (¿build anterior a 20261206m2d?)"
                    )
                return
        if isinstance(actual, int | float):
            x = round(float(actual), 3)
            if not inf.palanca_tras_suelto or inf.palanca_tras_suelto[-1] != x:
                inf.palanca_tras_suelto.append(x)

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
            id_mod = id_al_mod(self.id, self.generacion)  # el mod ignora un id que ya vio (§ 7.1)
            self.t.escribir_orden(orden(self.latido, self.generacion, id_mod, self.ejes))

    def restaurar(self) -> None:
        """Si se movió la palanca, se pide el valor de antes (con «suelto», no: es del jugador)."""
        if self.suelto or not self.informe.orden_confirmada or self.previo is None:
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


def _s(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f} s"


def texto_reloj(inf: Informe) -> str:
    """Cuánto avanza ``t`` del mod (``os.clock``) frente al reloj de pared."""
    a, b = inf.t_mod_primero, inf.t_mod_ultimo
    c, d = inf.primer_ciclo_s, inf.ultimo_ciclo_s
    if a is None or b is None or c is None or d is None:
        return "—"
    mod, pared = b - a, d - c
    razon = f" (×{mod / pared:.2f})" if pared > 0 else ""
    return f"{mod:.1f} s en {pared:.1f} s de pared{razon}"


def texto_ms(ms: list[float]) -> str:
    if not ms:
        return "—"
    o = sorted(ms)
    p95 = o[min(len(o) - 1, int(0.95 * len(o)))]
    return f"mediana {statistics.median(o):.1f} ms, p95 {p95:.1f} ms, máx {o[-1]:.1f} ms"


def texto_suelto(inf: Informe) -> str:
    if not inf.suelto_pedido:
        return "suelto: no pedido"
    estado = "CONFIRMADO" if inf.suelto_confirmado else "sin confirmar"
    vistas = " → ".join(f"{x:g}" for x in inf.palanca_tras_suelto) or "—"
    return f"suelto: {estado}; palanca después: {vistas}"


def texto_informe(inf: Informe) -> str:
    s = inf.saludo
    hz = f"{inf.hz:.1f} Hz" if inf.hz else "—"
    lineas = [
        f"saludo: {s.clase} (contrato {s.contrato}, build {s.build})" if s else "saludo: NO",
        f"tren: {inf.tren}",
        f"config: {'aplicada' if inf.config_aplicada else 'NO aplicada'} "
        f"{inf.motivos_rechazo or ''}",
        f"ciclos: {inf.ciclos} ({hz})",
        f"reloj del mod: {texto_reloj(inf)}",
        f"coste por ciclo: {texto_ms(inf.ms)}",
        f"edad máx. del latido: {_s(inf.edad_latido_max_s)}",
        f"orden: pedido {inf.pedido}, leído {inf.leido}, intentos {inf.intentos_orden}, "
        f"reaplicada por el mod {inf.reaplicada}, "
        f"{'CONFIRMADA' if inf.orden_confirmada else 'sin confirmar'} {inf.motivo_orden or ''}",
        f"palanca devuelta: {inf.restaurado}",
        texto_suelto(inf),
        f"eventos: {', '.join(inf.eventos) or '—'}",
    ]
    for nombre, n in inf.fallos_campos.most_common(10):
        lineas.append(f"  falla {n}×: {nombre} ({inf.motivos_fallo.get(nombre, '?')})")
    lineas += [f"AVISO: {a}" for a in inf.avisos]
    lineas += [f"ERROR: {e}" for e in inf.errores]
    lineas.append("HUMO OK" if inf.ok else "HUMO FALLA")
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--carpeta", type=Path, default=carpeta_por_defecto())
    ap.add_argument("--segundos", type=float, default=30.0)
    ap.add_argument("--freno", type=float, default=None, help="posición de la palanca a pedir")
    ap.add_argument("--espera-orden", type=float, default=5.0)
    ap.add_argument(
        "--suelto", action="store_true", help="tras la orden, mandar «suelto» (contrato 3.1)"
    )
    a = ap.parse_args(argv)
    humo = Humo(
        TransporteFicheros(a.carpeta),
        freno=a.freno,
        espera_orden_s=a.espera_orden,
        suelto=a.suelto,
    )
    print(f"esperando al mod en {a.carpeta} durante {a.segundos:g} s…")
    inf = humo.correr(a.segundos)
    print(texto_informe(inf))
    print(f"descartes: {humo.t.recuento}")
    return 0 if inf.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
