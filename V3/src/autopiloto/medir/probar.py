"""Conduce para probar V3 (ADR 0016): si V3 frena, manda V3; si no, acelera el programa.

En cada ciclo pasa la lectura por el núcleo de V3 (``paso()``), con la ficha de su formación. El
núcleo cree que sus órdenes se aplican (como el agente cuando solo mira): las protecciones de
verdad, y confirmar lo que hace la palanca, son cosa del ``Medidor``.

- **V3 pide freno**: esa posición va al mod tal cual.
- **V3 no pide nada**: el programa acelera hasta el límite (o el del ATC) menos 1,5 mph, sin pasar
  de ``v_max_ms``, y ahí deja rodar. No levanta el pie antes de un cartel: lo peor para V3.
- **Lo que V3 no frena** (un rojo mientras ``para_en_rojo`` esté apagado, el final de los km): lo
  para el programa con el freno máximo, y solo acelera si llega a la deceleración de confort.
- **Red de seguridad**: si ni con el freno máximo (al 70 %) se llega a un cartel, V3 frena tarde:
  para y acaba.
- **Parado** (andén, rojo, al empezar): el freno máximo. Sale cuando V3 no sujeta el tren, las
  puertas están cerradas y han pasado ``SALIR_S``.

Graba como el agente (línea ``config`` y una ``ciclo`` por ciclo en el técnico; estados y eventos en
el de conducción): el informe y el replay sirven igual.
"""

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime

from autopiloto.adaptadores.ficheros.conduccion import MemoriaConduccion, observar
from autopiloto.adaptadores.ficheros.registro import Registro
from autopiloto.adaptadores.mod.contrato import Ciclo
from autopiloto.config.muescas import Muescas
from autopiloto.medir.conductor import (
    ANTES_DEL_FIN_M,
    ANTES_DEL_ROJO_M,
    ARRANCAR_MS2,
    BAJO_LIMITE_MS,
    CONFIANZA,
    DT_MAX_S,
    ENTRA_BAR,
    ENTRA_S,
    LENTA_MS,
    NO_ARRANCA_S,
    NO_FRENA_MS2,
    NO_FRENA_S,
    PARADO_MS,
    REACCION_S,
    ROJO_S,
    SE_FRENA_SOLO_BAR,
    Fase,
    Tramo,
    Visto,
    cabe,
    visto_de,
)
from autopiloto.medir.palanca import Palanca
from autopiloto.nucleo.envio import RespuestaOrden
from autopiloto.nucleo.medidas import MPH_A_MS
from autopiloto.nucleo.mundo import EstadoMundo
from autopiloto.nucleo.paso import Lectura, MemoriaNucleo, Piezas, paso
from autopiloto.nucleo.tipos import Orden
from autopiloto.nucleo.traza import Traza, linea

MODO = "probar"
SALIR_S = 3.0
"""Parado, con las puertas cerradas y sin que V3 sujete el tren, lo que se espera para salir."""
MANTENER_MS = 1.5
"""Llegado al tope se deja rodar; se vuelve a acelerar cuando cae esto."""
SUAVE_MS = 2.0
"""A menos de esto del tope, una tracción intermedia: con toda, tirones; con la más floja, a
velocidad no empuja (M3A: 0,85 es un cuarto)."""
SALIDAS_MS = (5.0, 2.0)
"""Al salir de parado, sitio para llegar a esto y frenar: si no cabe lo primero, lo segundo (para
acercarse a un rojo tras parar lejos, con lo que se da por seguro que frena)."""
PUERTAS = "puertas_lado"
"""0 con las puertas cerradas (M3A: ``Tren.LadoDesbloqueado``)."""
MOJADO = ("lluvia", "nieve_suelo")


def respuesta_sombra(previa: Orden | None) -> RespuestaOrden | None:
    """Lo que contestaría el mod si hubiera aplicado ``previa`` tal cual (como ``agente.vivo``)."""
    if previa is None or previa.id == 0:
        return None
    return RespuestaOrden(previa.id, "aplicada", dict(previa.ejes), None)


