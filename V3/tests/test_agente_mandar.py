"""Fase 5, paso 3: el agente manda el freno y lo suelta (tecla, fichero, orden perdida, final)."""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import cast

import pytest

from autopiloto.adaptadores.ficheros.sesion import leer
from autopiloto.adaptadores.mod.contrato import (
    Ciclo,
    EjeOrden,
    EstadoOrden,
    Evento,
    Mensaje,
    Saludo,
)
from autopiloto.adaptadores.mod.ficheros import TransporteFicheros
from autopiloto.agente.parar import Parar, Peticion, codigo_tecla, flanco
from autopiloto.agente.replay import repetir
from autopiloto.agente.vivo import Agente
from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.montaje import montar
from autopiloto.panel.estado import EstadoPanel

CAMPOS = {
    k: v
    for k, v in montar(cargar("m3a_mnr"), cargar_muescas("m3a_mnr")).campos.items()
    if isinstance(v, str)
}
PALANCA = CAMPOS["mando_freno"]
CARTEL = {
    "velocidad_ms": 20.0,
    "aceleracion_ms2": 0.0,
    "limite_ms": 26.8,
    "limite_siguiente_ms": 10.0,
    "dist_limite_cm": 30000,
}
"""Un cartel de 22 mph a 300 m yendo a 45 mph: hay que frenar ya."""
SALUDO = Saludo("3.2", "falso", "s1", "RVM_NYH_MNR_M3a-B_C", (), ("entrada",), 200)


class ModFalso(TransporteFicheros):
    """Hace de mod en memoria: aplica la orden con ``id`` nuevo y la contesta en el ciclo."""

    def __init__(self, carpeta: Path, mueve: bool = True) -> None:
        super().__init__(carpeta)
        self.mueve = mueve
        """``False``: la palanca no se mueve nunca (la orden no se confirma)."""
        self.pendientes: list[Mensaje] = [SALUDO]
        self.palanca = 0.72
        self.ultimo_id: int | None = None
        self.estado: EstadoOrden | None = None
        self.ordenes: list[dict[str, object]] = []
        self.seq = 0
        self.valores: Mapping[str, object] = CARTEL
        self.config = 0
        self.config_escrita: int | None = None
        self.pedido: float | None = None
        self.antes: float | None = None
        self.leido: float | None = None

    def mensajes_nuevos(self) -> list[Mensaje]:
        salida, self.pendientes = self.pendientes, []
        return salida

    def escribir_config(self, config: dict[str, object]) -> None:
        generacion = config["generacion"]
        assert isinstance(generacion, int)
        self.config_escrita = generacion

    def escribir_orden(self, orden: dict[str, object]) -> None:
        """Hace de un ciclo del mod: con una orden de otra generación relee la config (§ 7.1);
        luego lee la palanca (``antes``, 3.2) y aplica."""
        self.ordenes.append(orden)
        if orden["config"] != self.config and self.config_escrita not in (None, self.config):
            assert self.config_escrita is not None
            self.config = self.config_escrita
            self.pendientes.append(Evento("config_aplicada", 0.0, {"generacion": self.config}))
        self.antes = self.palanca
        id_orden, ejes = orden["id"], orden["ejes"]
        assert isinstance(id_orden, int) and isinstance(ejes, Mapping)
        ejes = cast("Mapping[str, float]", ejes)
        if id_orden == self.ultimo_id:
            self.leido = self.palanca
            return
        self.ultimo_id = id_orden
        if ejes:
            self.pedido = float(ejes["freno"])
            if self.mueve:
                self.palanca = self.pedido
            self.estado = EstadoOrden(id_orden, "aplicada", {})
        elif id_orden != 0:
            self.pedido = None
            self.estado = EstadoOrden(id_orden, "aplicada", {})
        self.leido = self.palanca  # el mod lee después de escribir

    def leer_ciclo(self) -> Ciclo | None:
        self.seq += 1
        v = {CAMPOS[k]: x for k, x in self.valores.items()} | {PALANCA: self.palanca}
        dist = self.valores.get("dist_limite_cm")
        if isinstance(dist, int):
            v[CAMPOS["dist_limite_cm"]] = dist - self.seq  # quieta del todo sería un cartel falso
        estado = self.estado
        if estado is not None and self.pedido is not None:
            eje = EjeOrden(self.pedido, self.leido, antes=self.antes)
            estado = EstadoOrden(estado.id, estado.estado, {"freno": eje})
        return Ciclo(self.seq, self.seq * 0.1, self.config, v, {}, orden=estado)

    @property
    def ultima(self) -> dict[str, object]:
        return self.ordenes[-1]


