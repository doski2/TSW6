"""Configuración por capas (config/): esquemas, resolución y comprobaciones entre ficheros."""

import json
import re
import shutil
from pathlib import Path

import pytest

from autopiloto.config.capas import Aporte, Capa, Clave, ConfigResuelta, resolver
from autopiloto.config.carga import cargar
from autopiloto.config.errores import ErrorDeConfig
from autopiloto.config.esquemas import RAIZ_V3, como_dict, leer_json, validar
from autopiloto.config.indice import tren_de_clase

M3A = RAIZ_V3 / "trenes" / "m3a_mnr"


@pytest.fixture
def raiz(tmp_path: Path) -> Path:
    """Una copia mínima de V3/ con la M3A y su ruta, sin usuario.toml."""
    shutil.copytree(RAIZ_V3 / "esquemas", tmp_path / "esquemas")
    shutil.copytree(RAIZ_V3 / "rutas" / "gct_mnr", tmp_path / "rutas" / "gct_mnr")
    (tmp_path / "trenes" / "m3a_mnr").mkdir(parents=True)
    shutil.copy(RAIZ_V3 / "trenes" / "indice.txt", tmp_path / "trenes")
    for f in ("tren.json", "fisica.json", "campos.json", "formaciones.json"):
        shutil.copy(M3A / f, tmp_path / "trenes" / "m3a_mnr")
    return tmp_path


def _cambiar(fichero: Path, **cambios: object) -> None:
    datos = json.loads(fichero.read_text(encoding="utf-8"))
    for ruta, valor in cambios.items():
        nodo = datos
        *camino, ultima = ruta.split("__")
        for parte in camino:
            nodo = nodo[parte]
        nodo[ultima] = valor
    fichero.write_text(json.dumps(datos), encoding="utf-8")


# ------------------------------------------------------------------ con los datos reales


def test_la_m3a_carga_y_cada_valor_dice_de_donde_sale() -> None:
    c = cargar("m3a_mnr", "gct_mnr", sesion={"coches": 8, "servicio": "508"})
    assert c.numero("fisica.decel_max_servicio_ms2") == pytest.approx(0.85)  # 8 coches
    assert c.origen("fisica.decel_max_servicio_ms2").capa is Capa.FORMACION
    assert c.origen("fisica.factor_freno").capa is Capa.FORMACION
    assert c.texto("sesion.formacion") == "8_coches"
    assert c.texto("ruta.nombre") == "Grand Central Corridor (MNR)"
    assert c.texto("campos.velocidad_ms").startswith("Function.HUD_GetSpeed")


DATOS = sorted(
    p
    for carpeta in ("trenes", "rutas", "esquemas")
    for p in (RAIZ_V3 / carpeta).rglob("*.json")
    if "investigacion" not in p.parts
    and "tests" not in p.parts
    and not p.name.startswith("linea_base")
    and not re.search(r"\.v[0-9]+\.json$", p.name)
)


@pytest.mark.parametrize("fichero", DATOS, ids=lambda p: str(p.relative_to(RAIZ_V3)))
def test_todo_fichero_de_datos_pasa_su_esquema(fichero: Path) -> None:
    leer_json(fichero)


def test_los_esquemas_son_json_schema_validos() -> None:
    from jsonschema import Draft202012Validator

    for f in (RAIZ_V3 / "esquemas").glob("*.v*.json"):
        Draft202012Validator.check_schema(json.loads(f.read_text(encoding="utf-8")))


# ------------------------------------------------------------------ capas


def test_capas_de_la_mas_concreta_a_la_mas_general(raiz: Path) -> None:
    (raiz / "config").mkdir()
    (raiz / "config" / "usuario.toml").write_text(
        'esquema = "tsw6-usuario/1"\n[frenado]\nestilo = "conservador"\n', encoding="utf-8"
    )
    c = cargar("m3a_mnr", raiz=raiz)
    assert c.texto("frenado.estilo") == "conservador"
    assert c.origen("frenado.estilo").capa is Capa.USUARIO
    assert c.numero("frenado.margen_parada_m") == 1.0  # el resto de [frenado], del defecto
    assert c.origen("frenado").capa is Capa.USUARIO  # objeto: la capa más concreta de dentro
    assert not c.tiene("sesion")


def test_la_formacion_cambia_la_fisica(raiz: Path) -> None:
    _cambiar(
        raiz / "trenes/m3a_mnr/formaciones.json",
        formaciones__8_coches__fisica={"factor_freno": 0.93},
    )
    c8 = cargar("m3a_mnr", raiz=raiz, sesion={"coches": 8})
    assert c8.numero("fisica.factor_freno") == pytest.approx(0.93)
    assert c8.origen("fisica.factor_freno").capa is Capa.FORMACION
    assert c8.numero("fisica.tau_s") == pytest.approx(0.9)  # lo demás sigue siendo del tren
    c6 = cargar("m3a_mnr", raiz=raiz, sesion={"coches": 6})
    assert c6.numero("fisica.factor_freno") == 1.0


def test_formacion_desconocida_para(raiz: Path) -> None:
    with pytest.raises(ErrorDeConfig, match="4 coches"):
        cargar("m3a_mnr", raiz=raiz, sesion={"coches": 4})


CLAVES = {
    ("fisica",): Clave(("fisica",), frozenset({Capa.TREN, Capa.FORMACION}), panel=False),
    ("frenado", "estilo"): Clave(("frenado", "estilo"), frozenset({Capa.USUARIO}), panel=True),
    ("ruta",): Clave(("ruta",), frozenset({Capa.RUTA}), panel=False),
}


