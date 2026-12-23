"""Fase 5, paso 2: leer una sesión, el replay y el informe (con el contrafactual del agente)."""

import dataclasses
import gzip
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from autopiloto.adaptadores.ficheros.conduccion import MemoriaConduccion, observar
from autopiloto.adaptadores.ficheros.registro import Registro
from autopiloto.adaptadores.ficheros.sesion import ErrorDeSesion, leer, prefijo, ultima
from autopiloto.agente.replay import ErrorDeReplay, repetir
from autopiloto.agente.vivo import linea_ciclo, linea_config, respuesta_sombra
from autopiloto.config.carga import cargar
from autopiloto.config.muescas import cargar_muescas
from autopiloto.herramientas.informe import carteles, informar, main, texto
from autopiloto.montaje import montar
from autopiloto.nucleo.paso import Lectura, MemoriaNucleo, paso

CONFIG = cargar("m3a_mnr")
MUESCAS = cargar_muescas("m3a_mnr")
PIEZAS = montar(CONFIG, MUESCAS)
CAMPOS = {k: v for k, v in PIEZAS.campos.items() if isinstance(v, str)}
INICIO = datetime(2026, 12, 6, 21, 0, 0, tzinfo=UTC)


def _llegada(carpeta: Path, v0: float = 15.0, a: float = 0.5, pasa_m: float = 1.0) -> Path:
    """Una sesión sintética: el «usuario» frena a ``a`` constante y para ``pasa_m`` tras el punto.

    El agente solo mira (como en el juego): logs de conducción y técnico con ``Registro``.
    """
    recorrido = v0 * v0 / (2 * a)
    punto = recorrido - pasa_m + 400.0  # 400 m rodando antes de frenar
    r = Registro(carpeta, INICIO, {"tren": "m3a_mnr", "modo_agente": "mirar"})
    r.tecnico(linea_config(CONFIG.valores, MUESCAS))
    memoria, previa, conduccion = MemoriaNucleo(), None, MemoriaConduccion()
    x, v, t, seq = 0.0, v0, 0.0, 0
    while True:
        seq += 1
        frena = x >= 400.0
        gen = {
            "velocidad_ms": v,
            "aceleracion_ms2": -a if frena and v > 0 else 0.0,
            "limite_ms": 26.8,
            "mando_freno": 0.55 if frena else 0.72,
            "dist_parada_m": punto - x + PIEZAS.perfil_mundo.centro_a_cabeza_m,
            "dist_parada_cabeza_m": punto - x,
            "parar_aqui": True,
        }
        lectura = Lectura(seq, t, {CAMPOS[k]: val for k, val in gen.items()}, {}, None)
        lectura = dataclasses.replace(lectura, orden=respuesta_sombra(previa))
        memoria, previa, traza = paso(memoria, lectura, PIEZAS)
        r.tecnico(linea_ciclo(lectura, traza))
        conduccion, lineas = observar(traza, f"21:00:{int(t) % 60:02d}", conduccion)
        for linea in lineas:
            r.conduccion(linea)
        if v == 0.0:
            break
        x += v * 0.1 - (0.5 * a * 0.01 if frena else 0.0)
        v = max(0.0, v - a * 0.1) if frena else v
        t += 0.1
    r.cerrar()
    return carpeta / r.nombre


# ---------------------------------------------------------------- leer


def test_leer_por_prefijo_o_por_fichero(tmp_path: Path) -> None:
    sesion = _llegada(tmp_path)
    assert ultima(tmp_path) == sesion
    assert prefijo(tmp_path / f"{sesion.name}_tecnico.jsonl.gz") == (tmp_path, sesion.name)
    s = leer(tmp_path / f"{sesion.name}_conduccion.jsonl")
    assert s.cabecera["tren"] == "m3a_mnr" and s.config is not None
    assert len(s.ciclos) > 100 and s.estados and s.eventos
    with pytest.raises(ErrorDeSesion):
        leer(tmp_path / "20990101T000000Z")


