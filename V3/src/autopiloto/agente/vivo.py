"""El agente en vivo sobre el puente (arquitectura.md § 5; Fase 5, paso 1: solo mira).

Cada vuelta: mensajes del mod (``saludo`` → tren, config, logs nuevos) → ciclo nuevo → ``paso()`` →
los dos logs → ``orden.json`` con el latido.

**Solo mira** (paso 1): escribe la orden con ``id`` 0 y sin ejes, así que el mod no toca nada
(contrato § 7). El núcleo cree que sus órdenes se aplican: se le contesta ``aplicada`` con lo que
pidió el ciclo anterior (``respuesta_sombra``). La palanca la lleva el jugador; los logs dicen qué
haría el agente: modo, objetivo y la palanca que pediría.
"""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from autopiloto.adaptadores.ficheros.conduccion import MemoriaConduccion, observar
from autopiloto.adaptadores.ficheros.registro import Registro
from autopiloto.adaptadores.mod.contrato import Ciclo, Evento, Saludo, config_para, orden
from autopiloto.adaptadores.mod.ficheros import TransporteFicheros
from autopiloto.adaptadores.mod.lectura import lectura_de
from autopiloto.config.carga import cargar
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.config.indice import tren_de_clase
from autopiloto.config.muescas import Muescas, cargar_muescas
from autopiloto.montaje import montar
from autopiloto.nucleo.envio import RespuestaOrden
from autopiloto.nucleo.paso import Lectura, MemoriaNucleo, Piezas, paso
from autopiloto.nucleo.tipos import Orden
from autopiloto.nucleo.traza import Traza, linea

GENERACION = 1


def linea_config(
    valores: Mapping[str, object], muescas: Mapping[str, Muescas]
) -> dict[str, object]:
    """La config resuelta y las muescas: con ellas ``replay`` vuelve a montar las piezas."""
    return {
        "tipo": "config",
        "valores": valores,
        "muescas": {k: m.a_json() for k, m in muescas.items()},
    }


def linea_ciclo(
    lectura: Lectura, traza: Traza, ms: float | None = None, edad_latido_s: float | None = None
) -> dict[str, object]:
    """La traza y lo que entró en ``paso()`` (``valores`` y ``respuesta``): basta para el replay."""
    return {
        "tipo": "ciclo",
        **linea(traza),
        "valores": lectura.valores,
        "respuesta": lectura.orden,
        "ms": ms,
        "latido_edad_s": edad_latido_s,
    }


def respuesta_sombra(previa: Orden | None) -> RespuestaOrden | None:
    """Lo que contestaría el mod si hubiera aplicado ``previa`` tal cual."""
    if previa is None or previa.id == 0:
        return None
    return RespuestaOrden(previa.id, "aplicada", dict(previa.ejes), None)


@dataclass
class Sesion:
    """Lo de un tren cargado: de un ``saludo`` al siguiente."""

    saludo: Saludo
    tren: str
    piezas: Piezas
    registro: Registro
    config_aplicada: bool = False
    memoria: MemoriaNucleo = field(default_factory=MemoriaNucleo)
    conduccion: MemoriaConduccion = field(default_factory=MemoriaConduccion)
    previa: Orden | None = None
    ciclos: int = 0


