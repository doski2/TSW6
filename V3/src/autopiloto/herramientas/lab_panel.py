"""Abre el panel del laboratorio con una captura ya cargada.

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.lab_panel                  # la última captura
    .venv/Scripts/python -m autopiloto.herramientas.lab_panel <captura.jsonl>
    .venv/Scripts/python -m autopiloto.herramientas.lab_panel <captura.jsonl> --no-abrir

Escribe ``<carpeta de la captura>/panel_<captura>.html`` (fuera de git, junto a los datos) y lo
abre en el navegador. El panel también funciona solo: abre
``src/autopiloto/herramientas/panel_lab.html`` y arrastra el fichero.
"""

import argparse
import html
import sys
import webbrowser
from collections.abc import Sequence
from pathlib import Path

from autopiloto.herramientas.consola import salida_utf8
from autopiloto.herramientas.tren import ultima_captura

PLANTILLA = Path(__file__).with_name("panel_lab.html")
MARCA = '<script type="application/jsonl" id="captura-incrustada"></script>'


class ErrorDePanel(Exception):
    pass


def incrustar(plantilla: str, captura: Path) -> str:
    """El panel con la captura dentro del hueco ``MARCA``."""
    datos = captura.read_text(encoding="utf-8")
    if "</script" in datos.lower():
        raise ErrorDePanel("la captura contiene «</script»: no se puede incrustar")
    if MARCA not in plantilla:
        raise ErrorDePanel("panel_lab.html no tiene el hueco para la captura")
    nombre = html.escape(f"{captura.parent.name}/{captura.name}", quote=True)
    bloque = (
        f'<script type="application/jsonl" id="captura-incrustada" data-nombre="{nombre}">\n'
        f"{datos}</script>"
    )
    return plantilla.replace(MARCA, bloque)


def main(argv: Sequence[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else None)
    ap.add_argument("captura", nargs="?", type=Path, help="captura_*.jsonl; sin ella, la última")
    ap.add_argument("--no-abrir", action="store_true", help="solo escribe el HTML")
    a = ap.parse_args(argv)
    captura: Path | None = a.captura.resolve() if a.captura else ultima_captura()
    if captura is None:
        print("No hay capturas en V3/trenes/*/investigacion/.", file=sys.stderr)
        return 1
    try:
        panel = incrustar(PLANTILLA.read_text(encoding="utf-8"), captura)
    except ErrorDePanel as e:
        print(f"{captura}: {e}.", file=sys.stderr)
        return 1
    salida = captura.parent / f"panel_{captura.stem}.html"
    salida.write_text(panel, encoding="utf-8")
    print(salida)
    if not a.no_abrir:
        webbrowser.open(salida.as_uri())
    return 0


if __name__ == "__main__":
    sys.exit(main())
