"""Lo que enseña el panel (0007 § Enmienda): una foto del agente, solo de lectura.

Versión ``VERSION`` (2: todo en una pantalla, sesión 19; 3: los carteles de detrás, 0013).
La 1 está en la etiqueta git ``panel-v1``.

El hilo del agente la actualiza en cada ciclo (``ciclo``); el del servidor la lee (``foto``). Las
dos cosas pasan con el candado puesto y la foto sale copiada y lista para JSON: el servidor no toca
nada del agente. Si el panel falla, el agente sigue (``Agente._al_panel`` lo apaga y avisa).

Qué lleva:

- **Ahora**: los datos con unidades, lo que decide el agente y por qué (modo, motivo, objetivo y la
  deceleración que necesita), dónde empezaría a frenar, la palanca leída y la pedida, lo que falla.
- **Seguridades según el tren**: el ATC solo si ``tren.json`` tiene ``atc``; los sistemas de
  ``tren.json`` → ``seguridad``, cada uno con si está frenando.
- **Avisos**: solo lo que pide actuar al jugador (``AVISOS``: por nombre genérico, así sale en
  cualquier tren cuyo ``campos.json`` tenga el campo), un sistema que frena solo y la orden perdida.
- **Frenada**: desde que empieza a frenar hasta que suelta, un punto por ciclo frente a lo
  recorrido (velocidad, velocidad objetivo, deceleración medida y pedida, palanca). Se queda la
  última hasta que empieza otra.
- **Paradas** con su error y los **eventos** del log de conducción.

La comparación entre sesiones no está aquí: la hace ``sesiones.py`` con los logs de la carpeta
``carpeta_logs()``, cuando la página la pide.
"""

import threading
import time
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.medidas import ASPECTO_PARADA
from autopiloto.nucleo.tipos import Evaluado, Modo
from autopiloto.nucleo.traza import Traza, a_json

VERSION = "6"
"""La del panel (página y foto). Cambiarla al cambiar lo que se enseña."""
MAX_PUNTOS = 3000
"""Unos 5 minutos de frenada a 10 Hz."""
MAX_EVENTOS = 40
MISMO_SEMAFORO_M = 30.0
"""El siguiente (del juego) y el de la lista son el mismo a menos de esto (la lista llega tarde)."""
MAX_PARADAS = 60

DATOS = (
    "velocidad_ms",
    "aceleracion_ms2",
    "limite_ms",
    "limite_siguiente_ms",
    "dist_limite_m",
    "aspecto_senal",
    "dist_senal_m",
    "dist_parada_m",
    "dist_parada_cabeza_m",
    "parar_aqui",
    "embarque_ok",
    "estacion",
    "mando_freno",
    "pendiente_pct",
)
"""Los datos del juego que se enseñan (nombres genéricos de ``campos.json``)."""

AVISOS = (
    ("cabina_pide_reconocer", "Pulsa Acknowledge: la cabina pide reconocer"),
    ("acses_exceso", "ACSES: exceso de velocidad"),
    ("hombre_muerto_aviso", "Hombre muerto: pulsa el pedal o el botón"),
)
"""Campo genérico verdadero → aviso que parpadea. Sale en los trenes que tienen el campo (la M3A,
el hombre muerto todavía no: falta encontrar el campo que dice que suena)."""

FRENANDO = (Modo.FRENAR, Modo.EMERGENCIA)
"""Una frenada empieza al entrar en uno de estos."""
SIGUE = (Modo.FRENAR, Modo.EMERGENCIA, Modo.PARADO, Modo.CEDER, Modo.PAUSA)
"""Y sigue mientras el modo sea uno de estos (``ceder``: la lleva el jugador o la seguridad;
``pausa``: el juego se ha parado a media frenada)."""


