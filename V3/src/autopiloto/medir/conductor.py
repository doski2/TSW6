"""Conduce las pruebas de una en una: parado → acelera → rueda en neutro → frena hasta parar.

Puro: entra lo que se ve (``Visto``) y sale dónde va la palanca. Sale de ``pruebas.py`` de Nexus V5,
que midió así la 323 en TSC; aquí con una sola palanca, y con el límite del ATC y los semáforos del
núcleo de V3.

Reglas (ADR 0015):

- Solo acelera si, con lo que **sabe seguro** que frena (el 70 % de lo medido, y la cuesta contada
  siempre como bajada), cumple los carteles y para antes de un rojo y del final de los km.
- Empieza despacio y con el freno máximo: es el que usará si algo va mal.
- Ante cualquier duda, ``asegurar``: freno máximo de servicio hasta parar, y no sigue.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from autopiloto.adaptadores.ficheros.registro import Registro
from autopiloto.adaptadores.mod.contrato import Ciclo
from autopiloto.medir.palanca import Palanca
from autopiloto.medir.plan import BASTA, LENTA_MS, MEDIA_MS, Hecha, Prueba
from autopiloto.nucleo.mundo import EstadoMundo

BAJO_LIMITE_MS = 1.5
"""Hasta dónde se acelera; con un límite bajo, hasta un 10 % por debajo."""
MANTENER_MS = 1.5
"""Lo que se deja caer la velocidad, esperando a que suba el límite, antes de volver a acelerar."""
LIMITE_ABSURDO_MS = 100.0
"""Al cargar, el juego da a veces límites de 10²⁵: es como no tenerlo."""
ANTES_DEL_ROJO_M, ANTES_DEL_CARTEL_M = 60.0, 20.0
ANTES_DEL_FIN_M = 200.0
"""Los km los dice el usuario a ojo, y al final puede haber un tope de vía."""
RODAR_S = 12.0
SOLTAR_S = 8.0
"""Lo que se rueda en neutro en mitad de una frenada, para ver cómo se va el freno."""
SOLTAR_EN = 0.7
"""A qué parte de la velocidad del principio se suelta."""
ESCALON_S = 20.0
"""Lo que dura cada posición de tracción; después, la siguiente."""
NO_ARRANCA_S = 45.0
NEUTRO_S = 1.0
"""La primera vez, lo que se deja la palanca en neutro antes de dar tracción (``PorNeutro``).
INFERENCE: no se ha medido cuánto hace falta."""
HUECO_S = 0.5
PARADO_S, PARADO_MS = 3.0, 0.05
REACCION_S = 3.0
"""Lo que se cuenta de más al mirar si hay sitio: la palanca, el aire y el ciclo."""
REPOSO_S = 5.0
"""Desde que se mueve la palanca hasta que el freno está del todo."""
SUPUESTA_MS2 = 0.3
"""Lo que se cree que frena el máximo de un tren del que no se sabe nada. Poco a propósito."""
CONFIANZA = 0.7
A_MIN_MS2 = 0.03
ARRANCAR_MS2 = 0.2
"""Aceleración para calcular si hay sitio para empezar."""
CUESTA_PCT, MS2_POR_PCT = 0.5, 0.1
SE_FRENA_SOLO_BAR = 0.5
SIN_LIMITE_ALTO_S = 600.0
"""Lo que se sigue despacio, en una prueba deprisa, esperando a que suba el límite."""
NO_FRENA_S, NO_FRENA_MS2 = 8.0, 0.02
ENTRA_S, ENTRA_BAR = 15.0, 0.5
"""Parado y con el freno puesto, lo que se espera a ver aire en el cilindro antes de no salir."""
OTRA_S, OTRA_ROJO_S = 1.0, 20.0
"""Lo que se espera a que haya sitio para una prueba antes de mirar la siguiente. Parado, solo
cambia algo si lo que estorba es un rojo."""
ATMOSFERA_PA = 101_325.0
"""El juego da presión absoluta: vacío, el cilindro de la M3A marca 1,01 bar (20261220T183606Z)."""
INTENTOS = 2
ROJO_S = 300.0
"""Lo que se espera parado a que se abra un semáforo."""
DT_MAX_S = 1.0
"""Un hueco mayor entre ciclos es que el juego estaba parado."""


class Fase(StrEnum):
    ESPERA = "espera"
    ACELERA = "acelera"
    RUEDA = "rueda"
    FRENA = "frena"
    SUELTA = "suelta"
    ASEGURA = "asegura"
    """Parar con el freno máximo y acabar."""
    FIN = "fin"


@dataclass
class PorNeutro:
    """La palanca pasa una vez por el neutro, parado, antes de la primera tracción.

    M7A (logs del 2026-12-21 y 22): recién cargado el escenario, si se va del freno a la tracción de
    un salto el motor se queda a cero (8 de 8); desde que ha estado en neutro una vez, tira siempre.
    """

    hecho: bool = False
    _desde: float | None = None
    _ultimo: float = 0.0

    def empieza(self, t_s: float) -> None:
        self._desde = self._ultimo = t_s

    def sigue(self, t_s: float) -> bool:
        """¿Toca dejarla en neutro en este ciclo? Si algo la ha quitado de ahí, vuelve a contar."""
        if self.hecho or self._desde is None:
            return False
        if t_s - self._ultimo > HUECO_S:
            self._desde = t_s
        self._ultimo = t_s
        self.hecho = t_s - self._desde >= NEUTRO_S
        return not self.hecho


@dataclass(frozen=True, slots=True)
class Tramo:
    """Algo por delante: a esa distancia hay que ir como mucho a esa velocidad."""

    d_m: float
    v_ms: float


@dataclass(frozen=True, slots=True)
class Visto:
    """Lo que el conductor mira en cada ciclo."""

    t_s: float
    v_ms: float | None
    limite_ms: float | None = None
    """El de la vía o el del ATC, el más bajo."""
    carteles: tuple[Tramo, ...] = ()
    rojo_m: float | None = None
    cuesta_pct: float = 0.0
    bar: float | None = None
    """Aire en el cilindro, sin contar la atmósfera."""
    frenan: frozenset[str] = frozenset()
    """Sistemas del tren que están frenando solos."""
    atc_exceso: bool = False
    atras: bool = False
    pausa: bool = False


def visto_de(m: EstadoMundo) -> Visto:
    limites = [m.via.limite_ms] + ([m.atc.limite_ms] if m.atc is not None else [])
    validos = [x for x in limites if x is not None and 0 < x < LIMITE_ABSURDO_MS]
    carteles = [Tramo(c.dist_m, c.v_ms) for c in m.via.carteles]
    if m.via.limite_siguiente_ms is not None and m.via.dist_limite_m is not None:
        carteles.append(Tramo(m.via.dist_limite_m, m.via.limite_siguiente_ms))
    pa, caja = m.medidas.valor("cilindro_pa"), m.medidas.valor("velocidad_caja_ms")
    return Visto(
        m.t_s,
        m.tren.v_ms,
        min(validos, default=None),
        tuple(carteles),
        m.via.dist_rojo_m,
        abs(m.via.pendiente_pct or 0.0),
        None if isinstance(pa, bool | str) or pa is None else (pa - ATMOSFERA_PA) / 1e5,
        m.seguridad.activos,
        m.atc is not None and m.atc.exceso,
        isinstance(caja, float) and caja < -0.5,
        m.pausa,
    )


def cabe(v_ms: float, a_ms2: float, tramos: Sequence[Tramo], antes_m: float) -> bool:
    """¿Se llega a todo lo de delante frenando a ``a_ms2``, tras recorrer ``antes_m`` sin frenar?"""
    return all(
        antes_m + (v_ms**2 - t.v_ms**2) / (2 * a_ms2) <= t.d_m for t in tramos if v_ms > t.v_ms
    )


@dataclass
class Conductor:
    palanca: Palanca
    pruebas: list[Prueba]
    sabido: dict[float, float] = field(default_factory=dict[float, float])
    """Lo menos que ha frenado cada posición, en m/s²."""
    v_max_ms: float = math.inf
    metros: float = math.inf
    """Los que el usuario da por libres: el juego no dice dónde acaba la vía."""
    decir: Callable[[str], None] = print

    fase: Fase = Fase.ESPERA
    motivo: str = ""
    buenas: list[Hecha] = field(default_factory=list[Hecha])
    recorrido_m: float = 0.0
    no_frena: bool = False
    """Con el freno máximo puesto, el tren sigue igual: tiene que frenar el jugador."""
    _t_mod: float | None = None
    _t: float = 0.0
    """Segundos de juego sin las pausas."""
    _desde: float | None = None
    _v_desde: float = 0.0
    _v_prueba: float = 0.0
    """A la que empezó a frenar en esta prueba."""
    _traccion: int = 0
    _escalon: float = 0.0
    _v_escalon: float = 0.0
    _prueba: Prueba | None = None
    _intentos: int = 0
    _miradas: int = 0
    """Pruebas seguidas para las que no había sitio."""
    _meta: float = 0.0
    _deja_ir: bool = False
    _manteniendo: bool = False
    _estropeada: bool = False
    _soltado: bool = False
    _asentado: tuple[float, float] | None = None
    """(cuándo, a qué velocidad) empezó a contar esta frenada."""
    _sin_aire: float | None = None
    _rojo_desde: float | None = None
    _bar_base: float | None = None
    _solo: int = 0
    _dicho: str = ""
    _fuerte: tuple[float, float] | None = None
    """(cuándo, a qué velocidad) se puso el freno máximo."""
    _ultima: float | None = None
    numero: int = 0
    """De la prueba en marcha, en el registro."""
    _apuntadas: int = 0
    _neutro: PorNeutro = field(default_factory=PorNeutro)

    def __post_init__(self) -> None:
        self.total = len(self.pruebas)

    # ------------------------------------------------------------ lo que se sabe del freno

    def frena(self, posicion: float, cuesta_pct: float = 0.0) -> float:
        """Lo que se da por seguro que frena una posición. Una más fuerte frena al menos como la más
        floja; y la cuesta se cuenta siempre como bajada."""
        fuerza = self.palanca.fuerza(posicion)
        mias = [
            a * CONFIANZA
            for x, a in self.sabido.items()
            if self.palanca.fuerza(x) <= fuerza + 0.005
        ]
        parte = fuerza / self.palanca.fuerza(self.palanca.seguro)
        a = max(mias, default=SUPUESTA_MS2 * parte)
        if cuesta_pct >= CUESTA_PCT:
            a -= MS2_POR_PCT * cuesta_pct
        return max(a, A_MIN_MS2)

    def _aprender(self) -> None:
        if self._asentado is None or self._prueba is None or self._estropeada or self._soltado:
            return
        t0, v0 = self._asentado
        if self._t - t0 < 1.0 or v0 < 1.0:
            return
        a, x = v0 / (self._t - t0), self._prueba.freno
        self.sabido[x] = min(self.sabido.get(x, math.inf), a)

    # ------------------------------------------------------------ un ciclo

    def asegurar(self, motivo: str) -> None:
        """Parar ya, con el freno máximo, y no seguir."""
        if self.fase not in (Fase.ASEGURA, Fase.FIN):
            self.fase, self.motivo = Fase.ASEGURA, motivo
            self.decir(f"paro: {motivo}")

    def decide_ciclo(self, c: Ciclo, mundo: EstadoMundo) -> float:
        return self.decide(visto_de(mundo))

    def apuntar(self, c: Ciclo, mundo: EstadoMundo, posicion: float, registro: Registro) -> None:
        if not mundo.pausa:
            m = mundo.medidas
            registro.tecnico(
                {
                    "tipo": "medir",
                    "t": round(c.t, 3),
                    "v": m.velocidad_ms,
                    "pedida": posicion,
                    "leida": m.mando_freno,
                    "pend": m.pendiente_pct,
                    "fase": self.fase.value,
                    "prueba": 0 if self.fase in (Fase.ESPERA, Fase.FIN) else self.numero,
                    "valores": c.v,
                }
            )
        for h in self.buenas[self._apuntadas :]:
            registro.tecnico({"tipo": "hecha", "freno": h.freno, "v": h.v_ms, "suelta": h.suelta})
        self._apuntadas = len(self.buenas)

    def decide(self, z: Visto) -> float:
        """Dónde va la palanca en este ciclo."""
        dt = 0.0 if self._t_mod is None else min(max(z.t_s - self._t_mod, 0.0), DT_MAX_S)
        self._t_mod = z.t_s
        if z.pausa and self._ultima is not None and self.fase is not Fase.ASEGURA:
            return self._ultima  # en pausa no corre ningún reloj
        self._t += 0.0 if z.pausa else dt
        self._ultima = self._decide(z, dt)
        self._mirar_si_frena(z, self._ultima)
        return self._ultima

    def _mirar_si_frena(self, z: Visto, posicion: float) -> None:
        """El último recurso también puede fallar: la palanca se mueve y el freno no entra."""
        v = abs(z.v_ms or 0.0)
        if posicion != self.palanca.seguro or v < 1.0:
            self._fuerte, self.no_frena = None, False
            return
        if self._fuerte is None:
            self._fuerte = (self._t, v)
        t0, v0 = self._fuerte
        if self._t - t0 < NO_FRENA_S:
            return
        self.no_frena = v0 - v < NO_FRENA_MS2 * (self._t - t0)
        self._fuerte = (self._t, v)
        if self.no_frena:
            self._decir_una("¡FRENA TÚ! La palanca está en el freno y el tren no frena")
            self.asegurar("el freno no entra: la palanca se mueve y el tren no frena")

    def _decide(self, z: Visto, dt: float) -> float:
        seguro = self.palanca.seguro
        if z.v_ms is None:
            self.asegurar("el juego ha dejado de dar la velocidad")
            return seguro
        v = abs(z.v_ms)
        self.recorrido_m += v * dt
        if self.fase in (Fase.ASEGURA, Fase.FIN):
            if v < PARADO_MS:
                self.fase = Fase.FIN
            return seguro
        if z.frenan:
            self.asegurar(f"el tren frena por su cuenta ({', '.join(sorted(z.frenan))})")
            return seguro
        tramos = [Tramo(c.d_m - ANTES_DEL_CARTEL_M, c.v_ms) for c in z.carteles]
        if z.rojo_m is not None:
            tramos.append(self._hasta_rojo(z.rojo_m))
        if math.isfinite(self.metros):
            tramos.append(self._fin())
        if self.fase is Fase.ESPERA:
            return self._espera(z, v, tramos)
        if z.atras:
            self.asegurar("el tren va hacia atrás: mira el inversor")
            return seguro
        if self._frena_solo(z.bar):
            self.asegurar("el tren frena por su cuenta: mira el Acknowledge y el hombre muerto")
            return seguro
        if z.atc_exceso and not self._estropeada:
            self._estropeada = True
            self.decir("freno más fuerte: va por encima de lo que deja el ATC")
            self._empezar_a_frenar(v)
        if self.fase is Fase.ACELERA:
            return self._acelera(z, v, tramos)
        if self.fase is Fase.RUEDA:
            return self._rueda(z, v, tramos)
        if self.fase is Fase.SUELTA:
            return self._suelta(z, v, tramos)
        return self._frena(z, v, tramos)

    def _fin(self) -> Tramo:
        """Donde se acaban los km que dio el usuario."""
        return Tramo(self.metros - ANTES_DEL_FIN_M - self.recorrido_m, 0.0)

    @staticmethod
    def _hasta_rojo(rojo_m: float) -> Tramo:
        return Tramo(rojo_m - ANTES_DEL_ROJO_M, 0.0)

    def _pasar(self, fase: Fase, v: float) -> None:
        self.fase, self._desde, self._v_desde = fase, self._t, v
        self._bar_base, self._solo = None, 0

    def _empezar_a_frenar(self, v: float) -> None:
        if self.fase in (Fase.ACELERA, Fase.RUEDA):
            self._v_prueba = v
        self._pasar(Fase.FRENA, v)

    def _lleva(self) -> float:
        return 0.0 if self._desde is None else self._t - self._desde

    def _tope(self, limite: float | None) -> float:
        """Lo más deprisa que se puede ir aquí. Sin límite leído, despacio."""
        if limite is None:
            return min(LENTA_MS, self.v_max_ms)
        return min(limite - min(BAJO_LIMITE_MS, 0.1 * limite), self.v_max_ms)

    # ------------------------------------------------------------ cada fase

    def _espera(self, z: Visto, v: float, tramos: Sequence[Tramo]) -> float:
        seguro = self.palanca.seguro
        if self._neutro.sigue(self._t):
            return self.palanca.neutro
        if v >= PARADO_MS or self._desde is None:
            self._desde = self._t
            return seguro
        if z.bar is not None and z.bar < ENTRA_BAR and self.pruebas:
            self._sin_aire = self._t if self._sin_aire is None else self._sin_aire
            if self._t - self._sin_aire >= ENTRA_S:
                self.asegurar("con la palanca en el freno, el cilindro sigue sin aire: no salgo")
            return seguro
        self._sin_aire = None
        if self._lleva() < PARADO_S:
            return seguro
        if not self.pruebas:
            self.fase, self.motivo = Fase.FIN, "no quedan pruebas"
            return seguro
        p = self.pruebas[0]
        tope = self._tope(z.limite_ms)
        # Sitio para una prueba que sirva de algo: despacio, y con el freno que toca.
        corta = min(p.v_ms, tope, LENTA_MS, *(x.v_ms for x in tramos if x.v_ms > 0))
        acelerar = corta**2 / (2 * ARRANCAR_MS2) + corta * RODAR_S
        a = self.frena(p.freno, z.cuesta_pct)
        if not cabe(corta, a, tramos, acelerar):
            # La culpa es del rojo solo si es él quien no deja sitio; lejos no estorba.
            km = not cabe(corta, a, [self._fin()], acelerar)
            rojo = None
            if z.rojo_m is not None and not km:
                estorba = not cabe(corta, a, [self._hasta_rojo(z.rojo_m)], acelerar)
                rojo = z.rojo_m if estorba else None
            return self._sin_sitio(rojo, km)
        if not self._neutro.hecho:
            self._neutro.empieza(self._t)
            return self.palanca.neutro
        self._prueba, self._traccion, self._dicho, self._miradas = p, p.traccion, "", 0
        self._rojo_desde = None
        self._estropeada, self._soltado, self._asentado = False, False, None
        self._escalon, self._v_escalon = self._t, v
        self._deja_ir = self._manteniendo = False
        # Si el límite es bajo, una prueba deprisa no está hecha por llegar a él.
        self._meta = min(p.v_ms, self.v_max_ms, max(tope, MEDIA_MS))
        self._pasar(Fase.ACELERA, v)
        self.numero += 1
        self.decir(f"prueba {self.total - len(self.pruebas) + 1} de {self.total}: {p.texto()}")
        return self.palanca.tracciones[self._traccion]

    def _sin_sitio(self, rojo_m: float | None, km: bool) -> float:
        """Se espera parado, mirando si cabe otra prueba. Si no hay un rojo que se pueda abrir,
        esperar no arregla nada."""
        if rojo_m is None:
            que = "en los km que me diste" if km else "aquí"
            self._decir_una(f"esta prueba no cabe {que}: miro si cabe otra")
        elif self._rojo_desde is None:
            self._rojo_desde = self._t
            self.decir(f"semáforo en rojo a {rojo_m:.0f} m: espero parado a que se abra")
        elif self._t - self._rojo_desde > ROJO_S:
            self.fase = Fase.FIN
            self.motivo = f"el semáforo en rojo a {rojo_m:.0f} m no se abre"
            return self.palanca.seguro
        if self._lleva() > (OTRA_S if rojo_m is None else OTRA_ROJO_S):
            self.pruebas.append(self.pruebas.pop(0))
            self._desde, self._intentos, self._miradas = self._t, 0, self._miradas + 1
            if self._miradas >= len(self.pruebas) and rojo_m is None:
                self.fase = Fase.FIN
                self.motivo = (
                    f"se acaban los {self.metros / 1000:g} km que me diste"
                    if km
                    else "no caben más pruebas en la vía que queda"
                )
        return self.palanca.seguro

    def _acelera(self, z: Visto, v: float, tramos: Sequence[Tramo]) -> float:
        assert self._prueba is not None
        a = self.frena(self._prueba.freno, z.cuesta_pct)
        meta = min(self._prueba.v_ms, self._tope(z.limite_ms))
        hay_sitio = cabe(v, a, tramos, v * (RODAR_S + REACCION_S))
        if hay_sitio and BASTA * self._meta > meta and self._lleva() < SIN_LIMITE_ALTO_S:
            # El límite de aquí es bajo para esta prueba: se sigue, sin pasarlo, hasta que suba.
            antes = self._deja_ir
            self._deja_ir = v >= meta or (self._deja_ir and v > meta - MANTENER_MS)
            if self._deja_ir and not antes:
                # Para mantener, cada vez menos tracción: con toda, son tirones cada pocos segundos.
                self._traccion = max(self._traccion - 1, 0)
                self._manteniendo = True
            if self._deja_ir:
                self._escalon, self._v_escalon = self._t, v
                if z.limite_ms is None or v <= z.limite_ms:
                    return self.palanca.neutro
        elif self._manteniendo:  # ha subido el límite
            self._manteniendo = False
            self._traccion = max(self._traccion, self._prueba.traccion)
        if v >= meta or not hay_sitio:
            self._pasar(Fase.RUEDA, v)
            return self.palanca.neutro
        if self._t - self._escalon >= ESCALON_S:
            if self._traccion < len(self.palanca.tracciones) - 1:
                self._traccion += 1
            elif v < 0.5 and self._lleva() >= NO_ARRANCA_S:
                self.asegurar("el tren no arranca: mira las puertas y el inversor")
                return self.palanca.seguro
            elif v - self._v_escalon < 0.5 and v > 3.0:  # no da más de sí
                self._pasar(Fase.RUEDA, v)
                return self.palanca.neutro
            self._escalon, self._v_escalon = self._t, v
        return self.palanca.tracciones[self._traccion]

    def _puede_rodar(self, z: Visto, v: float, tramos: Sequence[Tramo]) -> bool:
        assert self._prueba is not None
        deprisa = z.limite_ms is not None and v > z.limite_ms
        a = self.frena(self._prueba.freno, z.cuesta_pct)
        return v > 2.0 and not deprisa and cabe(v, a, tramos, v * REACCION_S)

    def _rueda(self, z: Visto, v: float, tramos: Sequence[Tramo]) -> float:
        assert self._prueba is not None
        if self._lleva() < RODAR_S and self._puede_rodar(z, v, tramos):
            return self.palanca.neutro
        self._empezar_a_frenar(v)
        return self._prueba.freno

    def _frena(self, z: Visto, v: float, tramos: Sequence[Tramo]) -> float:
        assert self._prueba is not None
        p, lleva = self._prueba, self._lleva()
        if v < PARADO_MS:
            self._acabada()
            return self.palanca.seguro
        if self._asentado is None and lleva >= REPOSO_S:
            self._asentado = (self._t, v)
        if not self._estropeada and p.freno != self.palanca.seguro:
            fuerte = self.frena(self.palanca.seguro, z.cuesta_pct)
            mal = ""
            if not cabe(v, fuerte, tramos, v * 1.0):
                mal = "no llega a lo que hay delante"
            elif z.limite_ms is not None and v > z.limite_ms + 1.0 and lleva > 2 * REPOSO_S:
                mal = "va por encima del límite"
            elif lleva > NO_FRENA_S and (self._v_desde - v) / lleva < NO_FRENA_MS2:
                mal = "con esta posición el tren no frena aquí"
            if mal:
                self._estropeada = True
                self.decir(f"freno más fuerte: {mal}")
        if self._estropeada:
            return self.palanca.seguro
        toca = p.suelta and not self._soltado and lleva >= REPOSO_S
        if toca and 5.0 < v <= SOLTAR_EN * self._v_prueba and self._puede_rodar(z, v, tramos):
            self._soltado = True
            self._pasar(Fase.SUELTA, v)
            return self.palanca.neutro
        return p.freno

    def _suelta(self, z: Visto, v: float, tramos: Sequence[Tramo]) -> float:
        assert self._prueba is not None
        if self._lleva() < SOLTAR_S and self._puede_rodar(z, v, tramos):
            return self.palanca.neutro
        self._pasar(Fase.FRENA, v)
        return self._prueba.freno

    def _acabada(self) -> None:
        assert self._prueba is not None
        self._aprender()
        self._intentos += 1
        buena = not self._estropeada and self._v_prueba >= BASTA * self._meta
        if buena:
            self.buenas.append(Hecha(self._prueba.freno, self._v_prueba, self._soltado))
        if buena or self._intentos >= INTENTOS:
            self.pruebas.pop(0)
            self._intentos = 0
            if not buena:
                self.decir("esta prueba no ha salido en dos intentos: la dejo")
        self._pasar(Fase.ESPERA, 0.0)

    # ------------------------------------------------------------ vigilar

    def _frena_solo(self, bar: float | None) -> bool:
        """Sin freno pedido, el cilindro sube. Al soltar tarda en vaciarse: cuenta desde lo más bajo
        que ha estado."""
        if bar is None or self.fase not in (Fase.ACELERA, Fase.RUEDA, Fase.SUELTA):
            return False
        self._bar_base = bar if self._bar_base is None else min(self._bar_base, bar)
        self._solo = self._solo + 1 if bar > self._bar_base + SE_FRENA_SOLO_BAR else 0
        return self._solo >= 3

    def _decir_una(self, texto: str) -> None:
        if texto != self._dicho:
            self._dicho = texto
            self.decir(texto)
