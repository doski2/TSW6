"""Análisis de capturas del lab: paradas (analisis_parada) y freno (capturas_freno y otros)."""

import json
from pathlib import Path

import pytest

from autopiloto.herramientas import analisis_freno, analisis_parada
from autopiloto.herramientas.analisis_parada import CAMPOS as CP
from autopiloto.herramientas.capturas_freno import (
    CAMPOS as CF,
)
from autopiloto.herramientas.capturas_freno import (
    CapturaFreno,
    Fila,
    cargar,
    es_acses,
    es_deriva,
    poner_media,
)
from autopiloto.herramientas.tren import Muestra


def _escribir(ruta: Path, muestras: list[tuple[float, dict[str, object]]]) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    lineas = [json.dumps({"tipo": "inicio", "build": "prueba"})]
    lineas += [json.dumps({"tipo": "muestra", "t": t, "v": v}) for t, v in muestras]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return ruta


# ------------------------------------------------------------------ paradas


def _parada() -> list[Muestra]:
    def m(t: float, **kw: object) -> Muestra:
        return Muestra(t, {CP[k]: x for k, x in kw.items()})

    return [
        m(0.0, v=3.0, llegado=False, recta=12.0, desc="Estación A", hora="2026.12.05-06.35.58"),
        m(1.0, v=0.0, llegado=False, recta=0.4, cabeza=-0.2, desc="Estación A", prec=0.9),
        m(2.0, v=0.0, llegado=True, desc="Cargar", puerta_fl=0.0, hora="2026.12.05-06.36.00"),
        m(3.0, v=0.0, llegado=True, desc="Cargar", puerta_fl=1.0, lado_desb=1),
        m(4.0, v=0.0, llegado=True, desc="Cargar", puerta_fl=0.5, embarque=True, pasajeros=40),
        m(5.0, v=0.0, llegado=True, desc="Estación B", puerta_fl=0.0),
        m(6.0, v=1.0, llegado=False, desc="Estación B"),
        m(7.0, v=2.0, llegado=False, desc="Estación B", puerta_fl=1.0),
    ]


def test_llegadas_y_eventos_hasta_que_arranca() -> None:
    ms = _parada()
    assert analisis_parada.llegadas(ms, CP) == [2]
    sucesos = [(x.t, texto) for x, texto in analisis_parada.eventos(ms, 2, CP)]
    assert sucesos == [
        (3.0, "puerta FL se abre"),
        (3.0, "lado desbloqueado = izquierda"),
        (4.0, "puerta FL se cierra"),  # en cuanto baja de 0,95
        (4.0, "EMBARQUE TERMINADO (bIsConditionMet)"),
        (5.0, "objetivo → Estación B"),
        (6.0, "arranca"),
    ]


def test_paradas_usa_la_ultima_muestra_con_objetivo() -> None:
    lineas = analisis_parada.paradas(_parada(), CP)
    cabecera = next(x for x in lineas if x.startswith("== Parada 1"))
    assert "hora 06:36:00" in cabecera and "Estación A" in cabecera
    assert any("recta (centro) 0.4 m" in x and "CABEZA -0.2 m" in x for x in lineas)
    assert any("arranca" in x for x in lineas)


def test_sin_paradas_ni_formacion_ni_frenado() -> None:
    ms = [Muestra(0.0, {CP["v"]: 1.0})]
    assert analisis_parada.paradas(ms, CP)[-1].startswith("Sin paradas")
    assert analisis_parada.formacion(ms, CP)[0].startswith("Formación: —")
    assert analisis_parada.frenado(ms, CP)[-1].startswith("Distancia de frenado del juego: —")


def test_frenado_compara_con_la_deceleracion_medida() -> None:
    ms = [Muestra(0.0, {CP["v"]: 10.0, CP["a"]: -0.5, CP["frenado_juego"]: 100.0})]
    fila = analisis_parada.frenado(ms, CP)[3]
    assert fila.split() == ["10.0", "100.0", "100.0", "-0.50"]


def test_fmt_y_hora() -> None:
    assert [analisis_parada.fmt(x) for x in (None, True, False, 1.25, "x")] == [
        "—",
        "sí",
        "no",
        "1.2",
        "x",
    ]
    assert analisis_parada.hora({}, CP) == "—"


