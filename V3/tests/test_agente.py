"""Fase 5, paso 1: el agente en vivo que solo mira, el log de conducción y el registro."""

import gzip
import json
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from autopiloto.adaptadores.ficheros.conduccion import MemoriaConduccion, observar
from autopiloto.adaptadores.ficheros.registro import (
    Registro,
    comprimir_pendientes,
    nombre_sesion,
    pendientes,
    podar,
)
from autopiloto.adaptadores.ficheros.sesion import leer
from autopiloto.adaptadores.mod.ficheros import TransporteFicheros
from autopiloto.agente.replay import repetir
from autopiloto.agente.vivo import Agente, respuesta_sombra
from autopiloto.config.carga import cargar
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.config.muescas import cargar_muescas
from autopiloto.montaje import montar
from autopiloto.nucleo.envio import EstadoEnvio
from autopiloto.nucleo.paso import Lectura, MemoriaNucleo, paso
from autopiloto.nucleo.tipos import Orden
from autopiloto.nucleo.traza import Traza

PIEZAS = montar(cargar("m3a_mnr"), cargar_muescas("m3a_mnr"))
CAMPOS = {k: v for k, v in PIEZAS.campos.items() if isinstance(v, str)}
EN_MARCHA = {"velocidad_ms": 20.0, "aceleracion_ms2": 0.0, "limite_ms": 26.8, "mando_freno": 0.72}
LUA = shutil.which("lua5.4") or shutil.which("lua")


def _conducir(
    tramos: Sequence[Mapping[str, object]], fallos: Mapping[int, Mapping[str, str]] | None = None
) -> list[tuple[Traza, list[dict[str, object]]]]:
    """Cada tramo es un ciclo (0,1 s); el agente solo mira: se le contesta su propia orden."""
    memoria, previa, conduccion = MemoriaNucleo(), None, MemoriaConduccion()
    salida: list[tuple[Traza, list[dict[str, object]]]] = []
    for i, genericos in enumerate(tramos, start=1):
        valores = {CAMPOS[k]: v for k, v in genericos.items()}
        lectura = Lectura(i, i * 0.1, valores, (fallos or {}).get(i, {}), respuesta_sombra(previa))
        memoria, previa, traza = paso(memoria, lectura, PIEZAS)
        conduccion, lineas = observar(traza, "21:14:00", conduccion)
        salida.append((traza, lineas))
    return salida


def _eventos(salida: list[tuple[Traza, list[dict[str, object]]]]) -> list[dict[str, object]]:
    return [x for _, lineas in salida for x in lineas if x["tipo"] == "evento"]


# ---------------------------------------------------------------- respuesta en sombra


def test_respuesta_sombra() -> None:
    assert respuesta_sombra(None) is None
    assert respuesta_sombra(Orden()) is None
    r = respuesta_sombra(Orden(id=3, ejes={"freno": 0.5}))
    assert r is not None and (r.id, r.estado, dict(r.leidos)) == (3, "aplicada", {"freno": 0.5})
    suelto = respuesta_sombra(Orden(id=4))
    assert suelto is not None and dict(suelto.leidos) == {}


def test_en_sombra_las_ordenes_se_confirman_y_nunca_se_pierden() -> None:
    cartel = {**EN_MARCHA, "limite_siguiente_ms": 10.0, "dist_limite_cm": 30000}
    salida = _conducir([EN_MARCHA] + [cartel] * 60)
    envios = {t.envio for t, _ in salida}
    assert EstadoEnvio.CONFIRMADA in envios
    assert not envios & {EstadoEnvio.PERDIDA, EstadoEnvio.REENVIADA}
    assert any(t.orden.ejes.get("freno", 0.72) < 0.72 for t, _ in salida)  # pediría freno


# ---------------------------------------------------------------- log de conducción


def test_un_estado_por_segundo_y_eventos_al_cambiar() -> None:
    cartel = {**EN_MARCHA, "limite_siguiente_ms": 10.0, "dist_limite_cm": 30000}
    salida = _conducir([EN_MARCHA] * 15 + [cartel] * 15)
    estados = [x for _, lineas in salida for x in lineas if x["tipo"] == "estado"]
    assert [x["seq"] for x in estados] == [1, 11, 21]
    assert {"v_ms", "limite_ms", "parada_m", "palanca", "palanca_pedida", "modo"} <= set(estados[0])
    assert "45 mph" in str(estados[0]["texto"])  # 20 m/s
    eventos = _eventos(salida)
    assert [e["evento"] for e in eventos][:1] == ["modo"]  # el primero, libre
    assert any(e["evento"] == "objetivo" and "cartel 22 mph" in str(e["texto"]) for e in eventos)
    assert any(e["evento"] == "modo" and str(e["texto"]).startswith("frena") for e in eventos)
    assert all({"seq", "t_s", "hora", "texto"} <= set(e) for e in eventos)