@dataclass
class ConductorProbar:
    palanca: Palanca
    piezas: Piezas
    muescas: Mapping[str, Muescas]
    """Para la línea ``config`` del técnico (el replay vuelve a montar las piezas con ella)."""
    valores: Mapping[str, object]
    """La configuración resuelta, para lo mismo."""
    a_confort_ms2: float
    a_max_ms2: float
    para_en_rojo: bool = False
    v_max_ms: float = math.inf
    metros: float = math.inf
    decir: Callable[[str], None] = print
    hora: Callable[[], str] = lambda: datetime.now().strftime("%H:%M:%S")

    fase: Fase = Fase.ESPERA
    motivo: str = ""
    no_frena: bool = False
    recorrido_m: float = 0.0
    traza: Traza | None = None
    """La del último ciclo."""
    _memoria: MemoriaNucleo = field(default_factory=MemoriaNucleo)
    _previa: Orden | None = None
    _lectura: Lectura | None = None
    _conduccion: MemoriaConduccion = field(default_factory=MemoriaConduccion)
    _cabecera: bool = False
    _t_mod: float | None = None
    _t: float = 0.0
    """Segundos de juego sin las pausas."""
    _ultima: float | None = None
    _empuja: bool = False
    _parado_desde: float | None = None
    _sin_aire: float | None = None
    _rojo_desde: float | None = None
    _arranca_desde: float | None = None
    _propia: str = ""
    """Por qué frena el programa (un rojo, el final): V3 no frena por eso."""
    _bar_base: float | None = None
    _solo: int = 0
    _fuerte: tuple[float, float] | None = None
    _dicho: str = ""

    # ------------------------------------------------------------ lo que pide el Medidor

    def asegurar(self, motivo: str) -> None:
        if self.fase not in (Fase.ASEGURA, Fase.FIN):
            self.fase, self.motivo = Fase.ASEGURA, motivo
            self.decir(f"paro: {motivo}")

    def decide_ciclo(self, c: Ciclo, mundo: EstadoMundo) -> float:
        self._lectura = Lectura(c.seq, c.t, c.v, c.fallos, respuesta_sombra(self._previa))
        self._memoria, self._previa, traza = paso(self._memoria, self._lectura, self.piezas)
        self.traza = traza
        z = visto_de(traza.mundo)
        dt = 0.0 if self._t_mod is None else min(max(z.t_s - self._t_mod, 0.0), DT_MAX_S)
        self._t_mod = z.t_s
        if z.pausa and self._ultima is not None and self.fase is not Fase.ASEGURA:
            return self._ultima  # en pausa no corre ningún reloj
        self._t += 0.0 if z.pausa else dt
        self._ultima = self._decide(z, traza, dt)
        self._mirar_si_frena(z, self._ultima)
        return self._ultima

    def apuntar(self, c: Ciclo, mundo: EstadoMundo, posicion: float, registro: Registro) -> None:
        """Como el agente: la config una vez, cada ciclo en el técnico y lo que cambia aparte."""
        traza, lectura = self.traza, self._lectura
        assert traza is not None and lectura is not None
        if not self._cabecera:
            self._cabecera = True
            muescas = {k: m.a_json() for k, m in self.muescas.items()}
            registro.tecnico({"tipo": "config", "valores": self.valores, "muescas": muescas})
            m = traza.mundo.medidas
            agua = [m.valor(x) for x in MOJADO]
            mojado = any(isinstance(x, float) and x > 0.05 for x in agua)
            registro.conduccion(
                {
                    "tipo": "evento",
                    "seq": c.seq,
                    "t_s": c.t,
                    "hora": self.hora(),
                    "evento": "tiempo",
                    "mojado": mojado,
                    "texto": "llueve o nieva" if mojado else "seco",
                }
            )
        registro.tecnico(
            {
                "tipo": "ciclo",
                **linea(traza),
                "valores": lectura.valores,
                "respuesta": lectura.orden,
                "retoma": None,
                "ms": c.ms,
                "latido_edad_s": c.latido_edad_s,
                "pedida": posicion,
                "fase": self.fase.value,
            }
        )
        self._conduccion, lineas = observar(traza, self.hora(), self._conduccion)
        for x in lineas:
            registro.conduccion(x)

    # ------------------------------------------------------------ un ciclo

    def _decide(self, z: Visto, traza: Traza, dt: float) -> float:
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
        if z.atras:
            self.asegurar("el tren va hacia atrás: mira el inversor")
            return seguro
        tarde = self._tarde(z, v)
        if tarde:
            self.asegurar(f"V3 frena tarde para {tarde}: míralo en el log")
            return seguro
        propios = self._propios(z)
        if self._propia or not cabe(v, self._seguro_ms2(), propios, v * REACCION_S):
            return self._frenar_propio(z, v, propios)
        pedido = traza.orden.ejes.get("freno")
        if pedido is not None:
            self._empuja, self._arranca_desde = False, None
            self._bar_base, self._solo = None, 0  # al soltar, el cilindro baja desde aquí
            self.fase = Fase.FRENA
            return pedido
        if v < PARADO_MS and not (self.fase is Fase.ACELERA and self._empuja):
            return self._parado(z, traza, propios)
        self._parado_desde = None
        return self._en_marcha(z, v, propios)

    def _seguro_ms2(self) -> float:
        return CONFIANZA * self.a_max_ms2

    def _propios(self, z: Visto) -> list[Tramo]:
        """Lo de delante que V3 no frena: lo para el programa."""
        tramos: list[Tramo] = []
        if z.rojo_m is not None and not self.para_en_rojo:
            tramos.append(Tramo(z.rojo_m - ANTES_DEL_ROJO_M, 0.0))
        if math.isfinite(self.metros):
            tramos.append(Tramo(self.metros - ANTES_DEL_FIN_M - self.recorrido_m, 0.0))
        return tramos

    def _tarde(self, z: Visto, v: float) -> str:
        """¿Hay algo que V3 tendría que estar frenando y ni con el freno máximo se llega?"""
        a = self._seguro_ms2()
        for c in z.carteles:
            if not cabe(v, a, [Tramo(c.d_m, c.v_ms + MPH_A_MS)], v * 1.0):
                return f"el cartel de {c.v_ms / MPH_A_MS:.0f} mph a {c.d_m:.0f} m"
        if self.para_en_rojo and z.rojo_m is not None and not cabe(v, a, [Tramo(z.rojo_m, 0.0)], v):
            return f"el rojo a {z.rojo_m:.0f} m"
        return ""

    def _frenar_propio(self, z: Visto, v: float, propios: list[Tramo]) -> float:
        """Para el programa con el freno máximo: un rojo o el final de los km."""
        seguro = self.palanca.seguro
        self._empuja, self._arranca_desde = False, None
        self._bar_base, self._solo = None, 0
        if self._propia == "rojo" and z.rojo_m is None and v >= PARADO_MS:
            self._propia, self._rojo_desde = "", None  # se ha abierto antes de parar
            self.decir("se ha abierto el semáforo: sigo")
            return self.palanca.neutro
        if not self._propia:
            fin = math.isfinite(self.metros) and not cabe(
                v, self._seguro_ms2(), propios[-1:], v * REACCION_S
            )
            self._propia = "fin" if fin else "rojo"
            que = "se acaban los km que me diste" if fin else f"rojo a {z.rojo_m or 0:.0f} m"
            self.decir(f"freno yo: {que}")
            self.fase = Fase.FRENA
        if v >= PARADO_MS:
            return seguro
        if self._propia == "fin":
            self.fase, self.motivo = (
                Fase.FIN,
                f"se acaban los {self.metros / 1000:g} km que me diste",
            )
            return seguro
        # Parado ante el rojo: ``_parado`` se acerca si cabe, o espera a que se abra.
        self._propia, self.fase, self._parado_desde = "", Fase.ESPERA, None
        return seguro

    def _parado(self, z: Visto, traza: Traza, propios: list[Tramo]) -> float:
        seguro = self.palanca.seguro
        self._empuja = False
        if self.fase is not Fase.ESPERA:
            self.fase, self._parado_desde = Fase.ESPERA, None
        if z.bar is not None and z.bar < ENTRA_BAR:
            self._sin_aire = self._t if self._sin_aire is None else self._sin_aire
            if self._t - self._sin_aire >= ENTRA_S:
                self.asegurar("con la palanca en el freno, el cilindro sigue sin aire: no salgo")
            return seguro
        self._sin_aire = None
        puertas = traza.mundo.medidas.valor(PUERTAS)
        if isinstance(puertas, float) and puertas != 0.0:
            self._parado_desde = None
            self._decir_una("cuando acabe el embarque, cierra las puertas: entonces salgo")
            return seguro
        if self._parado_desde is None:
            self._parado_desde = self._t
        if self._t - self._parado_desde < SALIR_S:
            return seguro
        cortas = (min(x, self._tope(z.limite_ms)) for x in SALIDAS_MS)
        if not any(cabe(x, self.a_confort_ms2, propios, x**2 / (2 * ARRANCAR_MS2)) for x in cortas):
            return self._esperar_rojo(z)
        self._rojo_desde = None
        self.fase, self._empuja, self._arranca_desde = Fase.ACELERA, True, self._t
        self._bar_base, self._solo = None, 0
        self.decir("salgo")
        return self.palanca.tracciones[-1]

    def _esperar_rojo(self, z: Visto) -> float:
        """No cabe ni salir: si es por un rojo, se espera a que se abra; si no, se acaba."""
        if z.rojo_m is None:
            self.fase, self.motivo = Fase.FIN, "no queda vía para seguir"
        elif self._rojo_desde is None:
            self._rojo_desde = self._t
            self.decir(f"espero parado a que se abra el semáforo (a {z.rojo_m:.0f} m)")
        elif self._t - self._rojo_desde > ROJO_S:
            self.fase, self.motivo = Fase.FIN, f"el semáforo en rojo a {z.rojo_m:.0f} m no se abre"
        return self.palanca.seguro

    def _en_marcha(self, z: Visto, v: float, propios: list[Tramo]) -> float:
        self.fase = Fase.ACELERA
        if self._frena_solo(z.bar):
            self.asegurar("el tren frena por su cuenta: mira el Acknowledge y el hombre muerto")
            return self.palanca.seguro
        tope = self._tope(z.limite_ms)
        sitio = cabe(v, self.a_confort_ms2, propios, v * REACCION_S)
        self._empuja = sitio and (v < tope - MANTENER_MS or (self._empuja and v < tope))
        if not self._empuja:
            self._arranca_desde = None
            return self.palanca.neutro
        if v > 0.5:
            self._arranca_desde = None
        elif self._arranca_desde is None:
            self._arranca_desde = self._t
        elif self._t - self._arranca_desde >= NO_ARRANCA_S:
            self.asegurar("el tren no arranca: mira las puertas y el inversor")
            return self.palanca.seguro
        t = self.palanca.tracciones
        return t[len(t) // 2] if v > tope - SUAVE_MS else t[-1]

    def _tope(self, limite: float | None) -> float:
        """Lo más deprisa que se va aquí. Sin límite leído, despacio."""
        if limite is None:
            return min(LENTA_MS, self.v_max_ms)
        return min(limite - min(BAJO_LIMITE_MS, 0.1 * limite), self.v_max_ms)

    # ------------------------------------------------------------ vigilar

    def _mirar_si_frena(self, z: Visto, posicion: float) -> None:
        """Con el freno máximo puesto, el tren tiene que frenar."""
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

    def _frena_solo(self, bar: float | None) -> bool:
        """Sin freno pedido, el cilindro sube. Cuenta desde lo más bajo que ha estado."""
        if bar is None:
            return False
        self._bar_base = bar if self._bar_base is None else min(self._bar_base, bar)
        self._solo = self._solo + 1 if bar > self._bar_base + SE_FRENA_SOLO_BAR else 0
        return self._solo >= 3

    def _decir_una(self, texto: str) -> None:
        if texto != self._dicho:
            self._dicho = texto
            self.decir(texto)
