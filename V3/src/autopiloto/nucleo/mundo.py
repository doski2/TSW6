"""Mundo: ``Medidas`` + memoria → ``EstadoMundo`` (arquitectura.md § 3.2).

Junta las medidas y añade lo que necesita memoria o reglas del tren:

- **Deceleración filtrada** (la del HUD tiene ruido), positiva al frenar.
- **Distancia a la parada** según 0006: ``dist_parada_m`` desde lejos; cerca, la de la cabeza.
  Al parar, el juego deja de dar la distancia y ``parar_aqui`` (por debajo de ~0,1 m/s; NOTAS de la
  M3A, Fase 5 paso 1): despacio y sin ellas, se sigue con la última vista menos lo que avanza el
  tren (``fuente`` ``estimada``), para que el andén pueda retener hasta el embarque.
- **Seguridad**: las reglas de ``tren.json`` → ``seguridad`` dicen qué sistemas están frenando
  solos (0005 I.5). Puede haber varios a la vez.
- **ATC** (velocidad que permite la cabina): si el tren la excede y cuánto lleva así, si el tren
  tiene los campos ``atc_limite_ms`` y ``atc_exceso``.
- **Carteles por delante** (R-16, 0013): la lista del HUD, puesta a la distancia de ahora con el
  cartel siguiente del juego. El juego pierde a veces uno unos segundos (captura 20261220T163049Z:
  8 s): se recuerda, descontando lo que avanza el tren, hasta ``RECUERDO_CARTEL_S``.
- **Cartel quieto**: a veces el juego da un cartel siguiente a una distancia que no cambia aunque el
  tren avance (sesión 20261220T165348Z: 45 mph a 203 m durante 3,4 km, y V3 frenó por él). No es de
  fiar: el siguiente sale entonces de la lista del HUD, o no hay ninguno.
- **Semáforo en rojo**: el primero por delante (``nucleo/rojo.py``, 0014).
- **Patinaje**: con poca adherencia (nieve, sesión 20261220T222054Z: 0,01) las ruedas se bloquean al
  frenar y la velocidad del juego, que es la de la rueda, cae a 0 con el tren a 37 mph. V3 creía
  que estaba parado, soltaba el freno y frenaba el ATC del juego. Si la de la caja
  (``velocidad_caja_ms``) va más de ``PATINA_MS`` por encima, se usa la de la caja (y la aceleración
  sale de ella) y ``EstadoTren.patina`` lo dice: el mando afloja (``mando/curva``).
- **Límite absurdo**: a veces el juego da ~1e25 m/s unos segundos (sesión 20261220T214531Z); se
  sigue con el último de fiar.
- **Motor**: cuánto le falta para dejar de empujar si se quita la tracción (``nucleo/motor.py``).
- **Calidad**: qué falta de lo que usa el núcleo.
- **Pausa**: con el juego en pausa el mod sigue leyendo, pero la física se congela (idéntica
  hasta el último decimal) y la hora del juego no avanza (sesiones de la M3A del 2026-12-06: cuatro
  pausas, de 25 s a 104 s, ningún falso positivo). Hace falta la hora: los datos sintéticos (tests,
  simulador, logs de V2) repiten la física sin pausa. En pausa no se integra el recorrido ni se
  filtra la deceleración, y ``paso`` no decide nada nuevo (``Modo.PAUSA``).
"""

import dataclasses
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.medidas import CartelVisto, Medidas
from autopiloto.nucleo.motor import PerfilMotor, seguir_motor
from autopiloto.nucleo.rojo import MemoriaRojo, seguir_rojo
from autopiloto.nucleo.tipos import Seguridad

