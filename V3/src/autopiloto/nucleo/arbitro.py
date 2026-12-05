"""Árbitro: elige entre los objetivos con una sola regla, la deceleración necesaria (A1).

arquitectura.md § 3.4. Para cada objetivo::

    a_nec = (v² − v_obj²) / (2 · (d − margen − v · retardo))      (0 si ya va por debajo)

``retardo`` es lo que tarda el freno en responder: ``tiempo_muerto_s + tau_s`` si aún no se está
frenando y ``tau_s`` si ya se frena (con el freno aplicado responde antes, ``fisica.json``). Gana el
objetivo que más pide; como se recalcula en cada ciclo, el relevo entre objetivos sale solo.

Función pura: la histéresis va en ``MemoriaArbitro`` y vuelve con la decisión.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.tipos import Decision, Evaluado, Modo, Objetivo, Propuesta, Seguridad

FACTOR_SOLTAR = 0.5
"""Se deja de frenar cuando lo necesario baja de ``FACTOR_SOLTAR · a_inicio`` (histéresis)."""
V_PARADO_MS = 0.1
"""Por debajo, el tren está parado."""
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


def a_necesaria(v_ms: float, o: Objetivo, retardo_s: float) -> float:
    """Deceleración para ir de ``v_ms`` a ``o.v_obj_ms`` en lo que queda; ``inf`` si no queda."""
    if v_ms <= o.v_obj_ms:
        return 0.0
    d = o.distancia_m - o.margen_m - v_ms * retardo_s
    if d <= 0:
        return math.inf
    return (v_ms**2 - o.v_obj_ms**2) / (2 * d)


def decidir(
    v_ms: float,
    propuestas: Sequence[Propuesta],
    seguridad: Seguridad,
    perfil: PerfilArbitro,
    memoria: MemoriaArbitro,
) -> tuple[Decision, MemoriaArbitro]:
    """La decisión de este ciclo y la memoria para el siguiente."""
    acciones = tuple(a for p in propuestas for a in p.acciones)
    objetivos = [o for p in propuestas for o in p.objetivos]
    if seguridad.frenando:
        quien = ", ".join(sorted(seguridad.activos))
        return Decision(Modo.CEDER, None, f"frena {quien}", acciones=acciones), MemoriaArbitro()

    retardo = perfil.tau_s if memoria.frenando else perfil.tiempo_muerto_s + perfil.tau_s
    evaluados = tuple(
        sorted(
            (Evaluado(o, a_necesaria(v_ms, o, retardo)) for o in objetivos),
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
    if a > perfil.a_max_ms2 * (1 + TOLERANCIA_TECHO):
        motivo = f"no llega con el máximo de servicio: {quien} pide {a:.2f} m/s²"
        return decision(Modo.EMERGENCIA, perfil.a_max_ms2, motivo), MemoriaArbitro(frenando=True)
    umbral = perfil.a_soltar_ms2 if memoria.frenando else perfil.a_inicio_ms2
    if a >= umbral:
        pedida = min(a, perfil.a_max_ms2)
        return decision(Modo.FRENAR, pedida, quien), MemoriaArbitro(frenando=True)
    if a > 0:
        return decision(Modo.VIGILAR, 0.0, quien), MemoriaArbitro()
    return decision(Modo.LIBRE, 0.0, "ningún objetivo pide frenar"), MemoriaArbitro()
