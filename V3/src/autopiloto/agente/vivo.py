"""El agente en vivo sobre el puente (arquitectura.md § 5; Fase 5, pasos 1 y 3).

Cada vuelta: mensajes del mod (``saludo`` → tren, config, logs nuevos) → ciclo nuevo → ``paso()`` →
los dos logs → ``orden.json`` con el latido.

**Solo mira** (paso 1, por defecto): escribe la orden con ``id`` 0 y sin ejes, así que el mod no
toca nada (contrato § 7). El núcleo cree que sus órdenes se aplican: se le contesta ``aplicada``
con lo que pidió el ciclo anterior (``respuesta_sombra``). La palanca la lleva el jugador; los logs
dicen qué haría el agente: modo, objetivo y la palanca que pediría.

**Manda** (paso 3, ``mandar=True``): desde el primer ciclo que el mod lee con su config, escribe la
orden del núcleo y le pasa la respuesta real del mod. Suelta la palanca (orden «suelto», contrato
3.1: se queda donde está y vuelve a ser del jugador) y **sigue solo mirando** cuando:

- la orden se pierde (el núcleo deja de conducir, ``perdida``);
- el jugador pulsa la tecla (``parar``): otra pulsación y **vuelve a mandar**, con el núcleo sin lo
  que creyó mientras miraba (``Lectura.retoma``). Es el único caso con vuelta;
- el jugador crea el fichero (``parar``);
- el agente termina (Ctrl+C, ``segundos``, otro tren).

Si falta la velocidad, el núcleo ya manda «suelto» él solo (``sin_datos``) y vuelve cuando llega.

**Config:** con cada tren (``saludo``), una generación nueva (``generacion_nueva``): la primera
orden hace que el mod relea ``config.json`` aunque ya tuviera la de otro arranque del agente. Los
ciclos, y los eventos de config, cuentan desde que el mod lee con ella. La generación es también la
base de los ``id`` de las órdenes (``id_al_mod``): el núcleo cuenta desde 0 y el mod ve ids mayores
que los de cualquier arranque anterior. Los logs y el replay llevan los del núcleo.

**Formación:** los coches no vienen en el ``saludo`` sino en el primer ciclo. Ahí, antes de decidir
nada, se vuelve a cargar la ficha con ellos (``formaciones.json``). Si no hay una para esos coches,
se sigue con la general.
"""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from autopiloto.adaptadores.ficheros.conduccion import MemoriaConduccion, observar
from autopiloto.adaptadores.ficheros.registro import Registro, carpeta_logs
from autopiloto.adaptadores.mod.contrato import (
    Ciclo,
    Evento,
    Saludo,
    config_para,
    generacion_nueva,
    id_al_mod,
    id_del_mod,
    orden,
)
from autopiloto.adaptadores.mod.ficheros import TransporteFicheros
from autopiloto.adaptadores.mod.lectura import lectura_de
from autopiloto.agente.parar import Peticion
from autopiloto.config.carga import cargar
from autopiloto.config.errores import ErrorDeConfig
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.config.indice import tren_de_clase
from autopiloto.config.muescas import Muescas, cargar_muescas
from autopiloto.montaje import montar
from autopiloto.nucleo.envio import EstadoEnvio, RespuestaOrden
from autopiloto.nucleo.paso import Lectura, MemoriaNucleo, Piezas, paso
from autopiloto.nucleo.tipos import Orden
from autopiloto.nucleo.traza import Traza, linea
from autopiloto.panel.estado import EstadoPanel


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
        "retoma": lectura.retoma,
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
    generacion: int
    """La de su ``config``: los ciclos con otra se ignoran (el mod aún no la ha leído)."""
    config_aplicada: bool = False
    memoria: MemoriaNucleo = field(default_factory=MemoriaNucleo)
    conduccion: MemoriaConduccion = field(default_factory=MemoriaConduccion)
    previa: Orden | None = None
    ciclos: int = 0
    mandando: bool = False
    """Las órdenes del núcleo van al mod (paso 3). Empieza con la config aplicada."""
    soltada: bool = False
    """Soltó: solo mira."""
    con_vuelta: bool = False
    """Soltó por la tecla: otra pulsación le devuelve el mando."""
    retomar: bool = False
    """El jugador le ha devuelto el mando: manda desde el ciclo siguiente."""
    orden_mod: Orden = field(default_factory=Orden)
    """Lo que se escribe en ``orden.json`` en cada vuelta."""
    seq: int | None = None
    t_s: float | None = None
    bloqueada: bool = False
    """``tren.solo_mirar``: el tren no está comprobado y no se le manda nada."""