TAU_FILTRO_S = 0.5
"""Filtro de primer orden de la deceleración: quita el ruido del HUD sin retrasarla mucho."""
CERCA_PARADA_M = 150.0
"""Por debajo se usa la distancia desde la cabeza. Medido (sesiones 11–13 de la M3A): a menos de
200 m las dos se diferencian siempre en lo mismo (``centro_a_cabeza_m``); más lejos, la de la cabeza
se desvía en las curvas (hasta 2 m a 300, decenas a partir de 500)."""
V_ESTIMAR_PARADA_MS = 1.0
"""INFERENCE: por debajo, si el juego quita la distancia a la parada, se estima desde la última
vista. Por encima (el tren ha arrancado) se olvida la parada."""
CICLOS_PAUSA = 3
"""Con el tren en marcha, estos ciclos seguidos con la física idéntica ya son pausa, sin esperar a
la hora (la parada ``estimada`` no avanza de más). En el juego, en marcha y sin pausa, no se repite
nunca ni una vez (sesiones de la M3A del 2026-12-06)."""
V_PAUSA_MS = 0.05
"""Por debajo el tren está parado y su física se repite también sin pausa: solo vale la hora."""
HORA_PAUSA_S = 1.5
"""La hora del juego (``hora``, al segundo) sin cambiar durante esto (reloj del mod), con la física
quieta, es pausa. Sin pausa cambia cada segundo (con los ciclos de 0,1–0,3 s, cada ≤ 1,3 s)."""
RECUERDO_CARTEL_S = 10.0
"""INFERENCE (un solo caso medido, 8 s): más tiempo sería frenar por un cartel que ya no está en la
ruta (cambio de vía)."""
MISMO_CARTEL_M = 30.0
"""Dos carteles de la misma velocidad a menos de esto son el mismo (la lista llega hasta 0,2 s
tarde: unos 9 m a 100 mph). Más cerca que esto tampoco se recuerda: ya se está pasando."""
MISMA_V_MS = 0.05
CARTEL_QUIETO_M = 10.0
"""Avanzar esto sin que cambie ni un decimal la distancia al cartel siguiente es que está quieta. En
la sesión 20261220T165348Z, fuera del cartel falso, no se repitió nunca con el tren en marcha."""
PATINA_MS = 1.0
"""La rueda más lenta que la caja en esto es patinaje. Sin patinar van iguales al decimal (sesión
20261220T222054Z: 0,0 de diferencia fuera de los cuatro patinazos, de 5 a 37 mph dentro)."""
LIMITE_ABSURDO_MS = 150.0
"""Más que esto (335 mph) no es un límite: el juego da ~1e25 unos segundos al cargar."""
TOLERANCIA_REGLA = 0.01
TOLERANCIA_MANDO = 0.01

USA_EL_NUCLEO = ("velocidad_ms", "aceleracion_ms2", "limite_ms", "mando_freno")
"""Sin estos no hay mundo útil: la calidad los nombra si faltan."""


@dataclass(frozen=True, slots=True)
class EstadoTren:
    v_ms: float | None
    decel_ms2: float | None
    """Filtrada, positiva al frenar."""
    mando_freno: float | None
    masa_kg: float | None
    longitud_m: float | None
    patina: bool = False
    """Las ruedas patinan: ``v_ms`` es la de la caja (ver el docstring del módulo)."""
    motor_s: float = 0.0
    """Lo que tarda el motor en dejar de empujar si se quita ya la tracción (0: no empuja)."""


@dataclass(frozen=True, slots=True)
class Via:
    limite_ms: float | None
    limite_siguiente_ms: float | None
    """El del juego; si está quieto (docstring del módulo), el primero de la lista del HUD."""
    dist_limite_m: float | None
    pendiente_pct: float | None
    senal_roja: bool | None
    dist_senal_m: float | None
    carteles: tuple[CartelVisto, ...] = ()
    """Los próximos cambios de límite, de cerca a lejos (incluye el siguiente)."""
    dist_rojo_m: float | None = None
    """Al primer semáforo en rojo, sea el siguiente o no (``nucleo/rojo.py``)."""


@dataclass(frozen=True, slots=True)
class Parada:
    dist_m: float | None
    """La que se usa para frenar: ``fuente`` dice cuál es."""
    fuente: str | None
    """``cabeza`` (cerca), ``lejos`` (``DistanciaParada``, centro del primer coche) o ``estimada``
    (el juego la ha quitado al parar: la última vista menos lo avanzado)."""
    parar_aqui: bool | None
    embarque_ok: bool | None
    estacion: str | None


@dataclass(frozen=True, slots=True)
class Atc:
    """La velocidad que permite la cabina (señal de cabina) y si el sistema dice que se excede."""

    limite_ms: float
    exceso: bool
    """Con la histéresis del juego (M3A: entra a +1 mph y sale a −1 mph)."""
    exceso_s: float
    """Cuánto lleva en exceso; en pausa no corre."""


