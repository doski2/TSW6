"""Los dos logs de una sesión del agente (0007 § Enmienda; mantenimiento.md § 6).

En ``trenes/<id>/logs/`` (fuera de git), con la hora UTC de inicio en el nombre:

- ``<AAAAMMDDTHHMMSSZ>_conduccion.jsonl``: lo que ve el agente (``conduccion.observar``). Pequeño;
  se guarda siempre.
- ``<AAAAMMDDTHHMMSSZ>_tecnico.jsonl``: la traza de cada ciclo y los mensajes del mod. Al cerrar se
  comprime (``.jsonl.gz``) y solo se guardan los ``mantener`` últimos. Si se cierra la ventana en
  vez de acabar con Ctrl+C, no da tiempo: lo hace el siguiente arranque (``comprimir_pendientes``).

Los dos empiezan por una línea ``cabecera`` y se escriben en vivo, línea a línea: si el programa se
cae se pierde como mucho la última.
"""

import gzip
import json
import shutil
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO

from autopiloto.nucleo.traza import a_json

MANTENER_TECNICOS = 20
"""INFERENCE: ~20 sesiones de técnico (unos MB cada hora comprimido); el de conducción, todos."""


JUEGO = "tsw6"


def carpeta_logs(raiz: Path, tren: str, juego: str | None = None) -> Path:
    """``trenes/<id>/logs``; los de otro juego (``tsw7``), aparte dentro: la física puede cambiar, y
    juntos falsearían las medidas y la lista de lo comprobado."""
    logs = raiz / "trenes" / tren / "logs"
    return logs if juego in (None, JUEGO) else logs / juego


def nombre_sesion(inicio: datetime) -> str:
    """``AAAAMMDDTHHMMSSZ`` en UTC (como los logs de V2 y las capturas del lab)."""
    return inicio.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


class Registro:
    def __init__(
        self,
        carpeta: Path,
        inicio: datetime,
        cabecera: dict[str, object],
        mantener: int = MANTENER_TECNICOS,
    ) -> None:
        carpeta.mkdir(parents=True, exist_ok=True)
        self.carpeta = carpeta
        self.mantener = mantener
        self.nombre = nombre_sesion(inicio)
        self.ruta_conduccion = carpeta / f"{self.nombre}_conduccion.jsonl"
        self.ruta_tecnico = carpeta / f"{self.nombre}_tecnico.jsonl"
        self._conduccion: TextIO | None = self.ruta_conduccion.open("a", encoding="utf-8")
        self._tecnico: TextIO | None = self.ruta_tecnico.open("a", encoding="utf-8")
        local = inicio.astimezone()
        comun = {
            "tipo": "cabecera",
            "inicio_utc": inicio.astimezone(UTC).isoformat(timespec="seconds"),
            "inicio_local": local.isoformat(timespec="seconds"),
            **cabecera,
        }
        self.conduccion({**comun, "log": "conduccion", "version": 1})
        self.tecnico({**comun, "log": "tecnico", "version": 1})

    @staticmethod
    def _escribir(f: TextIO | None, linea: dict[str, object]) -> None:
        if f is None:
            return
        f.write(json.dumps(a_json(linea), ensure_ascii=False, separators=(",", ":")) + "\n")
        f.flush()

    def conduccion(self, linea: dict[str, object]) -> None:
        self._escribir(self._conduccion, linea)

    def tecnico(self, linea: dict[str, object]) -> None:
        self._escribir(self._tecnico, linea)

    def cerrar(self) -> Path | None:
        """Cierra los dos, comprime el técnico y poda los viejos. Devuelve el ``.gz``."""
        if self._conduccion is None or self._tecnico is None:
            return None
        self._conduccion.close()
        self._tecnico.close()
        self._conduccion = self._tecnico = None
        gz = comprimir(self.ruta_tecnico)
        podar(self.carpeta, self.mantener)
        return gz


def comprimir(ruta: Path) -> Path:
    """Deja ``<ruta>.gz`` y borra el original. El ``.gz`` aparece entero o no aparece: si se corta a
    medias, el original sigue ahí."""
    gz, parte = ruta.with_name(ruta.name + ".gz"), ruta.with_name(ruta.name + ".gz.parte")
    with ruta.open("rb") as origen, gzip.open(parte, "wb") as destino:
        shutil.copyfileobj(origen, destino)
    parte.replace(gz)
    ruta.unlink()
    return gz


def pendientes(carpeta: Path) -> list[Path]:
    """Los técnicos sin comprimir, también en ``tsw7``, ``medir`` y ``probar``."""
    return sorted(carpeta.rglob("*_tecnico.jsonl"))


def comprimir_pendientes(rutas: Iterable[Path]) -> tuple[list[Path], list[Path]]:
    """Comprime los que quedaron de un cierre de golpe. Da (hechos, los que no se han podido)."""
    hechos: list[Path] = []
    fallidos: list[Path] = []
    for ruta in rutas:
        try:
            ruta.rename(ruta)  # en Windows falla si otro programa lo tiene abierto: no se toca
            hechos.append(comprimir(ruta))
        except OSError:
            fallidos.append(ruta)
    return hechos, fallidos


def podar(carpeta: Path, mantener: int) -> list[Path]:
    """Borra los técnicos comprimidos más viejos que los ``mantener`` últimos (por nombre)."""
    viejos = sorted(carpeta.glob("*_tecnico.jsonl.gz"))[:-mantener] if mantener > 0 else []
    for p in viejos:
        p.unlink()
    return viejos
