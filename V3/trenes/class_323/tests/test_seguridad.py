"""Cuándo frenan solos el AWS/TPWS y el hombre muerto de la 323 (T4)."""

import pytest

from autopiloto.config.carga import cargar
from autopiloto.nucleo.medidas import Medidas
from autopiloto.nucleo.mundo import MemoriaMundo, PerfilMundo, actualizar

PERFIL = PerfilMundo.de_config(cargar("class_323"))


@pytest.mark.parametrize(
    ("otros", "activos"),
    [
        # Los tres momentos de la sesión 20261223T231854Z: bocina, frena, reconocido y aún frenando.
        ({"aws_bocina": True, "aws_tpws_frena": False, "aws_frena": False}, set[str]()),
        ({"aws_bocina": True, "aws_tpws_frena": True, "aws_frena": True}, {"AWS/TPWS"}),
        ({"aws_bocina": False, "aws_tpws_frena": True, "aws_frena": False}, {"AWS/TPWS"}),
        ({"hombre_muerto_aviso": True, "hombre_muerto_frena": False}, set[str]()),
        ({"hombre_muerto_frena": True}, {"hombre muerto"}),
    ],
)
def test_quien_frena(otros: dict[str, bool], activos: set[str]) -> None:
    m = Medidas(t_s=0.0, velocidad_ms=20.0, otros={**otros})
    assert actualizar(m, MemoriaMundo(), PERFIL)[0].seguridad.activos == activos
