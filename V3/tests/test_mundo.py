"""Normalizar y mundo (arquitectura.md § 3.1 y § 3.2), con la configuración real de la M3A."""

import json
import math

import pytest

from autopiloto.config.carga import cargar
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.nucleo.medidas import Medidas
from autopiloto.nucleo.mundo import (
    CERCA_PARADA_M,
    MemoriaMundo,
    PerfilMundo,
    ReglaSeguridad,
    actualizar,
    campos_de,
    elegir_distancia,
    filtrar,
)
from autopiloto.nucleo.normalizar import en_si, normalizar

CONFIG = cargar("m3a_mnr")
CAMPOS = campos_de(CONFIG)
PERFIL = PerfilMundo.de_config(CONFIG)
ACSES = ReglaSeguridad("ACSES", "demanda_freno", -4, sin_mando=True)

# Un ciclo de la M3A con nombres canónicos (los de campos.json)
CICLO: dict[str, object] = {
    "Function.HUD_GetSpeed.Speed (ms)": 20.0,
    "Function.HUD_GetAcceleration.Acceleration (ms2)": -0.5,
    "MasterController.Property.CurrentInputValue": 0.45,
    "Simulation/A-23 Braking Computer.BrakePos": -2.62,
    "Simulation/BrakeCylinder_1.Pressure": 413750.5,
    "DriverAid.Data.SpeedLimit": 26.8,
    "DriverAid.Data.NextSpeedLimit": 17.9,
    "DriverAid.Data.DistanceToNextSpeedLimit": 81234.0,
    "DriverAid.Data.SignalAspectClass": 2,
    "DriverAid.Data.DistanceToSignal": 45000.0,
    "DriverAid.Data.Gradient": -0.4,
    "HUD.Objetivo.DistanciaParada": 300.0,
    "HUD.Objetivo.Cabeza": 287.0,
    "HUD.Objetivo.Property.bCheckForStoppingOnTrackMarker": True,
    "Tren.MasaFormacion": 330000.0,
    "Juego.Hora": "06:36:12",
    "Function.HUD_GetAmmeter.Amps": float("nan"),
}


# ------------------------------------------------------------------ normalizar


def test_normaliza_nombres_y_unidades() -> None:
    m = normalizar(12.5, CICLO, CAMPOS)
    assert (m.t_s, m.velocidad_ms, m.aceleracion_ms2) == (12.5, 20.0, -0.5)
    assert m.dist_limite_m == pytest.approx(812.34)  # cm → m
    assert m.dist_senal_m == pytest.approx(450.0)
    assert (m.aspecto_senal, m.senal_roja) == (2, True)
    assert (m.parar_aqui, m.embarque_ok) == (True, None)
    assert m.demanda_freno == -2.62 and m.masa_kg == 330000.0


def test_lo_que_no_tiene_nombre_propio_va_a_otros_y_se_lee_igual() -> None:
    m = normalizar(0, CICLO, CAMPOS)
    assert m.otros["cilindro_pa"] == 413750.5
    assert m.otros["hora"] == "06:36:12"
    assert m.valor("cilindro_pa") == 413750.5 and m.valor("velocidad_ms") == 20.0
    assert m.valor("amperios") is None  # NaN no es un dato
    assert m.valor("no_existe") is None


def test_el_ciclo_del_contrato_tambien_se_normaliza() -> None:
    f = RAIZ_V3 / "mods" / "shared" / "fixtures" / "contrato" / "ciclo.json"
    ciclo = json.loads(f.read_text(encoding="utf-8"))
    m = normalizar(ciclo["t"], ciclo["v"], CAMPOS)
    assert (m.velocidad_ms, m.mando_freno, m.demanda_freno) == (10.03, 0.45, -1.8)
    assert m.dist_parada_m is None  # en fallos: ausente


def test_en_si() -> None:
    assert en_si("dist_senal_cm", 250.0) == ("dist_senal_m", 2.5)
    assert en_si("velocidad_ms", 3.0) == ("velocidad_ms", 3.0)
    assert en_si("dist_cm", True) == ("dist_cm", True)


# ------------------------------------------------------------------ mundo


