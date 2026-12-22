"""Un juego de mentira con su mod: lo mismo que ``TransporteFicheros``, pero sin ficheros ni juego.

La física es la del simulador (``fisica.json`` hacia delante). Del mod imita lo que importa aquí: el
rango, las muescas que paran la palanca (la reescribe en los ciclos siguientes), ``antes``, la orden
«suelto» y el vigilante. El de verdad lo prueban los tests de Lua.

Del juego, además, para probar V3 (0016): el ATC de la ruta y la parada. Parado cerca del punto, el
jugador abre las puertas; hecho el embarque, el HUD lo dice (``embarque_ok``) y pasa a la estación
siguiente (aquí, ninguna), y las puertas se cierran ``PUERTAS_S`` después.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import cast

from autopiloto.adaptadores.mod.contrato import (
    VERSION,
    Ciclo,
    EjeOrden,
    EstadoOrden,
    Evento,
    Mensaje,
    Saludo,
)
from autopiloto.config.capas import ConfigResuelta
from autopiloto.config.muescas import Muescas
from autopiloto.medir.conductor import ATMOSFERA_PA
from autopiloto.medir.palanca import palanca_de
from autopiloto.simulador.atc import AtcSim
from autopiloto.simulador.bucle import CERCA_PARADA_M, DT_S, a_canonicos
from autopiloto.simulador.escenario import Escenario, genericos
from autopiloto.simulador.semaforo import SemaforoSim
from autopiloto.simulador.tren import FisicaSim, TrenSim

BAR_POR_MS2 = 5.0
"""INFERENCE: aire del cilindro por m/s² de freno, para que suba y baje con él."""
LARGO_M = 155.0
NUNCA = float("inf")
PUERTAS_S = 4.0
"""Desde el embarque hecho hasta que el jugador cierra las puertas."""


@dataclass
class JuegoSim:
    cfg: ConfigResuelta
    muescas: Mapping[str, Muescas]
    ruta: Escenario
    clase: str
    pendiente: Callable[[float], float] = lambda x_m: 0.0
    """En %, positiva en subida."""
    contrato: str = VERSION
    factor_real: float = 1.0
    sin_aire: bool = False
    """El cilindro no se llena aunque la palanca esté en el freno (visto en TSC con la 143)."""
    sin_freno_desde_s: float = NUNCA
    tren_frena_desde_s: float = NUNCA
    """El tren frena solo, por el hombre muerto o el ACSES."""
    lo_dice: bool = True
    """Y lo dice (``cabina_frena``); si no, solo se ve en el cilindro."""
    pide_neutro: bool = False
    """Como la M7A: no hay tracción hasta que la palanca ha estado una vez en neutro."""
    mano: Callable[[float], float | None] = lambda t: None
    """El jugador: dónde pone la palanca en ese segundo, o ``None``."""

    t: float = 0.0
    seq: int = 0
    generacion: int = 0
    rechazadas: int = 0
    historia: list[tuple[float, float, float]] = field(
        default_factory=list[tuple[float, float, float]]
    )
    """(t, velocidad, palanca) de cada ciclo."""
    _config: dict[str, object] | None = None
    _orden: dict[str, object] | None = None
    _mensajes: list[Mensaje] = field(default_factory=list[Mensaje])
    _id: int | None = None
    _estado: EstadoOrden | None = None
    _pedido: float | None = None
    _leido: float | None = None
    _latido: tuple[object, float] = (None, 0.0)
    _vigilado: bool = False
    _parado_desde: float | None = None
    _embarque: float | None = None
    """Cuándo acabó el embarque."""
    puertas_abiertas: int = 0
    """Las veces que el jugador ha abierto las puertas."""

    def __post_init__(self) -> None:
        p = palanca_de(self.cfg, self.muescas)
        self.muesca = self.muescas[p.control]
        n = len(p.tracciones)
        partes = {x: (i + 1) / n for i, x in enumerate(p.tracciones)}
        self._neutro, self._partes = p.neutro, partes
        if self.pide_neutro:
            partes = dict.fromkeys(partes, 0.0)
        fisica = FisicaSim.de_config(self.cfg)
        self.tren = TrenSim(fisica, 0.0, 0.0, p.seguro, self.factor_real, tracciones=partes)
        self.semaforo = SemaforoSim(self.ruta.semaforo)
        self.atc = AtcSim(self.ruta.atc)
        clave = "tren.parada.centro_a_cabeza_m"
        self.centro_m = self.cfg.numero(clave) if self.cfg.tiene(clave) else 0.0
        saludo = Saludo(self.contrato, "simulado", "S", self.clase, (), ("entrada",), 200)
        self._mensajes.append(saludo)

    # ---------------------------------------------------------------- lo que usa el programa

    def otro_manda(self) -> bool:
        return False

    def mensajes_nuevos(self) -> list[Mensaje]:
        salida, self._mensajes = self._mensajes, []
        return salida

    def escribir_config(self, config: dict[str, object]) -> None:
        self._config = config

    def escribir_orden(self, orden: dict[str, object]) -> None:
        self._orden = orden

    def leer_ciclo(self) -> Ciclo | None:
        """Pasa un ciclo del juego y da lo que escribiría el mod."""
        self.seq += 1
        self.t = round(self.t + DT_S, 3)
        mano = self.mano(self.t)
        if mano is not None and mano != self.tren.palanca:
            self.tren.mover_palanca(self.t, mano)
        antes = self.tren.palanca
        if not self._atender() and self._pedido is not None and self._leido != self._pedido:
            self._escribir(self._pedido)  # reaplicar: como el mod, por lo leído el ciclo anterior
        self._vigilar()
        if self.t >= self.sin_freno_desde_s:
            self.tren.factor_real = 0.0
        if self.tren.palanca == self._neutro:
            self.tren.tracciones = self._partes
        x = self.tren.x_m
        debajo = sum(self.pendiente(x - LARGO_M * i / 10) for i in range(11)) / 11
        self.tren.avanzar(self.t, DT_S, 0.0, False, debajo)
        self._leido = self.tren.palanca
        self.historia.append((self.t, self.tren.v_ms, self.tren.palanca))
        return self._ciclo(antes)

    # ---------------------------------------------------------------- el mod

    def _escribir(self, destino: float) -> None:
        """Una muesca con bloqueo para la palanca al cruzarla."""
        aqui = self.tren.palanca
        cruza = self.muesca.bloqueos_entre(aqui, destino)
        x = min(cruza, key=lambda b: abs(b - aqui)) if cruza else destino
        if x != aqui:
            self.tren.mover_palanca(self.t, x)

    def _atender(self) -> bool:
        """¿Ha llegado una orden nueva?"""
        o = self._orden
        if o is None:
            return False
        if self._latido[0] != o["latido"]:
            self._latido = (o["latido"], self.t)
        if o["config"] != self.generacion and self._config is not None:
            self.generacion, self._vigilado = cast("int", self._config["generacion"]), False
            datos: dict[str, object] = {"generacion": self.generacion}
            self._mensajes.append(Evento("config_aplicada", self.t, datos))
        id_orden = cast("int", o["id"])
        if id_orden == self._id:
            return False
        self._id = id_orden
        pedido = cast("Mapping[str, float]", o["ejes"]).get("freno")
        self._estado = None if id_orden == 0 else EstadoOrden(id_orden, "aplicada", {})
        if pedido is None:
            self._pedido = None
            return True
        assert self._config is not None
        mandos = cast("Mapping[str, Mapping[str, tuple[float, float]]]", self._config["mandos"])
        lo, hi = mandos["freno"]["rango"]
        if self._vigilado or not lo <= pedido <= hi:
            self.rechazadas += 1
            self._estado = EstadoOrden(id_orden, "rechazada", {}, "fuera de rango o vigilado")
            return True
        self._pedido = pedido
        self._escribir(pedido)
        return True

    def _vigilar(self) -> None:
        v = None if self._config is None else self._config.get("vigilante")
        if v is None or self._vigilado or self._pedido is None:
            return
        d = cast("Mapping[str, object]", v)
        if self.t - self._latido[1] > cast("float", d["plazo_s"]):
            self._vigilado = True
            self._pedido = cast("Mapping[str, float]", d["ejes"])["freno"]
            self._escribir(self._pedido)
            datos: dict[str, object] = {"generacion": self.generacion}
            self._mensajes.append(Evento("vigilante", self.t, datos))

    def _ciclo(self, antes: float) -> Ciclo:
        tren, solo = self.tren, self.t >= self.tren_frena_desde_s
        bar = 0.0 if self.sin_aire else tren.a_freno_ms2 * BAR_POR_MS2 + (2.0 if solo else 0.0)
        ruta, puertas = self._parada()
        gen: dict[str, object] = {
            **genericos(ruta, tren.x_m, tren.v_ms, tren.a_ms2, tren.palanca, False),
            **self.semaforo.genericos(self.t, tren.x_m, tren.v_ms),
            **self.atc.genericos(self.t, tren.x_m, tren.v_ms),
            "puertas_lado": puertas,
            **({"embarque_ok": True} if self._embarque is not None else {}),
            "pendiente_pct": self.pendiente(tren.x_m),
            "cilindro_pa": ATMOSFERA_PA + bar * 1e5,
            "cabina_frena": solo and self.lo_dice,
            "masa_kg": 330_000.0,
            "longitud_m": LARGO_M,
            "coches": 6.0,
        }
        dist = gen.get("dist_parada_m")
        if isinstance(dist, float):  # como el juego: desde el centro del primer coche
            gen["dist_parada_m"] = dist + self.centro_m
        campos = cast("Mapping[str, object]", self.cfg.valor("campos"))
        e = self._estado
        if e is not None and e.estado == "aplicada" and self._pedido is not None:
            eje = EjeOrden(self._pedido, tren.palanca, 0, antes)
            e = EstadoOrden(e.id, "aplicada", {"freno": eje})
        return Ciclo(self.seq, self.t, self.generacion, a_canonicos(gen, campos), {}, 1.0, e)

    def _parada(self) -> tuple[Escenario, float]:
        """La ruta como la ve el HUD ahora (sin la parada si ya se hizo) y las puertas."""
        p, tren = self.ruta.parada, self.tren
        if p is None:
            return self.ruta, 0.0
        if self._embarque is not None:
            cerradas = self.t - self._embarque >= PUERTAS_S
            return replace(self.ruta, parada=None), 0.0 if cerradas else 1.0
        if tren.v_ms > 0.0 or abs(p.x_m - tren.x_m) > CERCA_PARADA_M:
            self._parado_desde = None
            return self.ruta, 0.0
        if self._parado_desde is None:
            self._parado_desde = self.t
            self.puertas_abiertas += 1
        if self.t - self._parado_desde >= p.embarque_s:
            self._embarque = self.t
            return replace(self.ruta, parada=None), 1.0
        return self.ruta, 1.0