@dataclass(frozen=True, slots=True)
class PerfilPanel:
    """De la configuración, lo que el panel necesita para explicar la decisión."""

    a_inicio_ms2: float | None = None
    retardo_s: float = 0.0
    margen_zona_ms: float = 0.0
    atc: bool = False
    para_en_rojo: bool = False
    sistemas: tuple[str, ...] = ()
    neutro: float | None = None
    fondo: float | None = None
    """Del mando de freno (``tren.mandos.freno``): la barra de la palanca va de uno a otro."""

    @staticmethod
    def de_config(config: ConfigResuelta) -> "PerfilPanel":
        def numero(clave: str, defecto: float | None) -> float | None:
            return config.numero(clave) if config.tiene(clave) else defecto

        retardo = (numero("fisica.tiempo_muerto_s", 0.0) or 0.0) + (
            numero("fisica.tau_s", 0.0) or 0.0
        )
        reglas = config.valor("tren.seguridad") if config.tiene("tren.seguridad") else ()
        # la configuración resuelta congela las listas en tuplas y los objetos en mappings
        sistemas = tuple(
            str(cast("Mapping[str, object]", r)["sistema"])
            for r in (
                cast("tuple[object, ...]", reglas) if isinstance(reglas, tuple | list) else ()
            )
            if isinstance(r, Mapping) and "sistema" in r
        )
        return PerfilPanel(
            a_inicio_ms2=numero("fisica.decel_confort_juego_ms2", None),
            retardo_s=retardo,
            margen_zona_ms=numero("frenado.margen_zona_ms", 0.0) or 0.0,
            atc=config.tiene("tren.atc"),
            para_en_rojo=config.tiene("frenado.para_en_rojo")
            and config.valor("frenado.para_en_rojo") is True,
            sistemas=sistemas,
            neutro=numero("tren.mandos.freno.neutro", None),
            fondo=numero("tren.mandos.freno.fondo", None),
        )


