"""Mando por curva: ``Decision`` → posición de la palanca de freno (arquitectura.md § 3.5).

Cuatro pasos, en este orden:

1. **Directo**: la curva de ``fisica.json`` al revés, con el neutro como punto de deceleración 0,
   el refuerzo por debajo de ``refuerzo_baja_v.v_ms`` y ``fisica.factor_freno`` (la formación).
2. **Muescas** (ADR 0009): si la posición no es válida, la válida más cercana **con más freno**, que
   cumple seguro (M3A: 0,68 → 0,64, nunca 0,72).
3. **Corrección**: un factor sobre lo pedido que sube si el tren frena menos de lo pedido y baja si
   frena más. Solo en ``frenar``, por encima de la velocidad del refuerzo y pasado el retardo del
   freno desde que se empezó a frenar. Se olvida al soltar (la pendiente y la carga cambian).
   Mientras el motor aún empuja (``EstadoTren.motor_s``) no hay freno que medir: el retardo cuenta
   desde que acaba (ADR 0017).
4. **Ritmo**: la palanca no se mueve más de ``ritmo_por_s`` por segundo (V2:
   ``MC_IPC_FRACTION_STEP`` 0,05 por ciclo a 20 Hz = 1,0/s). Si el paso cae entre muescas, salta a
   la siguiente válida camino del objetivo.

Sin zona continua (la 323), los pasos 1–3 son otros: ``escalones``.

**Patinaje** (``EstadoTren.patina``): las ruedas bloqueadas frenan menos, no más. Mientras patina,
la palanca va al freno mínimo de la curva (M3A: 0,64), como el antipatinaje de un tren real; al
agarrar otra vez vuelve lo pedido. La corrección no cambia patinando: lo medido no es la curva.
La emergencia no afloja nunca. Probado en el simulador: un tope tras patinar (no volver a pedir lo
que lo hizo patinar) paraba peor en el andén (con adherencia de 0,5 m/s², de 0,9 m antes a pasarse).

Sin nada que frenar (``libre``, ``vigilar``) la palanca es del jugador: en la M3A es la misma para
la tracción (por encima del neutro). Si veníamos frenando, se suelta hasta el neutro con ritmo, se
espera a **leerla** ahí (``SOLTAR_MAX_S`` como mucho) y después no se manda nada (A.3: la v1 solo
frena). Sin esperar, el «suelto» llegaba antes de que la palanca saliera de la muesca de 0,64 y el
tren se quedaba frenado (sesión 172702Z).

Si frena un sistema del tren, V3 no manda nada. Cuando suelta, si la palanca sigue donde la dejó V3
y el tren anda, V3 quita su freno (sesión 224017Z: se quedó en 0,57 hasta moverla el jugador).

La confirmación de la orden con ``ciclo.orden`` (§ 3.5.4) va en ``nucleo.paso()``: el mando no ve
lo que contesta el mod.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from autopiloto.config.capas import ConfigResuelta
from autopiloto.config.muescas import Muescas
from autopiloto.mando.curva import escalones
from autopiloto.nucleo.arbitro import G_MS2, V_PARADO_MS
from autopiloto.nucleo.mundo import EstadoMundo
from autopiloto.nucleo.tipos import Decision, Modo, Orden

EJE = "freno"
TOLERANCIA_NEUTRO = 0.001
TOLERANCIA_LEIDA = 0.01
SOLTAR_MAX_S = 2.0
"""INFERENCE: más que lo que tarda la palanca (~0,3 s); menos que lo que tarda el envío en dar la
orden por perdida (~3 s), que dejaría a V3 sin mandar."""
RITMO_POR_DEFECTO_S = 1.0
"""Recorrido de la palanca por segundo si ``tren.json`` no dice otro (V2: 0,05 × 20 Hz)."""

GANANCIA_POR_S = 0.5
"""INFERENCE: cuánto se corrige por segundo por cada 100 % de error; a afinar con el simulador."""
CORRECCION_MIN, CORRECCION_MAX = 0.7, 1.5
"""INFERENCE: más allá, la curva está mal y no se arregla corrigiendo (V2 escalaba al 70 %)."""
A_MIN_CORREGIR_MS2 = 0.15
"""Por debajo, la deceleración medida es casi todo ruido (V2: ``DECEL_MIN_PRED_MS2``)."""
V_APRENDER_MS = 1.0
"""INFERENCE: más despacio, parar del todo se confunde con frenar más."""


@dataclass(frozen=True, slots=True)
class PerfilCurva:
    """Lo que el mando necesita del tren (``tren.json`` y ``fisica.json``)."""

    neutro: float
    fondo: float
    puntos: tuple[tuple[float, float], ...]
    """(posición, deceleración), con el neutro a 0, de menos a más freno."""
    refuerzo_v_ms: float = 0.0
    refuerzo_factor: float = 1.0
    factor_freno: float = 1.0
    muescas: Muescas | None = None
    retardo_s: float = 0.0
    ritmo_por_s: float = RITMO_POR_DEFECTO_S
    continua: bool = True
    """``False``: solo valen los puntos de la curva (``escalones``)."""
    k_pendiente_ms2: float = G_MS2

    @property
    def a_max_ms2(self) -> float:
        return self.puntos[-1][1]

    @staticmethod
    def de_config(config: ConfigResuelta, muescas: Mapping[str, Muescas]) -> "PerfilCurva":
        neutro = config.numero("tren.mandos.freno.neutro")
        crudos = config.valor("fisica.curva_freno.puntos")
        assert isinstance(crudos, Sequence)
        puntos = [(float(p[0]), float(p[1])) for p in crudos]  # type: ignore[index]
        refuerzo = "fisica.curva_freno.refuerzo_baja_v"
        ritmo = "tren.mandos.freno.ritmo_por_s"
        continua = "fisica.curva_freno.continua"
        k = "fisica.deriva.k_pendiente_ms2"
        return PerfilCurva(
            neutro=neutro,
            fondo=config.numero("tren.mandos.freno.fondo"),
            puntos=((neutro, 0.0), *sorted(puntos, key=lambda p: p[1])),
            refuerzo_v_ms=config.numero(f"{refuerzo}.v_ms") if config.tiene(refuerzo) else 0.0,
            refuerzo_factor=config.numero(f"{refuerzo}.factor") if config.tiene(refuerzo) else 1.0,
            factor_freno=config.numero("fisica.factor_freno"),
            muescas=muescas.get(config.texto("tren.mandos.freno.control")),
            retardo_s=config.numero("fisica.tiempo_muerto_s") + config.numero("fisica.tau_s"),
            ritmo_por_s=config.numero(ritmo) if config.tiene(ritmo) else RITMO_POR_DEFECTO_S,
            continua=not config.tiene(continua) or config.valor(continua) is not False,
            k_pendiente_ms2=config.numero(k) if config.tiene(k) else G_MS2,
        )


@dataclass(frozen=True, slots=True)
class MemoriaCurva:
    t_s: float | None = None
    posicion: float | None = None
    """La última mandada."""
    correccion: float = 1.0
    frenando_desde_s: float | None = None
    neutro_desde_s: float | None = None
    """Desde cuándo se pide el neutro esperando a que la palanca llegue."""
    cedida: float | None = None
    """Dónde dejó V3 la palanca cuando empezó a frenar un sistema del tren."""
    sesgo: float | None = None
    """Lo aprendido con ``escalones``; se olvida al soltar, como la corrección."""
    quieta_desde_s: float | None = None
    """Desde cuándo se manda la misma posición."""


def _hacia(desde: float, hasta: float, paso: float) -> float:
    return hasta if abs(hasta - desde) <= paso else desde + math.copysign(paso, hasta - desde)


def posicion_directa(a_ms2: float, v_ms: float | None, perfil: PerfilCurva) -> float:
    """La curva al revés, sin muescas: la posición que da ``a_ms2`` a la velocidad ``v_ms``."""
    refuerzo = v_ms is not None and v_ms < perfil.refuerzo_v_ms
    a = a_ms2 / (perfil.factor_freno * (perfil.refuerzo_factor if refuerzo else 1.0))
    if a <= 0:
        return perfil.neutro
    for (x0, a0), (x1, a1) in zip(perfil.puntos, perfil.puntos[1:], strict=False):
        if a <= a1:
            return x0 + (x1 - x0) * (a - a0) / (a1 - a0)
    return perfil.fondo


def con_mas_freno(x: float, perfil: PerfilCurva) -> float:
    """``x`` si la palanca puede quedarse ahí; si no, la válida más cercana con más freno."""
    m = perfil.muescas
    if m is None or m.valida(x):
        return x
    return siguiente_valida(m, x, perfil.fondo)


def siguiente_valida(m: Muescas, x: float, objetivo: float) -> float:
    """La primera posición válida desde ``x`` camino de ``objetivo`` (``objetivo`` si no hay)."""
    extremos = [e for mu in m.lista for e in (mu.minimo, mu.maximo)]
    if objetivo >= x:
        return min((e for e in extremos if x < e <= objetivo), default=objetivo)
    return max((e for e in extremos if objetivo <= e < x), default=objetivo)


def _corregir(
    decision: Decision, mundo: EstadoMundo, perfil: PerfilCurva, memoria: MemoriaCurva, dt: float
) -> float:
    a, medida, v = decision.a_pedida_ms2, mundo.tren.decel_ms2, mundo.tren.v_ms
    desde = memoria.frenando_desde_s
    if (
        decision.modo is not Modo.FRENAR
        or a is None
        or a < A_MIN_CORREGIR_MS2
        or medida is None
        or v is None
        or v < perfil.refuerzo_v_ms
        or desde is None
        or mundo.tren.motor_s > 0
        or mundo.t_s - desde < perfil.retardo_s
    ):
        return memoria.correccion
    c = memoria.correccion + GANANCIA_POR_S * dt * (a - medida) / a
    return min(max(c, CORRECCION_MIN), CORRECCION_MAX)


def _en_escalones(
    decision: Decision, mundo: EstadoMundo, perfil: PerfilCurva, memoria: MemoriaCurva, dt: float
) -> tuple[float, float]:
    """La muesca que toca y el sesgo (ver ``escalones``)."""
    v, medida = mundo.tren.v_ms, mundo.tren.decel_ms2
    refuerzo = perfil.refuerzo_factor if v is not None and v < perfil.refuerzo_v_ms else 1.0
    fuerzas = [a * perfil.factor_freno * refuerzo for _, a in perfil.puntos[1:]]
    actual = next((i for i, p in enumerate(perfil.puntos) if p[0] == memoria.posicion), 0)
    sesgo = memoria.sesgo
    if sesgo is None:
        sesgo = escalones.acotar(perfil.k_pendiente_ms2 * (mundo.via.pendiente_pct or 0.0) / 100)
    quieta = memoria.quieta_desde_s
    asentado = quieta is not None and mundo.t_s - quieta >= 2 * perfil.retardo_s
    if (
        actual > 0
        and asentado
        and medida is not None
        and v is not None
        and v >= V_APRENDER_MS
        and mundo.tren.motor_s <= 0
        and not mundo.tren.patina
    ):
        sesgo = escalones.aprender(sesgo, medida, fuerzas[actual - 1], dt)
    g = decision.ganador
    espera, parar = False, False
    if decision.modo is Modo.FRENAR and g is not None and g.objetivo.a_ms2 is None:
        o, va = g.objetivo, v or 0.0
        parar = o.v_obj_ms == 0
        queda = o.distancia_m - o.margen_m
        espera = va >= escalones.LLEGANDO_MS and (parar or queda > va * escalones.CERCA_S)
    if parar and espera:
        i = escalones.alternar(decision.a_pedida_ms2 or 0.0, fuerzas, sesgo, actual)
        return perfil.puntos[i][0], sesgo
    i = escalones.elegir(decision.a_pedida_ms2 or 0.0, fuerzas, sesgo, actual, espera)
    return perfil.puntos[i][0], sesgo


def _sigue_donde(memoria: MemoriaCurva, mundo: EstadoMundo) -> bool:
    """¿Sigue la palanca donde la dejó V3? Parado, no: no se le quita el freno."""
    leida, v = mundo.tren.mando_freno, mundo.tren.v_ms
    if memoria.cedida is None or leida is None or v is None or abs(v) < V_PARADO_MS:
        return False
    return abs(leida - memoria.cedida) <= TOLERANCIA_LEIDA


def mandar(
    decision: Decision, mundo: EstadoMundo, perfil: PerfilCurva, memoria: MemoriaCurva
) -> tuple[Orden, MemoriaCurva]:
    """Una orden por ciclo; en ``ceder`` sin ejes (manda la seguridad del tren o el jugador)."""
    t = mundo.t_s
    if decision.a_pedida_ms2 is None:
        # La palanca deja de ser nuestra: al volver se parte de lo que se lea, no de lo mandado.
        dejada = memoria.posicion if memoria.posicion is not None else memoria.cedida
        return Orden(acciones=decision.acciones), MemoriaCurva(
            t, cedida=dejada if mundo.seguridad.frenando else None
        )
    if memoria.cedida is not None and decision.a_pedida_ms2 == 0 and _sigue_donde(memoria, mundo):
        memoria = MemoriaCurva(memoria.t_s, memoria.cedida)
    a = decision.a_pedida_ms2
    frenando = a > 0
    desde = (
        (memoria.frenando_desde_s if memoria.frenando_desde_s is not None else t)
        if frenando
        else None
    )
    if frenando and mundo.tren.motor_s > 0:
        desde = t
    dt = t - memoria.t_s if memoria.t_s is not None else 0.0
    if not frenando and memoria.posicion is None:
        # Nada que frenar y la palanca no es nuestra: no se toca (tracción del jugador, A.3).
        return Orden(acciones=decision.acciones), MemoriaCurva(t)
    patina = mundo.tren.patina
    correccion = 1.0
    sesgo = None
    if frenando and perfil.continua:
        correccion = (
            memoria.correccion if patina else _corregir(decision, mundo, perfil, memoria, dt)
        )

    if decision.modo is Modo.EMERGENCIA:
        objetivo = perfil.fondo
    elif frenando and patina:
        objetivo = perfil.puntos[1][0]  # el freno mínimo: afloja sin soltar
        sesgo = memoria.sesgo
    elif frenando and not perfil.continua:
        objetivo, sesgo = _en_escalones(decision, mundo, perfil, memoria, dt)
    else:
        objetivo = con_mas_freno(posicion_directa(a * correccion, mundo.tren.v_ms, perfil), perfil)

    actual = memoria.posicion if memoria.posicion is not None else mundo.tren.mando_freno
    posicion = objetivo
    if actual is not None and memoria.t_s is not None:
        posicion = _hacia(actual, objetivo, perfil.ritmo_por_s * dt)
        if perfil.muescas is not None and not perfil.muescas.valida(posicion):
            posicion = siguiente_valida(perfil.muescas, posicion, objetivo)
    posicion = round(posicion, 4)
    # Ya en el neutro (leída, no solo pedida): vuelve a ser del jugador desde el ciclo siguiente.
    en_neutro = not frenando and abs(posicion - perfil.neutro) <= TOLERANCIA_NEUTRO
    neutro_desde = None
    if en_neutro:
        neutro_desde = memoria.neutro_desde_s if memoria.neutro_desde_s is not None else t
    leida = mundo.tren.mando_freno
    suelta = neutro_desde is not None and (
        leida is None
        or leida >= perfil.neutro - TOLERANCIA_LEIDA
        or t - neutro_desde >= SOLTAR_MAX_S
    )
    quieta = memoria.quieta_desde_s if posicion == memoria.posicion else t
    nueva = MemoriaCurva(
        t,
        None if suelta else posicion,
        correccion,
        desde,
        neutro_desde,
        sesgo=sesgo,
        quieta_desde_s=quieta,
    )
    return Orden(ejes={EJE: posicion}, acciones=decision.acciones), nueva


@dataclass(frozen=True, slots=True)
class MandoCurva:
    """La familia tal como la usa ``nucleo.paso()`` (``FamiliaMando``)."""

    perfil: PerfilCurva

    def mandar(
        self, decision: Decision, mundo: EstadoMundo, memoria: object
    ) -> tuple[Orden, MemoriaCurva]:
        previa = memoria if isinstance(memoria, MemoriaCurva) else MemoriaCurva()
        return mandar(decision, mundo, self.perfil, previa)
