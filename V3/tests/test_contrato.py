"""Contrato 3.5 con el mod (adaptadores/mod/contrato.py) y sus fixtures compartidos con Lua (M1)."""

import json
from pathlib import Path
from typing import cast

import pytest

from autopiloto.adaptadores.ficheros.registro import carpeta_logs
from autopiloto.adaptadores.mod.contrato import (
    Ciclo,
    ErrorDeContrato,
    Evento,
    Saludo,
    config_para,
    es_lento,
    generacion_nueva,
    leer_mensaje,
    mayor,
    validar_mensaje,
)
from autopiloto.config.carga import cargar
from autopiloto.config.errores import ErrorDeConfig
from autopiloto.herramientas.fixtures_contrato import CARPETA, generados, texto

FIXTURES = sorted(CARPETA.glob("*.json"))


def _fx(nombre: str) -> dict[str, object]:
    return json.loads((CARPETA / nombre).read_text(encoding="utf-8"))


@pytest.mark.parametrize("f", FIXTURES, ids=lambda f: f.name)
def test_cada_fixture_cumple_el_esquema_de_su_tipo(f: Path) -> None:
    validar_mensaje(json.loads(f.read_text(encoding="utf-8")), f)


def test_los_fixtures_de_python_estan_al_dia() -> None:
    """Si falla: ``python -m autopiloto.herramientas.fixtures_contrato`` y pasar busted."""
    for nombre, datos in generados().items():
        assert (CARPETA / nombre).read_text(encoding="utf-8") == texto(datos), nombre


def test_saludo() -> None:
    s = leer_mensaje(_fx("saludo.json"))
    assert isinstance(s, Saludo)
    assert (s.contrato, s.build, s.clase) == ("3.5", "20261205a", "RVM_NYH_MNR_M3a-A_C")
    assert s.juego == "tsw6"
    assert s.modos_escritura == ("entrada",) and s.max_campos == 200
    assert "HUD.Objetivo" in s.familias


def test_un_saludo_sin_juego_es_de_un_puente_anterior() -> None:
    d = _fx("saludo.json")
    del d["juego"]
    s = leer_mensaje(d)
    assert isinstance(s, Saludo) and s.juego is None


def test_los_logs_de_otro_juego_van_aparte(tmp_path: Path) -> None:
    logs = tmp_path / "trenes" / "m7a_mnr" / "logs"
    assert carpeta_logs(tmp_path, "m7a_mnr") == logs
    assert carpeta_logs(tmp_path, "m7a_mnr", "tsw6") == logs
    assert carpeta_logs(tmp_path, "m7a_mnr", "tsw7") == logs / "tsw7"


def test_saludo_de_otra_version_mayor_no_conduce() -> None:
    with pytest.raises(ErrorDeContrato, match=r"contrato 4\.0 y V3 el 3\.5"):
        leer_mensaje({**_fx("saludo.json"), "contrato": "4.0"})


def test_ciclo_con_orden_aplicada() -> None:
    c = leer_mensaje(_fx("ciclo.json"))
    assert isinstance(c, Ciclo)
    assert (c.seq, c.config, c.latido_ultimo) == (1234, 1, 1201)
    assert c.v["Simulation/A-23 Braking Computer.BrakePos"] == pytest.approx(-1.8)
    assert c.fallos == {"HUD.Objetivo.DistanciaParada": "ausente"}
    assert c.orden is not None and c.orden.estado == "aplicada"
    assert c.orden.ejes["freno"].leido == pytest.approx(0.45)
    assert c.orden.ejes["freno"].reaplicada == 0


def test_ciclo_con_antes_contrato_3_2() -> None:
    d = _fx("ciclo.json")
    d = json.loads(json.dumps(d).replace('"leido"', '"antes": 0.9, "leido"', 1))
    c = leer_mensaje(d)
    assert isinstance(c, Ciclo) and c.orden is not None
    assert c.orden.ejes["freno"].antes == 0.9
    assert leer_mensaje(_fx("ciclo.json")).orden.ejes["freno"].antes is None  # type: ignore[union-attr]