@dataclass(frozen=True, slots=True)
class Calidad:
    faltan: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class EstadoMundo:
    t_s: float
    tren: EstadoTren
    via: Via
    parada: Parada
    seguridad: Seguridad
    calidad: Calidad
    medidas: Medidas
    """Para las políticas que necesitan algo más (``medidas.valor(nombre)``)."""
    pausa: bool = False
    """El juego está en pausa (ver el docstring del módulo)."""
    atc: Atc | None = None


@dataclass(frozen=True, slots=True)
class ReglaSeguridad:
    """``tren.json`` → ``seguridad[i]``: el sistema frena cuando ``campo`` vale ``igual``.

    ``respaldo``: la regla que vale si ``campo`` no llega.

    ``sin_mando``: solo cuenta si el mando de freno no lo explica (no está a fondo ni más allá: en
    la M3A, por debajo de 0,27 está la emergencia, y con el tren apagado la palanca va a 0).
    """

    sistema: str
    campo: str
    igual: float | bool
    sin_mando: bool = False
    respaldo: "ReglaSeguridad | None" = None

    def frena(self, m: Medidas, fondo: float | None, neutro: float | None = None) -> bool:
        v = m.valor(self.campo)
        if v is None and self.respaldo is not None:
            return self.respaldo.frena(m, fondo, neutro)
        if isinstance(self.igual, bool):
            return v is self.igual
        if not isinstance(v, float | int) or isinstance(v, bool):
            return False
        if abs(float(v) - self.igual) > TOLERANCIA_REGLA:
            return False
        if self.sin_mando and m.mando_freno is not None and fondo is not None:
            # Con el neutro se sabe hacia qué lado se frena; sin él, solo vale el fondo justo.
            if neutro is None:
                return abs(m.mando_freno - fondo) > TOLERANCIA_MANDO
            falta = m.mando_freno - fondo if fondo < neutro else fondo - m.mando_freno
            return falta > TOLERANCIA_MANDO
        return True


@dataclass(frozen=True, slots=True)
class PerfilMundo:
    reglas: tuple[ReglaSeguridad, ...] = ()
    fondo: float | None = None
    """Posición del mando a fondo (``tren.json``), para ``sin_mando``."""
    neutro: float | None = None
    """Posición sin freno: dice hacia qué lado está el freno."""
    centro_a_cabeza_m: float = 0.0
    """``tren.json`` → ``parada``: lo que ``dist_parada_m`` mide de más que desde la cabeza."""
    motor: PerfilMotor | None = None

    @staticmethod
    def de_config(config: ConfigResuelta) -> "PerfilMundo":
        reglas: list[ReglaSeguridad] = []
        seguridad = config.valor("tren.seguridad") if config.tiene("tren.seguridad") else ()
        for x in cast("Sequence[object]", seguridad):
            s = _mapa(x)
            reglas.append(_regla(str(s["sistema"]), _mapa(s.get("detectar"))))
        clave = "tren.parada.centro_a_cabeza_m"
        centro = config.numero(clave) if config.tiene(clave) else 0.0
        motor = PerfilMotor.de_config(config)
        if not config.tiene("tren.mandos"):
            return PerfilMundo(tuple(reglas), centro_a_cabeza_m=centro, motor=motor)
        fondo = config.numero("tren.mandos.freno.fondo")
        neutro = config.numero("tren.mandos.freno.neutro")
        return PerfilMundo(tuple(reglas), fondo, neutro, centro, motor)


@dataclass(frozen=True, slots=True)
class ParadaVista:
    """La última parada vista con ``parar_aqui``: distancia (o la estimada) y estación."""

    dist_m: float
    estacion: str | None


@dataclass(frozen=True, slots=True)
class CartelJuego:
    """El cartel siguiente tal cual lo da el juego y lo avanzado sin que cambie su distancia."""

    v_ms: float
    dist_m: float
    avanzado_m: float = 0.0

    @property
    def quieto(self) -> bool:
        return self.avanzado_m > CARTEL_QUIETO_M


