"""Muescas de las palancas (ADR 0009): modelo, muescas.json, carga y herramienta."""

import json
import shutil
from pathlib import Path

import pytest

from autopiloto.config.carga import cargar
from autopiloto.config.errores import ErrorDeConfig
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.config.muescas import Muesca, Muescas, cargar_muescas
from autopiloto.herramientas import muescas as herramienta
from autopiloto.herramientas.humo_puente import Humo

M3A = RAIZ_V3 / "trenes" / "m3a_mnr"
# Recorte del catálogo real (investigacion/20261205T221801Z, fuera de git): solo los mandos.
CATALOGO = M3A / "tests" / "fixtures" / "catalogo_muescas.json"

# Como llegan del catálogo de la M3A: float32 y bBlocker
FILAS_CATALOGO: list[dict[str, object]] = [
    {"MinimumInputValue": 0, "MaximumInputValue": 0, "bBlocker": False},
    {"MinimumInputValue": 0.2700000107, "MaximumInputValue": 0.6299999952, "bBlocker": False},
    {"MinimumInputValue": 0.6399999857, "MaximumInputValue": 0.6399999857, "bBlocker": True},
    {"MinimumInputValue": 0.7200000286, "MaximumInputValue": 0.7200000286, "bBlocker": False},
    {"MinimumInputValue": 0.8500000238, "MaximumInputValue": 0.8500000238, "bBlocker": True},
    {"MinimumInputValue": 1, "MaximumInputValue": 1, "bBlocker": False},
]
MC = Muescas.de_lista(FILAS_CATALOGO)


def test_del_catalogo_redondea_el_float32_y_distingue_zonas_de_puntos() -> None:
    assert MC.lista[1] == Muesca(0.27, 0.63, False)
    assert MC.lista[2] == Muesca(0.64, 0.64, True)
    assert MC.lista[1].es_zona and not MC.lista[2].es_zona


@pytest.mark.parametrize(
    ("x", "valida"),
    [
        (0.27, True),
        (0.45, True),
        (0.63, True),
        (0.64, True),
        (0.72, True),
        (0.7200000286, True),
        (0.66, False),
        (0.68, False),
        (0.635, False),
        (0.1, False),
        (0.0, True),
    ],
)
def test_valida(x: float, valida: bool) -> None:
    assert MC.valida(x) is valida


@pytest.mark.parametrize(
    ("x", "ajustado"),
    # Lo que hace el juego (NOTAS § Mando): 0,68 → 0,72 y 0,66 → 0,64
    [(0.45, 0.45), (0.68, 0.72), (0.66, 0.64), (0.2, 0.27), (0.7200000286, 0.72)],
)
def test_ajustar_al_extremo_mas_cercano(x: float, ajustado: float) -> None:
    assert MC.ajustar(x) == pytest.approx(ajustado)


def test_bloqueos_entre_dos_posiciones() -> None:
    assert MC.bloqueos_entre(0.72, 0.27) == (0.64,)
    assert MC.bloqueos_entre(0.27, 0.72) == (0.64,)
    assert MC.bloqueos_entre(0.72, 1.0) == (0.85,)
    assert MC.bloqueos_entre(0.64, 0.72) == ()  # sale de la muesca: no la cruza
    assert MC.bloqueos_entre(0.45, 0.27) == ()


def test_iguales_salvo_el_ruido_de_float32() -> None:
    redondeadas = Muescas.de_lista(MC.a_json())
    assert redondeadas.iguales(MC)
    otra = Muescas.de_lista([*MC.a_json()[:-1], {"min": 0.95, "max": 0.95, "bloqueo": False}])
    assert not otra.iguales(MC)


def test_sin_muescas_o_mal_formadas() -> None:
    with pytest.raises(ValueError, match="sin muescas"):
        Muescas(())
    with pytest.raises(ValueError, match="sin mínimo"):
        Muescas.de_lista([{"min": 0.1}])
    sin_muescas: dict[str, object] = {"mandos": [{"nombre": "Wiper", "mapa": []}]}
    assert Muescas.de_catalogo(sin_muescas, "Wiper") is None
    assert Muescas.de_catalogo({"mandos": []}, "MasterController") is None


# ------------------------------------------------------------------ con los datos reales


def test_las_muescas_guardadas_de_la_m3a_son_las_del_catalogo() -> None:
    guardadas = cargar_muescas("m3a_mnr")
    catalogo = json.loads(CATALOGO.read_text(encoding="utf-8"))
    vivas = Muescas.de_catalogo(catalogo, "MasterController")
    assert vivas is not None and guardadas["MasterController"].iguales(vivas)
    assert [m.minimo for m in vivas.lista if m.bloqueo] == [0.64, 0.85]


