"""El tren simulado: la física de ``fisica.json`` hacia delante (arquitectura.md § 7, A6).

Usa la misma curva que el mando, pero no su código: así un fallo en la curva al revés no se tapa
con el mismo fallo aquí. Lo que el simulador añade:

- **Retardo**: lo pedido a la palanca llega al freno tras ``tiempo_muerto_s`` y después con un
  primer orden de ``tau_s`` (0006). Al soltar (menos freno que el que hay), con los de
  ``fisica.soltar`` si están: en la M3A el freno se va más despacio de lo que llega.
- **Tren real distinto del modelo**: ``factor_real`` (masa, lluvia) multiplica la deceleración
  del freno; la corrección del mando tiene que encontrarlo.
- **Deriva**: ``c0 + c2·v² + k_pendiente·pendiente`` (``fisica.deriva``).
- **Adherencia** (``adherencia_ms2``): lo más que el carril deja frenar. Si el freno pide más, las
  ruedas se bloquean: la rueda (lo que da el juego como velocidad) cae a 0 en un momento, la caja
  frena solo ``DESLIZA`` de la adherencia, y agarran otra vez cuando el freno baja de ``AGARRA``
  de ella (sesión 20261220T222054Z, nieve: rueda a 0 con la caja a 37 mph).
- **Motor** (``fisica.traccion``, ADR 0017): sube y baja en línea recta en ``corte_s``, y el freno
  no entra hasta que llega a cero. Sin él en la ficha, el motor se corta al instante.
- **Conductor**: el jugador tiene la tracción (A.3). Mientras V3 no tiene la palanca, acelera
  hasta el límite vigente y ahí mantiene; no mira el cartel siguiente (lo peor para V3).
  Si el motor tarda en cortarse, levanta el pie antes, como un jugador que conoce su tren.
"""

import math
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from autopiloto.config.capas import ConfigResuelta

A_TRACCION_MAX_MS2 = 0.8
"""INFERENCE: tracción de la M3A a baja velocidad; con potencia fija baja con 1/v."""
POTENCIA_POR_MASA_W_KG = 12.0
"""INFERENCE: a 20 m/s da 0,6 m/s²."""
MARGEN_CONDUCTOR_MS = 0.3
"""El conductor deja de acelerar un poco por debajo del límite."""
PALANCA_TRACCION = 0.85
DESLIZA = 0.8
"""INFERENCE: rueda bloqueada, rozamiento de deslizamiento menor que el de rodadura."""
AGARRA = 0.9
"""INFERENCE: con el freno por debajo de esto de la adherencia, la rueda vuelve a rodar."""
RUEDA_CAE_MS2 = 10.0
"""INFERENCE: en el juego la rueda pasó de 42 a 0 mph en ~1,5 s."""