class Agente:
    def __init__(
        self,
        transporte: TransporteFicheros,
        raiz: Path = RAIZ_V3,
        logs: Path | None = None,
        consola: Callable[[str], None] = print,
        ahora: Callable[[], datetime] = lambda: datetime.now().astimezone(),
        mandar: bool = False,
        parar: Callable[[], Peticion | None] = lambda: None,
        panel: EstadoPanel | None = None,
    ) -> None:
        self.t = transporte
        self.raiz = raiz
        self.logs = logs
        """Carpeta de los logs; ``None``: ``trenes/<tren>/logs/`` (o la de su juego)."""
        self.consola = consola
        self.ahora = ahora
        self.mandar = mandar
        self.parar = parar
        """Se mira en cada vuelta: lo que pide el jugador, o ``None`` (``parar.py``)."""
        self.panel = panel
        """Lo que enseña el panel (paso 6); ``None`` sin panel."""
        self.sesion: Sesion | None = None
        self.latido = 0
        self.generacion = 0
        """La última que se ha mandado al mod."""
        self.errores: list[str] = []

    # ---------------------------------------------------------------- mensajes

    def _empezar(self, s: Saludo) -> None:
        # Si ya había soltado, sigue suelto en la cabina nueva. Antes de cerrar, que también suelta.
        previa = self.sesion
        suelto = previa is not None and previa.soltada and not previa.retomar
        con_vuelta = previa is not None and previa.con_vuelta
        self.cerrar()
        tren = tren_de_clase(s.clase, self.raiz)
        if tren is None:
            self._error(f"la clase {s.clase} no está en trenes/indice.txt: no se conduce")
            return
        cfg = cargar(tren, raiz=self.raiz)
        bloqueada = cfg.tiene("tren.solo_mirar") and cfg.valor("tren.solo_mirar") is True
        muescas = cargar_muescas(tren, self.raiz)
        piezas = montar(cfg, muescas)
        carpeta = self.logs or carpeta_logs(self.raiz, tren, s.juego)
        self.generacion = generacion_nueva(self.generacion, self.ahora().timestamp())
        cabecera: dict[str, object] = {
            "modo_agente": "mandar" if self.mandar and not bloqueada else "mirar",
            "tren": tren,
            "clase": s.clase,
            "contrato": s.contrato,
            "build": s.build,
            "juego": s.juego,
            "sesion_mod": s.sesion,
            "hora_utc_mod": s.hora_utc,
            "generacion": self.generacion,
        }
        registro = Registro(carpeta, self.ahora(), cabecera)
        registro.tecnico(linea_config(cfg.valores, muescas))
        self.sesion = Sesion(s, tren, piezas, registro, self.generacion, bloqueada=bloqueada)
        if suelto:
            self.sesion.soltada, self.sesion.con_vuelta = True, con_vuelta
        manda = self.mandar and not suelto and not bloqueada
        if self.mandar and bloqueada:
            self._aviso("solo_mirar", "este tren aún no está comprobado (tren.json): V3 solo mira")
        modo = "manda en cuanto el mod lea la config" if manda else "solo mira"
        self._al_panel(lambda p: p.empezar(cabecera, cfg, piezas.campos, modo, carpeta))
        self.t.escribir_config(config_para(cfg, self.generacion, familias=s.familias))
        modo = (
            "MANDA EL FRENO cuando el mod aplique la config"
            if manda
            else "SOLO MIRA: no toca la palanca" + (" (había soltado)" if suelto else "")
        )
        self.consola(
            f"{s.clase} → {tren} (contrato {s.contrato}, build {s.build}). {modo}. "
            f"Logs: {registro.ruta_conduccion.parent / registro.nombre}_*"
        )

    def _evento(self, e: Evento) -> None:
        s = self.sesion
        if s is None:
            return
        s.registro.tecnico({"tipo": "mod", "evento": e.evento, "t": e.t, "datos": e.datos})
        if e.evento.startswith("config_") and e.datos.get("generacion") != s.generacion:
            return  # de otro arranque: ``mod.jsonl`` se lee desde el principio
        if e.evento == "config_aplicada":
            s.config_aplicada = True
            self.consola("config aplicada por el mod")
        elif e.evento == "config_rechazada":
            self._error(f"el mod rechazó la config: {e.datos.get('motivos')}")

    def _al_panel(self, accion: Callable[[EstadoPanel], None]) -> None:
        """Un fallo del panel no para al agente: se avisa y se sigue sin panel."""
        if self.panel is None:
            return
        try:
            accion(self.panel)
        except Exception as e:
            self.panel = None
            self.consola(f"AVISO: el panel ha fallado y se apaga ({e!r}); el agente sigue")

    def _error(self, texto: str) -> None:
        self.errores.append(texto)
        self.consola(f"ERROR: {texto}")
        self._evento_conduccion("error", texto)

    def _aviso(self, evento: str, texto: str) -> None:
        self.consola(f"{self.ahora().strftime('%H:%M:%S')} ** {texto}")
        self._evento_conduccion(evento, texto)

    def _evento_conduccion(self, evento: str, texto: str) -> None:
        s = self.sesion
        if s is None:
            return
        linea_evento: dict[str, object] = {
            "tipo": "evento",
            "seq": s.seq,
            "t_s": s.t_s,
            "hora": self.ahora().strftime("%H:%M:%S"),
            "evento": evento,
            "texto": texto,
        }
        s.registro.conduccion(linea_evento)
        self._al_panel(lambda p: p.evento(str(linea_evento["hora"]), texto, evento))

    def _soltar(self, motivo: str, con_vuelta: bool = False) -> None:
        """Orden «suelto» con un ``id`` nuevo y, desde aquí, solo mirar (ver el docstring)."""
        s = self.sesion
        if s is None or not s.mandando:
            return
        s.mandando, s.soltada, s.con_vuelta = False, True, con_vuelta
        vuelve = "; otra vez y vuelve a mandar" if con_vuelta else ""
        self._al_panel(lambda p: p.modo_agente(f"solo mira (soltó: {motivo}{vuelve})"))
        s.orden_mod = Orden(id=s.orden_mod.id + 1)
        self._aviso("suelta", f"suelta la palanca ({motivo}): sigue solo mirando{vuelve}")

    def _atender(self, p: Peticion) -> None:
        """Lo que pide el jugador con la tecla o el fichero."""
        s = self.sesion
        if s is None or not self.mandar or s.bloqueada:
            return
        if s.mandando:
            self._soltar(p.motivo, con_vuelta=p.alterna)
        elif not s.soltada:
            return  # aún no ha empezado a mandar
        elif not p.alterna:
            if s.con_vuelta:
                s.con_vuelta = s.retomar = False
                self._al_panel(lambda x: x.modo_agente(f"solo mira (soltó: {p.motivo})"))
                self._aviso("sin_vuelta", f"{p.motivo}: para volver a mandar, reinicia el agente")
        elif s.con_vuelta:
            s.retomar = not s.retomar
        else:
            self._aviso("sin_vuelta", f"{p.motivo}: para volver a mandar, reinicia el agente")

    # ---------------------------------------------------------------- ciclo

    def _con_formacion(self, s: Sesion, c: Ciclo) -> None:
        """La ficha para los coches que lleva el tren (ver el docstring del módulo)."""

        def leido(campo: str) -> float | None:
            x = c.v.get(str(s.piezas.campos.get(campo)))
            return float(x) if isinstance(x, int | float) and not isinstance(x, bool) else None

        coches, masa_kg = leido("coches"), leido("masa_kg")
        if coches is None:
            self._aviso("formacion", "no se sabe cuántos coches lleva: ficha general")
            return
        sesion: dict[str, object] = {"coches": int(coches)}
        if masa_kg is not None:
            sesion["masa_t"] = masa_kg / 1000
        try:
            cfg = cargar(s.tren, sesion=sesion, raiz=self.raiz)
        except ErrorDeConfig as e:
            self._aviso("formacion", f"{int(coches)} coches: ficha general ({e.motivo})")
            return
        muescas = cargar_muescas(s.tren, self.raiz)
        s.piezas = montar(cfg, muescas)
        s.registro.tecnico(linea_config(cfg.valores, muescas))
        hay = cfg.tiene(
            "sesion.formacion"
        )  # un tren recién añadido puede no tener formaciones.json
        ficha = f"ficha de {cfg.texto('sesion.formacion')}" if hay else "ficha general"
        self._al_panel(lambda p: p.ficha(cfg))
        self._aviso("formacion", f"{int(coches)} coches: {ficha}")

    def _ciclo(self, c: Ciclo) -> None:
        s = self.sesion
        if s is None or c.config != s.generacion:
            return
        s.seq, s.t_s = c.seq, c.t
        if s.ciclos == 0:
            self._con_formacion(s, c)
        retoma: int | None = None
        if self.mandar and not s.bloqueada and not s.mandando and (s.retomar or not s.soltada):
            # El mod ya lee con nuestra config: es la generación de este arranque.
            if s.retomar:
                retoma = s.orden_mod.id
            texto = "manda el freno" if retoma is None else "vuelve a mandar el freno"
            s.mandando, s.soltada, s.con_vuelta, s.retomar = True, False, False, False
            self._al_panel(lambda p: p.modo_agente("manda el freno"))
            self._aviso("manda", f"el agente {texto}")
        real = lectura_de(c)
        if real.orden is not None:
            real = replace(
                real, orden=replace(real.orden, id=id_del_mod(real.orden.id, s.generacion))
            )
        lectura = (
            replace(real, retoma=retoma)
            if s.mandando
            else replace(real, orden=respuesta_sombra(s.previa))
        )
        s.memoria, s.previa, traza = paso(s.memoria, lectura, s.piezas)
        s.ciclos += 1
        if s.mandando:
            if traza.envio is EstadoEnvio.PERDIDA:
                self._soltar("la orden no se confirma")
            else:
                s.orden_mod = s.previa
        s.registro.tecnico(linea_ciclo(lectura, traza, c.ms, c.latido_edad_s))
        hora = self.ahora().strftime("%H:%M:%S")
        s.conduccion, lineas = observar(traza, hora, s.conduccion)
        for x in lineas:
            s.registro.conduccion(x)
            prefijo = "  · " if x["tipo"] == "evento" else ""
            self.consola(f"{hora} {prefijo}{x['texto']}")
        self._al_panel(lambda p: p.ciclo(traza, lineas, c.ms, c.latido_edad_s))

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
        peticion = self.parar()  # siempre: una pulsación de antes de mandar no queda pendiente
        if peticion is not None:
            self._atender(peticion)
        self._escribir_orden()

    def _escribir_orden(self) -> None:
        s = self.sesion
        if s is None:
            return
        self.latido += 1
        o = s.orden_mod
        self.t.escribir_orden(
            orden(self.latido, s.generacion, id_al_mod(o.id, s.generacion), o.ejes)
        )

    def cerrar(self) -> Path | None:
        """Suelta la palanca si la llevaba y cierra los logs (el técnico queda comprimido)."""
        if self.sesion is not None and self.sesion.mandando:
            self._soltar("fin del agente")
            self._escribir_orden()
        s, self.sesion = self.sesion, None
        if s is None:
            return None
        gz = s.registro.cerrar()
        self._al_panel(lambda p: p.terminar())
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
