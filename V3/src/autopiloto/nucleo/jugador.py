"""El jugador toma la palanca: detectarlo y cederle la frenada (Fase 5, paso 4).

**Detectar** (contrato 3.2): el mod dice en ``antes`` lo que tenía cada eje al empezar su ciclo,
antes de escribir. Si no es lo que leyó al final del ciclo anterior, alguien la ha movido entre
medias. No cuenta si es la palanca terminando el movimiento que pidió V3 (va hacia lo pedido sin
pasarse): el juego tarda ~0,1 s en mover la palanca de un salto (NOTAS de la M3A). Solo se mira
mientras V3 lleva la palanca (hay ejes pedidos).

**Ceder** (usuario, 2026-12-06: «al acabar la frenada»): desde ahí, V3 no manda (``ceder``: el
mando suelta) mientras siga el objetivo que ganaba cuando el jugador la tomó (misma política y
misma velocidad objetivo) y pida algo. Vuelve cuando ese objetivo ya no pide nada: pasado el
cartel, con el tren por debajo, o tras el embarque en el andén. El siguiente cartel o andén ya es
suyo. Si V3 ya estaba soltando (no pide frenar), no hay frenada que tomar: se le deja la palanca y
ya está. Si al tomarla no había objetivo, vuelve en cuanto el árbitro no pide frenar.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from autopiloto.nucleo.envio import RespuestaOrden
from autopiloto.nucleo.tipos import Decision, Modo

TOLERANCIA = 0.01
"""INFERENCE: más que el ruido de float32 y que la tolerancia del mod al reaplicar (0,005); menos
que un toque de teclado."""


@dataclass(frozen=True, slots=True)
class Tomada:
    """El objetivo que ganaba cuando el jugador tomó la palanca (``None``: no había)."""

    politica: str | None
    v_obj_ms: float | None
    eje: str
    posicion: float


@dataclass(frozen=True, slots=True)
class MemoriaJugador:
    leidos: Mapping[str, float] = field(default_factory=dict[str, float])
    """Lo leído al final del ciclo anterior (``respuesta.leidos``); solo de ese ciclo: tras un
    «suelto» no hay, y la primera orden nueva no se compara con una lectura vieja."""
    pedidos: Mapping[str, float] = field(default_factory=dict[str, float])
    """Lo que V3 pedía el ciclo anterior: la palanca aún puede estar acabando esa orden."""
    tomada: Tomada | None = None
    """Mientras no es ``None``, V3 cede."""


def movida(
    respuesta: RespuestaOrden | None,
    pedidos: Mapping[str, float],
    leidos_previos: Mapping[str, float],
    pedidos_previos: Mapping[str, float] | None = None,
) -> tuple[str, float] | None:
    """El eje que ha movido otro y dónde estaba al empezar el ciclo, o ``None``."""
    if respuesta is None or not pedidos:
        return None
    previos = pedidos_previos or {}
    for eje, antes in respuesta.antes.items():
        previo = leidos_previos.get(eje)
        if antes is None or previo is None or abs(antes - previo) <= TOLERANCIA:
            continue
        mov = antes - previo
        destinos = (x for x in (pedidos.get(eje), previos.get(eje)) if x is not None)
        if any(
            (d - previo) * mov > 0 and abs(mov) <= abs(d - previo) + TOLERANCIA for d in destinos
        ):
            continue  # la palanca acabando lo que pidió V3
        return eje, antes
    return None


def _sigue(tomada: Tomada, decision: Decision) -> bool:
    """¿Sigue la frenada que el jugador tomó?"""
    if tomada.politica is None:
        return decision.modo in (Modo.FRENAR, Modo.EMERGENCIA, Modo.PARADO)
    return any(
        e.objetivo.politica == tomada.politica
        and e.objetivo.v_obj_ms == tomada.v_obj_ms
        and (e.a_nec_ms2 > 0 or e.objetivo.retener)
        for e in decision.evaluados
    )


def ceder_al_jugador(
    decision: Decision,
    respuesta: RespuestaOrden | None,
    pedidos: Mapping[str, float],
    memoria: MemoriaJugador,
) -> tuple[Decision, MemoriaJugador, str]:
    """La decisión de este ciclo (``ceder`` si el jugador lleva la palanca), la memoria y un aviso.

    ``pedidos``: los ejes que V3 pedía hasta este ciclo (``Envio.ejes``). El aviso es ``""`` si no
    cambia nada; si no, ``toma`` o ``devuelve`` con el texto.
    """
    leidos = (
        {} if respuesta is None else {k: v for k, v in respuesta.leidos.items() if v is not None}
    )
    tomada, aviso = memoria.tomada, ""
    m = movida(respuesta, pedidos, memoria.leidos, memoria.pedidos) if tomada is None else None
    if m is not None and decision.modo in (Modo.LIBRE, Modo.VIGILAR):
        # V3 la llevaba al neutro para devolverla: suya desde ya, sin ceder ninguna frenada.
        cedida = replace(
            decision, modo=Modo.CEDER, a_pedida_ms2=None, motivo="el jugador coge la palanca suelta"
        )
        return cedida, MemoriaJugador(leidos, dict(pedidos)), ""
    if m is not None:
        g = decision.ganador
        tomada = Tomada(
            None if g is None else g.objetivo.politica,
            None if g is None else g.objetivo.v_obj_ms,
            *m,
        )
        aviso = f"toma: el jugador ha movido la palanca ({m[0]} {m[1]:.2f})"
    elif tomada is not None and not _sigue(tomada, decision):
        que = f" ({tomada.politica})" if tomada.politica else ""
        tomada, aviso = None, f"devuelve: acabada la frenada del jugador{que}, V3 vuelve a mandar"
    if tomada is None:
        return decision, MemoriaJugador(leidos, dict(pedidos)), aviso
    quien = tomada.politica or "frenada"
    cedida = replace(
        decision,
        modo=Modo.CEDER,
        a_pedida_ms2=None,
        motivo=f"el jugador lleva la palanca ({quien}; antes: {decision.motivo})",
    )
    return cedida, MemoriaJugador(leidos, dict(pedidos), tomada), aviso
