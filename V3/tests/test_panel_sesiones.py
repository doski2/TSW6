"""Comparación entre sesiones del panel (0007): resúmenes de los logs de conducción."""

import json
import os
import time
import urllib.request
from pathlib import Path
from typing import Any

from autopiloto.adaptadores.ficheros.sesion import leer_conduccion
from autopiloto.config.carga import cargar
from autopiloto.panel.estado import EstadoPanel
from autopiloto.panel.servidor import PAGINA, Servidor
from autopiloto.panel.sesiones import EN_CURSO_S, Sesiones, errores, resumir

type L = dict[str, object]


def _cab(modo: str, inicio: str = "2026-12-06T00:39:26+00:00") -> L:
    return {"tipo": "cabecera", "inicio_utc": inicio, "inicio_local": inicio, "modo_agente": modo}


def _estado(t: float, v: float, estacion: str | None = None) -> L:
    return {"tipo": "estado", "t_s": t, "v_ms": v, "estacion": estacion}


def _ev(t: float, evento: str, **datos: object) -> L:
    return {"tipo": "evento", "t_s": t, "hora": "01:00:00", "evento": evento, **datos, "texto": ""}


def _escribir(carpeta: Path, nombre: str, lineas: list[L], a_medias: bool = False) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    f = carpeta / f"{nombre}_conduccion.jsonl"
    texto = "".join(json.dumps(x) + "\n" for x in lineas)
    f.write_text(texto + ('{"tipo": "est' if a_medias else ""), encoding="utf-8")
    return f


def test_mirando_todas_las_paradas_son_del_jugador_y_suma_recorrido(tmp_path: Path) -> None:
    f = _escribir(
        tmp_path,
        "20261206T003926Z",
        [
            _cab("mirar"),
            _estado(0.0, 10.0),
            _estado(1.0, 10.0, "Harlem"),
            _estado(2.0, 0.0),
            _ev(2.0, "parada", error_m=9.3),
            _estado(100.0, 10.0),  # hueco: no suma
            _ev(100.0, "modo", modo="emergencia"),
            _ev(101.0, "parada", error_m=-1.1),
        ],
        a_medias=True,
    )
    r = resumir(leer_conduccion(f))
    assert r["modo_agente"] == "mirar"
    assert r["duracion_s"] == 101.0
    assert r["recorrido_km"] == (10.0 + 5.0) / 1000
    paradas: Any = r["paradas"]
    assert [(p["quien"], p["estacion"]) for p in paradas] == [
        ("jugador", "Harlem"),
        ("jugador", None),
    ]
    assert r["emergencias"] == 1
    assert r["errores_parada"] == {
        "n": 2,
        "media_abs_m": (9.3 + 1.1) / 2,
        "max_abs_m": 9.3,
        "dentro_precision": 1,
        "dentro_juego": 2,
    }


def test_mandando_quien_paro(tmp_path: Path) -> None:
    f = _escribir(
        tmp_path,
        "20261206T120000Z",
        [
            _cab("mandar"),
            _ev(1.0, "parada", error_m=0.5),  # antes de «manda»: el jugador
            _ev(2.0, "manda"),
            _ev(3.0, "parada", error_m=0.4),  # el agente
            _ev(4.0, "jugador", cambio="toma"),
            _ev(5.0, "jugador", cambio="devuelve"),
            _ev(6.0, "parada", error_m=-0.8),  # el agente, con el jugador en medio
            _ev(7.0, "parada", error_m=0.2),  # el agente otra vez: se olvida la toma
            _ev(8.0, "jugador", cambio="toma"),
            _ev(9.0, "parada", error_m=3.0),  # el jugador la tiene
            _ev(10.0, "jugador", cambio="devuelve"),
            _ev(11.0, "suelta"),
            _ev(12.0, "parada", error_m=1.0),  # soltó: el jugador
            _ev(13.0, "orden_perdida"),
            _ev(14.0, "error"),
        ],
    )
    r = resumir(leer_conduccion(f))
    paradas: Any = r["paradas"]
    assert [p["quien"] for p in paradas] == [
        "jugador",
        "agente",
        "los_dos",
        "agente",
        "jugador",
        "jugador",
    ]
    assert (r["tomas"], r["sueltas"], r["perdidas"], r["errores"]) == (2, 1, 1, 1)


def test_si_suelta_y_vuelve_a_mandar_la_parada_es_de_los_dos(tmp_path: Path) -> None:
    f = _escribir(
        tmp_path,
        "a",
        [
            _cab("mandar"),
            _ev(1.0, "manda"),
            _ev(2.0, "suelta"),
            _ev(3.0, "manda"),
            _ev(4.0, "parada", error_m=0.5),
            _ev(5.0, "parada", error_m=0.4),
        ],
    )
    paradas: Any = resumir(leer_conduccion(f))["paradas"]
    assert [p["quien"] for p in paradas] == ["los_dos", "agente"]


