"""Genera ``trenes/<id>/lab/candidatos.txt`` a partir de un volcado HTTP (RailBridge).

Toma todos los parámetros de Simulation del coche de cabina que respondieron por HTTP y los
escribe con su nombre canónico (PREGUNTAS H.10). El catálogo del lab (F9) los lee uno a uno
desde Lua para ver cuáles alcanza.

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.lab_candidatos <carpeta_volcado> <salida.txt>
"""

import argparse
import json
import sys
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import cast

from autopiloto.config.esquemas import como_dict
from autopiloto.herramientas.consola import salida_utf8

PREFIJO = "CurrentDrivableActor/Simulation/"


def recorrer(nodo: Mapping[str, object]) -> Iterator[dict[str, object]]:
    """Los ``endpoints`` del árbol del volcado, en profundidad."""
    for e in cast("list[object]", nodo.get("endpoints") or []):
        d = como_dict(e)
        if d is not None:
            yield d
    for hijo in cast("list[object]", nodo.get("children") or []):
        d = como_dict(hijo)
        if d is not None:
            yield from recorrer(d)


def respondio(valor: object) -> bool:
    """Si el parámetro dio un valor (``INVALID`` y ``…SKIPPED…`` no cuentan)."""
    return isinstance(valor, int | float | bool)


def candidatos(carpeta: Path) -> tuple[list[str], list[str]]:
    """(nombres canónicos ``Simulation/…`` que respondieron, ficheros de origen con su fecha)."""
    nombres: set[str] = set()
    origen: list[str] = []
    for f in sorted(carpeta.iterdir(), key=lambda p: p.name):
        if "CurrentDrivableActor" not in f.name:
            continue
        j = como_dict(json.loads(f.read_text(encoding="utf-8"))) or {}
        for e in recorrer(como_dict(j.get("tree")) or {}):
            ruta = e.get("full_path")
            if isinstance(ruta, str) and ruta.startswith(PREFIJO) and respondio(e.get("value")):
                nombres.add("Simulation/" + ruta[len(PREFIJO) :])
        origen.append(f"{f.name} ({j.get('captured_at_utc', '?')})")
    return sorted(nombres), origen


def texto(nombres: Sequence[str], origen: Sequence[str]) -> str:
    lineas = [
        "# Candidatos de Simulation para el catálogo del lab (F9).",
        "# Generado por autopiloto.herramientas.lab_candidatos desde:",
        *(f"#   {o}" for o in origen),
        f"# {len(nombres)} parámetros que respondieron por HTTP.",
        *nombres,
    ]
    return "\n".join(lineas) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else None)
    ap.add_argument("carpeta", type=Path, help="carpeta del volcado HTTP")
    ap.add_argument("salida", type=Path, help="candidatos.txt")
    a = ap.parse_args(argv)
    nombres, origen = candidatos(a.carpeta)
    salida: Path = a.salida
    salida.write_text(texto(nombres, origen), encoding="utf-8", newline="\n")
    print(f"{len(nombres)} candidatos -> {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