def _agente(
    tmp_path: Path, mod: ModFalso, parar: list[Peticion | None] | None = None
) -> tuple[Agente, list[str]]:
    consola: list[str] = []
    paradas = iter(parar or [])

    def pedir_parar() -> Peticion | None:
        return next(paradas, None)

    agente = Agente(
        mod, logs=tmp_path / "logs", consola=consola.append, mandar=True, parar=pedir_parar
    )
    return agente, consola


def _conduccion(tmp_path: Path) -> list[dict[str, object]]:
    fichero = next((tmp_path / "logs").glob("*_conduccion.jsonl"))
    return [json.loads(x) for x in fichero.read_text("utf-8").splitlines()]


# ---------------------------------------------------------------- mandar


def test_manda_el_freno_y_lo_suelta_al_terminar(tmp_path: Path) -> None:
    mod = ModFalso(tmp_path / "puente")
    agente, consola = _agente(tmp_path, mod)
    for _ in range(30):
        agente.vuelta()
    assert mod.palanca < 0.72  # frena de verdad
    assert mod.ultima["ejes"] == {"freno": pytest.approx(mod.palanca, abs=1e-3)}
    id_frenando = mod.ultima["id"]
    assert isinstance(id_frenando, int) and id_frenando > 0
    agente.cerrar()
    assert mod.ultima["ejes"] == {} and mod.ultima["id"] == id_frenando + 1  # «suelto»
    assert mod.estado is not None and mod.estado.estado == "aplicada" and not mod.estado.ejes
    assert not agente.errores
    lineas = _conduccion(tmp_path)
    assert lineas[0]["modo_agente"] == "mandar"
    eventos = [x["evento"] for x in lineas if x["tipo"] == "evento"]
    assert "manda" in eventos and eventos[-1] == "suelta"
    assert any("fin del agente" in x for x in consola)


def test_no_manda_hasta_que_el_mod_lee_con_la_config(tmp_path: Path) -> None:
    mod = ModFalso(tmp_path / "puente")
    mod.escribir_config = lambda config: None  # el mod no aplica la config
    agente, _ = _agente(tmp_path, mod)
    for _ in range(20):
        agente.vuelta()
    assert {o["id"] for o in mod.ordenes} == {0} and mod.palanca == 0.72


F8 = Peticion("tecla F8", alterna=True)
FICHERO = Peticion("fichero PARAR")


def test_la_tecla_suelta_y_ya_solo_mira(tmp_path: Path) -> None:
    mod = ModFalso(tmp_path / "puente")
    agente, consola = _agente(tmp_path, mod, [None] * 20 + [F8])
    for _ in range(22):  # la 1.ª vuelta, el mod lee la config con la orden: manda desde la 2.ª
        agente.vuelta()
    palanca, suelto = mod.palanca, mod.ultima
    assert palanca < 0.72 and suelto["ejes"] == {}
    for _ in range(30):  # el cartel sigue ahí: el núcleo pediría más freno
        agente.vuelta()
    assert mod.palanca == palanca  # nadie la toca
    assert {o["id"] for o in mod.ordenes[22:]} == {suelto["id"]}
    agente.cerrar()
    assert mod.ultima["id"] == suelto["id"]  # no suelta dos veces
    assert any("tecla F8" in x and "solo mirando" in x for x in consola)
    sueltas = [x for x in _conduccion(tmp_path) if x.get("evento") == "suelta"]
    assert len(sueltas) == 1 and sueltas[0]["seq"] is not None


def test_otra_f8_le_devuelve_el_mando(tmp_path: Path) -> None:
    mod = ModFalso(tmp_path / "puente")
    agente, consola = _agente(tmp_path, mod, [None] * 20 + [F8] + [None] * 30 + [F8])
    for _ in range(21):
        agente.vuelta()
    suelto = cast("int", mod.ultima["id"])
    mod.palanca = 0.85  # el jugador la lleva y tracciona
    for _ in range(31):
        agente.vuelta()
    assert mod.palanca == 0.85
    for _ in range(30):  # el cartel sigue ahí: vuelve a frenar
        agente.vuelta()
    assert agente.sesion is not None and agente.sesion.mandando
    assert mod.palanca < 0.72 and cast("int", mod.ultima["id"]) > suelto
    assert not agente.errores and any("vuelve a mandar el freno" in x for x in consola)
    assert not any("el jugador ha movido" in x for x in consola)  # no es una toma
    agente.cerrar()
    sesion = leer(next((tmp_path / "logs").glob("*_conduccion.jsonl")))
    envios = [c["envio"] for c in sesion.ciclos]
    assert "reenviada" not in envios and "perdida" not in envios
    assert repetir(sesion).igual  # el log basta también con la vuelta
    assert sum(x.get("evento") == "manda" for x in _conduccion(tmp_path)) == 2