@dataclass(frozen=True, slots=True)
class FisicaSim:
    neutro: float
    puntos: tuple[tuple[float, float], ...]
    """(posición, deceleración) de más freno a menos, con el neutro a 0."""
    refuerzo_v_ms: float
    refuerzo_factor: float
    tiempo_muerto_s: float
    tau_s: float
    c0_ms2: float
    c2_s2_m: float
    k_pendiente_ms2: float
    tiempo_muerto_soltar_s: float = 0.0
    tau_soltar_s: float = 0.0
    """Sin ``fisica.soltar``, ``de_config`` pone los de apretar."""
    corte_motor_s: float = 0.0
    palanca_traccion: float = PALANCA_TRACCION
    """Dónde pone la palanca el conductor para ir a tope."""

    @staticmethod
    def de_config(config: ConfigResuelta) -> "FisicaSim":
        crudos = config.valor("fisica.curva_freno.puntos")
        assert isinstance(crudos, Sequence)
        puntos = sorted(((float(p[0]), float(p[1])) for p in crudos), key=lambda p: p[0])  # type: ignore[index]
        neutro = config.numero("fisica.curva_freno.neutro")
        refuerzo = "fisica.curva_freno.refuerzo_baja_v"
        muerto = config.numero("fisica.tiempo_muerto_s")
        tau = config.numero("fisica.tau_s")
        soltar = config.tiene("fisica.soltar")
        motor = config.tiene("fisica.traccion")
        return FisicaSim(
            neutro=neutro,
            puntos=(*puntos, (neutro, 0.0)),
            refuerzo_v_ms=config.numero(f"{refuerzo}.v_ms"),
            refuerzo_factor=config.numero(f"{refuerzo}.factor"),
            tiempo_muerto_s=muerto,
            tau_s=tau,
            c0_ms2=config.numero("fisica.deriva.c0_ms2"),
            c2_s2_m=config.numero("fisica.deriva.c2_s2_m"),
            k_pendiente_ms2=config.numero("fisica.deriva.k_pendiente_ms2"),
            tiempo_muerto_soltar_s=(
                config.numero("fisica.soltar.tiempo_muerto_s") if soltar else muerto
            ),
            tau_soltar_s=config.numero("fisica.soltar.tau_s") if soltar else tau,
            corte_motor_s=config.numero("fisica.traccion.corte_s") if motor else 0.0,
            palanca_traccion=(config.numero("fisica.traccion.tope") if motor else PALANCA_TRACCION),
        )

    def freno(self, palanca: float, v_ms: float) -> float:
        """Deceleración del freno en régimen con la palanca en ``palanca`` (0 en tracción)."""
        if palanca >= self.neutro:
            return 0.0
        a = self.puntos[0][1]
        for (x0, a0), (x1, a1) in zip(self.puntos, self.puntos[1:], strict=False):
            if x0 <= palanca <= x1:
                a = a0 + (a1 - a0) * (palanca - x0) / (x1 - x0)
                break
        return a * (self.refuerzo_factor if v_ms < self.refuerzo_v_ms else 1.0)

    def deriva(self, v_ms: float, pendiente_pct: float) -> float:
        """Deceleración sin freno ni tracción (positiva frena); la pendiente en % (+ sube)."""
        resistencia = (self.c0_ms2 + self.c2_s2_m * v_ms * v_ms) if v_ms > 0 else 0.0
        return resistencia + self.k_pendiente_ms2 * pendiente_pct / 100


def _aceleracion(
    f: FisicaSim, v_ms: float, empuje: float, freno: float, pendiente_pct: float
) -> float:
    """El freno y el rozamiento van contra la marcha, hacia delante o hacia atrás; parado, sujetan
    mientras puedan con lo demás (la tracción y la cuesta)."""
    empuja = empuje - f.k_pendiente_ms2 * pendiente_pct / 100
    roce = freno + (f.c0_ms2 + f.c2_s2_m * v_ms * v_ms if v_ms != 0 else 0.0)
    if v_ms > 0:
        return empuja - roce
    if v_ms < 0:
        return empuja + roce
    if abs(empuja) <= roce:
        return 0.0
    return empuja - math.copysign(roce, empuja)


def traccion(v_ms: float) -> float:
    return min(A_TRACCION_MAX_MS2, POTENCIA_POR_MASA_W_KG / max(v_ms, 0.1))