class EstadoPanel:
    def __init__(self, reloj: Callable[[], float] = time.monotonic) -> None:
        self._candado = threading.Lock()
        self._reloj = reloj
        self._logs: Path | None = None
        self._vaciar()

    def _vaciar(self) -> None:
        self._sesion: dict[str, object] | None = None
        self._perfil = PerfilPanel()
        self._modo_agente = ""
        self._ahora: dict[str, object] | None = None
        self._t_ultimo: float | None = None
        self._frenada: dict[str, object] | None = None
        self._puntos: list[dict[str, object]] = []
        self._recorrido_m = 0.0
        self._t_s: float | None = None
        self._eventos: deque[dict[str, object]] = deque(maxlen=MAX_EVENTOS)
        self._paradas: deque[dict[str, object]] = deque(maxlen=MAX_PARADAS)

    # ---------------------------------------------------------------- desde el agente

    def empezar(
        self,
        cabecera: Mapping[str, object],
        config: ConfigResuelta,
        campos: Mapping[str, object],
        modo_agente: str,
        logs: Path | None = None,
    ) -> None:
        """Un tren nuevo (``saludo``): se olvida lo de antes. ``logs``: su carpeta de logs.

        ``campos`` ya no se enseña (panel 2); se queda en la firma para no cambiar a quien llama."""
        perfil = PerfilPanel.de_config(config)
        with self._candado:
            self._vaciar()
            self._sesion = dict(cabecera)
            self._perfil = perfil
            self._modo_agente = modo_agente
            self._logs = logs

    def ficha(self, config: ConfigResuelta) -> None:
        """La misma sesión con la ficha de sus coches (llega con el primer ciclo)."""
        perfil = PerfilPanel.de_config(config)
        with self._candado:
            self._perfil = perfil

    def modo_agente(self, texto: str) -> None:
        """``mira``, ``manda``, ``soltada (tecla F8)``…"""
        with self._candado:
            self._modo_agente = texto

    def evento(self, hora: str, texto: str, tipo: str = "evento") -> None:
        with self._candado:
            self._eventos.appendleft({"hora": hora, "tipo": tipo, "texto": texto})

    def terminar(self) -> None:
        with self._candado:
            self._sesion = None
            self._ahora = None

    def ciclo(
        self,
        t: Traza,
        lineas: Sequence[Mapping[str, object]],
        ms: float | None = None,
        latido_edad_s: float | None = None,
    ) -> None:
        """Un ciclo del agente: la traza y las líneas que dio el log de conducción."""
        with self._candado:
            ahora = _ahora(t, ms, latido_edad_s, self._perfil)
            self._ahora = ahora
            self._t_ultimo = self._reloj()
            self._seguir_frenada(t)
            for x in lineas:
                if x.get("tipo") != "evento":
                    continue
                hora, texto = str(x.get("hora", "")), str(x.get("texto", ""))
                self._eventos.appendleft({"hora": hora, "tipo": x.get("evento"), "texto": texto})
                if x.get("evento") == "parada":
                    self._paradas.appendleft(
                        {
                            "hora": hora,
                            "estacion": t.mundo.parada.estacion,
                            "error_m": x.get("error_m"),
                            "conduce": self._modo_agente,
                            "texto": texto,
                        }
                    )

    def _seguir_frenada(self, t: Traza) -> None:
        d, m = t.decision, t.mundo
        v = m.tren.v_ms
        dt = 0.0 if self._t_s is None else max(0.0, t.t_s - self._t_s)
        self._t_s = t.t_s
        activa = self._frenada is not None and self._frenada.get("activa") is True
        if d.modo in FRENANDO and not activa:
            g = d.ganador
            self._frenada = {
                "activa": True,
                "desde_seq": t.seq,
                "objetivo": None if g is None else g.objetivo.politica,
                "motivo": d.motivo,
                "v_inicio_ms": v,
            }
            self._puntos, self._recorrido_m, activa = [], 0.0, True
        elif activa and d.modo not in SIGUE:
            assert self._frenada is not None
            self._frenada["activa"] = False
            self._frenada["hasta_seq"] = t.seq
            return
        if not activa:
            return
        if v is not None:
            self._recorrido_m += abs(v) * dt
        g = d.ganador
        if len(self._puntos) < MAX_PUNTOS:
            self._puntos.append(
                {
                    "x_m": round(self._recorrido_m, 2),
                    "v_ms": v,
                    "v_obj_ms": None if g is None else g.objetivo.v_obj_ms,
                    "x_obj_m": None
                    if g is None
                    else round(self._recorrido_m + g.objetivo.distancia_m, 2),
                    "a_ms2": m.tren.decel_ms2,
                    "a_pedida_ms2": d.a_pedida_ms2,
                    "palanca": m.tren.mando_freno,
                    "modo": d.modo.value,
                }
            )

    # ---------------------------------------------------------------- desde el servidor

    def carpeta_logs(self) -> Path | None:
        """La del último tren (se queda al terminar: el panel sigue comparando sus sesiones)."""
        with self._candado:
            return self._logs

    def foto(self) -> dict[str, object]:
        """Todo lo que enseña el panel, copiado y listo para ``json.dumps``."""
        with self._candado:
            edad = None if self._t_ultimo is None else self._reloj() - self._t_ultimo
            frenada = None
            if self._frenada is not None:
                frenada = {**self._frenada, "puntos": list(self._puntos)}
            d = {
                "version": VERSION,
                "sesion": self._sesion,
                "palanca": {"neutro": self._perfil.neutro, "fondo": self._perfil.fondo},
                "para_en_rojo": self._perfil.para_en_rojo,
                "modo_agente": self._modo_agente,
                "edad_s": edad,
                "ahora": self._ahora,
                "frenada": frenada,
                "paradas": list(self._paradas),
                "eventos": list(self._eventos),
            }
        salida = a_json(d)  # inf → "inf": JSON válido para el navegador
        assert isinstance(salida, dict)
        return salida  # type: ignore[return-value]


def falta_para_frenar(v: float | None, g: Evaluado | None, p: PerfilPanel) -> float | None:
    """Metros hasta donde V3 empezaría a frenar para el ganador, con la regla del árbitro.

    ``a_nec`` llega a ``a_inicio`` cuando ``d − margen − v·retardo = (v² − v_obj²) / (2·a_inicio)``.
    ``None`` si no aplica (sin objetivo, sin velocidad, ya por debajo o un objetivo sin punto)."""
    if g is None or v is None or p.a_inicio_ms2 is None or p.a_inicio_ms2 <= 0:
        return None
    o = g.objetivo
    if o.a_ms2 is not None or o.mantener or v <= o.v_obj_ms:
        return None
    necesita = (v * v - o.v_obj_ms**2) / (2 * p.a_inicio_ms2) + o.margen_m + v * p.retardo_s
    return max(0.0, o.distancia_m - necesita)