@pytest.mark.parametrize("pide", [F8, FICHERO])
def test_al_cambiar_de_cabina_lo_soltado_sigue_suelto(tmp_path: Path, pide: Peticion) -> None:
    mod = ModFalso(tmp_path / "puente")
    agente, _ = _agente(tmp_path, mod, [None] * 20 + [pide] + [None] * 30 + [F8])
    for _ in range(21):
        agente.vuelta()
    mod.pendientes.append(SALUDO)  # el mod vuelve a empezar con la otra cabina
    mod.palanca = 0.72
    for _ in range(30):
        agente.vuelta()
    assert agente.sesion is not None and not agente.sesion.mandando and mod.palanca == 0.72
    for _ in range(30):
        agente.vuelta()
    assert agente.sesion.mandando is (pide is F8)  # solo la tecla tiene vuelta
    assert (mod.palanca < 0.72) is (pide is F8)
    agente.cerrar()


def test_al_cambiar_de_cabina_mandando_sigue_mandando(tmp_path: Path) -> None:
    mod = ModFalso(tmp_path / "puente")
    agente, _ = _agente(tmp_path, mod)
    for _ in range(20):
        agente.vuelta()
    mod.pendientes.append(SALUDO)
    for _ in range(20):
        agente.vuelta()
    assert agente.sesion is not None and agente.sesion.mandando
    agente.cerrar()


def test_tras_el_fichero_la_f8_no_devuelve_el_mando(tmp_path: Path) -> None:
    for i, pide in enumerate(([FICHERO, F8], [F8, FICHERO, F8])):  # también ya soltada por F8
        mod = ModFalso(tmp_path / f"puente{i}")
        agente, consola = _agente(tmp_path / str(i), mod, [None] * 20 + pide)
        for _ in range(50):
            agente.vuelta()
        assert agente.sesion is not None and not agente.sesion.mandando
        assert any("reinicia el agente" in x for x in consola)
        agente.cerrar()


def test_tras_perder_la_orden_la_f8_no_devuelve_el_mando(tmp_path: Path) -> None:
    mod = ModFalso(tmp_path / "puente", mueve=False)
    agente, consola = _agente(tmp_path, mod, [None] * 70 + [F8])
    for _ in range(90):
        agente.vuelta()
    assert agente.sesion is not None and not agente.sesion.mandando and mod.ultima["ejes"] == {}
    assert any("reinicia el agente" in x for x in consola)


def test_solo_mirando_la_f8_no_hace_nada(tmp_path: Path) -> None:
    mod = ModFalso(tmp_path / "puente")
    agente = Agente(mod, logs=tmp_path / "logs", consola=lambda _: None, parar=lambda: F8)
    for _ in range(30):
        agente.vuelta()
    assert {o["id"] for o in mod.ordenes} == {0}


def test_si_el_jugador_mueve_la_palanca_cede_sin_dejar_de_mandar(tmp_path: Path) -> None:
    """Paso 4: el núcleo cede (orden «suelto») y anota; el agente no se apaga como con F8."""
    mod = ModFalso(tmp_path / "puente")
    agente, consola = _agente(tmp_path, mod)
    for _ in range(20):
        agente.vuelta()
    assert mod.palanca < 0.72
    for _ in range(10):  # el jugador la pone en 0,45 y la mantiene
        mod.palanca = 0.45
        agente.vuelta()
    assert mod.ultima["ejes"] == {} and mod.palanca == 0.45
    assert agente.sesion is not None and agente.sesion.mandando  # sigue: volverá al acabar
    assert any("el jugador ha movido la palanca" in x for x in consola)
    eventos = [x for x in _conduccion(tmp_path) if x.get("evento") == "jugador"]
    assert eventos and eventos[0]["cambio"] == "toma"


def test_si_la_orden_no_se_confirma_suelta(tmp_path: Path) -> None:
    mod = ModFalso(tmp_path / "puente", mueve=False)
    agente, consola = _agente(tmp_path, mod)
    for _ in range(60):
        agente.vuelta()
    assert mod.ultima["ejes"] == {}
    assert any("la orden no se confirma" in x for x in consola)


