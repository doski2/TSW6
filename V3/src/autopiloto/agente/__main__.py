"""El agente en vivo. Fase 5, paso 1: **solo mira** (no toca la palanca).

Uso, desde V3/, con el juego abierto, ``TSW6Bridge`` activo (``-Modo puente``) y el tren cargado::

    .venv/Scripts/python -m autopiloto.agente              # hasta Ctrl+C
    .venv/Scripts/python -m autopiloto.agente --segundos 600

Conduce tú. En la consola sale una línea por segundo y los eventos; en ``trenes/<tren>/logs/``
quedan el log de conducción y el técnico (comprimido al terminar).
"""

import argparse
from pathlib import Path

from autopiloto.adaptadores.mod.ficheros import TransporteFicheros, carpeta_por_defecto
from autopiloto.agente.vivo import Agente
from autopiloto.herramientas.consola import salida_utf8


def main(argv: list[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--carpeta", type=Path, default=carpeta_por_defecto(), help="la del puente")
    ap.add_argument("--segundos", type=float, default=None, help="sin esto, hasta Ctrl+C")
    ap.add_argument("--logs", type=Path, default=None, help="por defecto, trenes/<tren>/logs/")
    a = ap.parse_args(argv)
    agente = Agente(TransporteFicheros(a.carpeta), logs=a.logs)
    print(f"esperando al mod en {a.carpeta}… (Ctrl+C para terminar)")
    agente.correr(a.segundos)
    return 1 if agente.errores else 0


if __name__ == "__main__":
    raise SystemExit(main())
