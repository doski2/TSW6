"""El agente con un tren recién añadido: sin ``formaciones.json`` y sin comprobar (Class 323)."""

import json
import shutil
from pathlib import Path

import pytest

from autopiloto.adaptadores.mod.contrato import Ciclo, Mensaje, Saludo
from autopiloto.adaptadores.mod.ficheros import TransporteFicheros
from autopiloto.agente.parar import Peticion
from autopiloto.agente.vivo import Agente
from autopiloto.config.esquemas import RAIZ_V3

CLASE = "RVM_BCC_WRM_Class323_DMS_A_C"
FRENAR_YA = {
    "Function.HUD_GetSpeed.Speed (ms)": 20.0,
    "Function.HUD_GetAcceleration.Acceleration (ms2)": 0.0,
    "DriverAid.Data.SpeedLimit": 15.0,
    "PowerBrakeHandle.Property.CurrentInputValue": 0.0,
    "Tren.Coches": 3,
    "Tren.MasaFormacion": 121400,
}


class ModQuieto(TransporteFicheros):
    """Aplica la config y guarda las órdenes; el tren va siempre por encima del límite."""

    def __init__(self, carpeta: Path) -> None:
        super().__init__(carpeta)
        self.pendientes: list[Mensaje] = [Saludo("3.5", "falso", "s", CLASE, (), ("entrada",), 200)]
        self.ordenes: list[dict[str, object]] = []
        self.seq, self.config = 0, 0

    def mensajes_nuevos(self) -> list[Mensaje]:
        salida, self.pendientes = self.pendientes, []
        return salida

    def escribir_config(self, config: dict[str, object]) -> None:
        generacion = config["generacion"]
        assert isinstance(generacion, int)
        self.config = generacion

    def escribir_orden(self, orden: dict[str, object]) -> None:
        self.ordenes.append(orden)

    def leer_ciclo(self) -> Ciclo | None:
        self.seq += 1
        return Ciclo(self.seq, self.seq * 0.1, self.config, FRENAR_YA, {})


def _raiz(tmp_path: Path, solo_mirar: bool) -> Path:
    raiz = tmp_path / "v3"
    for carpeta in ("esquemas", "config"):
        shutil.copytree(RAIZ_V3 / carpeta, raiz / carpeta)
    tren = raiz / "trenes" / "class_323"
    tren.mkdir(parents=True)
    shutil.copy(RAIZ_V3 / "trenes" / "indice.txt", raiz / "trenes")
    for f in ("tren.json", "fisica.json", "campos.json", "muescas.json"):
        shutil.copy(RAIZ_V3 / "trenes" / "class_323" / f, tren)
    d = json.loads((tren / "tren.json").read_text(encoding="utf-8"))
    d["solo_mirar"] = solo_mirar
    (tren / "tren.json").write_text(json.dumps(d), encoding="utf-8")
    return raiz


@pytest.mark.parametrize("solo_mirar", [True, False])
def test_sin_formaciones_no_se_cae_y_solo_mirar_no_manda(tmp_path: Path, solo_mirar: bool) -> None:
    # 2026-12-23, primera vez con la 323 en TSW 7: KeyError «sesion.formacion» en el primer ciclo.
    mod = ModQuieto(tmp_path / "puente")
    consola: list[str] = []
    f8 = iter([None] * 10 + [Peticion("tecla F8", alterna=True)] * 2)
    agente = Agente(
        mod,
        raiz=_raiz(tmp_path, solo_mirar),
        logs=tmp_path / "logs",
        consola=consola.append,
        mandar=True,
        parar=lambda: next(f8, None),
    )
    for _ in range(20):
        agente.vuelta()
    agente.cerrar()
    assert any("3 coches: ficha general" in x for x in consola)
    assert any(o["ejes"] for o in mod.ordenes) is not solo_mirar
    assert any("V3 solo mira" in x for x in consola) is solo_mirar
    cabecera = next((tmp_path / "logs").glob("*_conduccion.jsonl")).read_text("utf-8")
    modo = "mirar" if solo_mirar else "mandar"
    assert json.loads(cabecera.splitlines()[0])["modo_agente"] == modo