def test_sin_mandar_nunca_escribe_un_id(tmp_path: Path) -> None:
    mod = ModFalso(tmp_path / "puente")
    agente = Agente(mod, logs=tmp_path / "logs", consola=lambda _: None)
    for _ in range(30):
        agente.vuelta()
    agente.cerrar()
    assert {o["id"] for o in mod.ordenes} == {0} and mod.palanca == 0.72


# ---------------------------------------------------------------- panel (paso 6)


def test_el_agente_alimenta_el_panel(tmp_path: Path) -> None:
    panel = EstadoPanel()
    agente = Agente(
        ModFalso(tmp_path / "puente"),
        logs=tmp_path / "logs",
        consola=lambda _: None,
        mandar=True,
        panel=panel,
    )
    for _ in range(20):
        agente.vuelta()
    foto = panel.foto()
    assert foto["modo_agente"] == "manda el freno"
    assert isinstance(foto["ahora"], dict) and foto["ahora"]["modo"] == "frenar"
    assert isinstance(foto["sesion"], dict) and foto["sesion"]["modo_agente"] == "mandar"
    agente.cerrar()
    assert panel.foto()["sesion"] is None


class PanelRoto(EstadoPanel):
    def ciclo(self, *args: object, **kwargs: object) -> None:
        raise RuntimeError("roto")


def test_si_el_panel_falla_el_agente_sigue_frenando(tmp_path: Path) -> None:
    mod = ModFalso(tmp_path / "puente")
    consola: list[str] = []
    agente = Agente(
        mod, logs=tmp_path / "logs", consola=consola.append, mandar=True, panel=PanelRoto()
    )
    for _ in range(30):
        agente.vuelta()
    assert agente.panel is None and mod.palanca < 0.72
    assert sum("el panel ha fallado" in x for x in consola) == 1


# ---------------------------------------------------------------- parar


@pytest.mark.parametrize(("nombre", "codigo"), [("F8", 0x77), ("f1", 0x70), ("Pausa", 0x13)])
def test_codigo_tecla(nombre: str, codigo: int) -> None:
    assert codigo_tecla(nombre) == codigo


@pytest.mark.parametrize("nombre", ["F13", "A", ""])
def test_tecla_no_admitida(nombre: str) -> None:
    with pytest.raises(ValueError, match="tecla no admitida"):
        codigo_tecla(nombre)


def test_una_pulsacion_larga_cuenta_una_vez() -> None:
    #         inicio, suelta, abajo (repite), arriba con el bit 1, nada, toque entre vueltas, nada
    estados = iter([1, 0, 0x8001, 0x8001, 0x8000, 1, 0, 1, 0])
    pulsada = flanco(lambda: next(estados))
    assert [pulsada() for _ in range(8)] == [False, True, False, False, False, False, True, False]


def test_parar_con_el_fichero(tmp_path: Path) -> None:
    fichero = tmp_path / "PARAR"
    fichero.write_text("de otra vez")
    parar = Parar(fichero, tecla=None)
    assert not fichero.exists()  # el de otra vez no cuenta
    assert not parar.con_tecla and parar() is None
    fichero.write_text("")
    assert parar() == FICHERO and not fichero.exists()
    assert parar() is None


# ---------------------------------------------------------------- generación de la config


def test_otro_arranque_hace_que_el_mod_relea_la_config(tmp_path: Path) -> None:
    """El mod ya tiene la config de un agente anterior: el nuevo manda otra y la usa (deuda)."""
    mod = ModFalso(tmp_path / "puente")
    primero, _ = _agente(tmp_path, mod)
    for _ in range(5):
        primero.vuelta()
    primero.cerrar()
    vieja = mod.config
    assert vieja == primero.generacion > 0

    mod.pendientes = [SALUDO]  # el mismo tren, sin recargarlo
    segundo, consola = _agente(tmp_path, mod)
    segundo.vuelta()
    assert segundo.generacion > vieja and mod.ultima["config"] == segundo.generacion
    assert mod.config == segundo.generacion  # relee config.json con la primera orden
    for _ in range(5):
        segundo.vuelta()
    assert any("config aplicada" in x for x in consola)
    assert any("manda el freno" in x for x in consola)
    segundo.cerrar()