@dataclass(slots=True)
class TrenSim:
    """Estado mutable del tren simulado (solo vive dentro de ``simular``)."""

    fisica: FisicaSim
    x_m: float
    v_ms: float
    palanca: float
    factor_real: float = 1.0
    a_freno_ms2: float = 0.0
    a_ms2: float = 0.0
    """Aceleración total del último paso (negativa al frenar), lo que mide el HUD."""
    pendientes: deque[tuple[float, float]] = field(default_factory=deque[tuple[float, float]])
    """(t en que llega al freno, deceleración pedida): el tiempo muerto."""
    objetivo_freno: float = 0.0
    adherencia_ms2: float | None = None
    """Sin ella, el carril deja frenar todo."""
    rueda_ms: float = 0.0
    """La velocidad de la rueda: la del tren, salvo bloqueada."""
    bloqueada: bool = False
    tracciones: Mapping[float, float] = field(default_factory=dict[float, float])
    """Posición → parte de la tracción, si la lleva el programa de medir (ADR 0015). Vacío: la
    tracción es del conductor."""
    motor: float = 0.0
    """La parte de la tracción que da el motor ahora (0–1)."""

    def _parte_pedida(self) -> float:
        f = self.fisica
        if self.palanca <= f.neutro:
            return 0.0
        if self.palanca in self.tracciones:
            return self.tracciones[self.palanca]
        if f.corte_motor_s <= 0:
            return 1.0
        return min((self.palanca - f.neutro) / (f.palanca_traccion - f.neutro), 1.0)

    def _mover_motor(self, dt: float) -> None:
        pide, corte = self._parte_pedida(), self.fisica.corte_motor_s
        if corte <= 0:
            self.motor = pide
            return
        paso = dt / corte
        baja = pide < self.motor
        self.motor = max(pide, self.motor - paso) if baja else min(pide, self.motor + paso)

    def mover_palanca(self, t_s: float, palanca: float) -> None:
        self.palanca = palanca
        a = self.fisica.freno(palanca, self.v_ms) * self.factor_real
        ultimo = self.pendientes[-1][1] if self.pendientes else self.objetivo_freno
        f = self.fisica
        muerto = f.tiempo_muerto_soltar_s if a < ultimo else f.tiempo_muerto_s
        self.pendientes.append((t_s + muerto, a))

    def avanzar(
        self, t_s: float, dt: float, limite_ms: float, conductor: bool, pendiente_pct: float
    ) -> None:
        """Un paso de ``dt``. ``conductor``: el jugador tiene la palanca (V3 no manda)."""
        if conductor:
            aun_gana = traccion(self.v_ms) * self.motor * self.fisica.corte_motor_s / 2
            quiere = self.v_ms < limite_ms - MARGEN_CONDUCTOR_MS - aun_gana
            nueva = self.fisica.palanca_traccion if quiere else self.fisica.neutro
            if nueva != self.palanca:
                self.mover_palanca(t_s, nueva)
        self._mover_motor(dt)
        while self.pendientes and self.pendientes[0][0] <= t_s:
            self.objetivo_freno = self.pendientes.popleft()[1]
        # El refuerzo a baja velocidad cambia el objetivo con la velocidad, sin mover la palanca.
        if self.palanca < self.fisica.neutro and not self.pendientes:
            self.objetivo_freno = self.fisica.freno(self.palanca, self.v_ms) * self.factor_real
        espera = self.fisica.corte_motor_s > 0 and self.motor > 0
        objetivo = 0.0 if espera else self.objetivo_freno
        tau = self.fisica.tau_soltar_s if objetivo < self.a_freno_ms2 else self.fisica.tau_s
        self.a_freno_ms2 += (objetivo - self.a_freno_ms2) * (1 - math.exp(-dt / tau))
        empuje = traccion(self.v_ms) * self.motor
        freno = self.a_freno_ms2
        adh = self.adherencia_ms2
        if adh is not None and self.v_ms > 0:
            if self.bloqueada and self.a_freno_ms2 < adh * AGARRA:
                self.bloqueada = False
            elif not self.bloqueada and self.a_freno_ms2 > adh:
                self.bloqueada = True
            if self.bloqueada:
                freno = adh * DESLIZA
        a = _aceleracion(self.fisica, self.v_ms, empuje, freno, pendiente_pct)
        v = self.v_ms + a * dt
        if (v < 0 < self.v_ms or self.v_ms < 0 < v) or (v <= 0 == self.v_ms and empuje <= 0):
            # El freno y el rozamiento paran el tren, no le dan la vuelta.
            v, a = 0.0, -self.v_ms / dt if dt > 0 else 0.0
        self.x_m += (self.v_ms + v) / 2 * dt
        if self.bloqueada and v > 0:
            rueda = max(self.rueda_ms - RUEDA_CAE_MS2 * dt, 0.0)
            a = (rueda - self.rueda_ms) / dt if dt > 0 else a  # el HUD mide la rueda
            self.rueda_ms = rueda
        else:
            self.bloqueada = self.bloqueada and v > 0
            self.rueda_ms = v
        self.v_ms, self.a_ms2 = v, a
