"""Lo que enseña el panel (0007 § Enmienda): una foto del agente, solo de lectura.

El hilo del agente la actualiza en cada ciclo (``ciclo``); el del servidor la lee (``foto``). Las
dos cosas pasan con el candado puesto y la foto sale copiada y lista para JSON: el servidor no toca
nada del agente. Si el panel falla, el agente sigue (``Agente._al_panel`` lo apaga y avisa).

Qué lleva:

- **Ahora**: los datos con unidades y el campo del juego del que salen (``campos.json``), lo que
  decide el agente y por qué (modo, motivo, objetivo y la deceleración que necesita), la palanca
  leída y la pedida, lo que falla o falta.
- **Frenada**: desde que empieza a frenar hasta que suelta, un punto por ciclo frente a lo
  recorrido (velocidad, velocidad objetivo, deceleración medida y pedida, palanca). Se queda la
  última hasta que empieza otra.
- **Paradas** con su error y los **eventos** del log de conducción.
- **Configuración**: los valores que más se miran, con la capa y el fichero de donde salen.

La comparación entre sesiones no está aquí: la hace ``sesiones.py`` con los logs de la carpeta
``carpeta_logs()``, cuando la página la pide.
"""

import threading
import time
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from autopiloto.config.capas import ConfigResuelta
from autopiloto.nucleo.normalizar import en_si
from autopiloto.nucleo.tipos import Modo
from autopiloto.nucleo.traza import Traza, a_json

MAX_PUNTOS = 3000
"""Unos 5 minutos de frenada a 10 Hz."""
MAX_EVENTOS = 40
MAX_PARADAS = 60

DATOS = (
    "velocidad_ms",
    "aceleracion_ms2",
    "limite_ms",
    "limite_siguiente_ms",
    "dist_limite_m",
    "dist_parada_m",
    "dist_parada_cabeza_m",
    "parar_aqui",
    "embarque_ok",
    "estacion",
    "mando_freno",
    "pendiente_pct",
)
"""Los datos del juego que se enseñan con su campo (el nombre genérico de ``campos.json``)."""

CONFIG = (
    "frenado.margen_parada_m",
    "frenado.retener_m",
    "frenado.margen_cartel_ms",
    "frenado.margen_cartel_m",
    "frenado.margen_zona_ms",
    "fisica.decel_confort_juego_ms2",
    "fisica.decel_max_servicio_ms2",
    "fisica.tiempo_muerto_s",
    "fisica.tau_s",
    "fisica.factor_freno",
)

FRENANDO = (Modo.FRENAR, Modo.EMERGENCIA)
"""Una frenada empieza al entrar en uno de estos."""
SIGUE = (Modo.FRENAR, Modo.EMERGENCIA, Modo.PARADO, Modo.CEDER, Modo.PAUSA)
"""Y sigue mientras el modo sea uno de estos (``ceder``: la lleva el jugador o la seguridad;
``pausa``: el juego se ha parado a media frenada)."""


def _fila_config(config: ConfigResuelta, clave: str) -> dict[str, object] | None:
    if not config.tiene(clave):
        return None
    o = config.origen(clave)
    fichero = None if o.fichero is None else Path(o.fichero).name
    return {"clave": clave, "valor": config.valor(clave), "capa": o.capa.value, "fichero": fichero}


def _campos_del_juego(campos: Mapping[str, object]) -> dict[str, str]:
    """Nombre genérico → campo del juego, para los datos que se enseñan."""
    salida: dict[str, str] = {}
    for nombre, canonico in campos.items():
        si, _ = en_si(nombre, 1.0)  # campos.json lleva la unidad del juego (``dist_limite_cm``)
        if si in DATOS and isinstance(canonico, str):
            salida[si] = canonico
    return salida


class EstadoPanel:
    def __init__(self, reloj: Callable[[], float] = time.monotonic) -> None:
        self._candado = threading.Lock()
        self._reloj = reloj
        self._logs: Path | None = None
        self._vaciar()

    def _vaciar(self) -> None:
        self._sesion: dict[str, object] | None = None
        self._config: list[dict[str, object]] = []
        self._campos: dict[str, str] = {}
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
        """Un tren nuevo (``saludo``): se olvida lo de antes. ``logs``: su carpeta de logs."""
        filas = [f for c in CONFIG if (f := _fila_config(config, c)) is not None]
        with self._candado:
            self._vaciar()
            self._sesion = dict(cabecera)
            self._config = filas
            self._campos = _campos_del_juego(campos)
            self._modo_agente = modo_agente
            self._logs = logs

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
        ahora = _ahora(t, ms, latido_edad_s)
        with self._candado:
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
                "sesion": self._sesion,
                "modo_agente": self._modo_agente,
                "edad_s": edad,
                "ahora": self._ahora,
                "campos": dict(self._campos),
                "frenada": frenada,
                "paradas": list(self._paradas),
                "eventos": list(self._eventos),
                "config": list(self._config),
            }
        salida = a_json(d)  # inf → "inf": JSON válido para el navegador
        assert isinstance(salida, dict)
        return salida  # type: ignore[return-value]


def _ahora(t: Traza, ms: float | None, latido_edad_s: float | None) -> dict[str, object]:
    m, d = t.mundo, t.decision
    g = d.ganador
    medidas = m.medidas
    pedida = next(iter(t.orden.ejes.values()), None)
    return {
        "seq": t.seq,
        "t_s": t.t_s,
        "ms": ms,
        "latido_edad_s": latido_edad_s,
        "datos": {n: medidas.valor(n) for n in DATOS},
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
            "distancia_m": g.objetivo.distancia_m,
            "motivo": g.objetivo.motivo,
            "a_nec_ms2": g.a_nec_ms2,
        },
        "seguridad": sorted(m.seguridad.activos),
        "faltan": sorted(m.calidad.faltan),
        "fallos": dict(t.fallos),
        "envio": t.envio.value,
        "motivo_envio": t.motivo_envio,
        "propuestas": [{"politica": p.politica, "nota": p.nota} for p in t.propuestas if p.nota],
    }