def _avisos(t: Traza) -> list[dict[str, str]]:
    m = t.mundo
    salida = [
        {"nivel": "mal", "texto": f"Frena {s}: V3 no toca nada"}
        for s in sorted(m.seguridad.activos)
    ]
    salida += [
        {"nivel": "actuar", "texto": texto}
        for campo, texto in AVISOS
        if m.medidas.valor(campo) is True
    ]
    if t.envio.value == "perdida":
        salida.append({"nivel": "mal", "texto": f"La orden no se confirma: {t.motivo_envio}"})
    return salida


def _detras(t: Traza) -> list[dict[str, float]]:
    """Los carteles detrás del siguiente, de cerca a lejos (suban o bajen)."""
    dist = t.mundo.via.dist_limite_m
    if dist is None:
        return []
    detras = [c for c in t.mundo.via.carteles if c.dist_m > dist + 1.0]
    return [{"v_ms": c.v_ms, "dist_m": c.dist_m} for c in detras]


def _rojos(t: Traza) -> list[float]:
    """Metros a cada semáforo en rojo por delante: el siguiente (del juego) y los de la lista."""
    m = t.mundo
    rojos: list[float] = []
    if m.via.senal_roja and m.via.dist_senal_m is not None:
        rojos.append(m.via.dist_senal_m)
    for s in m.medidas.semaforos or ():
        if s.aspecto == ASPECTO_PARADA and all(abs(s.dist_m - d) > MISMO_SEMAFORO_M for d in rojos):
            rojos.append(s.dist_m)
    return sorted(rojos)


def _ahora(
    t: Traza, ms: float | None, latido_edad_s: float | None, p: PerfilPanel
) -> dict[str, object]:
    m, d = t.mundo, t.decision
    g = d.ganador
    medidas = m.medidas
    pedida = next(iter(t.orden.ejes.values()), None)
    atc = None
    if p.atc:
        atc = {"hay_datos": m.atc is not None}
        if m.atc is not None:
            atc |= {
                "limite_ms": m.atc.limite_ms,
                "exceso": m.atc.exceso,
                "exceso_s": m.atc.exceso_s,
                "mantener_ms": m.atc.limite_ms + p.margen_zona_ms,
            }
    return {
        "seq": t.seq,
        "t_s": t.t_s,
        "ms": ms,
        "latido_edad_s": latido_edad_s,
        "datos": {n: medidas.valor(n) for n in DATOS}
        | {
            # los del mundo: sin el cartel falso que el juego da a veces
            "limite_siguiente_ms": m.via.limite_siguiente_ms,
            "dist_limite_m": m.via.dist_limite_m,
        },
        "decel_filtrada_ms2": m.tren.decel_ms2,
        "parada": {"dist_m": m.parada.dist_m, "fuente": m.parada.fuente},
        "palanca": m.tren.mando_freno,
        "palanca_pedida": pedida,
        "modo": d.modo.value,
        "motivo": d.motivo,
        "a_pedida_ms2": d.a_pedida_ms2,
        "objetivo": None
        if g is None
        else {
            "politica": g.objetivo.politica,
            "v_obj_ms": g.objetivo.v_obj_ms,
            "limite_ms": g.objetivo.v_obj_ms + g.objetivo.holgura_ms,
            "distancia_m": g.objetivo.distancia_m,
            "motivo": g.objetivo.motivo,
            "a_nec_ms2": g.a_nec_ms2,
        },
        "carteles_detras": _detras(t),
        "semaforos_rojos_m": _rojos(t),
        "falta_frenar_m": falta_para_frenar(m.tren.v_ms, g, p),
        "seguridades": {
            "atc": atc,
            "sistemas": [{"sistema": s, "frena": s in m.seguridad.activos} for s in p.sistemas],
        },
        "avisos": _avisos(t),
        "faltan": sorted(m.calidad.faltan),
        "fallos": dict(t.fallos),
        "envio": t.envio.value,
        "motivo_envio": t.motivo_envio,
    }
