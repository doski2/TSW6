"""Cómo se le dice al agente que suelte la palanca, o la retome, sin ir a la consola (Fase 5).

- **Una tecla** (F8 por defecto, elegida por el usuario el 2026-12-06): se lee con
  ``GetAsyncKeyState`` de Windows, que ve el teclado aunque el juego tenga el foco. En otros
  sistemas no hay tecla. **Alterna** (usuario, 2026-12-06): una pulsación suelta y la siguiente
  devuelve el mando al agente. Mantenerla pulsada cuenta como una.
- **Un fichero** ``PARAR`` en la carpeta del puente: si aparece, se borra y se para (sin vuelta: hay
  que reiniciar el agente).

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
    """Dice si hay una pulsación nueva desde la última vez; ``None`` fuera de Windows."""
    if sys.platform != "win32":
        return None
    estado = ctypes.windll.user32.GetAsyncKeyState
    return flanco(lambda: int(estado(codigo)))


def flanco(estado: Callable[[], int]) -> Callable[[], bool]:
    """Una vez por pulsación. ``estado`` es ``GetAsyncKeyState``: el bit 0x8000 dice que está
    abajo; el 1, que se pulsó desde la llamada anterior (un toque entre dos vueltas)."""
    abajo = bool(estado() & 0x8000)  # descarta una pulsación anterior al arranque

    def pulsada() -> bool:
        nonlocal abajo
        e, antes = estado(), abajo
        abajo = bool(e & 0x8000)
        return not antes and bool(e & 0x8001)

    return pulsada


@dataclass(frozen=True, slots=True)
class Peticion:
    motivo: str
    alterna: bool = False
    """La tecla: si el agente ya había soltado por ella, vuelve a mandar."""


@dataclass
class Parar:
    """Se llama en cada vuelta: devuelve lo que pide el jugador, o ``None``."""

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

    def __call__(self) -> Peticion | None:
        tecla = self._pulsada is not None and self._pulsada()
        if self.fichero.exists():  # antes que la tecla: es el que no tiene vuelta
            self.fichero.unlink(missing_ok=True)
            return Peticion(f"fichero {self.fichero.name}")
        if tecla:
            return Peticion(f"tecla {self.tecla}", alterna=True)
        return None
