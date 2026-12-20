"""Lleva al mod lo que pide el conductor, vigila que se cumpla y lo graba todo (ADR 0015).

El tren es suyo solo mientras nada se tuerce:

- **Mueves la palanca**: el tren es tuyo y no vuelve a tocarla.
- **F8, Ctrl+C o el fichero PARAR**: freno máximo hasta parar, y acaba.
- **Se cuelga o se cierra**: a los 2 s frena el mod (vigilante, contrato 3.4).
- **La palanca no obedece**: freno máximo; si tampoco, avisa para que frenes tú.

Al acabar deja el freno puesto, la palanca para el jugador y el mod sin permiso para dar tracción.
"""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol, cast

from autopiloto.adaptadores.ficheros.registro import Registro
from autopiloto.adaptadores.mod.contrato import (
    VERSION,
    Ciclo,
    Evento,
    MandoCompleto,
    Mensaje,
    Saludo,
    config_para,
    generacion_nueva,
    id_al_mod,
    id_del_mod,
    orden,
    tiene_vigilante,
)
from autopiloto.adaptadores.mod.lectura import lectura_de
from autopiloto.agente.parar import Peticion
from autopiloto.config.capas import ConfigResuelta
from autopiloto.config.carga import cargar
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.config.indice import tren_de_clase
from autopiloto.config.muescas import cargar_muescas
from autopiloto.medir.conductor import Conductor, Fase, visto_de
from autopiloto.medir.palanca import Palanca, palanca_de
from autopiloto.nucleo.envio import Envio, EstadoEnvio, RespuestaOrden, enviar
from autopiloto.nucleo.jugador import movida
from autopiloto.nucleo.mundo import EstadoMundo, MemoriaMundo, PerfilMundo, actualizar
from autopiloto.nucleo.normalizar import normalizar

MODO = "medir"
ESPERA_SALUDO_S, ESPERA_CONFIG_S, DESPEDIDA_S = 15.0, 5.0, 4.0
PITAR_CADA_S = 2.0
SIN_CICLOS_S = 3.0
DORMIR_S = 0.03
PIDE_RECONOCER = "cabina_pide_reconocer"
"""El campo que dice que el tren espera que el jugador pulse Acknowledge."""
MOJADO = ("lluvia", "nieve_suelo")


class Fallo(Exception):
    """No se puede empezar. El texto dice por qué."""


class Puente(Protocol):
    """``TransporteFicheros``, o el juego simulado."""

    def otro_manda(self) -> bool: ...
    def mensajes_nuevos(self) -> list[Mensaje]: ...
    def leer_ciclo(self) -> Ciclo | None: ...
    def escribir_config(self, config: dict[str, object]) -> None: ...
    def escribir_orden(self, orden: dict[str, object]) -> None: ...


@dataclass(frozen=True, slots=True)
class Tren:
    id: str
    cfg: ConfigResuelta
    palanca: Palanca
    campos: Mapping[str, object]
    perfil: PerfilMundo


def tren_de(id_tren: str, raiz: Path = RAIZ_V3) -> Tren:
    cfg = cargar(id_tren, raiz=raiz)
    campos = cast("Mapping[str, object]", cfg.valor("campos"))
    palanca = palanca_de(cfg, cargar_muescas(id_tren, raiz))
    return Tren(id_tren, cfg, palanca, campos, PerfilMundo.de_config(cfg))


