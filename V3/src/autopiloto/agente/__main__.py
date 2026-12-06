"""El agente en vivo: sin ``--mandar`` solo mira (Fase 5, paso 1); con ``--mandar`` frena (paso 3).

Uso, desde V3/, con el juego abierto, ``TSW6Bridge`` activo (``-Modo puente``) y el tren cargado::

    .venv/Scripts/python -m autopiloto.agente              # solo mira, hasta Ctrl+C
    .venv/Scripts/python -m autopiloto.agente --segundos 600
    .venv/Scripts/python -m autopiloto.agente --mandar     # manda el freno

Con ``--mandar``, **F8** (aunque el juego tenga el foco), un fichero ``PARAR`` en la carpeta del
puente o Ctrl+C sueltan la palanca: se queda donde está, vuelve a ser tuya y el agente sigue solo
mirando. También suelta si una orden no se confirma y al terminar.

En la consola sale una línea por segundo y los eventos; en ``trenes/<tren>/logs/`` quedan el log de
conducción y el técnico (comprimido al terminar).
"""

import argparse
from pathlib import Path

from autopiloto.adaptadores.mod.ficheros import TransporteFicheros, carpeta_por_defecto
from autopiloto.agente.parar import FICHERO, TECLA, Parar
from autopiloto.agente.vivo import Agente
from autopiloto.herramientas.consola import salida_utf8


def main(argv: list[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--carpeta", type=Path, default=carpeta_por_defecto(), help="la del puente")
    ap.add_argument("--segundos", type=float, default=None, help="sin esto, hasta Ctrl+C")
    ap.add_argument("--logs", type=Path, default=None, help="por defecto, trenes/<tren>/logs/")
    ap.add_argument("--mandar", action="store_true", help="manda el freno (paso 3)")
    ap.add_argument("--tecla", default=TECLA, help=f"para soltar (F1–F12 o Pausa; {TECLA})")
    a = ap.parse_args(argv)
    try:
        parar = Parar(a.carpeta / FICHERO, a.tecla)
    except ValueError as e:
        ap.error(str(e))
    agente = Agente(TransporteFicheros(a.carpeta), logs=a.logs, mandar=a.mandar, parar=parar)
    print(f"esperando al mod en {a.carpeta}… (Ctrl+C para terminar)")
    if a.mandar:
        tecla = f"{a.tecla}, " if parar.con_tecla else ""
        print(f"MANDA EL FRENO. Para soltar: {tecla}fichero {parar.fichero} o Ctrl+C")
    agente.correr(a.segundos)
    return 1 if agente.errores else 0


if __name__ == "__main__":
    raise SystemExit(main())