def test_filtro_de_primer_orden() -> None:
    assert filtrar(None, 0.5, 0.1) == 0.5
    assert filtrar(0.0, 0.6, 0.1) == pytest.approx(0.1)  # α = 0,1 / 0,6
    assert filtrar(0.3, None, 0.1) == 0.3


def test_la_deceleracion_se_filtra_y_es_positiva_al_frenar() -> None:
    m0 = normalizar(0.0, {**CICLO, "Function.HUD_GetAcceleration.Acceleration (ms2)": 0.0}, CAMPOS)
    mundo, mem = actualizar(m0, MemoriaMundo(), PERFIL)
    assert mundo.tren.decel_ms2 == 0.0
    mundo, mem = actualizar(normalizar(0.1, CICLO, CAMPOS), mem, PERFIL)
    assert mundo.tren.decel_ms2 == pytest.approx(0.5 / 6)
    assert mem == MemoriaMundo(0.1, mundo.tren.decel_ms2)


def test_distancia_a_la_parada_segun_0006() -> None:
    lejos = Medidas(0, dist_parada_m=2000, dist_parada_cabeza_m=2400)
    assert elegir_distancia(lejos) == (2000, "lejos")  # desde lejos la de la cabeza no vale
    cerca = Medidas(0, dist_parada_m=CERCA_PARADA_M - 1, dist_parada_cabeza_m=120)
    assert elegir_distancia(cerca) == (120, "cabeza")
    pasado = Medidas(0, dist_parada_m=10, dist_parada_cabeza_m=-3)
    assert elegir_distancia(pasado) == (-3, "cabeza")
    assert elegir_distancia(Medidas(0, dist_parada_m=80)) == (80, "lejos")
    assert elegir_distancia(Medidas(0)) == (None, None)


def test_mundo_completo_de_un_ciclo() -> None:
    mundo, _ = actualizar(normalizar(5, CICLO, CAMPOS), MemoriaMundo(), PERFIL)
    assert mundo.via.limite_siguiente_ms == 17.9 and mundo.via.senal_roja is True
    assert mundo.parada.dist_m == 300.0 and mundo.parada.fuente == "lejos"
    assert mundo.seguridad.activos == frozenset()
    assert mundo.calidad.faltan == frozenset()


def test_la_calidad_dice_lo_que_falta() -> None:
    mundo, _ = actualizar(Medidas(0, velocidad_ms=3.0), MemoriaMundo(), PERFIL)
    assert mundo.calidad.faltan == {"aceleracion_ms2", "limite_ms", "mando_freno"}


# ------------------------------------------------------------------ seguridad


def test_el_perfil_de_la_m3a_trae_el_acses_y_el_fondo() -> None:
    assert PerfilMundo((ACSES,), 0.27) == PERFIL


@pytest.mark.parametrize(
    ("demanda", "mando", "frena"),
    [
        (-4.0, 0.45, True),  # BrakePos −4 sin que la palanca lo pida: ACSES
        (-4.0, 0.27, False),  # a fondo: lo pide la palanca
        (-3.995, 0.6, True),  # dentro de la tolerancia
        (-2.62, 0.45, False),
        (-4.0, None, True),  # sin saber la palanca, se cede
    ],
)
def test_regla_del_acses(demanda: float, mando: float | None, frena: bool) -> None:
    assert ACSES.frena(Medidas(0, demanda_freno=demanda, mando_freno=mando), 0.27) is frena


def test_varios_sistemas_a_la_vez() -> None:
    atc = ReglaSeguridad("ATC", "atc_frenando", 1)
    perfil = PerfilMundo((ACSES, atc), 0.27)
    m = Medidas(0, demanda_freno=-4, mando_freno=0.6, otros={"atc_frenando": 1.0})
    mundo, _ = actualizar(m, MemoriaMundo(), perfil)
    assert mundo.seguridad.activos == {"ACSES", "ATC"} and mundo.seguridad.frenando


def test_una_regla_sobre_un_campo_que_no_llega_no_frena() -> None:
    assert not ReglaSeguridad("X", "no_existe", 1).frena(Medidas(0), None)
    assert not ReglaSeguridad("X", "hora", 1).frena(Medidas(0, otros={"hora": "06:00"}), None)
    assert math.isfinite(CERCA_PARADA_M)
