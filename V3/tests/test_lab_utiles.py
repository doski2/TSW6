"""Utilidades del lab: horario de un servicio, candidatos del catálogo y panel con la captura."""

import json
import sqlite3
from pathlib import Path

import pytest

from autopiloto.herramientas import horario, lab_candidatos, lab_panel

# ------------------------------------------------------------------ horario

ESQUEMA = """
create table routes (id integer primary key, name text);
create table timetables (id integer primary key, service_name text, current_service_name text,
                         route_id integer, start_time text, bound text);
create table timetable_actions (id integer primary key, name text);
create table locations (id integer primary key, name text);
create table timetable_entries (timetable_id integer, sort_order integer, action_id integer,
                                location_id integer, structure_number text, time1 text,
                                time2 text, waiting_time text);
insert into routes values (1, 'Harlem Line'), (2, 'Otra');
insert into timetables values (10, '508', 'Train 508', 1, '06:31:00', 'southbound'),
                              (11, '508', 'Train 508 bis', 2, '07:00:00', 'northbound');
insert into timetable_actions values (1, 'STOP AT LOCATION'), (2, 'LOAD PASSENGERS'),
                                     (3, 'UNLOAD PASSENGERS'), (4, 'GO VIA');
insert into locations values (1, 'North White Plains'), (2, 'Grand Central'), (3, 'Lejos');
insert into timetable_entries values
  (10, 1, 1, 1, '3', '06:36:00', null, null),
  (10, 2, 2, 1, null, '06:37:00', null, '00:02:00'),
  (10, 3, 4, 3, null, null, null, null),
  (10, 4, 1, 2, '39', '07:21:00', null, null),
  (10, 5, 3, 2, null, null, null, '00:02:00'),
  (11, 1, 1, 3, '1', '07:10:00', null, null);
"""


@pytest.fixture
def db(tmp_path: Path) -> Path:
    ruta = tmp_path / "tsw_hud.db"
    c = sqlite3.connect(ruta)
    c.executescript(ESQUEMA)
    c.commit()
    c.close()
    return ruta


def test_horario_junta_parada_y_viajeros(db: Path) -> None:
    res = horario.horario(db, "508", "White Plains")
    assert [s.id for s in res] == [10]
    s = res[0]
    assert (s.ruta, s.inicio, s.sentido) == ("Harlem Line", "06:31:00", "southbound")
    assert [(p.estacion, p.via, p.llegada, p.salida, p.pasajeros, p.espera) for p in s.paradas] == [
        ("North White Plains", "3", "06:36:00", "06:37:00", "carga", "00:02:00"),
        ("Grand Central", "39", "07:21:00", None, "descarga", "00:02:00"),
    ]


def test_horario_sin_estacion_da_todos(db: Path) -> None:
    assert [s.id for s in horario.horario(db, "Train 508 bis")] == [11]
    assert len(horario.horario(db, "508")) == 2
    assert horario.horario(db, "999") == []


def test_horario_main(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert horario.main(["508", "--estacion", "Grand", "--db", str(db)]) == 0
    salida = capsys.readouterr().out.splitlines()
    assert salida[0] == "508 · Train 508 · Harlem Line · inicio 06:31:00 (southbound)"
    assert salida[2].split() == [
        "Grand",
        "Central",
        "vía",
        "39",
        "llega",
        "07:21:00",
        "sale",
        "-",
        "descarga",
        "00:02:00",
    ]
    assert horario.main(["508", "--json", "--db", str(db)]) == 0
    datos = json.loads(capsys.readouterr().out)
    assert datos[0]["paradas"][0]["estacion"] == "North White Plains"
    assert horario.main(["999", "--db", str(db)]) == 1
    assert horario.main(["508", "--db", str(db.with_name("no.db"))]) == 1


# ------------------------------------------------------------------ candidatos


def test_lab_candidatos(tmp_path: Path) -> None:
    pre = lab_candidatos.PREFIJO
    arbol = {
        "endpoints": [{"full_path": pre + "A.Uno", "value": 1.5}],
        "children": [
            {
                "endpoints": [
                    {"full_path": pre + "B.Dos", "value": True},
                    {"full_path": pre + "B.Mal", "value": "INVALID"},
                    {"full_path": pre + "B.Saltado", "value": "SKIPPED (lento)"},
                    {"full_path": "CurrentDrivableActor/Otro.X", "value": 1},
                ],
                "children": [{"endpoints": [{"full_path": pre + "A.Uno", "value": 2}]}],
            }
        ],
    }
    volcado = tmp_path / "volcado"
    volcado.mkdir()
    (volcado / "export-CurrentDrivableActor-1.json").write_text(
        json.dumps({"tree": arbol, "captured_at_utc": "2026-10-03"}), encoding="utf-8"
    )
    (volcado / "export-Otro.json").write_text("no es json", encoding="utf-8")
    nombres, origen = lab_candidatos.candidatos(volcado)
    assert nombres == ["Simulation/A.Uno", "Simulation/B.Dos"]
    assert origen == ["export-CurrentDrivableActor-1.json (2026-10-03)"]
    salida = tmp_path / "candidatos.txt"
    assert lab_candidatos.main([str(volcado), str(salida)]) == 0
    lineas = salida.read_text(encoding="utf-8").splitlines()
    assert lineas[-3:] == ["# 2 parámetros que respondieron por HTTP.", *nombres]


# ------------------------------------------------------------------ panel


def test_la_plantilla_del_panel_tiene_el_hueco() -> None:
    assert lab_panel.MARCA in lab_panel.PLANTILLA.read_text(encoding="utf-8")


def test_incrustar(tmp_path: Path) -> None:
    captura = tmp_path / "s&1" / "captura_1.jsonl"
    captura.parent.mkdir()
    captura.write_text('{"tipo": "inicio"}\n', encoding="utf-8")
    panel = lab_panel.incrustar(f"<html>{lab_panel.MARCA}</html>", captura)
    assert 'data-nombre="s&amp;1/captura_1.jsonl">\n{"tipo": "inicio"}\n</script></html>' in panel
    with pytest.raises(lab_panel.ErrorDePanel, match="hueco"):
        lab_panel.incrustar("<html></html>", captura)
    captura.write_text("</SCRIPT>", encoding="utf-8")
    with pytest.raises(lab_panel.ErrorDePanel, match="script"):
        lab_panel.incrustar(lab_panel.MARCA, captura)


def test_lab_panel_main_sin_abrir(tmp_path: Path) -> None:
    captura = tmp_path / "s1" / "captura_1.jsonl"
    captura.parent.mkdir()
    captura.write_text('{"tipo": "inicio"}\n', encoding="utf-8")
    assert lab_panel.main([str(captura), "--no-abrir"]) == 0
    assert (captura.parent / "panel_captura_1.html").exists()
    captura.write_text("</script>", encoding="utf-8")
    assert lab_panel.main([str(captura), "--no-abrir"]) == 1
