"""La lista común de nombres de campo (``esquemas/campos.v1.json``): cerrada y sin sueltos."""

import json
from pathlib import Path

import pytest

from autopiloto.adaptadores.ficheros.conduccion import MOJADO
from autopiloto.config.carga import cargar
from autopiloto.config.errores import ErrorDeConfig
from autopiloto.config.esquemas import RAIZ_V3, leer_json, validar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.herramientas import analisis_parada, capturas_freno
from autopiloto.medir.programa import PIDE_RECONOCER
from autopiloto.montaje import montar
from autopiloto.nucleo.medidas import NOMBRES_PROPIOS
from autopiloto.nucleo.mundo import USA_EL_NUCLEO
from autopiloto.nucleo.normalizar import en_si
from autopiloto.panel.estado import AVISOS

ESQUEMA = json.loads((RAIZ_V3 / "esquemas" / "campos.v1.json").read_text("utf-8"))
LISTA: frozenset[str] = frozenset(ESQUEMA["properties"]) - {"esquema"}
EN_SI = frozenset(en_si(n, 0.0)[0] for n in LISTA)
"""Como los ve el núcleo: ``dist_senal_cm`` ya es ``dist_senal_m``."""
CALCULADOS = frozenset({"senal_roja"})
"""No los da el juego: salen de otros al normalizar."""
TRENES = sorted((RAIZ_V3 / "trenes").glob("*/campos.json"))


def _de(fichero: Path) -> frozenset[str]:
    return frozenset(k for k in leer_json(fichero) if not k.startswith("_")) - {"esquema"}


def test_un_nombre_que_no_esta_en_la_lista_no_carga() -> None:
    bueno = {"esquema": "tsw6-campos/1", "velocidad_ms": "V", "mando_freno": "M", "_nota": "x"}
    assert validar(bueno, "campos.json")
    with pytest.raises(ErrorDeConfig, match="dvd_avisa"):
        validar({**bueno, "dvd_avisa": "X"}, "campos.json")


def test_lo_que_pide_el_codigo_esta_en_la_lista() -> None:
    usados = (
        set(NOMBRES_PROPIOS)
        | set(USA_EL_NUCLEO)
        | {n for n, _ in AVISOS}
        | {*MOJADO, PIDE_RECONOCER}
    )
    usados |= {*analisis_parada.GENERICOS.values(), *capturas_freno.GENERICOS.values()}
    for f in TRENES:
        for p in montar(cargar(f.parent.name), cargar_muescas(f.parent.name)).politicas:
            usados |= p.necesita
    assert {en_si(n, 0.0)[0] for n in usados} - EN_SI - CALCULADOS == set()


def test_cada_aviso_del_panel_lo_da_algun_tren() -> None:
    """El del hombre muerto no salía con la 323: su ficha lo llamaba de otra forma."""
    en_trenes = frozenset[str]().union(*(_de(f) for f in TRENES))
    assert {n for n, _ in AVISOS} <= en_trenes
    assert "hombre_muerto_aviso" in _de(RAIZ_V3 / "trenes" / "class_323" / "campos.json")


def test_la_lista_no_guarda_nombres_que_no_usa_nadie() -> None:
    en_trenes = frozenset[str]().union(*(_de(f) for f in TRENES))
    assert LISTA - en_trenes == {"estacion"}  # solo lo dan los logs de V2
