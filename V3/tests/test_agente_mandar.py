"""Fase 5, paso 3: el agente manda el freno y lo suelta (tecla, fichero, orden perdida, final)."""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import cast

import pytest

from autopiloto.adaptadores.mod.contrato import (
    Ciclo,
    EjeOrden,
    EstadoOrden,
    Evento,
    Mensaje,
    Saludo,
)
from autopiloto.adaptadores.mod.ficheros import TransporteFicheros
from autopiloto.agente.parar import Parar, codigo_tecla
from autopiloto.agente.vivo import GENERACION, Agente
from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.montaje import montar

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
SALUDO = Saludo("3.1", "falso", "s1", "RVM_NYH_MNR_M3a-B_C", (), ("entrada",), 200)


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

    def mensajes_nuevos(self) -> list[Mensaje]:
        salida, self.pendientes = self.pendientes, []
        return salida

    def escribir_config(self, config: dict[str, object]) -> None:
        self.config = GENERACION
        self.pendientes.append(Evento("config_aplicada", 0.0, {"generacion": GENERACION}))

    def escribir_orden(self, orden: dict[str, object]) -> None:
        self.ordenes.append(orden)
        id_orden, ejes = orden["id"], orden["ejes"]
        assert isinstance(id_orden, int) and isinstance(ejes, Mapping)
        ejes = cast("Mapping[str, float]", ejes)
        if id_orden == self.ultimo_id:
            return
        self.ultimo_id = id_orden
        if ejes:
            pedido = float(ejes["freno"])
            if self.mueve:
                self.palanca = pedido
            self.estado = EstadoOrden(
                id_orden, "aplicada", {"freno": EjeOrden(pedido, self.palanca)}
            )
        elif id_orden != 0:
            self.estado = EstadoOrden(id_orden, "aplicada", {})

    def leer_ciclo(self) -> Ciclo | None:
        self.seq += 1
        v = {CAMPOS[k]: x for k, x in self.valores.items()} | {PALANCA: self.palanca}
        return Ciclo(self.seq, self.seq * 0.1, self.config, v, {}, orden=self.estado)

    @property
    def ultima(self) -> dict[str, object]:
        return self.ordenes[-1]


def _agente(
    tmp_path: Path, mod: ModFalso, parar: list[str | None] | None = None
) -> tuple[Agente, list[str]]:
    consola: list[str] = []
    paradas = iter(parar or [])

    def pedir_parar() -> str | None:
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
    assert mod.ultima["ejes"] == {"freno": mod.palanca}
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


def test_la_tecla_suelta_y_ya_solo_mira(tmp_path: Path) -> None:
    mod = ModFalso(tmp_path / "puente")
    agente, consola = _agente(tmp_path, mod, [None] * 20 + ["tecla F8"])
    for _ in range(21):
        agente.vuelta()
    palanca, suelto = mod.palanca, mod.ultima
    assert palanca < 0.72 and suelto["ejes"] == {}
    for _ in range(30):  # el cartel sigue ahí: el núcleo pediría más freno
        agente.vuelta()
    assert mod.palanca == palanca  # nadie la toca
    assert {o["id"] for o in mod.ordenes[21:]} == {suelto["id"]}
    agente.cerrar()
    assert mod.ultima["id"] == suelto["id"]  # no suelta dos veces
    assert any("tecla F8" in x and "solo mirando" in x for x in consola)
    sueltas = [x for x in _conduccion(tmp_path) if x.get("evento") == "suelta"]
    assert len(sueltas) == 1 and sueltas[0]["seq"] is not None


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


# ---------------------------------------------------------------- parar


@pytest.mark.parametrize(("nombre", "codigo"), [("F8", 0x77), ("f1", 0x70), ("Pausa", 0x13)])
def test_codigo_tecla(nombre: str, codigo: int) -> None:
    assert codigo_tecla(nombre) == codigo


@pytest.mark.parametrize("nombre", ["F13", "A", ""])
def test_tecla_no_admitida(nombre: str) -> None:
    with pytest.raises(ValueError, match="tecla no admitida"):
        codigo_tecla(nombre)


def test_parar_con_el_fichero(tmp_path: Path) -> None:
    fichero = tmp_path / "PARAR"
    fichero.write_text("de otra vez")
    parar = Parar(fichero, tecla=None)
    assert not fichero.exists()  # el de otra vez no cuenta
    assert not parar.con_tecla and parar() is None
    fichero.write_text("")
    assert parar() == "fichero PARAR" and not fichero.exists()
    assert parar() is None