def test_cada_tren_lleva_su_generacion(tmp_path: Path) -> None:
    mod = ModFalso(tmp_path / "puente")
    agente, _ = _agente(tmp_path, mod)
    agente.vuelta()
    una = agente.generacion
    mod.pendientes = [SALUDO]  # otro saludo: otro tren (o el mismo, recargado)
    agente.vuelta()
    assert agente.generacion > una and mod.ultima["config"] == agente.generacion
    agente.cerrar()


def test_los_eventos_de_config_de_otro_arranque_no_cuentan(tmp_path: Path) -> None:
    mod = ModFalso(tmp_path / "puente")
    vieja = Evento("config_rechazada", 0.0, {"generacion": 5, "motivos": ["de antes"]})
    mod.pendientes = [SALUDO, Evento("config_aplicada", 0.0, {"generacion": 5}), vieja]
    agente, consola = _agente(tmp_path, mod)
    agente.vuelta()
    assert not agente.errores and not any("config aplicada" in x for x in consola)
    agente.vuelta()  # la de verdad, con su generación
    assert any("config aplicada" in x for x in consola)
    mala = Evento("config_rechazada", 0.0, {"generacion": agente.generacion, "motivos": ["x"]})
    mod.pendientes.append(mala)
    agente.vuelta()
    assert agente.errores == ["el mod rechazó la config: ['x']"]
    agente.cerrar()


# ---------------------------------------------------------------- ids de las órdenes


def test_el_mod_ya_vio_el_id_1_y_la_primera_orden_no_se_pierde(tmp_path: Path) -> None:
    """Como en el juego (2026-12-06): tras ``humo_puente`` o un agente anterior, el mod tiene el
    ``id`` 1 y no aplica otra orden con ese ``id``."""
    mod = ModFalso(tmp_path / "puente")
    mod.ultimo_id = 1
    mod.estado = EstadoOrden(1, "aplicada", {})
    mod.pedido = 0.72  # lo que pidió el humo
    agente, consola = _agente(tmp_path, mod)
    for _ in range(30):
        agente.vuelta()
    assert mod.palanca < 0.72  # la primera orden de freno se aplica
    assert not any("suelta" in x for x in consola) and not agente.errores
    ids = [cast("int", o["id"]) for o in mod.ordenes if o["id"] != 0]
    assert ids and min(ids) > agente.generacion  # ids de este arranque
    agente.cerrar()
    ciclos = leer(next((tmp_path / "logs").glob("*_conduccion.jsonl"))).ciclos
    envios = [c["envio"] for c in ciclos]
    assert "confirmada" in envios and "reenviada" not in envios  # sin el id 2 de rescate, ~1 s


def test_los_logs_llevan_los_ids_del_nucleo(tmp_path: Path) -> None:
    """El técnico guarda lo que entra en ``paso()``: el replay no sabe de la base."""
    mod = ModFalso(tmp_path / "puente")
    agente, _ = _agente(tmp_path, mod)
    for _ in range(30):
        agente.vuelta()
    agente.cerrar()
    sesion = leer(next((tmp_path / "logs").glob("*_conduccion.jsonl")))
    respuestas = [c["respuesta"] for c in sesion.ciclos if c.get("respuesta")]
    assert respuestas and all(0 < r["id"] < 100 for r in respuestas)  # type: ignore[index]
    assert repetir(sesion).igual


@pytest.mark.parametrize(
    ("coches", "factor", "tau"), [(8, 0.94, 1.15), (6, 1.0, 0.9), (12, 1.0, 0.9), (None, 1.0, 0.9)]
)
def test_usa_la_ficha_de_sus_coches(
    tmp_path: Path, coches: int | None, factor: float, tau: float
) -> None:
    """Con 12 coches (sin formación) o sin saberlo, la general: nunca deja de conducir."""
    mod = ModFalso(tmp_path / "puente")
    mod.valores = CARTEL if coches is None else {**CARTEL, "coches": coches, "masa_kg": 470000.0}
    agente, _ = _agente(tmp_path, mod)
    for _ in range(30):
        agente.vuelta()
    assert mod.palanca < 0.72 and not agente.errores
    agente.cerrar()
    sesion = leer(next((tmp_path / "logs").glob("*_conduccion.jsonl")))
    assert sesion.config is not None
    fisica = cast("dict[str, dict[str, float]]", sesion.config["valores"])["fisica"]
    assert (fisica["factor_freno"], fisica["tau_s"]) == (factor, tau)
    assert repetir(sesion).igual  # el replay usa la misma ficha
