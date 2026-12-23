"""Tipos del núcleo: lo que proponen las políticas, lo que decide el árbitro y lo que sale al mando.

arquitectura.md § 4. Todos inmutables. Unidades SI; una **deceleración es positiva** al frenar.

Nada supone un solo freno ni un solo sistema de seguridad (usuario, 2026-12-05; arquitectura.md
§ 6): el árbitro pide deceleración y la familia de mando la reparte entre los ejes del tren;
``Seguridad`` lleva varios sistemas a la vez; una política puede pedir, además de objetivos,
acciones (reconocer un aviso).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum


@dataclass(frozen=True, slots=True)
class Objetivo:
    """Lo que una política quiere: ir a ``v_obj_ms`` cuando falten ``distancia_m``."""

    politica: str
    v_obj_ms: float
    distancia_m: float
    """Desde la cabeza del tren hasta el punto donde hay que ir ya a ``v_obj_ms``."""
    margen_m: float = 0.0
    """Se queda antes del punto (márgenes del servicio)."""
    motivo: str = ""
    retener: bool = False
    """Parado aquí, no salir (andén hasta la regla de salida; señal en rojo)."""
    reserva_m: float = 0.0
    """Del margen, lo que no se cede aunque ya no quepa entero (el semáforo en rojo, 0014)."""
    holgura_ms: float = 0.0
    """Lo que se puede llegar por encima de ``v_obj_ms`` sin fallo (el cartel ya pide un margen bajo
    el límite). Con el margen, decide si hay ``emergencia`` (``arbitro.a_necesaria``)."""
    a_ms2: float | None = None
    """Pide esta deceleración hasta ``v_obj_ms``, sin punto donde llegar (el plazo del ATC).
    Con ella ``distancia_m`` solo informa."""
    mantener: bool = False
    """Solo cuenta si V3 ya está frenando: alarga la frenada, no la empieza (histéresis)."""


@dataclass(frozen=True, slots=True)
class Accion:
    """Algo que no es mover un eje de freno: pulsar un botón, reconocer un aviso (A3).

    La v1 no tiene ninguna; el tipo existe para que AWS, PZB o las puertas no cambien el núcleo.
    """

    tipo: str
    """``pulsar`` por ahora."""
    mando: str
    """Nombre del eje en ``config.mandos`` del tren."""
    motivo: str = ""


@dataclass(frozen=True, slots=True)
class Propuesta:
    """Lo que devuelve una política en un ciclo."""

    politica: str
    objetivos: tuple[Objetivo, ...] = ()
    acciones: tuple[Accion, ...] = ()
    nota: str = ""
    """Por qué no propone nada, si es el caso (falta un dato…): va a la traza."""


@dataclass(frozen=True, slots=True)
class Seguridad:
    """Sistemas de seguridad del tren o de la ruta que están **frenando solos** ahora.

    Los que limitan o piden reconocer no van aquí: son políticas (arquitectura.md § 6).
    """

    activos: frozenset[str] = frozenset()

    @property
    def frenando(self) -> bool:
        return bool(self.activos)


class Modo(StrEnum):
    """arquitectura.md § 3.4."""

    LIBRE = "libre"
    """Nadie pide nada: soltar freno."""
    VIGILAR = "vigilar"
    """Hay objetivos, pero aún no hace falta frenar."""
    FRENAR = "frenar"
    PARADO = "parado"
    """Retener el tren parado (andén, señal)."""
    CEDER = "ceder"
    """Un sistema de seguridad frena: no se manda nada."""
    EMERGENCIA = "emergencia"
    """No se llega ni con el máximo de servicio: máximo de servicio y fallo de planificación."""
    SIN_DATOS = "sin_datos"
    """Falta la velocidad: no se manda nada (el mod deja la última orden) y la traza lo dice."""
    PAUSA = "pausa"
    """El juego está en pausa (``EstadoMundo.pausa``): no se decide nada; la orden sigue igual."""


@dataclass(frozen=True, slots=True)
class Evaluado:
    """Un objetivo con la deceleración que necesita, calculada por el árbitro."""

    objetivo: Objetivo
    a_nec_ms2: float
    a_limite_ms2: float = 0.0
    """La del límite real (``v_obj + holgura`` en el punto, sin margen): decide la emergencia."""
    """``inf`` si ya se ha llegado al objetivo (el margen es blando: ``arbitro.a_necesaria``)."""


@dataclass(frozen=True, slots=True)
class Decision:
    modo: Modo
    a_pedida_ms2: float | None
    """``None`` en ``ceder``: no se manda nada."""
    motivo: str
    ganador: Evaluado | None = None
    evaluados: tuple[Evaluado, ...] = ()
    acciones: tuple[Accion, ...] = ()


@dataclass(frozen=True, slots=True)
class Orden:
    """Lo que sale hacia el mod: posición de cada eje y acciones (contrato § 7)."""

    id: int = 0
    """Lo pone ``nucleo.paso()`` (contrato § 7): sube solo si cambia lo pedido o se reenvía."""
    ejes: Mapping[str, float] = field(default_factory=dict[str, float])
    acciones: tuple[Accion, ...] = ()