def test_parada_en_el_anden_con_su_error() -> None:
    frenando = {**EN_MARCHA, "velocidad_ms": 0.5, "dist_parada_m": 2.0, "dist_parada_cabeza_m": 1.5}
    parado = {**frenando, "velocidad_ms": 0.0, "dist_parada_cabeza_m": -1.3}
    eventos = _eventos(_conducir([frenando] * 3 + [parado] * 5))
    paradas = [e for e in eventos if e["evento"] == "parada"]
    assert len(paradas) == 1  # una sola, aunque siga parado
    assert paradas[0]["error_m"] == pytest.approx(1.3)
    assert "1.3 m pasado del punto" in str(paradas[0]["texto"])


def test_parada_cuando_el_juego_quita_la_distancia_al_parar() -> None:
    """Fase 5, paso 1: por debajo de ~0,1 m/s el juego deja de dar la distancia a la parada."""
    llegando = {
        **EN_MARCHA,
        "velocidad_ms": 0.12,
        "dist_parada_m": 13.1,
        "dist_parada_cabeza_m": 0.35,
    }
    parado = {k: v for k, v in llegando.items() if not k.startswith("dist_parada")}
    eventos = _eventos(_conducir([llegando] * 3 + [{**parado, "velocidad_ms": 0.0}] * 3))
    (p,) = [e for e in eventos if e["evento"] == "parada"]
    assert p["error_m"] == pytest.approx(-0.35)
    assert "0.3 m antes del punto" in str(p["texto"])


def test_parado_lejos_del_anden_no_es_una_parada() -> None:
    parado = {**EN_MARCHA, "velocidad_ms": 0.0, "dist_parada_m": 800.0}
    eventos = _eventos(_conducir([parado] * 3))
    assert [e["evento"] for e in eventos if e["evento"] in ("parada", "parado")] == ["parado"]


def test_fallos_y_lo_que_falta() -> None:
    sin_v = {k: v for k, v in EN_MARCHA.items() if k != "velocidad_ms"}
    fallo = {"Campo.Raro": "ausente"}
    eventos = _eventos(_conducir([EN_MARCHA, sin_v, EN_MARCHA], {2: fallo}))
    tipos = [e["evento"] for e in eventos]
    assert tipos.count("fallos") == 2  # falla y vuelve
    assert tipos.count("faltan") == 2
    assert any(e["evento"] == "modo" and "sin datos" in str(e["texto"]) for e in eventos)


# ---------------------------------------------------------------- registro


def test_registro_escribe_los_dos_y_comprime_el_tecnico(tmp_path: Path) -> None:
    inicio = datetime(2026, 12, 6, 21, 14, 3, tzinfo=UTC)
    r = Registro(tmp_path, inicio, {"tren": "m3a_mnr"})
    r.conduccion({"tipo": "estado", "seq": 1, "v": float("inf")})
    r.tecnico({"tipo": "ciclo", "seq": 1})
    gz = r.cerrar()
    assert gz is not None
    assert gz == tmp_path / "20261206T211403Z_tecnico.jsonl.gz"
    assert not (tmp_path / "20261206T211403Z_tecnico.jsonl").exists()
    lineas = (tmp_path / "20261206T211403Z_conduccion.jsonl").read_text("utf-8").splitlines()
    cabecera, estado = (json.loads(x) for x in lineas)
    assert cabecera["tipo"] == "cabecera" and cabecera["log"] == "conduccion"
    assert cabecera["tren"] == "m3a_mnr" and cabecera["inicio_utc"].startswith("2026-12-06T21:14")
    assert estado["v"] == "inf"
    with gzip.open(gz, "rt", encoding="utf-8") as f:
        tecnico = [json.loads(x) for x in f]
    assert [x["tipo"] for x in tecnico] == ["cabecera", "ciclo"]
    assert r.cerrar() is None  # dos veces no rompe


def test_lo_que_quedo_sin_comprimir_se_recoge(tmp_path: Path) -> None:
    """Al cerrar la ventana de golpe el técnico queda en ``.jsonl``; quizá con un corte a medias."""
    dentro = tmp_path / "tsw7" / "medir"
    dentro.mkdir(parents=True)
    texto = b'{"tipo":"ciclo"}\n{cortada'
    (tmp_path / "a_tecnico.jsonl").write_bytes(texto)
    (tmp_path / "a_tecnico.jsonl.gz.parte").write_bytes(b"a medias")
    (dentro / "b_tecnico.jsonl").write_bytes(texto)
    (tmp_path / "a_conduccion.jsonl").write_bytes(texto)  # este se queda como está
    hechos, fallidos = comprimir_pendientes(pendientes(tmp_path))
    assert [p.name for p in hechos] == ["a_tecnico.jsonl.gz", "b_tecnico.jsonl.gz"]
    assert not fallidos and not pendientes(tmp_path)
    assert all(gzip.decompress(p.read_bytes()) == texto for p in hechos)
    assert not list(tmp_path.rglob("*.parte"))
    assert (tmp_path / "a_conduccion.jsonl").exists()


