"""Transporte por ficheros con el mod (adaptadores/mod/ficheros.py)."""

import json
from pathlib import Path

import pytest

from autopiloto.adaptadores.mod.contrato import Ciclo, ErrorDeContrato, Evento, Saludo
from autopiloto.adaptadores.mod.ficheros import TransporteFicheros, escribir_atomico
from autopiloto.herramientas.fixtures_contrato import CARPETA as FIXTURES


def _fx(nombre: str) -> dict[str, object]:
    return json.loads((FIXTURES / nombre).read_text(encoding="utf-8"))


def _linea(d: dict[str, object]) -> str:
    return json.dumps(d, ensure_ascii=False) + "\n"


def test_escritura_atomica_sin_temporales(tmp_path: Path) -> None:
    t = TransporteFicheros(tmp_path / "puente")
    t.escribir_orden(_fx("orden.json"))
    t.escribir_config(_fx("config_m3a.json"))
    assert json.loads((t.carpeta / "orden.json").read_text(encoding="utf-8")) == _fx("orden.json")
    assert sorted(p.name for p in t.carpeta.iterdir()) == ["config.json", "orden.json"]


def test_escritura_atomica_reintenta_si_el_destino_esta_ocupado(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os

    real = os.replace
    fallos = iter([True, True, False])

    def replace(a: object, b: object) -> None:
        if next(fallos):
            raise PermissionError("en uso")
        real(a, b)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "replace", replace)
    escribir_atomico(tmp_path / "x.json", "{}\n", espera_s=0)
    assert (tmp_path / "x.json").read_text(encoding="utf-8") == "{}\n"


def test_ciclo_nuevo_a_medias_o_repetido(tmp_path: Path) -> None:
    t = TransporteFicheros(tmp_path)
    assert t.leer_ciclo() is None  # todavía no hay
    ruta = tmp_path / "ciclo.json"
    texto = json.dumps(_fx("ciclo.json"))
    ruta.write_text(texto[:40], encoding="utf-8")
    assert t.leer_ciclo() is None and t.recuento.ciclos_ilegibles == 1
    ruta.write_text(texto, encoding="utf-8")
    c = t.leer_ciclo()
    assert isinstance(c, Ciclo) and c.seq == 1234
    assert t.leer_ciclo() is None and t.recuento.ciclos_repetidos == 1
    ruta.write_text(json.dumps({**_fx("ciclo.json"), "seq": -3}), encoding="utf-8")
    assert t.leer_ciclo() is None and t.recuento.ciclos_invalidos == 1
    assert t.recuento.ultimo_error is not None and "seq" in t.recuento.ultimo_error


def test_mod_jsonl_por_partes(tmp_path: Path) -> None:
    t = TransporteFicheros(tmp_path)
    ruta = tmp_path / "mod.jsonl"
    saludo, evento = _linea(_fx("saludo.json")), _linea(_fx("evento_config_rechazada.json"))
    ruta.write_text(saludo + evento[:20], encoding="utf-8")  # la 2.ª línea, a medias
    m = t.mensajes_nuevos()
    assert len(m) == 1 and isinstance(m[0], Saludo)
    ruta.write_text(saludo + evento, encoding="utf-8")
    m = t.mensajes_nuevos()
    assert len(m) == 1 and isinstance(m[0], Evento)
    assert t.mensajes_nuevos() == []


def test_mod_jsonl_vaciado_por_partida_nueva(tmp_path: Path) -> None:
    t = TransporteFicheros(tmp_path)
    ruta = tmp_path / "mod.jsonl"
    saludo = _linea(_fx("saludo.json"))
    ruta.write_text(saludo + _linea(_fx("evento_config_rechazada.json")), encoding="utf-8")
    assert len(t.mensajes_nuevos()) == 2
    (tmp_path / "ciclo.json").write_text(json.dumps(_fx("ciclo.json")), encoding="utf-8")
    assert t.leer_ciclo() is not None
    ruta.write_text(saludo, encoding="utf-8")  # el mod lo vacía y saluda otra vez
    m = t.mensajes_nuevos()
    assert len(m) == 1 and isinstance(m[0], Saludo)
    assert t.leer_ciclo() is not None  # el seq vuelve a empezar: el mismo seq vale


def test_mod_jsonl_de_otro_saludo_con_el_mismo_tamano(tmp_path: Path) -> None:
    t = TransporteFicheros(tmp_path)
    ruta = tmp_path / "mod.jsonl"
    saludo = _fx("saludo.json")
    ruta.write_text(_linea({**saludo, "sesion": "A"}), encoding="utf-8")
    assert len(t.mensajes_nuevos()) == 1
    ruta.write_text(_linea({**saludo, "sesion": "B"}), encoding="utf-8")
    m = t.mensajes_nuevos()
    assert len(m) == 1 and isinstance(m[0], Saludo) and m[0].sesion == "B"
    assert t.mensajes_nuevos() == []


def test_linea_invalida_se_cuenta_y_otra_version_para(tmp_path: Path) -> None:
    t = TransporteFicheros(tmp_path)
    ruta = tmp_path / "mod.jsonl"
    ruta.write_text('{"tipo":"evento","evento":"nada","t":1}\n', encoding="utf-8")
    assert t.mensajes_nuevos() == [] and t.recuento.lineas_invalidas == 1
    with ruta.open("a", encoding="utf-8") as f:
        f.write(_linea({**_fx("saludo.json"), "contrato": "4.0"}))
    with pytest.raises(ErrorDeContrato):
        t.mensajes_nuevos()


def test_catalogo(tmp_path: Path) -> None:
    t = TransporteFicheros(tmp_path)
    assert t.leer_catalogo() is None
    (tmp_path / "catalogo.json").write_text('{"resumen": {"mandos": 2}}', encoding="utf-8")
    assert t.leer_catalogo() == {"resumen": {"mandos": 2}}