@dataclass(frozen=True, slots=True)
class MemoriaMundo:
    t_s: float | None = None
    decel_ms2: float | None = None
    parada: ParadaVista | None = None
    fisica: tuple[float | None, float | None] | None = None
    """Velocidad y aceleración del ciclo anterior, tal cual (para la pausa)."""
    repetidos: int = 0
    """Ciclos seguidos con la física idéntica a la del anterior."""
    hora: str | None = None
    t_hora_s: float | None = None
    """Cuándo (reloj del mod) cambió la hora del juego por última vez."""
    exceso_s: float = 0.0
    """Cuánto lleva el tren por encima de lo que permite el ATC."""
    carteles: tuple[tuple[CartelVisto, float], ...] = ()
    """Cada cartel por delante y cuándo se vio en la lista por última vez."""
    cartel_juego: CartelJuego | None = None
    rojo: MemoriaRojo | None = None
    caja_ms: float | None = None
    """La velocidad de la caja del ciclo anterior (la aceleración al patinar)."""
    limite_ms: float | None = None
    """El último límite de fiar (``LIMITE_ABSURDO_MS``)."""
    motor: float | None = None
    """La parte de la tracción que lleva el motor (0–1)."""


@dataclass(frozen=True, slots=True)
class Pausa:
    """Lo que la memoria del mundo guarda para ver la pausa."""

    pausa: bool
    fisica: tuple[float | None, float | None]
    repetidos: int
    hora: str | None
    t_hora_s: float | None


def ver_pausa(m: Medidas, memoria: MemoriaMundo) -> Pausa:
    """¿Está el juego en pausa? Ver el docstring del módulo.

    Hace falta la hora del juego y la física quieta (velocidad y aceleración idénticas a las del
    ciclo anterior). Con eso, la hora sin cambiar ``HORA_PAUSA_S`` (en marcha o parado) o, en
    marcha, ``CICLOS_PAUSA`` ciclos idénticos.
    """
    fisica = (m.velocidad_ms, m.aceleracion_ms2)
    quieta = memoria.fisica is not None and fisica == memoria.fisica and m.velocidad_ms is not None
    repetidos = memoria.repetidos + 1 if quieta else 0
    h = m.valor("hora")
    hora = h if isinstance(h, str) else None
    t_hora = memoria.t_hora_s
    if hora is None or hora != memoria.hora or t_hora is None:
        t_hora = m.t_s
    v = m.velocidad_ms
    congelada = repetidos >= CICLOS_PAUSA - 1 and v is not None and abs(v) > V_PAUSA_MS
    hora_quieta = m.t_s - t_hora >= HORA_PAUSA_S
    pausa = quieta and hora is not None and (hora_quieta or congelada)
    return Pausa(pausa, fisica, repetidos, hora, t_hora)


def seguir_parada(
    m: Medidas, dt_s: float | None, vista: ParadaVista | None, centro_a_cabeza_m: float = 0.0
) -> tuple[Parada, ParadaVista | None]:
    """La parada de este ciclo y la que se recuerda (ver el docstring del módulo)."""
    dist, fuente = elegir_distancia(m, centro_a_cabeza_m)
    actual = Parada(dist, fuente, m.parar_aqui, m.embarque_ok, m.estacion)
    v = m.velocidad_ms
    if dist is not None:
        nueva = ParadaVista(dist, m.estacion) if m.parar_aqui is True else None
        return actual, nueva
    if vista is None or m.parar_aqui is False or m.embarque_ok is True:
        return actual, None  # con el embarque hecho no se retiene: no frenar al arrancar
    if v is None:
        return actual, vista  # sin velocidad no se estima, pero no se olvida
    if abs(v) >= V_ESTIMAR_PARADA_MS:
        return actual, None
    avance = abs(v) * dt_s if dt_s is not None and dt_s > 0 else 0.0
    nueva = ParadaVista(vista.dist_m - avance, vista.estacion)
    estacion = m.estacion if m.estacion is not None else vista.estacion
    return Parada(nueva.dist_m, "estimada", True, m.embarque_ok, estacion), nueva


def sin_patinaje(
    m: Medidas, caja_previa: float | None, dt_s: float | None
) -> tuple[Medidas, bool, float | None]:
    """Medidas con la velocidad de la caja si las ruedas patinan; si patinan; la caja de ahora."""
    caja = m.valor("velocidad_caja_ms")
    if not isinstance(caja, float) or not math.isfinite(caja):
        return m, False, None
    rueda = m.velocidad_ms
    if rueda is None or abs(caja) - abs(rueda) <= PATINA_MS:
        return m, False, caja
    a = None
    if caja_previa is not None and dt_s is not None and dt_s > 0:
        a = (caja - caja_previa) / dt_s
    return dataclasses.replace(m, velocidad_ms=caja, aceleracion_ms2=a), True, caja


