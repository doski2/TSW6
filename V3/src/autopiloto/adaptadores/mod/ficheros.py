"""Transporte del contrato por ficheros (docs/contrato-mod.md § 3), lado Python.

Carpeta ``%TEMP%\\TSW6BridgeV3\\``:

- ``config.json`` y ``orden.json`` los escribe Python **de forma atómica** (temporal +
  ``os.replace``), así el mod nunca lee uno a medias (regla 1).
- ``ciclo.json`` lo reescribe el mod en cada vuelta: si está a medias o ``seq`` no ha avanzado, se
  descarta y se espera al siguiente (regla 2).
- ``mod.jsonl`` (saludo y eventos) crece; el mod lo vacía al empezar partida. Se lee desde donde se
  quedó la última vez; si encoge o cambia la primera línea (otro saludo), se vuelve al principio.
"""

import json
import os
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from autopiloto.adaptadores.mod.contrato import Ciclo, ErrorDeContrato, Mensaje, leer_mensaje
from autopiloto.config.errores import ErrorDeConfig

REINTENTOS_ESCRITURA = 5
"""Windows: ``os.replace`` falla si el mod tiene el destino abierto en ese momento."""


def carpeta_por_defecto() -> Path:
    return Path(os.environ.get("TEMP") or tempfile.gettempdir()) / "TSW6BridgeV3"


def escribir_atomico(ruta: Path, texto: str, espera_s: float = 0.005) -> None:
    """Escribe ``texto`` en un temporal y lo pone en su sitio de una vez."""
    tmp = ruta.with_name(f".{ruta.name}.{os.getpid()}.tmp")
    tmp.write_text(texto, encoding="utf-8", newline="\n")
    for intento in range(REINTENTOS_ESCRITURA):
        try:
            os.replace(tmp, ruta)
            return
        except PermissionError:
            if intento == REINTENTOS_ESCRITURA - 1:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(espera_s * (intento + 1))


@dataclass
class Recuento:
    """Lo que se ha descartado, para avisar si se repite (contrato § 8)."""

    ciclos_ilegibles: int = 0
    ciclos_repetidos: int = 0
    ciclos_invalidos: int = 0
    lineas_invalidas: int = 0
    ultimo_error: str | None = None


@dataclass
class TransporteFicheros:
    carpeta: Path = field(default_factory=carpeta_por_defecto)
    recuento: Recuento = field(default_factory=Recuento)
    _ultimo_seq: int | None = None
    _pos_mod: int = 0
    _primera: bytes = b""

    def __post_init__(self) -> None:
        self.carpeta.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------------- Python → mod

    def escribir_config(self, config: dict[str, object]) -> None:
        escribir_atomico(
            self.carpeta / "config.json", json.dumps(config, ensure_ascii=False) + "\n"
        )

    def escribir_orden(self, orden: dict[str, object]) -> None:
        escribir_atomico(self.carpeta / "orden.json", json.dumps(orden, ensure_ascii=False) + "\n")

    def otro_manda(self, espera_s: float = 0.4) -> bool:
        """¿Hay ya otro programa escribiendo órdenes? Se mira antes de escribir la primera: dos a la
        vez se pelearían por la palanca. Los dos la reescriben unas 20 veces por segundo."""

        def marca() -> int | None:
            try:
                return (self.carpeta / "orden.json").stat().st_mtime_ns
            except OSError:
                return None

        antes = marca()
        if antes is None:
            return False
        time.sleep(espera_s)
        return marca() != antes

    # ---------------------------------------------------------------- mod → Python

    def leer_ciclo(self) -> Ciclo | None:
        """El ciclo nuevo; ``None`` si no hay, está a medias, no cumple o ``seq`` no avanza."""
        try:
            texto = (self.carpeta / "ciclo.json").read_text(encoding="utf-8")
        except (FileNotFoundError, PermissionError):
            return None
        try:
            datos: object = json.loads(texto)
        except json.JSONDecodeError:
            self.recuento.ciclos_ilegibles += 1
            return None
        try:
            c = leer_mensaje(datos, "ciclo.json")
        except (ErrorDeConfig, ErrorDeContrato) as e:
            self.recuento.ciclos_invalidos += 1
            self.recuento.ultimo_error = str(e)
            return None
        if not isinstance(c, Ciclo):
            self.recuento.ciclos_invalidos += 1
            return None
        if self._ultimo_seq is not None and c.seq == self._ultimo_seq:
            self.recuento.ciclos_repetidos += 1
            return None
        self._ultimo_seq = c.seq
        return c

    def mensajes_nuevos(self) -> list[Mensaje]:
        """Saludo y eventos añadidos a ``mod.jsonl`` desde la última llamada.

        Un ``saludo`` de otra versión MAYOR lanza ``ErrorDeContrato`` (no se conduce). Una línea sin
        terminar se deja para la próxima vez.
        """
        ruta = self.carpeta / "mod.jsonl"
        try:
            datos = ruta.read_bytes()
        except (FileNotFoundError, PermissionError):
            return []
        # El mod lo ha vaciado: partida o cabina nueva. Solo con el tamaño no basta: puede haber
        # vuelto a crecer igual entre dos lecturas.
        if len(datos) < self._pos_mod or not datos.startswith(self._primera):
            self._pos_mod = 0
            self._ultimo_seq = None
        nuevo = datos[self._pos_mod :]
        fin = nuevo.rfind(b"\n")
        if fin < 0:
            return []
        self._pos_mod += fin + 1
        self._primera = datos[: datos.index(b"\n") + 1]
        salida: list[Mensaje] = []
        for linea in nuevo[: fin + 1].decode("utf-8", errors="replace").splitlines():
            if not linea.strip():
                continue
            try:
                salida.append(leer_mensaje(json.loads(linea), "mod.jsonl"))
            except (json.JSONDecodeError, ErrorDeConfig) as e:
                self.recuento.lineas_invalidas += 1
                self.recuento.ultimo_error = str(e)
        return salida

    def leer_catalogo(self) -> dict[str, object] | None:
        try:
            datos: object = json.loads((self.carpeta / "catalogo.json").read_text(encoding="utf-8"))
        except (FileNotFoundError, PermissionError, json.JSONDecodeError):
            return None
        return datos if isinstance(datos, dict) else None  # type: ignore[return-value]
