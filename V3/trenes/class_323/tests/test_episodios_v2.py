"""Los episodios de V2 en la Class 323 (0008), con V3 conduciendo en el simulador."""

import json
from pathlib import Path

import pytest

from autopiloto.adaptadores.ficheros.log_v2 import leer_log_v2
from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.montaje import montar
from autopiloto.simulador.bucle import simular
from autopiloto.simulador.escenario import desde_episodio
from autopiloto.simulador.tren import FisicaSim

CARPETA = Path(__file__).parent / "episodios_v2"
FICHEROS = sorted(CARPETA.glob("*.jsonl"))
CONFIG = cargar("class_323")
PIEZAS = montar(CONFIG, cargar_muescas("class_323"))
FISICA = FisicaSim.de_config(CONFIG)
ACELERA_AL_FINAL = {
    "20261023T221121Z_emergencia_v2_0848.3s",
    "20261023T221121Z_emergencia_v2_0850.7s",
    "20261023T223846Z_cartel_1093.2s",
}
"""V3 suelta ya por debajo del límite nuevo y el conductor simulado vuelve a dar tracción hasta
justo antes del cartel: 0,2–0,3 s de ``emergencia``, sin exceso que cuente (ADR 0018)."""


def test_el_indice_cuadra_con_los_ficheros() -> None:
    indice = json.loads((CARPETA / "indice.json").read_text(encoding="utf-8"))
    assert sorted(e["fichero"] for e in indice["episodios"]) == [f.name for f in FICHEROS]
    assert len(FICHEROS) == 14


@pytest.mark.parametrize("f", FICHEROS, ids=lambda f: f.stem)
def test_v3_respeta_el_limite(f: Path) -> None:
    esc = desde_episodio(f.stem, next(iter(leer_log_v2(f))).medidas)
    assert esc is not None
    r = simular(esc, PIEZAS, FISICA)
    assert not r.pasa_cartel and not r.excede and not r.perdida
    assert r.modos.get("emergencia", 0) <= (3 if f.stem in ACELERA_AL_FINAL else 0)