def limite_de_fiar(m: Medidas, previo: float | None) -> tuple[Medidas, float | None]:
    """Sin el límite absurdo (``LIMITE_ABSURDO_MS``): el último de fiar, si lo hubo.

    Si no lo hubo, tal cual: medir va despacio sin límite leído, y el núcleo no frena por él.
    """
    lim = m.limite_ms
    if lim is None or (math.isfinite(lim) and lim <= LIMITE_ABSURDO_MS):
        return m, lim
    if previo is None:
        return m, None
    return dataclasses.replace(m, limite_ms=previo), previo


def filtrar(previo: float | None, nuevo: float | None, dt_s: float | None) -> float | None:
    """Primer orden con ``TAU_FILTRO_S``; sin dato nuevo se queda el anterior."""
    if nuevo is None:
        return previo
    if previo is None or dt_s is None or dt_s <= 0:
        return nuevo
    alfa = dt_s / (TAU_FILTRO_S + dt_s)
    return previo + alfa * (nuevo - previo)


def elegir_distancia(m: Medidas, centro_a_cabeza_m: float = 0.0) -> tuple[float | None, str | None]:
    """0006: desde lejos ``dist_parada_m``; cerca, la de la cabeza si está.

    A la de lejos se le quita ``centro_a_cabeza_m``: sin ello, al cambiar de una a otra faltaban de
    golpe 12,75 m y V3 pedía un 10 % más de freno en cada parada (sesiones 11–13).
    """
    lejos, cabeza = m.dist_parada_m, m.dist_parada_cabeza_m
    if cabeza is not None and (lejos is None or lejos <= CERCA_PARADA_M):
        return cabeza, "cabeza"
    if lejos is not None:
        return lejos - centro_a_cabeza_m, "lejos"
    return None, None


def ver_atc(m: Medidas, dt_s: float | None, exceso_previo_s: float) -> tuple[Atc | None, float]:
    """El ATC de este ciclo y lo que se recuerda: cuánto lleva en exceso."""
    limite, exceso = m.valor("atc_limite_ms"), m.valor("atc_exceso")
    if not isinstance(limite, float) or limite <= 0 or not isinstance(exceso, bool):
        return None, 0.0
    # El primer ciclo en exceso cuenta: pudo empezar justo después del anterior.
    s = exceso_previo_s + max(dt_s or 0.0, 0.0) if exceso else 0.0
    return Atc(limite, exceso, s), s


def seguir_cartel_juego(
    m: Medidas, dt_s: float | None, previo: CartelJuego | None
) -> CartelJuego | None:
    """El cartel siguiente del juego; ``quieto`` si su distancia no cambia al avanzar el tren."""
    v, dist = m.limite_siguiente_ms, m.dist_limite_m
    if v is None or dist is None:
        return None
    if previo is None or v != previo.v_ms or dist != previo.dist_m:
        return CartelJuego(v, dist)
    avance = abs(m.velocidad_ms or 0.0) * max(dt_s or 0.0, 0.0)
    return CartelJuego(v, dist, previo.avanzado_m + avance)


def seguir_carteles(
    m: Medidas,
    dt_s: float | None,
    vistos: tuple[tuple[CartelVisto, float], ...],
    juego: CartelJuego | None,
) -> tuple[tuple[CartelVisto, float], ...]:
    """Los carteles por delante de este ciclo y cuándo se vieron (ver el docstring del módulo)."""
    lista = m.carteles or ()
    if juego is not None and not juego.quieto:
        sig, dist = juego.v_ms, juego.dist_m
        # La lista se copió hace un momento; la distancia del cartel siguiente es de ahora.
        mismo = next((c for c in lista if abs(c.v_ms - sig) < MISMA_V_MS), None)
        if mismo is not None and abs(mismo.dist_m - dist) <= MISMO_CARTEL_M:
            falta = dist - mismo.dist_m
            lista = tuple(CartelVisto(c.v_ms, c.dist_m + falta) for c in lista)
    avance = abs(m.velocidad_ms or 0.0) * max(dt_s or 0.0, 0.0)
    ahora = [(c, m.t_s) for c in lista if c.dist_m > 0]
    for c, t in vistos:
        d = c.dist_m - avance
        esta = any(
            abs(n.v_ms - c.v_ms) < MISMA_V_MS and abs(n.dist_m - d) <= MISMO_CARTEL_M for n in lista
        )
        if not esta and d > MISMO_CARTEL_M and m.t_s - t <= RECUERDO_CARTEL_S:
            ahora.append((CartelVisto(c.v_ms, d), t))
    return tuple(sorted(ahora, key=lambda x: x[0].dist_m))


