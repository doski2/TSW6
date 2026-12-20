"""Fixtures del contrato que genera Python (mod M1): ``config`` y ``orden`` de la M3A.

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.fixtures_contrato

Los escribe en ``mods/shared/fixtures/contrato/``. Los lee el test de Lua (``contrato_spec.lua``):
así se comprueba que el mod acepta lo que Python le manda. Los que genera el mod (``saludo``,
``ciclo``, ``evento_*``) están escritos a mano y el test de Lua comprueba que el mod produce eso.
``tests/test_contrato.py`` falla si estos ficheros no son lo que el código genera hoy.
"""

import json
from pathlib import Path

from autopiloto.adaptadores.mod.contrato import MandoCompleto, config_para, orden
from autopiloto.config.carga import cargar
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.herramientas.consola import salida_utf8

CARPETA = RAIZ_V3 / "mods" / "shared" / "fixtures" / "contrato"


def generados() -> dict[str, dict[str, object]]:
    cfg = cargar("m3a_mnr")
    return {
        "config_m3a.json": config_para(cfg, generacion=1),
        "config_m3a_medir.json": config_para(
            cfg, generacion=2, completo=MandoCompleto(tope=1.0, seguro=0.27)
        ),
        "orden.json": orden(latido=1201, config=1, id_orden=42, ejes={"freno": 0.45}),
    }


def texto(datos: object) -> str:
    return json.dumps(datos, ensure_ascii=False, indent=2) + "\n"


def main(carpeta: Path = CARPETA) -> int:
    salida_utf8()
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre, datos in generados().items():
        (carpeta / nombre).write_text(texto(datos), encoding="utf-8", newline="\n")
        print(f"escrito {carpeta / nombre}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
