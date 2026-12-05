"""Lo que las herramientas leen de trenes/<id>/ (herramientas/tren.py) y el ajuste numérico."""

import json
import math
import os
from pathlib import Path

import pytest

from autopiloto.herramientas.ajuste import lstsq, media, rmse
from autopiloto.herramientas.tren import (
    CurvaFreno,
    Techo,
    curva_del_tren,
    leer_captura,
    numero,
    techo_del_tren,
    tren_de_ruta,
    ultima_captura,
    usar_campos,
)


def _tren(raiz: Path, nombre: str, datos: dict[str, object]) -> None:
    carpeta = raiz / "trenes" / "t1"
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / nombre).write_text(json.dumps(datos), encoding="utf-8")


def test_curva_y_techo_del_tren(tmp_path: Path) -> None:
    _tren(
        tmp_path,
        "fisica.json",
        {
            "curva_freno": {
                "neutro": 0.72,
                "puntos": [[0.27, 0.91], [0.66, 0.30], "basura", [0.45]],
                "refuerzo_baja_v": {"v_ms": 4, "factor": 1.15},
            },
            "decel_max_servicio_ms2": 0.91,
        },
    )
    curva = curva_del_tren("t1", tmp_path)
    assert curva is not None
    assert curva == CurvaFreno(0.72, ((0.66, 0.30), (0.27, 0.91)))
    assert curva.decel(0.8) == 0.0
    assert curva.decel(0.69) == pytest.approx(0.15)
    assert curva.decel(0.1) == 0.91
    techo = techo_del_tren("t1", tmp_path)
    assert techo is not None
    assert techo == Techo(0.91, 4.0, 1.15)
    assert techo.en(10) == 0.91
    assert techo.en(2) == pytest.approx(0.91 * 1.15)


def test_sin_fisica_no_hay_curva_ni_techo(tmp_path: Path) -> None:
    assert curva_del_tren("t1", tmp_path) is None
    assert techo_del_tren("t1", tmp_path) is None
    _tren(tmp_path, "fisica.json", {"decel_max_servicio_ms2": 0.8})
    assert curva_del_tren("t1", tmp_path) is None
    assert techo_del_tren("t1", tmp_path) == Techo(0.8)


def test_el_tren_real_tiene_curva_y_techo() -> None:
    curva, techo = curva_del_tren("m3a_mnr"), techo_del_tren("m3a_mnr")
    assert curva is not None and curva.neutro == 0.72
    assert techo is not None and techo.ms2 > 0


def test_tren_de_ruta(tmp_path: Path) -> None:
    assert tren_de_ruta(tmp_path / "trenes" / "m3a" / "investigacion" / "x.jsonl") == "m3a"
    assert tren_de_ruta(tmp_path / "otra" / "x.jsonl") is None
    assert tren_de_ruta(tmp_path / "trenes") is None


def test_usar_campos(tmp_path: Path) -> None:
    _tren(tmp_path, "campos.json", {"velocidad_ms": "Vel.Propia", "_doc": "x", "raro": 3})
    por_defecto = {"v": "Vel", "a": "Acel"}
    genericos = {"v": "velocidad_ms", "a": "aceleracion_ms2"}
    assert usar_campos("t1", por_defecto, genericos, tmp_path) == {"v": "Vel.Propia", "a": "Acel"}
    assert usar_campos(None, por_defecto, genericos, tmp_path) == por_defecto
    assert usar_campos("otro", por_defecto, genericos, tmp_path) == por_defecto
    assert por_defecto == {"v": "Vel", "a": "Acel"}  # no se toca


def test_leer_captura_se_salta_la_linea_a_medias(tmp_path: Path) -> None:
    ruta = tmp_path / "captura.jsonl"
    lineas = [
        json.dumps({"tipo": "inicio", "build": "b1"}),
        json.dumps({"tipo": "muestra", "t": 0.1, "v": {"x": 1}}),
        json.dumps({"tipo": "evento", "t": 0.2}),
        "",
        json.dumps({"tipo": "muestra", "t": 0.3, "v": {"x": 2}}),
        '{"tipo": "muestra", "t": 0.4, "v": {"x"',
    ]
    ruta.write_text("\n".join(lineas), encoding="utf-8")
    cap = leer_captura(ruta)
    assert cap.inicio["build"] == "b1"
    assert [(m.t, m.v) for m in cap.muestras] == [(0.1, {"x": 1}), (0.3, {"x": 2})]


def test_ultima_captura(tmp_path: Path) -> None:
    assert ultima_captura(tmp_path) is None
    carpeta = tmp_path / "trenes" / "t1" / "investigacion" / "s1"
    carpeta.mkdir(parents=True)
    vieja, nueva = carpeta / "captura_1.jsonl", carpeta / "captura_2.jsonl"
    vieja.write_text("", encoding="utf-8")
    nueva.write_text("", encoding="utf-8")
    os.utime(vieja, (1, 1))
    assert ultima_captura(tmp_path) == nueva


def test_numero() -> None:
    v: dict[str, object] = {"a": 1, "b": 2.5, "c": True, "d": "3"}
    assert [numero(v, k) for k in ("a", "b", "c", "d", "e")] == [1.0, 2.5, None, None, None]


def test_lstsq_recupera_una_recta_exacta() -> None:
    x = [[1.0, float(i), float(i * i)] for i in range(6)]
    y = [2.0 - 0.5 * i + 0.25 * i * i for i in range(6)]
    co = lstsq(x, y)
    assert co == pytest.approx([2.0, -0.5, 0.25])
    assert rmse(x, y, co) == pytest.approx(0.0, abs=1e-9)


def test_rmse_y_media() -> None:
    assert rmse([[1.0], [1.0]], [1.0, 3.0], [2.0]) == pytest.approx(1.0)
    assert media([1.0, None, 3.0]) == 2.0
    assert media([None]) is None
    assert media([]) is None
    assert not math.isnan(rmse([[1.0]], [1.0], [1.0]))
