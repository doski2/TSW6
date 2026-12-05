"""Prueba de humo de M2 sin juego: el puente Lua (UE falso) y Python hablando por ficheros reales.

Necesita ``lua`` (5.4) en el PATH; si no está, se salta. En la CI lo instala el job de Linux.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

from autopiloto.adaptadores.mod.ficheros import TransporteFicheros
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.herramientas.humo_puente import Humo, texto_informe

LUA = shutil.which("lua5.4") or shutil.which("lua")


@pytest.mark.skipif(LUA is None, reason="no hay lua en el PATH")
def test_humo_de_extremo_a_extremo(tmp_path: Path) -> None:
    assert LUA is not None
    mod = subprocess.Popen(
        [LUA, "mods/tests/simular_puente.lua", str(tmp_path), "5"],
        cwd=RAIZ_V3,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        humo = Humo(TransporteFicheros(tmp_path), freno=0.45, espera_orden_s=0.5)
        inf = humo.correr(2.5, periodo_s=0.05)
    finally:
        salida, error = mod.communicate(timeout=30)
    print(texto_informe(inf))
    assert mod.returncode == 0, error
    assert inf.ok, texto_informe(inf)
    assert inf.saludo is not None and inf.saludo.clase == "RVM_NYH_MNR_M3a-B_C"
    assert inf.tren == "m3a_mnr"
    assert inf.ciclos >= 10
    assert inf.pedido == 0.45 and inf.leido == pytest.approx(0.45)
    assert inf.restaurado is True
    assert "freno en 0.27" in salida  # la palanca vuelve a donde estaba
    assert {"catalogo", "config_aplicada"} <= set(inf.eventos)


@pytest.mark.skipif(LUA is None, reason="no hay lua en el PATH")
def test_humo_con_suelto(tmp_path: Path) -> None:
    assert LUA is not None
    mod = subprocess.Popen(
        [LUA, "mods/tests/simular_puente.lua", str(tmp_path), "5"],
        cwd=RAIZ_V3,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        humo = Humo(TransporteFicheros(tmp_path), freno=0.45, espera_orden_s=0.5, suelto=True)
        inf = humo.correr(2.5, periodo_s=0.05)
    finally:
        _, error = mod.communicate(timeout=30)
    assert mod.returncode == 0, error
    assert inf.ok, texto_informe(inf)
    assert inf.suelto_confirmado and inf.restaurado is None  # la palanca no se devuelve
    assert inf.palanca_tras_suelto[:1] == [0.45]