def test_un_tren_sin_muescas_json_no_tiene_muescas(tmp_path: Path) -> None:
    assert cargar_muescas("m3a_mnr", tmp_path) == {}


@pytest.fixture
def raiz(tmp_path: Path) -> Path:
    shutil.copytree(RAIZ_V3 / "esquemas", tmp_path / "esquemas")
    (tmp_path / "trenes" / "m3a_mnr").mkdir(parents=True)
    shutil.copy(RAIZ_V3 / "trenes" / "indice.txt", tmp_path / "trenes")
    for f in ("tren.json", "fisica.json", "campos.json", "muescas.json"):
        shutil.copy(M3A / f, tmp_path / "trenes" / "m3a_mnr")
    return tmp_path


def test_la_carga_rechaza_un_punto_de_la_curva_entre_muescas(raiz: Path) -> None:
    f = raiz / "trenes/m3a_mnr/fisica.json"
    datos = json.loads(f.read_text(encoding="utf-8"))
    datos["curva_freno"]["puntos"][0] = [0.66, 0.30]
    f.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(ErrorDeConfig, match=r"curva_freno\.puntos\.0.*0\.66.*lleva a 0\.64"):
        cargar("m3a_mnr", raiz=raiz)


def test_sin_muescas_json_la_carga_no_comprueba_posiciones(raiz: Path) -> None:
    (raiz / "trenes/m3a_mnr/muescas.json").unlink()
    f = raiz / "trenes/m3a_mnr/fisica.json"
    datos = json.loads(f.read_text(encoding="utf-8"))
    datos["curva_freno"]["puntos"][0] = [0.66, 0.30]
    f.write_text(json.dumps(datos), encoding="utf-8")
    cargar("m3a_mnr", raiz=raiz)


def test_la_herramienta_escribe_compara_y_avisa_si_el_juego_cambia(
    raiz: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (raiz / "trenes/m3a_mnr/muescas.json").unlink()
    assert herramienta.main([str(CATALOGO), "--tren", "m3a_mnr", "--escribir"], raiz) == 0
    escrito = (raiz / "trenes/m3a_mnr/muescas.json").read_text(encoding="utf-8")
    assert '{ "min": 0.64, "max": 0.64, "bloqueo": true }' in escrito
    real = json.loads((M3A / "muescas.json").read_text(encoding="utf-8"))
    assert json.loads(escrito)["mandos"] == real["mandos"]
    assert herramienta.main([str(CATALOGO), "--tren", "m3a_mnr"], raiz) == 0
    assert "Iguales" in capsys.readouterr().out

    cambiado = json.loads(CATALOGO.read_text(encoding="utf-8"))
    for m in cambiado["mandos"]:
        if m["nombre"] == "MasterController":
            m["muescas"][2]["bBlocker"] = False
    otro = raiz / "catalogo.json"
    otro.write_text(json.dumps(cambiado), encoding="utf-8")
    assert herramienta.main([str(otro), "--tren", "m3a_mnr"], raiz) == 1
    assert "MasterController:" in capsys.readouterr().out


# ------------------------------------------------------------------ humo_puente


def _humo(tmp_path: Path, freno: float | None) -> Humo:
    from autopiloto.adaptadores.mod.ficheros import TransporteFicheros

    h = Humo(TransporteFicheros(tmp_path), freno=freno)
    h.componente, h.neutro, h.fondo, h.rango = "MasterController", 0.72, 0.27, (0.27, 0.72)
    h.muescas = MC
    return h


def test_humo_con_la_palanca_en_emergencia_pide_el_fondo(tmp_path: Path) -> None:
    h = _humo(tmp_path, None)
    assert h._posicion_previa(0.0) == 0.27  # pyright: ignore[reportPrivateUsage]
    assert "fuera del rango" in h.informe.avisos[0]
    assert h._posicion_previa(0.7200000286) == 0.72  # pyright: ignore[reportPrivateUsage]


def test_humo_lleva_el_freno_pedido_a_una_posicion_valida(tmp_path: Path) -> None:
    h = _humo(tmp_path, 0.68)
    assert h._valor_pedido() == 0.72  # pyright: ignore[reportPrivateUsage]
    assert "0.68 no es una posición" in h.informe.avisos[0]
    h = _humo(tmp_path, 0.45)
    assert h._valor_pedido() == 0.45  # pyright: ignore[reportPrivateUsage]
    assert h.informe.avisos == []
