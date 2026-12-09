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
    assert "panel carteles           3 llegan ·     1 con 1 ·     2 con 2+" in texto
    assert "DriverAid carteles       3 llegan ·     0 con 1 ·     0 con 2+" in texto
    assert "diferencia máxima 0.000 m/s; distancia, 0 cm" in texto
    assert "06:36:01 ·   60 mph · 45 mph a 420 m · 20 mph a 930 m | anuncio a 600 m" in texto
    assert "06:36:02" not in texto
    assert "06:36:03 ·   60 mph · 20 mph a 500 m | rojo a 200 m" in texto
