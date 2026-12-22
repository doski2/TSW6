"""Bucle cerrado: ``nucleo.paso()`` conduce el tren simulado (arquitectura.md § 7, A6).

Cada ciclo: lo que daría el HUD → ``Lectura`` (con los nombres canónicos de ``campos.json``, como el
mod) → ``paso()`` → la orden mueve la palanca (el mod la aplica y contesta ``aplicada``) → física.
Las métricas son las de A.5 que se pueden medir sin juego.
"""

import random
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from autopiloto.nucleo.envio import EstadoEnvio, RespuestaOrden
from autopiloto.nucleo.medidas import MPH_A_MS
from autopiloto.nucleo.normalizar import en_si
from autopiloto.nucleo.paso import Lectura, MemoriaNucleo, Piezas, paso
from autopiloto.nucleo.tipos import Modo
from autopiloto.nucleo.traza import Traza
from autopiloto.simulador.atc import AtcSim
from autopiloto.simulador.escenario import Escenario, genericos
from autopiloto.simulador.semaforo import SemaforoSim
from autopiloto.simulador.tren import FisicaSim, TrenSim

DT_S = 0.1
"""El mod va a 9–10 Hz (humo de M2)."""
TOLERANCIA_CARTEL_MS = MPH_A_MS
"""El juego penaliza a partir de 1 mph sobre el límite (la misma vara que la línea base de V2)."""
CERCA_PARADA_M = 10.0
"""Parado a menos de esto, el juego da el embarque."""
PASADO_FIN_M = 50.0
V_FRENAZO_MS = 2.0


@dataclass(frozen=True, slots=True)
class Muestra:
    t_s: float
    x_m: float
    v_ms: float
    a_ms2: float
    palanca: float
    limite_ms: float
    modo: str
    a_pedida_ms2: float | None = None
    a_nec_ms2: float | None = None


@dataclass(frozen=True, slots=True)
class Resultado:
    escenario: str
    muestras: tuple[Muestra, ...]
    exceso_max_ms: float
    """Lo más que se ha ido por encima del límite vigente (negativo: siempre por debajo)."""
    v_cartel_ms: float | None
    limite_cartel_ms: float | None
    decel_max_ms2: float
    error_parada_m: float | None
    """Positivo: se ha pasado del punto. ``None`` si no hay parada o no paró."""
    modos: Mapping[str, int] = field(default_factory=dict[str, int])
    perdida: bool = False
    frenazo: bool = False
    """Con la parada, pide el máximo de servicio por debajo de ``V_FRENAZO_MS``: llega mal."""
    atc_salta: bool = False
    """Ha agotado el plazo del ATC sin corregir el exceso."""
    queda_rojo_m: float | None = None
    """Lo que faltaba hasta el semáforo, desde la cabeza, al parar ante el rojo."""
    rojo_rebasado: bool = False

    @property
    def pasa_cartel(self) -> bool:
        """Pasa el cartel que baja por encima de su límite + 1 mph."""
        if self.v_cartel_ms is None or self.limite_cartel_ms is None:
            return False
        return self.v_cartel_ms > self.limite_cartel_ms + TOLERANCIA_CARTEL_MS

    @property
    def excede(self) -> bool:
        return self.exceso_max_ms > TOLERANCIA_CARTEL_MS


def a_canonicos(gen: Mapping[str, object], campos: Mapping[str, object]) -> dict[str, object]:
    """Genérico en SI → canónico en las unidades del juego (lo contrario de ``normalizar``)."""
    salida: dict[str, object] = {}
    for g, canonico in campos.items():
        if g.startswith("_") or not isinstance(canonico, str):
            continue
        nombre, factor = en_si(g, 1.0)
        if nombre not in gen:
            continue
        v = gen[nombre]
        if isinstance(v, int | float) and not isinstance(v, bool) and isinstance(factor, float):
            v = float(v) / factor
        salida[canonico] = v
    return salida


