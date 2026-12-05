"""El paquete se instala y tiene las capas de arquitectura.md § 2."""

import importlib
from pathlib import Path

import autopiloto

CAPAS = [
    "nucleo",
    "politicas",
    "mando",
    "mando.curva",
    "servicio",
    "servicio.cercanias",
    "config",
    "adaptadores",
    "adaptadores.mod",
    "adaptadores.ficheros",
    "panel",
    "herramientas",
]


def test_version() -> None:
    partes = autopiloto.__version__.split(".")
    assert len(partes) == 3
    assert all(p.isdigit() for p in partes)


def test_capas_se_importan() -> None:
    for capa in CAPAS:
        modulo = importlib.import_module(f"autopiloto.{capa}")
        assert modulo.__doc__, f"autopiloto.{capa} sin docstring"


def test_es_un_paquete_tipado() -> None:
    assert (Path(autopiloto.__file__).parent / "py.typed").exists()
