"""Cómo se le dice al agente que suelte la palanca sin ir a la consola (Fase 5, paso 3).

- **Una tecla** (F8 por defecto, elegida por el usuario el 2026-12-06): se lee con
  ``GetAsyncKeyState`` de Windows, que ve el teclado aunque el juego tenga el foco. En otros
  sistemas no hay tecla.
- **Un fichero** ``PARAR`` en la carpeta del puente: si aparece, se borra y se para.

Ctrl+C en la consola también para (``Agente.correr``).
"""

import ctypes
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

FICHERO = "PARAR"
TECLA = "F8"


def codigo_tecla(nombre: str) -> int:
    """Código virtual de Windows de ``F1``–``F12`` o ``Pausa``."""
    n = nombre.strip().upper()
    if n in ("PAUSA", "PAUSE"):
        return 0x13
    if n.startswith("F") and n[1:].isdigit() and 1 <= int(n[1:]) <= 12:
        return 0x70 + int(n[1:]) - 1
    raise ValueError(f"tecla no admitida: {nombre!r} (F1–F12 o Pausa)")


def lector_de_tecla(codigo: int) -> Callable[[], bool] | None:
    """Dice si la tecla se ha pulsado desde la última vez; ``None`` fuera de Windows."""
    if sys.platform != "win32":
        return None
    estado = ctypes.windll.user32.GetAsyncKeyState
    estado(codigo)  # descarta una pulsación anterior al arranque

    def pulsada() -> bool:
        return bool(estado(codigo) & 0x8001)

    return pulsada


@dataclass
class Parar:
    """Se llama en cada vuelta: devuelve por qué hay que soltar, o ``None``."""

    fichero: Path
    tecla: str | None = TECLA
    _pulsada: Callable[[], bool] | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.tecla is not None:
            self._pulsada = lector_de_tecla(codigo_tecla(self.tecla))
        self.fichero.unlink(missing_ok=True)  # uno de otra vez no para nada

    @property
    def con_tecla(self) -> bool:
        return self._pulsada is not None

    def __call__(self) -> str | None:
        if self._pulsada is not None and self._pulsada():
            return f"tecla {self.tecla}"
        if self.fichero.exists():
            self.fichero.unlink(missing_ok=True)
            return f"fichero {self.fichero.name}"
        return None
