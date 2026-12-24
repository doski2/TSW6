"""Leer los dos logs de una sesión del agente (``registro``): el informe y el replay parten de aquí.

Una sesión se nombra por su prefijo UTC (``20261206T003926Z``) o por la ruta de cualquiera de sus
dos ficheros. El técnico puede estar comprimido (``.jsonl.gz``, al cerrar) o no (si el agente no se
cerró bien). Una última línea a medias (el agente se cayó escribiéndola) se descarta.
"""

import gzip
import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

type Linea = dict[str, object]

SUFIJOS = ("_conduccion.jsonl", "_tecnico.jsonl.gz", "_tecnico.jsonl")


class ErrorDeSesion(Exception):
    pass


@dataclass
class SesionLeida:
    nombre: str
    conduccion: list[Linea] = field(default_factory=list[Linea])
    tecnico: list[Linea] = field(default_factory=list[Linea])

    def de_tipo(self, log: list[Linea], tipo: str) -> list[Linea]:
        return [x for x in log if x.get("tipo") == tipo]

    @property
    def cabecera(self) -> Linea:
        for x in self.conduccion or self.tecnico:
            if x.get("tipo") == "cabecera":
                return x
        return {}

    @property
    def config(self) -> Linea | None:
        # La última: la primera es la general y, con el primer ciclo, llega la de sus coches.
        return next((x for x in reversed(self.tecnico) if x.get("tipo") == "config"), None)

    @property
    def ciclos(self) -> list[Linea]:
        return self.de_tipo(self.tecnico, "ciclo")

    @property
    def estados(self) -> list[Linea]:
        return self.de_tipo(self.conduccion, "estado")

    @property
    def eventos(self) -> list[Linea]:
        return self.de_tipo(self.conduccion, "evento")


def prefijo(ruta: Path) -> tuple[Path, str]:
    """(carpeta, nombre de la sesión) de un fichero de la sesión o de ``carpeta/nombre``."""
    for s in SUFIJOS:
        if ruta.name.endswith(s):
            return ruta.parent, ruta.name[: -len(s)]
    return ruta.parent, ruta.name


def ultima(carpeta: Path) -> Path | None:
    """La sesión más reciente de la carpeta (por nombre: UTC ordena bien)."""
    nombres = sorted(p.name[: -len(SUFIJOS[0])] for p in carpeta.glob(f"*{SUFIJOS[0]}"))
    return carpeta / nombres[-1] if nombres else None


def _lineas(texto: Iterator[str]) -> Iterator[Linea]:
    for x in texto:
        if not x.strip():
            continue
        try:
            d: object = json.loads(x)
        except json.JSONDecodeError:
            continue  # la última, a medias
        if isinstance(d, dict):
            yield cast("Linea", d)


def leer_conduccion(ruta: Path) -> SesionLeida:
    """Solo el log de conducción (el panel compara sesiones sin descomprimir el técnico)."""
    carpeta, nombre = prefijo(ruta)
    conduccion = carpeta / f"{nombre}{SUFIJOS[0]}"
    if not conduccion.exists():
        raise ErrorDeSesion(f"no hay log de conducción de la sesión {nombre} en {carpeta}")
    with conduccion.open(encoding="utf-8") as f:
        return SesionLeida(nombre, list(_lineas(f)))


def ciclo(ruta: Path, seq: int) -> Linea | None:
    """Un solo ciclo del técnico, sin cargarlo entero (puede pasar de 200 MB)."""
    carpeta, nombre = prefijo(ruta)
    gz, plano = carpeta / f"{nombre}{SUFIJOS[1]}", carpeta / f"{nombre}{SUFIJOS[2]}"
    if not gz.exists() and not plano.exists():
        return None
    marca = f'"seq":{seq},'
    with (
        gzip.open(gz, "rt", encoding="utf-8") if gz.exists() else plano.open(encoding="utf-8") as f
    ):
        candidatas = (x for x in f if marca in x)
        for d in _lineas(candidatas):
            if d.get("tipo") == "ciclo" and d.get("seq") == seq:
                return d
    return None


def leer(ruta: Path) -> SesionLeida:
    carpeta, nombre = prefijo(ruta)
    s = SesionLeida(nombre)
    conduccion = carpeta / f"{nombre}{SUFIJOS[0]}"
    if conduccion.exists():
        with conduccion.open(encoding="utf-8") as f:
            s.conduccion = list(_lineas(f))
    gz, plano = carpeta / f"{nombre}{SUFIJOS[1]}", carpeta / f"{nombre}{SUFIJOS[2]}"
    if gz.exists():
        with gzip.open(gz, "rt", encoding="utf-8") as f:
            s.tecnico = list(_lineas(f))
    elif plano.exists():
        with plano.open(encoding="utf-8") as f:
            s.tecnico = list(_lineas(f))
    if not s.conduccion and not s.tecnico:
        raise ErrorDeSesion(f"no hay logs de la sesión {nombre} en {carpeta}")
    return s
