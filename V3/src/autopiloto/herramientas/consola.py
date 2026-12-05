"""Lo común de la salida por consola de las herramientas."""

import io
import sys


def salida_utf8() -> None:
    """La consola de Windows no es UTF-8: se cambia la salida estándar si es un fichero de texto.

    Con la salida capturada (pytest, una tubería ya envuelta) no se toca.
    """
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")  # pyright: ignore[reportUnknownMemberType]