def test_leer_descarta_la_ultima_linea_a_medias(tmp_path: Path) -> None:
    f = tmp_path / "20261206T210000Z_conduccion.jsonl"
    f.write_text('{"tipo":"cabecera"}\n{"tipo":"estado","seq":1}\n{"tipo":"est', encoding="utf-8")
    assert [x["tipo"] for x in leer(f).conduccion] == ["cabecera", "estado"]


# ---------------------------------------------------------------- replay


def test_replay_sale_igual(tmp_path: Path) -> None:
    r = repetir(leer(_llegada(tmp_path)), guardar_trazas=True)
    assert r.igual, r.diferencias[:3]
    assert len(r.trazas) == r.ciclos


def test_replay_encuentra_lo_que_cambia(tmp_path: Path) -> None:
    s = leer(_llegada(tmp_path))
    ciclo = s.ciclos[10]
    ciclo["decision"] = {**dict(ciclo["decision"]), "modo": "emergencia"}  # type: ignore[arg-type]
    r = repetir(s)
    assert [(d.seq, d.campo) for d in r.diferencias] == [(ciclo["seq"], "decision")]


def test_replay_de_un_log_sin_valores(tmp_path: Path) -> None:
    s = leer(_llegada(tmp_path))
    for x in s.ciclos:
        del x["valores"]
    with pytest.raises(ErrorDeReplay, match="anterior al paso 2"):
        repetir(s)


# ---------------------------------------------------------------- informe


def test_informe_de_una_llegada(tmp_path: Path) -> None:
    inf = informar(leer(_llegada(tmp_path, pasa_m=3.0)), "m3a_mnr")
    (p,) = inf.paradas
    assert p.error_m == pytest.approx(3.0, abs=0.6)  # la integración del test, a pasos de 0,1 s
    assert p.frena_desde_m == pytest.approx(225.0 - 3.0, abs=2.0)  # 15²/(2·0,5) − 3
    assert p.frena_desde_ms == pytest.approx(15.0)
    assert p.agente_desde_m is not None and p.agente_pide_ms2 is not None
    assert p.simulado is not None and p.simulado.error_m is not None
    assert abs(p.simulado.error_m) <= 2.0 and not p.simulado.emergencia
    assert inf.replay.startswith("igual en")
    t = texto(inf)
    assert "m pasado" in t and "agente: frenaría desde" in t and "Replay: igual" in t


def test_informe_cli_con_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sesion = _llegada(tmp_path)
    salida = tmp_path / "informe.json"
    assert main([str(sesion), "--json", str(salida)]) == 0
    assert "Paradas" in capsys.readouterr().out
    datos = json.loads(salida.read_text("utf-8"))
    assert datos["paradas"][0]["simulado"]["error_m"] is not None


def test_tecnico_sin_comprimir_tambien_se_lee(tmp_path: Path) -> None:
    sesion = _llegada(tmp_path)
    gz = tmp_path / f"{sesion.name}_tecnico.jsonl.gz"
    with gzip.open(gz, "rt", encoding="utf-8") as f:
        (tmp_path / f"{sesion.name}_tecnico.jsonl").write_text(f.read(), encoding="utf-8")
    gz.unlink()
    assert repetir(leer(sesion)).igual


def test_informe_con_un_aviso_de_antes_del_primer_ciclo(tmp_path: Path) -> None:
    """``solo_mirar`` sale sin ``seq`` ni ``t_s`` (323, sesión 20261223T223511Z)."""
    f = tmp_path / "S_conduccion.jsonl"
    aviso = '{"tipo":"evento","seq":null,"t_s":null,"hora":"23:35:11","evento":"solo_mirar"}'
    f.write_text('{"tipo":"cabecera"}\n' + aviso + "\n", encoding="utf-8")
    assert carteles(leer(f)) == []