def simular(
    esc: Escenario,
    piezas: Piezas,
    fisica: FisicaSim,
    ruido_ms2: float = 0.0,
    semilla: int = 0,
    al_ciclo: Callable[[Traza], None] | None = None,
) -> Resultado:
    """``al_ciclo``: se llama con la traza de cada ciclo (la demo del panel la enseña en vivo).

    El conductor acelera hasta que V3 empieza a frenar para la parada; desde ahí ya no tracciona,
    aunque V3 suelte (si suelta antes de tiempo, se ve). Frenar por un cartel o la zona no cuenta.
    """
    azar = random.Random(semilla)
    tren = TrenSim(
        fisica,
        0.0,
        esc.v0_ms,
        esc.palanca0,
        esc.factor_real,
        adherencia_ms2=esc.adherencia_ms2,
        rueda_ms=esc.v0_ms,
        motor=esc.motor0,
    )
    memoria = MemoriaNucleo()
    respuesta: RespuestaOrden | None = None
    parado_desde: float | None = None
    muestras: list[Muestra] = []
    modos: Counter[str] = Counter()
    perdida = False
    cartel = esc.cartel_que_baja()
    v_cartel: float | None = None
    atc = AtcSim(esc.atc)
    semaforo = SemaforoSim(esc.semaforo)
    tomada = False
    llegando = False
    t, seq = 0.0, 0
    while t < esc.duracion_max_s and tren.x_m < esc.fin_m:
        seq += 1
        parada = esc.parada
        cerca = parada is not None and abs(parada.x_m - tren.x_m) <= CERCA_PARADA_M
        embarque = (
            parada is not None
            and parado_desde is not None
            and cerca
            and t - parado_desde >= parada.embarque_s
        )
        a_medida = tren.a_ms2 + (azar.gauss(0.0, ruido_ms2) if ruido_ms2 > 0 else 0.0)
        gen = {
            **genericos(esc, tren.x_m, tren.v_ms, a_medida, tren.palanca, embarque, tren.rueda_ms),
            **atc.genericos(t, tren.x_m, tren.v_ms),
            **semaforo.genericos(t, tren.x_m, tren.v_ms),
        }
        dist = gen.get("dist_parada_m")
        if isinstance(dist, float):  # como el juego: desde el centro del primer coche
            gen["dist_parada_m"] = dist + piezas.perfil_mundo.centro_a_cabeza_m
        lectura = Lectura(seq, t, a_canonicos(gen, piezas.campos), {}, respuesta)
        memoria, orden, traza = paso(memoria, lectura, piezas)
        if al_ciclo is not None:
            al_ciclo(traza)
        modos[traza.decision.modo.value] += 1
        perdida = perdida or traza.envio is EstadoEnvio.PERDIDA
        if esc.jugador is not None and (tomada or tren.x_m >= esc.jugador[0]):
            tomada = True
            if tren.palanca != esc.jugador[1]:  # entre dos ciclos del mod; insiste si se la quitan
                tren.mover_palanca(t, esc.jugador[1])
        antes = tren.palanca  # contrato 3.2: el mod la lee antes de escribir
        pedido = orden.ejes.get("freno")
        if pedido is not None:
            if pedido != tren.palanca:
                tren.mover_palanca(t, pedido)
            leidos = {"freno": tren.palanca}
            respuesta = RespuestaOrden(orden.id, "aplicada", leidos, None, {"freno": antes})
        elif orden.id != 0:
            respuesta = RespuestaOrden(orden.id, "aplicada", {})  # «suelto»
        x_antes = tren.x_m
        ganador = traza.decision.ganador
        frena = traza.decision.modo in (Modo.FRENAR, Modo.EMERGENCIA)  # no al soltar por un cartel
        if pedido is not None and frena and ganador and ganador.objetivo.v_obj_ms == 0.0:
            llegando = True
        if ganador is None and semaforo.verde:
            llegando = False  # el semáforo ha cambiado: el conductor sigue
        conductor = pedido is None and not tomada and not llegando
        if pedido is None and not conductor and tren.palanca > fisica.neutro:
            tren.mover_palanca(t, fisica.neutro)  # el conductor suelta la tracción
        tren.avanzar(t, DT_S, esc.limite(tren.x_m), conductor, esc.pendiente_pct)
        t += DT_S
        if cartel is not None and v_cartel is None and x_antes < cartel[0] <= tren.x_m:
            v_cartel = tren.v_ms
        muestras.append(
            Muestra(
                t,
                tren.x_m,
                tren.v_ms,
                tren.a_ms2,
                tren.palanca,
                esc.limite(tren.x_m),
                traza.decision.modo.value,
                traza.decision.a_pedida_ms2,
                None if ganador is None else ganador.a_nec_ms2,
            )
        )
        if parada is not None:
            if tren.v_ms == 0.0:
                parado_desde = t if parado_desde is None else parado_desde
                if embarque and traza.decision.modo.value == "libre":
                    break  # embarque hecho y V3 suelta: fin de la llegada
            else:
                parado_desde = None
            if tren.x_m > parada.x_m + PASADO_FIN_M:
                break

    en_marcha = [m for m in muestras if m.v_ms > 0]
    error = None
    if esc.parada is not None and muestras and muestras[-1].v_ms == 0.0:
        error = muestras[-1].x_m - esc.parada.x_m
    return Resultado(
        escenario=esc.nombre,
        muestras=tuple(muestras),
        exceso_max_ms=max((m.v_ms - m.limite_ms for m in muestras), default=0.0),
        v_cartel_ms=v_cartel,
        limite_cartel_ms=None if cartel is None else cartel[1],
        decel_max_ms2=max((-m.a_ms2 for m in en_marcha), default=0.0),
        error_parada_m=error,
        modos=dict(modos),
        perdida=perdida,
        atc_salta=atc.salta,
        queda_rojo_m=semaforo.parado_a_m,
        rojo_rebasado=semaforo.rebasado,
        frenazo=esc.parada is not None
        and any(
            m.v_ms < V_FRENAZO_MS and (m.a_pedida_ms2 or 0.0) >= piezas.perfil_arbitro.a_max_ms2
            for m in en_marcha
        ),
    )
