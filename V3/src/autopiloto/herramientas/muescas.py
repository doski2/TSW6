"""Muescas de las palancas de un tren, del catálogo del juego a ``trenes/<id>/muescas.json``.

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.muescas <catalogo.json>
    .venv/Scripts/python -m autopiloto.herramientas.muescas <catalogo.json> --tren m3a_mnr
    .venv/Scripts/python -m autopiloto.herramientas.muescas <catalogo> --tren m3a_mnr --escribir

Sin ``--tren`` enseña las muescas de cada palanca. Con ``--tren`` las compara con las guardadas y
dice qué ha cambiado (0004: detectar cambios del juego). Con ``--escribir`` guarda las del catálogo.
El catálogo lo escribe el mod al cargar el tren (``%TEMP%\\TSW6BridgeV3\\catalogo.json``, build
``20261205m2c`` o posterior); conviene copiarlo antes a ``trenes/<id>/investigacion/<sesión>/``.
"""

import argparse
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import cast

from autopiloto.config.esquemas import RAIZ_V3, como_dict, validar
from autopiloto.config.muescas import Muescas, cargar_muescas, fichero
from autopiloto.herramientas.consola import salida_utf8


def palancas(catalogo: Mapping[str, object]) -> dict[str, tuple[str, Muescas]]:
    """Las palancas del catálogo que traen muescas: nombre → (clase, muescas)."""
    salida: dict[str, tuple[str, Muescas]] = {}
    for x in cast("list[object]", catalogo.get("mandos") or []):
        m = como_dict(x) or {}
        nombre = m.get("nombre")
        if isinstance(nombre, str):
            muescas = Muescas.de_catalogo(catalogo, nombre)
            if muescas is not None:
                salida[nombre] = (str(m.get("clase") or ""), muescas)
    return salida


def texto(nombre: str, clase: str, m: Muescas) -> list[str]:
    lineas = [f"{nombre} ({clase})"]
    for i, x in enumerate(m.lista):
        pos = f"{x.minimo:.2f} – {x.maximo:.2f}" if x.es_zona else f"{x.minimo:.2f}"
        lineas.append(f"  {i}: {pos:<12}{'  bloqueo' if x.bloqueo else ''}")
    return lineas


def diferencias(guardadas: Mapping[str, Muescas], nuevas: Mapping[str, Muescas]) -> list[str]:
    salida: list[str] = []
    for nombre in sorted(set(guardadas) | set(nuevas)):
        a, b = guardadas.get(nombre), nuevas.get(nombre)
        if a is None:
            salida.append(f"{nombre}: nueva")
        elif b is None:
            salida.append(f"{nombre}: ya no está en el catálogo")
        elif not a.iguales(b):
            salida.append(f"{nombre}: {a.a_json()} → {b.a_json()}")
    return salida


def documento(
    catalogo: Mapping[str, object], fuente: str, pal: Mapping[str, tuple[str, Muescas]]
) -> dict[str, object]:
    d: dict[str, object] = {
        "esquema": "tsw6-muescas/1",
        "_doc": "Generado con autopiloto.herramientas.muescas: no se edita a mano (ADR 0009).",
        "fuente": fuente,
    }
    build = catalogo.get("build")
    if isinstance(build, str):
        d["build"] = build
    d["mandos"] = {n: {"clase": c, "muescas": m.a_json()} for n, (c, m) in sorted(pal.items())}
    return d


_MUESCA = re.compile(r'\{\s+("min": [^,]+),\s+("max": [^,]+),\s+("bloqueo": \w+)\s+\}')


def a_texto(doc: Mapping[str, object]) -> str:
    """JSON con sangría y una muesca por línea."""
    return _MUESCA.sub(r"{ \1, \2, \3 }", json.dumps(doc, ensure_ascii=False, indent=2)) + "\n"


def main(argv: Sequence[str] | None = None, raiz: Path = RAIZ_V3) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else None)
    ap.add_argument("catalogo", type=Path, help="catalogo.json del mod")
    ap.add_argument("--tren", help="id del tren (carpeta en trenes/)")
    ap.add_argument("--escribir", action="store_true", help="guardar en trenes/<tren>/muescas.json")
    a = ap.parse_args(argv)
    ruta = cast("Path", a.catalogo).resolve()
    catalogo = como_dict(json.loads(ruta.read_text(encoding="utf-8"))) or {}
    pal = palancas(catalogo)
    if not pal:
        print("El catálogo no trae muescas (¿build anterior a 20261205m2c?).", file=sys.stderr)
        return 1
    for nombre, (clase, m) in sorted(pal.items()):
        print("\n".join(texto(nombre, clase, m)))
    if a.tren is None:
        return 0
    tren = cast("str", a.tren)
    guardadas = cargar_muescas(tren, raiz)
    cambios = diferencias(guardadas, {n: m for n, (_, m) in pal.items()})
    if guardadas:
        print("\n".join(["", "Cambios respecto a muescas.json:", *cambios]) if cambios else "")
        print("" if cambios else f"\nIguales que trenes/{tren}/muescas.json.")
    if a.escribir:
        destino = fichero(tren, raiz)
        carpeta = destino.parent
        fuente = ruta.relative_to(carpeta).as_posix() if ruta.is_relative_to(carpeta) else ruta.name
        doc = documento(catalogo, fuente, pal)
        validar(doc, destino, raiz)
        destino.write_text(a_texto(doc), encoding="utf-8")
        print(f"Escrito {destino.relative_to(raiz).as_posix()}.")
    return 1 if guardadas and cambios and not a.escribir else 0


if __name__ == "__main__":
    sys.exit(main())