def test_main_parada(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ruta = _escribir(tmp_path / "s1" / "captura_1.jsonl", [(m.t, m.v) for m in _parada()])
    assert analisis_parada.main([str(ruta)]) == 0
    salida = capsys.readouterr().out
    assert "Captura s1/captura_1.jsonl: build prueba, 8 muestras" in salida
    assert "== Parada 1" in salida


# ------------------------------------------------------------------ freno


def _frenada(tmp_path: Path, n: int = 40) -> Path:
    """Palanca 0,45 desde t = 1 s y 0,32 desde 4,5 s; a = −0,5 m/s² (0,05 cada 0,1 s); g = 0,01."""
    muestras: list[tuple[float, dict[str, object]]] = []
    for i in range(n):
        t = round(0.1 * i, 1)
        muestras.append(
            (
                t,
                {
                    CF["v"]: 20.0 - 0.05 * i,
                    CF["a"]: -0.5,
                    CF["L"]: 0.72 if i < 10 else 0.45 if i < 45 else 0.32,
                    CF["g"]: 0.01,
                    CF["cil"]: 250000.0,
                },
            )
        )
    muestras.insert(3, (0.25, {CF["v"]: 1.0}))  # sin palanca: no es fila
    return _escribir(tmp_path / "s1" / "captura_1.jsonl", muestras)


def test_cargar_calcula_dv_distancia_y_tiempo_desde_la_palanca(tmp_path: Path) -> None:
    cap = cargar(_frenada(tmp_path), CF)
    filas = cap.filas
    assert cap.tiene_g and len(filas) == 40
    assert filas[0].dv is None
    assert filas[20].dv == pytest.approx(-0.5)
    assert filas[20].cil == pytest.approx(2.5)
    assert filas[0].s == 0.0
    assert filas[2].s == pytest.approx(0.1 * (19.95 + 19.9))
    assert filas[9].dt_palanca == pytest.approx(0.9)
    assert filas[15].dt_palanca == pytest.approx(0.5)
    assert filas[0].captura == "s1"


def test_poner_media(tmp_path: Path) -> None:
    cap = cargar(_frenada(tmp_path), CF)
    poner_media(cap, 10.0)
    assert cap.filas[0].gm is None  # aún no ha recorrido 9 m
    assert cap.filas[-1].gm == pytest.approx(0.01)
    poner_media(cap, 0)
    assert all(f.gm == 0.01 for f in cap.filas)
    llano = CapturaFreno(cap.filas, tiene_g=False)
    poner_media(llano, 10.0)
    assert all(f.gm == 0.0 for f in cap.filas)


def test_acses_y_deriva() -> None:
    f = Fila("c", 0.0, 10.0, -0.1, 0.72, dv=-0.02, bp=-4.0, cil=0.5, amps=1.0)
    assert es_acses(f)
    assert es_deriva(f, 0.72)
    assert not es_deriva(f, 0.45)
    f.L = 0.27
    assert not es_acses(f)


def test_tramo_v() -> None:
    assert analisis_freno.tramo_v(0.5) == (0, 1)
    assert analisis_freno.tramo_v(5.0) == (4, 6)
    assert analisis_freno.tramo_v(99.0) == (25, 35)


def test_main_freno(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ruta = _frenada(tmp_path, 80)
    assert analisis_freno.main([str(ruta), "--largo", "5"]) == 0
    salida = capsys.readouterr().out
    assert "CAMPOS por defecto (M3A), neutro 0.72" in salida
    assert "sin tramos de deriva con pendiente: se usa deriva 0" in salida
    assert "== 2. Palanca → deceleración en régimen" in salida
    assert "  0.45" in salida
    assert "+0.000·palanca" in salida and "cero en —" in salida  # misma decel con las dos
    assert "== 5." in salida


def test_main_freno_sin_capturas(capsys: pytest.CaptureFixture[str]) -> None:
    assert analisis_freno.main([]) == 2
    assert "Hace falta una captura o --tren" in capsys.readouterr().err
