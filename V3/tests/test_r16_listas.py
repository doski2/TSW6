"""R-16: el análisis de una captura con las listas del panel de ruta del HUD."""

import json
from pathlib import Path

from autopiloto.herramientas.r16_listas import analizar

MPH = 0.44704


def _muestra(
    t: float, carteles: list[tuple[float, float]], senales: list[tuple[int, float]]
) -> str:
    v = {
        "Juego.Hora": f"06:36:{int(t):02d}",
        "Function.HUD_GetSpeed.Speed (ms)": 60 * MPH,
        "HUD.Ruta.Clase": "HUDRouteInfoPanelWidget_C",
        "HUD.Ruta.Carteles": [{"v_ms": mph * MPH, "dist_cm": d} for mph, d in carteles],
        "HUD.Ruta.Semaforos": [{"aspecto": a, "dist_cm": d} for a, d in senales],
        "DriverAid.Data.NextSpeedLimits": [],
    }
    if carteles:
        v["DriverAid.Data.NextSpeedLimit"] = carteles[0][0] * MPH
        v["DriverAid.Data.DistanceToNextSpeedLimit"] = carteles[0][1]
    return json.dumps({"tipo": "muestra", "t": t, "v": v})


def test_cuenta_las_listas_compara_unidades_y_da_los_cambios(tmp_path: Path) -> None:
    ruta = tmp_path / "captura_000000.jsonl"
    lineas = [
        json.dumps({"tipo": "inicio", "build": "20261209a"}),
        _muestra(1, [(45, 42000), (20, 93000)], [(1, 60000)]),
        _muestra(2, [(45, 41000), (20, 92000)], [(1, 59000)]),  # misma lista: no es un cambio
        _muestra(3, [(20, 50000)], [(2, 20000)]),
        '{"tipo": "muestra", "t": 4',  # cortada al cerrar el juego
    ]
    ruta.write_text("\n".join(lineas), encoding="utf-8")
    texto = "\n".join(analizar(ruta))
    assert "Build del lab: 20261209a · 3 muestras" in texto
    assert "Widget de ruta: HUDRouteInfoPanelWidget_C" in texto
    assert "panel carteles             3 llegan ·     1 con 1 ·     2 con 2+" in texto
    assert "DriverAid carteles         3 llegan ·     0 con 1 ·     0 con 2+" in texto
    assert "diferencia máxima 0.000 m/s; distancia, 0 cm" in texto
    assert "06:36:01 ·   60 mph · 45 mph a 420 m · 20 mph a 930 m | anuncio a 600 m" in texto
    assert "06:36:02" not in texto
    assert "06:36:03 ·   60 mph · 20 mph a 500 m | rojo a 200 m" in texto


def test_con_los_hijos_de_la_barra_deduce_las_unidades(tmp_path: Path) -> None:
    ruta = tmp_path / "captura_000001.jsonl"
    v = {
        "Juego.Hora": "07:37:48",
        "Function.HUD_GetSpeed.Speed (ms)": 51 * MPH,
        "DriverAid.Data.NextSpeedLimit": 40 * MPH,
        "DriverAid.Data.DistanceToNextSpeedLimit": 54830.0,
        "HUD.Ruta.CartelesHUD": [  # desordenados y uno oculto: se ordenan y se quita
            {"visible": True, "v_ms": 35 * MPH, "dist": 1200.0},
            {"visible": False, "v_ms": 60 * MPH, "dist": 10.0},
            {"visible": True, "v_ms": 40 * MPH, "dist": 548.3},
        ],
        "HUD.Ruta.SemaforosHUD": [{"visible": True, "aspecto": 0, "dist": 493.2}],
        "HUD.Ruta.Tamanos": {"carteles": 0, "semaforos": 0, "estaciones": 0},
    }
    ruta.write_text(json.dumps({"tipo": "muestra", "t": 1, "v": v}), encoding="utf-8")
    texto = "\n".join(analizar(ruta))
    assert "1 unidad de distancia = 100 cm del DriverAid" in texto
    assert "HUD carteles (hijos)       1 llegan ·     0 con 1 ·     1 con 2+" in texto
    assert "07:37:48 ·   51 mph · 40 mph a 548 m · 35 mph a 1200 m | verde a 493 m" in texto
    assert "GetArrayNum), última muestra: {'carteles': 0" in texto


def test_con_las_marcas_vivas_las_prefiere(tmp_path: Path) -> None:
    ruta = tmp_path / "captura_000002.jsonl"
    v = {
        "Juego.Hora": "07:40:00",
        "Function.HUD_GetSpeed.Speed (ms)": 40 * MPH,
        "DriverAid.Data.NextSpeedLimit": 35 * MPH,
        "DriverAid.Data.DistanceToNextSpeedLimit": 30000.0,
        "HUD.Ruta.CartelesHUD": [],
        "HUD.Ruta.MarcasCarteles": [
            {"visible": True, "v_ms": 20 * MPH, "dist": 900.0},
            {"visible": True, "v_ms": 35 * MPH, "dist": 300.0},
        ],
        "HUD.Ruta.Paneles": [{"nombre": "p1", "visible": False}, {"nombre": "p2", "visible": True}],
    }
    ruta.write_text(json.dumps({"tipo": "muestra", "t": 1, "v": v}), encoding="utf-8")
    texto = "\n".join(analizar(ruta))
    assert "07:40:00 ·   40 mph · 35 mph a 300 m · 20 mph a 900 m | ninguno" in texto
    assert "Paneles de ruta, última muestra: [{'nombre': 'p1'" in texto


def test_con_los_ganchos_los_prefiere_y_ensena_su_diagnostico(tmp_path: Path) -> None:
    ruta = tmp_path / "captura_000003.jsonl"
    v = {
        "Juego.Hora": "07:41:00",
        "Function.HUD_GetSpeed.Speed (ms)": 60 * MPH,
        "DriverAid.Data.NextSpeedLimit": 45 * MPH,
        "DriverAid.Data.DistanceToNextSpeedLimit": 40000.0,
        "HUD.Ruta.GanchoCarteles": {},  # la lista, vacía: usa las marcas
        "HUD.Ruta.GanchoMarcasCarteles": [
            {"v_ms": 20 * MPH, "dist": 90000.0},
            {"v_ms": 45 * MPH, "dist": 40000.0},
        ],
        "HUD.Ruta.MarcasCarteles": [{"visible": True, "v_ms": 35 * MPH, "dist": 300.0}],
        "HUD.Ruta.Ganchos": {"GanchoCarteles": {"puesto": "/Game/X", "llamadas": 12}},
    }
    ruta.write_text(json.dumps({"tipo": "muestra", "t": 1, "v": v}), encoding="utf-8")
    texto = "\n".join(analizar(ruta))
    assert "gancho marcas cart.        1 llegan ·     0 con 1 ·     1 con 2+" in texto
    assert "07:41:00 ·   60 mph · 45 mph a 400 m · 20 mph a 900 m | ninguno" in texto
    assert "GanchoCarteles: {'puesto': '/Game/X', 'llamadas': 12}" in texto
