"""Límites de lo que crece (herramientas/limites.py)."""

from pathlib import Path

import pytest

from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.herramientas.limites import leer_reglas, main, revisar

PYPROJECT = """
[[tool.autopiloto.limites.lineas]]
patrones = ["src/**/*.py"]
aviso = 3
maximo = 5

[[tool.autopiloto.limites.carpetas]]
patrones = ["trenes/*/tests"]
aviso_mb = 0.000001
"""


@pytest.fixture
def raiz(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (tmp_path / "src" / "a").mkdir(parents=True)
    (tmp_path / "src" / "a" / "corto.py").write_text("x\n" * 3, encoding="utf-8")
    (tmp_path / "src" / "a" / "medio.py").write_text("x\n" * 4, encoding="utf-8")
    (tmp_path / "trenes" / "t" / "tests").mkdir(parents=True)
    (tmp_path / "trenes" / "t" / "tests" / "e.jsonl").write_text("{}\n" * 10, encoding="utf-8")
    return tmp_path


def test_aviso_sin_fallo(raiz: Path) -> None:
    h = list(revisar(raiz, leer_reglas(raiz / "pyproject.toml")))
    assert [(x.ruta.name, x.falla) for x in h] == [("medio.py", False), ("tests", False)]
    assert main(["--raiz", str(raiz)]) == 0


def test_pasar_el_maximo_falla(raiz: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (raiz / "src" / "a" / "largo.py").write_text("x\n" * 6, encoding="utf-8")
    assert main(["--raiz", str(raiz)]) == 1
    assert "FALLA: src/a/largo.py: 6 líneas (aviso 3, máximo 5)" in capsys.readouterr().out


def test_regla_sin_aviso(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[[tool.autopiloto.limites.lineas]]\npatrones = ["*.py"]\n', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="sin aviso"):
        leer_reglas(tmp_path / "pyproject.toml")


def test_el_repositorio_cumple_sus_limites() -> None:
    assert not [h for h in revisar(RAIZ_V3, leer_reglas(RAIZ_V3 / "pyproject.toml")) if h.falla]
