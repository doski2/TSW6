"""Árbitro: elige entre los objetivos con una sola regla, la deceleración necesaria (A1).

arquitectura.md § 3.4. Para cada objetivo::

    a_nec = (v² − v_obj²) / (2 · (d − margen − v · retardo))      (0 si ya va por debajo)

``retardo`` es lo que tarda el freno en responder: ``tiempo_muerto_s + tau_s`` si aún no se está
frenando y ``tau_s`` si ya se frena (con el freno aplicado responde antes, ``fisica.json``). Gana el
objetivo que más pide; como se recalcula en cada ciclo, el relevo entre objetivos sale solo.

**Sostener hasta parar** (Fase 5, primera frenada en el juego): a baja velocidad el retardo se come
la parada entera; contar con que la deceleración de ahora sigue hace creer que el tren ya para solo,
se suelta a 2 m del punto a 1 m/s y el freno se va (en la M3A, ``fisica.soltar``, en ~1,5 s): el
tren llega al punto a 0,4–0,6 m/s. Por eso, frenando para un objetivo de parar (``v_obj`` = 0), por
debajo de ``V_SOSTENER_MS`` no se suelta si, descontando lo que frena la pendiente, haría falta al
menos ``a_soltar`` para parar antes del punto: se pide lo necesario sin el retardo. Sin descontar
la pendiente, en subida el freno mínimo (0,64 en la M3A) y la gravedad paraban 2 m antes.

**Volver a frenar**: si ya se soltó (o no se frenaba), con el retardo y ``D_MIN_M`` lo necesario no
llegaba a ``a_inicio`` por debajo de ~0,95 m/s y el tren rodaba hasta pasarse. Por eso la misma
regla vale sin estar frenando, con un umbral algo mayor (``FACTOR_VOLVER``) y solo si lo que el tren
ya decelera no basta: si el jugador está parando el tren con su freno, no se le quita la palanca.

**El motor que aún empuja** (``motor_s``, ADR 0017): si el tren va con tracción, lo necesario se
calcula desde donde estará cuando el motor llegue a cero, con la velocidad que tendrá entonces
(``nucleo/motor.py``): hasta ese momento no hay freno. Por eso un cartel cuenta aunque el tren vaya
todavía por debajo de su límite, si acelerando lo va a pasar. La zona no cambia.

Función pura: la histéresis va en ``MemoriaArbitro`` y vuelve con la decisión.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.motor import Empuje, prever
from autopiloto.nucleo.tipos import Decision, Evaluado, Modo, Objetivo, Propuesta, Seguridad

FACTOR_SOLTAR = 0.5
"""Se deja de frenar cuando lo necesario baja de ``FACTOR_SOLTAR · a_inicio`` (histéresis)."""
V_PARADO_MS = 0.1
"""Por debajo, el tren está parado."""
D_MIN_M = 1.0
"""Suelo de la distancia útil mientras no se ha llegado (simulador, Fase 3 paso 6): ir 0,01 m/s
sobre lo pedido junto al cartel no es un infinito. Una diferencia grande sigue dando
``emergencia``."""
V_ARRASTRE_MS = 2.0
"""INFERENCE (simulador, Fase 3 paso 6): por debajo, no llegar es comerse el margen de la parada
por centímetros, no un fallo de planificación: ``frenar`` al máximo, no ``emergencia``."""
V_SOSTENER_MS = 3.0
"""INFERENCE (simulador con ``fisica.soltar``, llegadas a 4–8 m/s): por debajo se sostiene el freno
hasta parar. Se soltaba a 1–2 m/s; por encima no cambia nada."""
FACTOR_VOLVER = 1.2
"""INFERENCE (simulador: de 1 a 1,5 da casi lo mismo; con 2 vuelve tarde): ya suelto, se vuelve a
frenar para parar cuando hace falta ``FACTOR_VOLVER · a_soltar``."""
G_MS2 = 9.81
TOLERANCIA_TECHO = 0.02
"""Pasarse del máximo de servicio menos de esto todavía es ``frenar`` (ruido de la medida)."""


@dataclass(frozen=True, slots=True)
class PerfilArbitro:
    """Lo que el árbitro necesita del tren (``fisica.json``)."""

    tiempo_muerto_s: float
    tau_s: float
    a_max_ms2: float
    """Máximo de servicio: techo, para no provocar la seguridad del tren (0006)."""
    a_inicio_ms2: float
    """Se empieza a frenar cuando lo necesario llega aquí (confort del juego)."""
    a_parado_ms2: float
    """Freno para retener el tren parado."""

    @property
    def a_soltar_ms2(self) -> float:
        return FACTOR_SOLTAR * self.a_inicio_ms2

    @staticmethod
    def de_config(config: ConfigResuelta) -> "PerfilArbitro":
        a_inicio = config.numero("fisica.decel_confort_juego_ms2")
        return PerfilArbitro(
            tiempo_muerto_s=config.numero("fisica.tiempo_muerto_s"),
            tau_s=config.numero("fisica.tau_s"),
            a_max_ms2=config.numero("fisica.decel_max_servicio_ms2"),
            a_inicio_ms2=a_inicio,
            a_parado_ms2=a_inicio,
        )


@dataclass(frozen=True, slots=True)
class MemoriaArbitro:
    frenando: bool = False


def a_necesaria(
    v_ms: float,
    o: Objetivo,
    retardo_s: float,
    a_actual_ms2: float = 0.0,
    al_limite: bool = False,
    empuje: Empuje | None = None,
) -> float:
    """Deceleración para ir de ``v_ms`` a ``o.v_obj_ms`` en lo que queda; ``inf`` si ya se llegó.

    ``al_limite``: la del límite real (``v_obj + holgura`` en el punto, solo con ``reserva_m``), que
    decide si hay ``emergencia``; sin él, la del plan (``v_obj`` antes del margen),
    que decide cuánto frenar.

    Durante ``retardo_s`` el tren sigue con ``a_actual_ms2`` (lo que frena ahora): un cambio en el
    mando no se nota antes. Si con eso ya llega a ``v_obj``, se calcula sin el retardo. La distancia
    útil nunca baja de ``D_MIN_M`` mientras no se haya llegado.

    ``empuje``: lo que el motor aún hace ganar y avanzar antes de que pueda entrar el freno.
    """
    v_obj = o.v_obj_ms + (o.holgura_ms if al_limite else 0.0)
    margen = o.reserva_m if al_limite else o.margen_m
    distancia = o.distancia_m
    if empuje is not None and o.a_ms2 is None:
        v_ms, distancia = max(0.0, v_ms + empuje.gana_ms), distancia - empuje.avanza_m
    if v_ms <= v_obj:
        return 0.0
    if o.a_ms2 is not None:
        return o.a_ms2
    v_tras = max(0.0, v_ms - a_actual_ms2 * retardo_s)
    if v_tras <= v_obj:
        v_tras, recorrido = v_ms, 0.0
    else:
        recorrido = (v_ms + v_tras) / 2 * retardo_s
    d = distancia - margen - recorrido
    if d < D_MIN_M:
        if o.distancia_m <= 0:
            return math.inf
        d = D_MIN_M  # margen consumido o el freno no llega a tiempo, pero aún no se ha llegado
    return (v_tras**2 - v_obj**2) / (2 * d)


def decidir(
    v_ms: float,
    propuestas: Sequence[Propuesta],
    seguridad: Seguridad,
    perfil: PerfilArbitro,
    memoria: MemoriaArbitro,
    a_actual_ms2: float | None = None,
    pendiente_pct: float | None = None,
    cedida: bool = False,
    motor_s: float = 0.0,
) -> tuple[Decision, MemoriaArbitro]:
    """La decisión de este ciclo y la memoria para el siguiente.

    ``a_actual_ms2``: la deceleración medida (filtrada). Cuenta siempre, frene o no V3: lo que el
    tren decelera ahora sigue durante el retardo (si no, al soltar cambia el cálculo y se alterna
    entre frenar y soltar en cada ciclo). Si acelera, cuenta 0.

    ``pendiente_pct`` (+ sube): solo para sostener hasta parar; sin ella, llano.

    ``cedida``: la palanca la lleva el jugador; un objetivo ``mantener`` no cuenta, porque no hay
    frenada de V3 que alargar.

    ``motor_s``: lo que tarda el motor en dejar de empujar si se quita ya la tracción.
    """
    acciones = tuple(a for p in propuestas for a in p.acciones)
    sigue = memoria.frenando and not cedida
    empuje = prever(v_ms, motor_s, a_actual_ms2, pendiente_pct)
    objetivos = [
        o
        for p in propuestas
        for o in p.objetivos
        if sigue or not o.mantener or (not cedida and _lo_pasara(v_ms, o, empuje))
    ]
    if seguridad.frenando:
        quien = ", ".join(sorted(seguridad.activos))
        return Decision(Modo.CEDER, None, f"frena {quien}", acciones=acciones), MemoriaArbitro()

    retardo = perfil.tau_s if memoria.frenando else perfil.tiempo_muerto_s + perfil.tau_s
    a_ahora = max(0.0, a_actual_ms2 or 0.0)
    evaluados = tuple(
        sorted(
            (
                Evaluado(
                    o,
                    a_necesaria(v_ms, o, retardo, a_ahora, empuje=empuje),
                    a_necesaria(v_ms, o, retardo, a_ahora, al_limite=True, empuje=empuje),
                )
                for o in objetivos
            ),
            key=lambda e: e.a_nec_ms2,
            reverse=True,
        )
    )
    ganador = evaluados[0] if evaluados else None

    def decision(modo: Modo, a: float | None, motivo: str) -> Decision:
        return Decision(modo, a, motivo, ganador, evaluados, acciones)

    retener = [o for o in objetivos if o.retener]
    if retener and abs(v_ms) < V_PARADO_MS:
        motivo = f"retener: {retener[0].politica} {retener[0].motivo}".rstrip()
        return decision(Modo.PARADO, perfil.a_parado_ms2, motivo), MemoriaArbitro(frenando=True)
    if ganador is None:
        return decision(Modo.LIBRE, 0.0, "sin objetivos"), MemoriaArbitro()

    a = ganador.a_nec_ms2
    quien = f"{ganador.objetivo.politica} {ganador.objetivo.motivo}".rstrip()
    techo = perfil.a_max_ms2 * (1 + TOLERANCIA_TECHO)
    if a > techo and v_ms < V_ARRASTRE_MS:
        motivo = f"{quien}: al máximo a paso de hombre (pide {a:.2f} m/s²)"
        return decision(Modo.FRENAR, perfil.a_max_ms2, motivo), MemoriaArbitro(frenando=True)
    peor = max(evaluados, key=lambda e: e.a_limite_ms2)
    if peor.a_limite_ms2 > techo:
        otro = f"{peor.objetivo.politica} {peor.objetivo.motivo}".rstrip()
        motivo = f"no llega con el máximo de servicio: {otro} pide {peor.a_limite_ms2:.2f} m/s²"
        return decision(Modo.EMERGENCIA, perfil.a_max_ms2, motivo), MemoriaArbitro(frenando=True)
    if a > techo:
        # Solo se ha comido el margen del plan: frenar lo que pida el límite real, sin emergencia.
        pedida = min(max(ganador.a_limite_ms2, perfil.a_inicio_ms2), perfil.a_max_ms2)
        motivo = f"{quien}: margen consumido (el plan pide {a:.2f} m/s²)"
        return decision(Modo.FRENAR, pedida, motivo), MemoriaArbitro(frenando=True)
    umbral = perfil.a_soltar_ms2 if memoria.frenando else perfil.a_inicio_ms2
    if a >= umbral:
        pedida = min(a, perfil.a_max_ms2)
        return decision(Modo.FRENAR, pedida, quien), MemoriaArbitro(frenando=True)
    sostener_desde = perfil.a_soltar_ms2 * (1.0 if memoria.frenando else FACTOR_VOLVER)
    sostener = _sostener(v_ms, evaluados, perfil, pendiente_pct or 0.0, sostener_desde)
    # Sin frenar V3, solo si lo que ya decelera el tren no basta (puede frenar el jugador).
    if sostener is not None and (memoria.frenando or a_ahora < sostener[1]):
        e, pedida = sostener
        que = "sostiene hasta parar" if memoria.frenando else "vuelve a frenar para parar"
        quien = f"{e.objetivo.politica} {e.objetivo.motivo}".rstrip()
        motivo = f"{quien}: {que}"
        return decision(Modo.FRENAR, pedida, motivo), MemoriaArbitro(frenando=True)
    if a > 0:
        return decision(Modo.VIGILAR, 0.0, quien), MemoriaArbitro()
    return decision(Modo.LIBRE, 0.0, "ningún objetivo pide frenar"), MemoriaArbitro()


def _lo_pasara(v_ms: float, o: Objetivo, empuje: Empuje | None) -> bool:
    """Un ``mantener`` por un punto: el tren va aún por debajo, pero el motor lo llevará por encima.
    La zona (``a_ms2``) no: su punto es la velocidad de ahora."""
    if empuje is None or o.a_ms2 is not None:
        return False
    return v_ms + empuje.gana_ms > o.v_obj_ms + o.holgura_ms


def _sostener(
    v_ms: float,
    evaluados: Sequence[Evaluado],
    perfil: PerfilArbitro,
    pendiente_pct: float,
    umbral_ms2: float,
) -> tuple[Evaluado, float] | None:
    """El objetivo de parar que no deja soltar y lo que pide (ver el docstring del módulo)."""
    if not V_PARADO_MS <= v_ms < V_SOSTENER_MS:
        return None
    for e in evaluados:
        o = e.objetivo
        if o.v_obj_ms > 0 or o.retener:
            continue
        queda = o.distancia_m - o.margen_m
        a = v_ms**2 / (2 * max(queda, D_MIN_M))
        if queda > D_MIN_M and a - G_MS2 * pendiente_pct / 100 < umbral_ms2:
            continue  # con poco freno (o la subida sola) aún para antes: se puede soltar
        return e, min(max(a, perfil.a_soltar_ms2), perfil.a_max_ms2)
    return None
