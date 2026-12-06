"""Simulador: V3 conduce el tren simulado y se compara con A.5 y la línea base de V2 (0008).

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.simulador --tren m3a_mnr
    .venv/Scripts/python -m autopiloto.herramientas.simulador --tren m3a_mnr --json resumen.json

Corre la batería de andenes y los episodios de V2 del tren (``trenes/<tren>/tests/episodios_v2``).
Sale con 1 si no cumple: menos del 95 % de paradas a ±2 m, un cartel pasado, un exceso de más de
1 mph o una emergencia. La deceleración de la línea base es la del HUD suavizada 1 s; la del
simulador, la física sin ruido: comparables a grandes rasgos.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import cast

from autopiloto.config.carga import cargar
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.config.muescas import cargar_muescas
from autopiloto.herramientas.consola import salida_utf8
from autopiloto.montaje import montar
from autopiloto.simulador.bateria import Resumen, andenes, correr, episodios_v2, linea_base
from autopiloto.simulador.tren import FisicaSim


def texto(resumen: Resumen, base: dict[str, float] | None) -> list[str]:
    r = resumen.a_json()
    err = cast("dict[str, float | None]", r["error_parada_m"])

    def m(x: float | None) -> str:
        return "—" if x is None else f"{x:+.2f}"

    lineas = [
        f"Simulaciones: {r['simulaciones']}",
        f"Paradas a ±2 m: {resumen.paradas_ok}/{len(resumen.paradas)} "
        f"(error mín {m(err['min'])}, mediana {m(err['mediana'])}, máx {m(err['max'])} m)",
        f"Carteles pasados: {len(resumen.carteles_pasados)}",
        f"Lo más por encima del límite: {resumen.exceso_max_ms:+.2f} m/s "
        f"(excesos de más de 1 mph: {len(resumen.excesos)})",
        f"Emergencias: {len(resumen.emergencias)}",
        f"Frenazos al llegar (no cuenta en A.5): {len(resumen.frenazos)}",
        f"Deceleración máxima: {resumen.decel_max_ms2:.2f} m/s²",
    ]
    if base is not None:
        lineas += [
            "",
            f"Línea base de V2 ({base['horas']:.1f} h en el juego): excesos {base['excesos']:.0f}, "
            f"lo más por encima {base['exceso_max_ms']:+.2f} m/s, deceleración máx "
            f"{base['decel_max_ms2']:.2f} m/s² ({base['s_sobre_techo']:.0f} s sobre el máximo de "
            f"servicio), emergencias propias {base['emergencias_v2']:.0f}",
        ]
    lineas += ["", "Cumple A.5 en el simulador." if resumen.cumple() else "NO cumple A.5."]
    for clave in ("carteles_pasados", "excesos", "emergencias", "frenazos"):
        for nombre in cast("list[str]", r[clave]):
            lineas.append(f"  {clave}: {nombre}")
    return lineas


def main(argv: Sequence[str] | None = None, raiz: Path = RAIZ_V3) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else None)
    ap.add_argument("--tren", default="m3a_mnr", help="id del tren (carpeta en trenes/)")
    ap.add_argument("--rapida", action="store_true", help="batería de andenes reducida")
    ap.add_argument("--json", type=Path, help="guardar el resumen en este fichero")
    a = ap.parse_args(argv)
    tren = cast("str", a.tren)
    config = cargar(tren, raiz=raiz)
    piezas = montar(config, cargar_muescas(tren, raiz))
    fisica = FisicaSim.de_config(config)
    carpeta = raiz / "trenes" / tren
    escenarios = [*andenes(completa=not a.rapida)]
    escenarios += [(e, 0.0) for e in episodios_v2(carpeta / "tests" / "episodios_v2")]
    resumen = correr(piezas, fisica, escenarios)
    f_base = carpeta / "linea_base_v2.json"
    base = linea_base(f_base) if f_base.exists() else None
    print("\n".join(texto(resumen, base)))
    if a.json is not None:
        datos = {**resumen.a_json(), "linea_base_v2": base}
        cast("Path", a.json).write_text(
            json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8"
        )
    return 0 if resumen.cumple() else 1


if __name__ == "__main__":
    sys.exit(main())