def test_errores_vacios() -> None:
    assert errores([]) == {
        "n": 0,
        "media_abs_m": None,
        "max_abs_m": None,
        "dentro_precision": 0,
        "dentro_juego": 0,
    }


def test_foto_ordena_limita_agrupa_y_marca_la_en_curso(tmp_path: Path) -> None:
    viejo = _escribir(
        tmp_path, "20261201T000000Z", [_cab("mirar"), _ev(1.0, "parada", error_m=4.0)]
    )
    _escribir(
        tmp_path,
        "20261202T000000Z",
        [_cab("mandar"), _ev(0.0, "manda"), _ev(1.0, "parada", error_m=-1.0)],
    )
    _escribir(tmp_path, "20261203T000000Z", [_cab("mirar")])
    (tmp_path / "20261203T000000Z_tecnico.jsonl.gz").write_bytes(b"no se lee")
    (tmp_path / "otra_cosa.txt").write_text("x")
    hace = time.time() - 3600
    os.utime(viejo, (hace, hace))

    d: Any = Sesiones(maximo=2).foto(tmp_path)
    assert [s["nombre"] for s in d["sesiones"]] == ["20261203T000000Z", "20261202T000000Z"]
    assert d["por_quien"]["agente"]["n"] == 1
    assert d["por_quien"]["jugador"]["n"] == 0  # la del 1 queda fuera del máximo

    d = Sesiones().foto(tmp_path)
    assert [s["en_curso"] for s in d["sesiones"]] == [True, True, False]
    assert d["por_quien"]["jugador"]["n"] == 1
    assert d["precision_m"] == 2.0 and d["tolerancia_juego_m"] == 10.0

    d = Sesiones(reloj=lambda: time.time() + EN_CURSO_S + 1).foto(tmp_path)
    assert not any(s["en_curso"] for s in d["sesiones"])


def test_guarda_el_resumen_hasta_que_el_log_cambia(tmp_path: Path) -> None:
    f = _escribir(tmp_path, "20261201T000000Z", [_cab("mirar"), _ev(1.0, "parada", error_m=4.0)])
    s = Sesiones()
    primera: Any = s.foto(tmp_path)
    assert primera["sesiones"][0]["errores_parada"]["n"] == 1
    with f.open("a", encoding="utf-8") as x:
        x.write(json.dumps(_ev(2.0, "parada", error_m=1.0)) + "\n")
    segunda: Any = s.foto(tmp_path)
    assert segunda["sesiones"][0]["errores_parada"]["n"] == 2


def test_sin_carpeta() -> None:
    d: Any = Sesiones().foto(None)
    assert d["carpeta"] is None and d["sesiones"] == [] and d["por_quien"] == {}
    d = Sesiones().foto(Path("no/existe"))
    assert d["sesiones"] == []


def test_un_log_ilegible_no_rompe_la_foto(tmp_path: Path) -> None:
    _escribir(tmp_path, "20261201T000000Z", [_cab("mirar")])
    (tmp_path / "20261202T000000Z_conduccion.jsonl").write_bytes(b"\xff\xfe\x00roto")
    d: Any = Sesiones().foto(tmp_path)
    assert [s["nombre"] for s in d["sesiones"]] == ["20261201T000000Z"]


def test_el_servidor_da_las_sesiones_de_la_carpeta_del_tren(tmp_path: Path) -> None:
    _escribir(tmp_path, "20261201T000000Z", [_cab("mirar"), _ev(1.0, "parada", error_m=4.0)])
    estado = EstadoPanel()
    servidor = Servidor(estado, puerto=0)
    url = servidor.arrancar()
    try:
        with urllib.request.urlopen(url + "sesiones", timeout=5) as r:
            assert json.loads(r.read())["sesiones"] == []  # sin tren todavía
        estado.empezar({"tren": "m3a_mnr"}, cargar("m3a_mnr"), {}, "mira", tmp_path)
        estado.terminar()  # la carpeta se queda
        with urllib.request.urlopen(url + "sesiones", timeout=5) as r:
            d = json.loads(r.read())
        assert [s["nombre"] for s in d["sesiones"]] == ["20261201T000000Z"]
    finally:
        servidor.parar()


def test_la_pagina_ya_no_pide_las_sesiones() -> None:
    """Panel 2 (sesión 19): la pantalla única enseña solo la sesión en curso; ``/sesiones`` se queda
    en el servidor para comparar sesiones más adelante."""
    html = PAGINA.read_text(encoding="utf-8")
    assert 'fetch("/sesiones"' not in html
