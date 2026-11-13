"""Genera trenes/<id>/lab/candidatos.txt a partir de un volcado HTTP (RailBridge).

Toma todos los parámetros de Simulation del coche de cabina que respondieron por HTTP y los
escribe con su nombre canónico (PREGUNTAS H.10). El catálogo del lab (F9) los lee uno a uno
desde Lua para ver cuáles alcanza.

Uso:
    python -I lab_candidatos.py <carpeta_volcado_http> <salida.txt>
"""
import json
import os
import sys

PREFIJO = "CurrentDrivableActor/Simulation/"


def recorrer(nodo, acc):
    acc.extend(nodo.get("endpoints") or [])
    for hijo in nodo.get("children") or []:
        recorrer(hijo, acc)


def respondio(valor):
    if valor == "INVALID":
        return False
    if isinstance(valor, str) and "SKIPPED" in valor:
        return False
    return isinstance(valor, (int, float, bool))


def main(carpeta, salida):
    endpoints = []
    origen = []
    for f in sorted(os.listdir(carpeta)):
        if "CurrentDrivableActor" not in f:
            continue
        j = json.load(open(os.path.join(carpeta, f), encoding="utf-8"))
        recorrer(j["tree"], endpoints)
        origen.append(f"{f} ({j.get('captured_at_utc', '?')})")
    nombres = sorted({
        "Simulation/" + e["full_path"][len(PREFIJO):]
        for e in endpoints
        if e["full_path"].startswith(PREFIJO) and respondio(e.get("value"))
    })
    with open(salida, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# Candidatos de Simulation para el catálogo del lab (F9).\n")
        fh.write("# Generado por herramientas/lab_candidatos.py desde:\n")
        for o in origen:
            fh.write(f"#   {o}\n")
        fh.write(f"# {len(nombres)} parámetros que respondieron por HTTP.\n")
        for n in nombres:
            fh.write(n + "\n")
    print(f"{len(nombres)} candidatos -> {salida}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
