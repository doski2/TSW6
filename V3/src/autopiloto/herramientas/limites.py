"""Límites de lo que crece (docs/mantenimiento.md § 6): líneas por fichero y tamaño de carpetas.

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.limites

Los límites están en ``pyproject.toml`` (``[tool.autopiloto.limites]``). Pasar el **aviso** solo
avisa (es la señal para partir un módulo o archivar); pasar el **máximo** hace fallar la CI. Un
límite se sube en el propio ``pyproject.toml``, con el motivo en un comentario.
"""

import argparse
import io
import os
import sys
import tomllib
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from autopiloto.config.esquemas import RAIZ_V3, como_dict

MB = 1_000_000


@dataclass(frozen=True, slots=True)
class Regla:
    patrones: tuple[str, ...]
    aviso: float
    maximo: float | None
    unidad: str
    """``líneas`` (cada fichero) o ``MB`` (cada carpeta, con todo lo de dentro)."""


@dataclass(frozen=True, slots=True)
class Hallazgo:
    ruta: Path
    medida: float
    regla: Regla

    @property
    def falla(self) -> bool:
        return self.regla.maximo is not None and self.medida > self.regla.maximo

    def texto(self, raiz: Path) -> str:
        r = self.regla
        tope = f", máximo {r.maximo:g}" if r.maximo is not None else ""
        nivel = "FALLA" if self.falla else "aviso"
        rel = self.ruta.relative_to(raiz).as_posix()
        medida = f"{self.medida:.1f}" if r.unidad == "MB" else f"{self.medida:g}"
        return f"{nivel}: {rel}: {medida} {r.unidad} (aviso {r.aviso:g}{tope})"


def _num(x: object) -> float | None:
    return None if isinstance(x, bool) or not isinstance(x, int | float) else float(x)


def leer_reglas(pyproject: Path) -> list[Regla]:
    datos = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    tool = como_dict(datos.get("tool")) or {}
    limites = como_dict((como_dict(tool.get("autopiloto")) or {}).get("limites")) or {}
    reglas: list[Regla] = []
    for clave, unidad, sufijo in (("lineas", "líneas", ""), ("carpetas", "MB", "_mb")):
        for x in cast("list[object]", limites.get(clave) or []):
            d = como_dict(x) or {}
            aviso = _num(d.get(f"aviso{sufijo}"))
            patrones = cast("list[str]", d.get("patrones") or [])
            if aviso is None or not patrones:
                raise ValueError(f"[tool.autopiloto.limites.{clave}] sin aviso o sin patrones: {d}")
            reglas.append(Regla(tuple(patrones), aviso, _num(d.get(f"maximo{sufijo}")), unidad))
    return reglas


def lineas(f: Path) -> int:
    with f.open("rb") as fh:
        return sum(1 for _ in fh)


def tamano_mb(carpeta: Path) -> float:
    return sum(f.stat().st_size for f in carpeta.rglob("*") if f.is_file()) / MB


def revisar(raiz: Path, reglas: Sequence[Regla]) -> Iterator[Hallazgo]:
    """Lo que pasa del aviso. Un fichero lo mide la primera regla que lo cubre."""
    vistos: set[Path] = set()
    for regla in reglas:
        for patron in regla.patrones:
            for ruta in sorted(raiz.glob(patron)):
                if ruta in vistos:
                    continue
                vistos.add(ruta)
                if regla.unidad == "MB":
                    medida: float | None = tamano_mb(ruta) if ruta.is_dir() else None
                else:
                    medida = lineas(ruta) if ruta.is_file() else None
                if medida is not None and medida > regla.aviso:
                    yield Hallazgo(ruta, medida, regla)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--raiz", type=Path, default=RAIZ_V3)
    a = ap.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        # La consola de Windows no es UTF-8.
        sys.stdout.reconfigure(encoding="utf-8")  # pyright: ignore[reportUnknownMemberType]
    raiz: Path = a.raiz
    hallazgos = list(revisar(raiz, leer_reglas(raiz / "pyproject.toml")))
    en_github = os.environ.get("GITHUB_ACTIONS") == "true"
    for h in hallazgos:
        if en_github:  # anotación en el PR
            nivel = "error" if h.falla else "warning"
            print(f"::{nivel} file=V3/{h.ruta.relative_to(raiz).as_posix()}::{h.texto(raiz)}")
        else:
            print(h.texto(raiz))
    fallos = sum(h.falla for h in hallazgos)
    print(f"límites: {len(hallazgos) - fallos} avisos, {fallos} fallos")
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