def actualizar(
    m: Medidas, memoria: MemoriaMundo, perfil: PerfilMundo
) -> tuple[EstadoMundo, MemoriaMundo]:
    p = ver_pausa(m, memoria)
    dt = None if memoria.t_s is None else m.t_s - memoria.t_s
    if p.pausa:
        dt = 0.0  # el tren no avanza ni cambia su deceleración
    m, patina, caja = sin_patinaje(m, memoria.caja_ms, dt)
    m, limite = limite_de_fiar(m, memoria.limite_ms)
    crudo = None if m.aceleracion_ms2 is None else -m.aceleracion_ms2
    decel = memoria.decel_ms2 if p.pausa else filtrar(memoria.decel_ms2, crudo, dt)
    parada, vista = seguir_parada(m, dt, memoria.parada, perfil.centro_a_cabeza_m)
    motor = seguir_motor(m.mando_freno, memoria.motor, dt, perfil.motor)
    motor_s = 0.0 if perfil.motor is None else motor * perfil.motor.corte_s
    atc, exceso_s = ver_atc(m, dt, memoria.exceso_s)
    juego = seguir_cartel_juego(m, dt, memoria.cartel_juego)
    carteles = seguir_carteles(m, dt, memoria.carteles, juego)
    siguiente, dist_siguiente = m.limite_siguiente_ms, m.dist_limite_m
    if juego is not None and juego.quieto:
        primero = carteles[0][0] if carteles else None
        siguiente = None if primero is None else primero.v_ms
        dist_siguiente = None if primero is None else primero.dist_m
    avance = abs(m.velocidad_ms or 0.0) * max(dt or 0.0, 0.0)
    rojo = seguir_rojo(m, avance, memoria.rojo or MemoriaRojo())
    activos = frozenset(r.sistema for r in perfil.reglas if r.frena(m, perfil.fondo, perfil.neutro))
    faltan = frozenset(n for n in USA_EL_NUCLEO if _falta(m.valor(n)))
    mundo = EstadoMundo(
        t_s=m.t_s,
        tren=EstadoTren(
            m.velocidad_ms, decel, m.mando_freno, m.masa_kg, m.longitud_m, patina, motor_s
        ),
        via=Via(
            m.limite_ms,
            siguiente,
            dist_siguiente,
            m.pendiente_pct,
            m.senal_roja,
            m.dist_senal_m,
            tuple(c for c, _ in carteles),
            rojo.rojo_m,
        ),
        parada=parada,
        seguridad=Seguridad(activos),
        calidad=Calidad(faltan),
        medidas=m,
        pausa=p.pausa,
        atc=atc,
    )
    recuerda = MemoriaMundo(
        m.t_s,
        decel,
        vista,
        p.fisica,
        p.repetidos,
        p.hora,
        p.t_hora_s,
        exceso_s,
        carteles,
        juego,
        rojo,
        caja,
        limite,
        motor,
    )
    return mundo, recuerda


def _regla(sistema: str, d: Mapping[str, object]) -> ReglaSeguridad:
    igual, respaldo = d["igual"], d.get("respaldo")
    return ReglaSeguridad(
        sistema=sistema,
        campo=str(d["campo"]),
        igual=igual if isinstance(igual, bool) else float(cast("float", igual)),
        sin_mando=d.get("sin_mando") is True,
        respaldo=None if respaldo is None else _regla(sistema, _mapa(respaldo)),
    )


def _mapa(x: object) -> Mapping[str, object]:
    """Un objeto de la config resuelta (congelado) como mapping; vacío si no lo es."""
    return cast("Mapping[str, object]", x) if isinstance(x, Mapping) else {}


def _falta(v: object) -> bool:
    return v is None or (isinstance(v, float) and not math.isfinite(v))


def campos_de(config: ConfigResuelta) -> Mapping[str, object]:
    """``campos.json`` resuelto (genérico → canónico) para ``normalizar``."""
    return cast("Mapping[str, object]", config.valor("campos"))