class Medidor:
    def __init__(
        self,
        puente: Puente,
        decir: Callable[[str], None] = print,
        parar: Callable[[], Peticion | None] = lambda: None,
        pitar: Callable[[], None] = lambda: None,
        reloj: Callable[[], float] = time.monotonic,
        dormir: Callable[[float], None] = time.sleep,
        raiz: Path = RAIZ_V3,
    ) -> None:
        self.p, self.parar, self.pitar = puente, parar, pitar
        self.contar, self.reloj, self.dormir, self.raiz = decir, reloj, dormir, raiz
        self.saludo: Saludo | None = None
        self.tren: Tren | None = None
        self.registro: Registro | None = None
        self.suelto = False
        """La palanca ya no es de este programa: ni siquiera para frenar."""
        self.motivo = ""
        self.generacion = 0
        self._latido = 0
        self._envio = Envio()
        self._pedidos: Mapping[str, float] = {}
        self._leidos: dict[str, float] = {}
        self._memoria = MemoriaMundo()
        self._mundo: EstadoMundo | None = None
        self._t_ciclo = 0.0
        self._pitado = -PITAR_CADA_S
        self._pedia = False
        """El tren ya estaba pidiendo el Acknowledge."""
        self._callado = False
        """Ya se ha dicho que el juego no contesta."""
        self._insiste = False
        """La palanca ya no obedeció una vez."""
        self._numero = 0
        """De la prueba, en el registro."""
        self._apuntadas = 0

    def decir(self, texto: str) -> None:
        self.contar(texto)
        if self.registro is not None:
            t = None if self._mundo is None else round(self._mundo.t_s, 1)
            self.registro.conduccion({"tipo": "texto", "t_s": t, "texto": texto})

    # ------------------------------------------------------------ empezar

    def conectar(self) -> Tren:
        """El tren que hay en el juego. No escribe nada."""
        if self.p.otro_manda():
            raise Fallo("hay otro programa mandando (¿iniciar_v3?): ciérralo antes")
        fin, vistos = self.reloj() + ESPERA_SALUDO_S, 0
        while self.reloj() < fin and (self.saludo is None or vistos < 2):
            for m in self.p.mensajes_nuevos():
                if isinstance(m, Saludo):
                    self.saludo = m
            if self.p.leer_ciclo() is not None:
                vistos += 1  # un fichero de otra vez da uno; el juego en marcha, más
            else:
                self.dormir(DORMIR_S)
        s = self.saludo
        if s is None or vistos < 2:
            raise Fallo("el mod no contesta: ¿está el tren cargado y el puente instalado?")
        if not tiene_vigilante(s.contrato):
            raise Fallo(
                f"el mod instalado (contrato {s.contrato}) no sabe frenar solo si esto se cuelga. "
                f"Hace falta el {VERSION}: cierra el juego e instala el puente con "
                "herramientas\\lab_instalar.ps1 -Modo puente"
            )
        id_tren = tren_de_clase(s.clase, self.raiz)
        if id_tren is None:
            raise Fallo(f"V3 no conoce este tren ({s.clase}): hace falta su ficha")
        self.tren = tren_de(id_tren, self.raiz)
        return self.tren

    def preparar(self) -> EstadoMundo:
        """Configura el mod y comprueba que se puede salir. No mueve nada."""
        tren, s = self.tren, self.saludo
        assert tren is not None and s is not None
        self.generacion = generacion_nueva(self.generacion)
        completo = MandoCompleto(tope=tren.palanca.tope, seguro=tren.palanca.seguro)
        self.p.escribir_config(
            config_para(tren.cfg, self.generacion, familias=s.familias, completo=completo)
        )
        fin, z = self.reloj() + ESPERA_CONFIG_S, None
        while self.reloj() < fin and (z is None or z.calidad.faltan):
            self._latir()
            for m in self.p.mensajes_nuevos():
                if isinstance(m, Evento) and m.evento == "config_rechazada" and self._mio(m):
                    raise Fallo(f"el mod rechaza la configuración: {m.datos.get('motivos')}")
            c = self.p.leer_ciclo()
            if c is None:
                self.dormir(DORMIR_S)
            elif c.config == self.generacion:
                z = self._mirar(c, tren)
        if z is None:
            raise Fallo("el mod no contesta a la configuración")
        if z.calidad.faltan:
            raise Fallo(f"el juego no da: {', '.join(sorted(z.calidad.faltan))}")
        if abs(z.tren.v_ms or 0.0) > 0.05:
            raise Fallo("el tren tiene que estar parado para empezar")
        return z

    def _mio(self, e: Evento) -> bool:
        return e.datos.get("generacion") == self.generacion

    def _mirar(self, c: Ciclo, tren: Tren) -> EstadoMundo:
        medidas = normalizar(c.t, c.v, tren.campos)
        self._mundo, self._memoria = actualizar(medidas, self._memoria, tren.perfil)
        return self._mundo

    # ------------------------------------------------------------ conducir

    def correr(self, conductor: Conductor, registro: Registro) -> str:
        """Hasta acabar las pruebas o hasta que algo lo pare. Siempre deja el tren frenado, salvo
        si lo ha tomado el jugador. Da el motivo."""
        self.registro = registro
        conductor.decir = self.decir
        self._apuntar_formacion(registro)
        self._t_ciclo = self.reloj()
        try:
            while not self.suelto:
                if conductor.fase is Fase.FIN and self._envio.confirmada:
                    break
                self._vuelta(conductor, registro)
        except KeyboardInterrupt:
            conductor.asegurar("parado por ti (Ctrl+C): el tren se queda frenando")
        finally:  # también si el programa falla
            self.motivo = self.motivo or conductor.motivo
            self._despedirse()
        return self.motivo

    def _vuelta(self, conductor: Conductor, registro: Registro) -> None:
        for m in self.p.mensajes_nuevos():
            self._mensaje(m)
        peticion = self.parar()
        if peticion is not None:
            conductor.asegurar(f"parado por ti ({peticion.motivo})")
        if self.suelto:
            return
        c = self.p.leer_ciclo()
        if c is not None:
            self._t_ciclo, self._callado = self.reloj(), False
            self._ciclo(c, conductor, registro)
        elif self.reloj() - self._t_ciclo > SIN_CICLOS_S and not self._callado:
            self._callado = True
            self.decir("el juego no contesta (¿está cargando?): espero")
        if not self.suelto:
            self._latir()
        if c is None:
            self.dormir(DORMIR_S)

    def _mensaje(self, m: Mensaje) -> None:
        otra = isinstance(m, Evento) and m.evento in ("fin_partida", "actor_invalido")
        if isinstance(m, Saludo) or otra:
            self._soltar("has cambiado de partida o de cabina")
        elif isinstance(m, Evento) and m.evento == "vigilante" and self._mio(m):
            self._soltar("el programa ha tardado demasiado y ha frenado el mod: el tren es tuyo")

    def _ciclo(self, c: Ciclo, conductor: Conductor, registro: Registro) -> None:
        assert self.tren is not None
        if c.config != self.generacion:
            self._soltar("¡FRENA TÚ! Otro programa ha cambiado la configuración del mod")
            return
        mundo = self._mirar(c, self.tren)
        respuesta = self._respuesta(c)
        ejes = self._envio.ejes
        tocada = movida(respuesta, ejes, self._leidos, self._pedidos)
        if tocada is not None:
            for m in self.p.mensajes_nuevos():  # ¿o la ha movido el vigilante?
                self._mensaje(m)
            self._soltar(f"has movido tú la palanca (a {tocada[1]:.2f}): el tren es tuyo")
            return
        self._pedidos = dict(ejes)
        self._leidos = (
            {}
            if respuesta is None
            else {k: v for k, v in respuesta.leidos.items() if v is not None}
        )
        antes = conductor.fase
        posicion = conductor.decide(visto_de(mundo))
        self._pedir(posicion, respuesta, conductor, self.tren.palanca.seguro)
        self._contesta(mundo, conductor)
        if antes is Fase.ESPERA and conductor.fase is Fase.ACELERA:
            self._numero += 1
        self._apuntar(c, mundo, conductor, registro, posicion)

    def _respuesta(self, c: Ciclo) -> RespuestaOrden | None:
        r = lectura_de(c).orden
        if r is None or (propio := id_del_mod(r.id, self.generacion)) < 0:
            return None
        return RespuestaOrden(propio, r.estado, r.leidos, r.motivo, r.antes)

    def _pedir(
        self, posicion: float, r: RespuestaOrden | None, conductor: Conductor, seguro: float
    ) -> None:
        self._envio, estado, motivo = enviar({"freno": posicion}, r, self._envio)
        if estado is not EstadoEnvio.PERDIDA:
            return
        if self._insiste or posicion == seguro:
            self._soltar(f"¡FRENA TÚ! La palanca no obedece ({motivo})")
            return
        self._insiste = True
        conductor.asegurar(f"la palanca no obedece ({motivo})")
        self._envio, _, _ = enviar({"freno": seguro}, None, Envio(id=self._envio.id))

    def _contesta(self, mundo: EstadoMundo, conductor: Conductor) -> None:
        """Pita mientras el tren espere el Acknowledge: si no, a los pocos segundos frena él."""
        pide = mundo.medidas.valor(PIDE_RECONOCER) is True
        if pide and not self._pedia:
            self.decir("¡CONTESTA! El tren pide el Acknowledge")
        self._pedia = pide
        if (pide or conductor.no_frena) and self.reloj() - self._pitado >= PITAR_CADA_S:
            self._pitado = self.reloj()
            self.pitar()

    def _latir(self) -> None:
        """La orden de ahora, con otro latido: el mod sabe que esto sigue vivo."""
        self._latido += 1
        e = self._envio
        self.p.escribir_orden(
            orden(self._latido, self.generacion, id_al_mod(e.id, self.generacion), e.ejes)
        )

    # ------------------------------------------------------------ grabar

    def _apuntar_formacion(self, registro: Registro) -> None:
        assert self._mundo is not None
        m = self._mundo.medidas
        agua = [m.valor(x) for x in MOJADO]
        registro.tecnico(
            {
                "tipo": "formacion",
                "coches": m.valor("coches"),
                "masa_kg": m.masa_kg,
                "largo_m": m.longitud_m,
                "mojado": any(isinstance(x, float) and x > 0.05 for x in agua),
            }
        )

    def _apuntar(
        self,
        c: Ciclo,
        mundo: EstadoMundo,
        conductor: Conductor,
        registro: Registro,
        posicion: float,
    ) -> None:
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
                    "fase": conductor.fase.value,
                    "prueba": 0 if conductor.fase in (Fase.ESPERA, Fase.FIN) else self._numero,
                    "valores": c.v,
                }
            )
        for h in conductor.buenas[self._apuntadas :]:
            registro.tecnico({"tipo": "hecha", "freno": h.freno, "v": h.v_ms, "suelta": h.suelta})
        self._apuntadas = len(conductor.buenas)

    # ------------------------------------------------------------ acabar

    def _soltar(self, motivo: str) -> None:
        """Desde aquí, la palanca es del jugador."""
        if not self.suelto:
            self.suelto, self.motivo = True, motivo
            self.decir(motivo)
            self.pitar()

    def _despedirse(self) -> None:
        """Freno puesto si la palanca era nuestra, y el mod sin permiso para dar tracción."""
        assert self.tren is not None and self.saludo is not None
        seguro = {"freno": self.tren.palanca.seguro}
        if not self.suelto and self._envio.id and not self._hasta_confirmar(seguro):
            # Se deja de latir con el vigilante puesto: frena el mod.
            self.decir("¡OJO! No sé si el freno ha entrado. Mira la palanca en el juego.")
            self.pitar()
            return
        # «Suelto» con una config sin tracción ni vigilante: la palanca se queda donde está.
        ultimo = id_al_mod(self._envio.id, self.generacion)
        self.generacion = generacion_nueva(self.generacion)
        self.p.escribir_config(
            config_para(self.tren.cfg, self.generacion, familias=self.saludo.familias)
        )
        self._envio = Envio(id=max(ultimo + 1 - self.generacion, 1))
        fin = self.reloj() + DESPEDIDA_S
        while self.reloj() < fin:
            self._latir()
            c = self.p.leer_ciclo()
            if c is None:
                self.dormir(DORMIR_S)
            elif c.config == self.generacion:
                self._avisar_si_tira(self._mirar(c, self.tren), self.tren.palanca)
                return

    def _avisar_si_tira(self, mundo: EstadoMundo, p: Palanca) -> None:
        """Al mover tú la palanca, el mod puede haberla reescrito una última vez."""
        x = mundo.tren.mando_freno
        if x is not None and (x - p.neutro) * (p.tope - p.neutro) > 1e-4:
            self.decir("¡OJO! La palanca está dando tracción: quítala tú")
            self.pitar()

    def _hasta_confirmar(self, ejes: Mapping[str, float]) -> bool:
        fin = self.reloj() + DESPEDIDA_S
        while self.reloj() < fin:
            c = self.p.leer_ciclo()
            if c is None:
                self._latir()
                self.dormir(DORMIR_S)
                continue
            self._envio, estado, _ = enviar(ejes, self._respuesta(c), self._envio)
            if estado is EstadoEnvio.CONFIRMADA:
                return True
            if estado is EstadoEnvio.PERDIDA:
                return False
            self._latir()
        return False


def abrir_registro(carpeta: Path, tren: Tren, s: Saludo) -> Registro:
    """En ``trenes/<id>/logs/medir``: aparte de los del agente, y sin borrar los viejos."""
    cabecera: dict[str, object] = {
        "modo_agente": MODO,
        "tren": tren.id,
        "clase": s.clase,
        "contrato": s.contrato,
        "build": s.build,
        "sesion_mod": s.sesion,
    }
    return Registro(carpeta, datetime.now().astimezone(), cabecera, mantener=0)