@pytest.mark.skipif(sys.platform != "win32", reason="solo Windows bloquea un fichero abierto")
def test_no_toca_el_log_de_otro_programa(tmp_path: Path) -> None:
    ruta = tmp_path / "a_tecnico.jsonl"
    with ruta.open("w", encoding="utf-8") as f:
        f.write("{}")
        assert comprimir_pendientes([ruta]) == ([], [ruta])
    assert ruta.read_text("utf-8") == "{}" and not list(tmp_path.glob("*.gz*"))


def test_podar_deja_los_ultimos(tmp_path: Path) -> None:
    base = datetime(2026, 12, 1, tzinfo=UTC)
    for i in range(5):
        (tmp_path / f"{nombre_sesion(base + timedelta(days=i))}_tecnico.jsonl.gz").write_bytes(b"")
    borrados = podar(tmp_path, 3)
    assert [p.name[:8] for p in borrados] == ["20261201", "20261202"]
    assert len(list(tmp_path.glob("*.gz"))) == 3


# ---------------------------------------------------------------- de extremo a extremo


@pytest.mark.skipif(LUA is None, reason="no hay lua en el PATH")
def test_agente_mirando_contra_el_puente(tmp_path: Path) -> None:
    assert LUA is not None
    puente = tmp_path / "puente"
    logs = tmp_path / "logs"
    mod = subprocess.Popen(
        [LUA, "mods/tests/simular_puente.lua", str(puente), "4"],
        cwd=RAIZ_V3,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    consola: list[str] = []
    try:
        agente = Agente(TransporteFicheros(puente), logs=logs, consola=consola.append)
        agente.correr(2.5, periodo_s=0.05)
    finally:
        salida, error = mod.communicate(timeout=30)
    assert mod.returncode == 0, error
    assert not agente.errores, consola
    assert "freno en 0.27" in salida  # solo mira: la palanca sigue donde la dejó el UE falso
    assert any("SOLO MIRA" in x for x in consola)
    conduccion = next(logs.glob("*_conduccion.jsonl"))
    lineas = [json.loads(x) for x in conduccion.read_text("utf-8").splitlines()]
    assert lineas[0]["tipo"] == "cabecera" and lineas[0]["modo_agente"] == "mirar"
    assert any(x["tipo"] == "estado" for x in lineas)
    with gzip.open(next(logs.glob("*_tecnico.jsonl.gz")), "rt", encoding="utf-8") as f:
        tecnico = [json.loads(x) for x in f]
    tipos = [x["tipo"] for x in tecnico]
    assert tipos[:2] == ["cabecera", "config"] and "ciclo" in tipos
    assert any(x["tipo"] == "mod" and x["evento"] == "config_aplicada" for x in tecnico)
    seqs = {x["seq"] for x in tecnico if x["tipo"] == "ciclo"}
    assert {x["seq"] for x in lineas if x["tipo"] == "estado"} <= seqs  # enlazados por seq
    assert repetir(leer(conduccion)).igual  # el técnico basta para repetir la sesión


@pytest.mark.skipif(LUA is None, reason="no hay lua en el PATH")
def test_un_agente_nuevo_hace_que_el_puente_relea_la_config(tmp_path: Path) -> None:
    """Dos agentes seguidos contra el mismo puente: el segundo también ve ``config_aplicada``."""
    assert LUA is not None
    puente = tmp_path / "puente"
    mod = subprocess.Popen(
        [LUA, "mods/tests/simular_puente.lua", str(puente), "4"],
        cwd=RAIZ_V3,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    agentes: list[Agente] = []
    try:
        for n in (1, 2):
            agente = Agente(TransporteFicheros(puente), logs=tmp_path / f"logs{n}", consola=print)
            agente.correr(1.2, periodo_s=0.05)
            agentes.append(agente)
    finally:
        _, error = mod.communicate(timeout=30)
    assert mod.returncode == 0, error
    for n, agente in enumerate(agentes, 1):
        assert not agente.errores
        with gzip.open(next((tmp_path / f"logs{n}").glob("*_tecnico.jsonl.gz")), "rt") as f:
            tecnico = [json.loads(x) for x in f]
        aplicadas = [x for x in tecnico if x["tipo"] == "mod" and x["evento"] == "config_aplicada"]
        assert aplicadas and aplicadas[-1]["datos"]["generacion"] == agente.generacion
        assert any(x["tipo"] == "ciclo" for x in tecnico)  # lee los ciclos con su config
    assert agentes[1].generacion > agentes[0].generacion