def test_una_capa_no_puede_pisar_lo_que_no_es_suyo() -> None:
    aporte = Aporte(Capa.USUARIO, "usuario.toml", {"fisica": {"tau_s": 0.1}})
    with pytest.raises(ErrorDeConfig, match=r"usuario\.toml: fisica\.tau_s: la capa «usuario»"):
        resolver([aporte], CLAVES)


def test_clave_no_declarada() -> None:
    with pytest.raises(ErrorDeConfig, match=r"frenado.otra: clave no declarada"):
        resolver([Aporte(Capa.USUARIO, None, {"frenado": {"otra": 1}})], CLAVES)


def test_mezcla_objetos_y_sustituye_listas_sin_comentarios() -> None:
    general = {"fisica": {"puntos": [[1, 2], [3, 4]], "tau_s": 1.0, "_nota": "x"}}
    concreto = {"fisica": {"puntos": [[5, 6]]}}
    c = resolver([Aporte(Capa.TREN, "t", general), Aporte(Capa.FORMACION, "f", concreto)], CLAVES)
    assert c.valor("fisica.puntos") == ((5, 6),)
    assert c.numero("fisica.tau_s") == 1.0
    assert not c.tiene("fisica._nota")


def test_un_objeto_vacio_no_borra_lo_de_una_capa_mas_general() -> None:
    c = resolver(
        [
            Aporte(Capa.DEFECTO, None, {"ruta": {"estaciones": {"A": {"x": 1}}}}),
            Aporte(Capa.RUTA, "r", {"ruta": {"estaciones": {}}}),
        ],
        CLAVES,
    )
    assert c.valor("ruta.estaciones.A.x") == 1


def test_la_configuracion_resuelta_no_se_puede_cambiar() -> None:
    c: ConfigResuelta = resolver([Aporte(Capa.TREN, "t", {"fisica": {"tau_s": 1.0}})], CLAVES)
    fisica = c.valor("fisica")
    with pytest.raises(TypeError):
        fisica["tau_s"] = 2.0  # type: ignore[index]
    with pytest.raises(KeyError, match=r"fisica.nada"):
        c.valor("fisica.nada")


# ------------------------------------------------------------------ errores de datos


def test_error_de_esquema_dice_fichero_y_clave(raiz: Path) -> None:
    f = raiz / "trenes/m3a_mnr/fisica.json"
    _cambiar(f, tau_s=99)
    with pytest.raises(ErrorDeConfig) as e:
        cargar("m3a_mnr", raiz=raiz)
    assert e.value.fichero == str(f) and e.value.clave == "tau_s"


def test_clave_con_errata_en_un_fichero(raiz: Path) -> None:
    _cambiar(raiz / "trenes/m3a_mnr/fisica.json", tau=0.9)
    with pytest.raises(ErrorDeConfig, match="tau"):
        cargar("m3a_mnr", raiz=raiz)


def test_neutro_del_tren_y_de_la_fisica_deben_coincidir(raiz: Path) -> None:
    _cambiar(raiz / "trenes/m3a_mnr/tren.json", mandos__freno__neutro=0.7)
    with pytest.raises(ErrorDeConfig, match=r"mandos\.freno\.neutro"):
        cargar("m3a_mnr", raiz=raiz)


def test_la_curva_debe_frenar_cada_vez_mas(raiz: Path) -> None:
    f = raiz / "trenes/m3a_mnr/fisica.json"
    datos = json.loads(f.read_text(encoding="utf-8"))
    datos["curva_freno"]["puntos"][1][1] = 0.2
    f.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(ErrorDeConfig, match=r"curva_freno.puntos"):
        cargar("m3a_mnr", raiz=raiz)


def test_la_seguridad_usa_campos_que_existen(raiz: Path) -> None:
    f = raiz / "trenes/m3a_mnr/campos.json"
    datos = json.loads(f.read_text(encoding="utf-8"))
    del datos["demanda_freno"]
    f.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(ErrorDeConfig, match="demanda_freno"):
        cargar("m3a_mnr", raiz=raiz)


def test_esquema_desconocido_o_sin_esquema() -> None:
    with pytest.raises(ErrorDeConfig, match="no existe ese esquema"):
        validar({"esquema": "tsw6-nada/1"}, "x.json")
    with pytest.raises(ErrorDeConfig, match="esquema: falta"):
        validar({"id": "x"}, "x.json")
    assert como_dict([1]) is None


def test_tren_de_clase() -> None:
    assert tren_de_clase("RVM_NYH_MNR_M3a-B_C") == "m3a_mnr"
    assert tren_de_clase("RVM_BCC_WRM_Class323_C") == "class_323"
    assert tren_de_clase("Otra") is None and tren_de_clase(None) is None


def test_la_323_frena_mas_con_seis_coches() -> None:
    tres = cargar("class_323", sesion={"coches": 3, "masa_t": 121.4})
    seis = cargar("class_323", sesion={"coches": 6, "masa_t": 262.19})  # 20261223T232533Z
    assert tres.texto("sesion.formacion") == "3_coches"
    assert seis.texto("sesion.formacion") == "6_coches"
    assert (tres.numero("fisica.factor_freno"), seis.numero("fisica.factor_freno")) == (1.0, 1.18)