class Agente:
    def __init__(
        self,
        transporte: TransporteFicheros,
        raiz: Path = RAIZ_V3,
        logs: Path | None = None,
        consola: Callable[[str], None] = print,
        ahora: Callable[[], datetime] = lambda: datetime.now().astimezone(),
    ) -> None:
        self.t = transporte
        self.raiz = raiz
        self.logs = logs
        """Carpeta de los logs; ``None``: ``trenes/<tren>/logs/``."""
        self.consola = consola
        self.ahora = ahora
        self.sesion: Sesion | None = None
        self.latido = 0
        self.errores: list[str] = []

    # ---------------------------------------------------------------- mensajes

    def _empezar(self, s: Saludo) -> None:
        self.cerrar()
        tren = tren_de_clase(s.clase, self.raiz)
        if tren is None:
            self._error(f"la clase {s.clase} no está en trenes/indice.txt: no se conduce")
            return
        cfg = cargar(tren, raiz=self.raiz)
        muescas = cargar_muescas(tren, self.raiz)
        piezas = montar(cfg, muescas)
        carpeta = self.logs if self.logs is not None else self.raiz / "trenes" / tren / "logs"
        cabecera: dict[str, object] = {
            "modo_agente": "mirar",
            "tren": tren,
            "clase": s.clase,
            "contrato": s.contrato,
            "build": s.build,
            "sesion_mod": s.sesion,
            "hora_utc_mod": s.hora_utc,
            "generacion": GENERACION,
        }
        registro = Registro(carpeta, self.ahora(), cabecera)
        registro.tecnico(linea_config(cfg.valores, muescas))
        self.sesion = Sesion(s, tren, piezas, registro)
        self.t.escribir_config(config_para(cfg, GENERACION))
        self.consola(
            f"{s.clase} → {tren} (contrato {s.contrato}, build {s.build}). SOLO MIRA: no toca la "
            f"palanca. Logs: {registro.ruta_conduccion.parent / registro.nombre}_*"
        )

    def _evento(self, e: Evento) -> None:
        s = self.sesion
        if s is None:
            return
        s.registro.tecnico({"tipo": "mod", "evento": e.evento, "t": e.t, "datos": e.datos})
        if e.evento == "config_aplicada":
            s.config_aplicada = True
            self.consola("config aplicada por el mod")
        elif e.evento == "config_rechazada":
            self._error(f"el mod rechazó la config: {e.datos.get('motivos')}")

    def _error(self, texto: str) -> None:
        self.errores.append(texto)
        self.consola(f"ERROR: {texto}")
        if self.sesion is not None:
            hora = self.ahora().strftime("%H:%M:%S")
            linea_error: dict[str, object] = {
                "tipo": "evento",
                "hora": hora,
                "evento": "error",
                "texto": texto,
            }
            self.sesion.registro.conduccion(linea_error)

    # ---------------------------------------------------------------- ciclo

    def _ciclo(self, c: Ciclo) -> None:
        s = self.sesion
        if s is None or c.config != GENERACION:
            return
        lectura = replace(lectura_de(c), orden=respuesta_sombra(s.previa))
        s.memoria, s.previa, traza = paso(s.memoria, lectura, s.piezas)
        s.ciclos += 1
        s.registro.tecnico(linea_ciclo(lectura, traza, c.ms, c.latido_edad_s))
        hora = self.ahora().strftime("%H:%M:%S")
        s.conduccion, lineas = observar(traza, hora, s.conduccion)
        for x in lineas:
            s.registro.conduccion(x)
            prefijo = "  · " if x["tipo"] == "evento" else ""
            self.consola(f"{hora} {prefijo}{x['texto']}")

    # ---------------------------------------------------------------- bucle

    def vuelta(self) -> None:
        for m in self.t.mensajes_nuevos():
            if isinstance(m, Saludo):
                self._empezar(m)
            elif isinstance(m, Evento):
                self._evento(m)
        c = self.t.leer_ciclo()
        if c is not None:
            self._ciclo(c)
        if self.sesion is not None:
            self.latido += 1
            self.t.escribir_orden(orden(self.latido, GENERACION, 0, {}))

    def cerrar(self) -> Path | None:
        """Cierra los logs de la sesión (el técnico queda comprimido)."""
        s, self.sesion = self.sesion, None
        if s is None:
            return None
        gz = s.registro.cerrar()
        self.consola(f"sesión cerrada: {s.ciclos} ciclos; {s.registro.ruta_conduccion}")
        return gz

    def correr(self, segundos: float | None = None, periodo_s: float = 0.05) -> None:
        """Hasta ``segundos`` (``None``: hasta Ctrl+C). Siempre cierra los logs."""
        fin = None if segundos is None else time.monotonic() + segundos
        try:
            while fin is None or time.monotonic() < fin:
                self.vuelta()
                time.sleep(periodo_s)
        except KeyboardInterrupt:
            self.consola("parado con Ctrl+C")
        finally:
            self.cerrar()
