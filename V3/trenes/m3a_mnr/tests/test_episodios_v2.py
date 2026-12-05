"""Los episodios de V2 en la M3A (0008): fixtures que V3 tendrá que igualar o mejorar.

Se comprueba que se leen, que V2 cumple en ellos lo que dice la línea base y que V3, en el
simulador (Fase 3), no pasa del límite ni frena de emergencia arrancando como cada episodio.
"""

import json
from pathlib import Path

import pytest

from autopiloto.adaptadores.ficheros.log_v2 import leer_log_v2
from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.montaje import montar
from autopiloto.nucleo.medidas import MPH_A_MS
from autopiloto.simulador.bucle import simular
from autopiloto.simulador.escenario import desde_episodio
from autopiloto.simulador.tren import FisicaSim

CARPETA = Path(__file__).parent / "episodios_v2"
FICHEROS = sorted(CARPETA.glob("*.jsonl"))


def _cabecera(f: Path) -> dict[str, object]:
    with f.open(encoding="utf-8") as fh:
        return json.loads(fh.readline())


def test_el_indice_cuadra_con_los_ficheros() -> None:
    indice = json.loads((CARPETA / "indice.json").read_text(encoding="utf-8"))
    assert sorted(e["fichero"] for e in indice["episodios"]) == [f.name for f in FICHEROS]
    assert len(FICHEROS) == 46


@pytest.mark.parametrize("f", FICHEROS, ids=lambda f: f.stem)
def test_episodio_legible_y_dentro_de_su_ventana(f: Path) -> None:
    cab = _cabecera(f)
    muestras = list(leer_log_v2(f))
    assert len(muestras) > 100
    t0, t1 = float(cab["t_inicio_s"]), float(cab["t_fin_s"])  # type: ignore[arg-type]
    assert all(t0 <= m.medidas.t_s <= t1 for m in muestras)


@pytest.mark.parametrize("f", [f for f in FICHEROS if "_cartel_" in f.name], ids=lambda f: f.stem)
def test_v2_respeta_el_cartel(f: Path) -> None:
    datos = _cabecera(f)["datos"]
    assert isinstance(datos, dict)
    assert datos["v_max_despues_ms"] <= datos["limite_despues_ms"] + MPH_A_MS


# ------------------------------------------------------------------ V3 en el simulador (Fase 3)

CONFIG = cargar("m3a_mnr")
PIEZAS = montar(CONFIG, cargar_muescas("m3a_mnr"))
FISICA = FisicaSim.de_config(CONFIG)


@pytest.mark.parametrize("f", FICHEROS, ids=lambda f: f.stem)
def test_v3_en_el_simulador_no_pasa_del_limite_ni_frena_de_emergencia(f: Path) -> None:
    """0008: V3 iguala o mejora a V2. Arranca como la primera muestra; el conductor acelera."""
    esc = desde_episodio(f.stem, next(iter(leer_log_v2(f))).medidas)
    assert esc is not None
    r = simular(esc, PIEZAS, FISICA)
    assert not r.pasa_cartel and not r.excede, (r.v_cartel_ms, r.exceso_max_ms)
    assert "emergencia" not in r.modos
    assert r.decel_max_ms2 <= FISICA.puntos[0][1]