def test_ciclo_con_orden_reaplicada_por_una_muesca() -> None:
    d = _fx("ciclo.json")
    d = json.loads(json.dumps(d).replace('"leido"', '"reaplicada": 1, "leido"', 1))
    c = leer_mensaje(d)
    assert isinstance(c, Ciclo) and c.orden is not None
    assert c.orden.ejes["freno"].reaplicada == 1


def test_ciclo_sin_config_y_orden_rechazada() -> None:
    c = leer_mensaje(_fx("ciclo_sin_config.json"))
    assert isinstance(c, Ciclo) and c.config == 0 and c.orden is None and c.fallos == {}
    r = leer_mensaje(_fx("ciclo_orden_rechazada.json"))
    assert isinstance(r, Ciclo) and r.orden is not None
    assert (r.orden.estado, r.orden.motivo) == ("rechazada", "freno = 0.1 fuera de [0.27, 0.72]")


def test_evento() -> None:
    e = leer_mensaje(_fx("evento_config_rechazada.json"))
    assert isinstance(e, Evento) and e.evento == "config_rechazada"
    assert e.datos["generacion"] == 2 and len(e.datos["motivos"]) == 2  # type: ignore[arg-type]


def test_lo_que_manda_python_no_se_lee_como_mensaje_del_mod() -> None:
    with pytest.raises(ErrorDeContrato, match="lo manda Python"):
        leer_mensaje(_fx("orden.json"))
    with pytest.raises(ErrorDeContrato, match="tipo de mensaje desconocido"):
        validar_mensaje({"tipo": "hola"})


def test_mensaje_mal_formado_dice_que_clave() -> None:
    with pytest.raises(ErrorDeConfig) as e:
        validar_mensaje({**_fx("ciclo.json"), "seq": -1}, "ciclo.json")
    assert e.value.clave == "seq"
    with pytest.raises(ErrorDeConfig):  # rechazada sin motivo
        orden = {"id": 3, "estado": "rechazada"}
        validar_mensaje({**_fx("ciclo.json"), "orden": orden})


def test_una_version_menor_nueva_se_lee() -> None:
    s = leer_mensaje({**_fx("saludo.json"), "contrato": "3.99", "algo_nuevo": 1})
    assert isinstance(s, Saludo)


def test_config_de_la_m3a() -> None:
    c = _fx("config_m3a.json")
    assert c["mandos"] == {
        "freno": {"componente": "MasterController", "modo": "entrada", "rango": [0.27, 0.72]}
    }
    suscripcion: list[dict[str, str]] = c["suscripcion"]  # type: ignore[assignment]
    nombres = [s["nombre"] for s in suscripcion]
    assert nombres == sorted(set(nombres))
    assert "Function.HUD_GetSpeed.Speed (ms)" in nombres


def test_mayor_y_lento() -> None:
    assert mayor("3.0") == 3 and mayor("3") is None and mayor(3) is None and mayor("3.x") is None
    assert es_lento("HUD.Objetivo.DistanciaParada") and es_lento("Tren.Coches")
    assert not es_lento("Tren.VelocidadAdelante") and not es_lento("DriverAid.Data.SpeedLimit")


def test_generacion_nueva_en_milisegundos_y_siempre_sube() -> None:
    assert generacion_nueva(0, 1796500000.1234) == 1796500000123
    assert generacion_nueva(1796500000123, 1796500000.1234) == 1796500000124  # mismo milisegundo
    assert generacion_nueva(1796500000200, 1796500000.1234) == 1796500000201  # reloj hacia atrás
    assert generacion_nueva() > 1_700_000_000_000


def test_a_un_mod_anterior_al_3_3_no_se_le_pide_la_barra_de_ruta() -> None:
    """Con un nombre que no entiende rechazaría la config entera y V3 no conduciría."""
    cfg = cargar("m3a_mnr")

    def ruta(*familias: str) -> list[object]:
        s = cast("list[dict[str, object]]", config_para(cfg, 1, familias=familias)["suscripcion"])
        return [x["nombre"] for x in s if str(x["nombre"]).startswith("HUD.Ruta.")]

    assert ruta("Function", "HUD.Objetivo") == []
    assert ruta("Function", "HUD.Ruta") == [
        "HUD.Ruta.GanchoCarteles",
        "HUD.Ruta.GanchoSemaforos",
        "HUD.Ruta.Ganchos",
    ]
