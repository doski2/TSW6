"""R-16: ¿se leen el segundo cartel y el segundo semáforo? Análisis de una captura del lab.

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.r16_listas [captura.jsonl]

Sin captura, la más reciente de ``trenes/*/investigacion/``. Compara las dos vías de la build
``20261209a`` del lab:

- **DriverAid**: ``DriverAid.Data.NextSpeedLimits`` y ``NextSignals`` (salida de
  ``GetDriverAidData``; con UE4SS v3 llegaban vacías siempre, R-14);
- **panel de ruta**: ``HUD.Ruta.Carteles``, ``Semaforos`` y ``Estaciones`` (propiedades del widget
  ``UHUDRouteInfoPanelWidget_C``).

Dice en cuántas muestras llega cada lista y con cuántos elementos, si el primer cartel del panel
coincide con el del DriverAid (velocidad y distancia: confirma las unidades), y cada cambio de la
lista de carteles y semáforos con la hora del juego, para comparar con lo que se vio en pantalla.
"""

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import cast

from autopiloto.herramientas.consola import salida_utf8
from autopiloto.herramientas.tren import Muestra, leer_captura, numero, ultima_captura

MPH = 0.44704
LISTAS = {
    "DriverAid carteles": "DriverAid.Data.NextSpeedLimits",
    "DriverAid semáforos": "DriverAid.Data.NextSignals",
    "panel carteles": "HUD.Ruta.Carteles",
    "panel semáforos": "HUD.Ruta.Semaforos",
    "panel estaciones": "HUD.Ruta.Estaciones",
    "HUD carteles (hijos)": "HUD.Ruta.CartelesHUD",
    "HUD semáforos (hijos)": "HUD.Ruta.SemaforosHUD",
    "marcas carteles": "HUD.Ruta.MarcasCarteles",
    "marcas semáforos": "HUD.Ruta.MarcasSemaforos",
    "gancho carteles": "HUD.Ruta.GanchoCarteles",
    "gancho semáforos": "HUD.Ruta.GanchoSemaforos",
    "gancho marcas cart.": "HUD.Ruta.GanchoMarcasCarteles",
    "gancho marcas sem.": "HUD.Ruta.GanchoMarcasSemaforos",
}
ASPECTOS = {0: "verde", 1: "anuncio", 2: "rojo"}


def _lista(v: Mapping[str, object], campo: str) -> list[Mapping[str, object]] | None:
    """La lista de ``campo``; de los widgets hijos (``…HUD``), solo los visibles y por distancia."""
    x = v.get(campo)
    if not isinstance(x, list):
        return None
    lista = [
        cast("Mapping[str, object]", e) for e in cast("list[object]", x) if isinstance(e, Mapping)
    ]
    if campo.endswith("HUD") or ".Marcas" in campo or ".Gancho" in campo:
        lista = [e for e in lista if e.get("visible") is not False]
        lista.sort(key=lambda e: numero(e, "dist") or 0.0)
    return lista


def _fuente(v: Mapping[str, object], que: str) -> str:
    """De dónde sacar carteles o semáforos: ganchos, marcas vivas, hijos o el panel."""
    for campo in (
        f"HUD.Ruta.Gancho{que}",
        f"HUD.Ruta.GanchoMarcas{que}",
        f"HUD.Ruta.Marcas{que}",
        f"HUD.Ruta.{que}HUD",
    ):
        if _lista(v, campo):
            return campo
    return f"HUD.Ruta.{que}"


def _factor_cm(muestras: Sequence[Muestra]) -> float | None:
    """Cuántos cm del DriverAid vale una unidad de ``dist`` de los hijos (mediana).

    Se compara el cartel siguiente del DriverAid con el hijo de la misma velocidad más cercano."""
    razones: list[float] = []
    for m in muestras:
        v_da = numero(m.v, "DriverAid.Data.NextSpeedLimit")
        d_da = numero(m.v, "DriverAid.Data.DistanceToNextSpeedLimit")
        hijos = _lista(m.v, _fuente(m.v, "Carteles")) or []
        if v_da is None or d_da is None or d_da <= 0:
            continue
        iguales = [h for h in hijos if abs((_num(h, "v_ms") or -1) - v_da) < 0.05]
        d = _num(iguales[0], "dist") if iguales else None
        if d is not None and d > 0:
            razones.append(d_da / d)
    if not razones:
        return None
    razones.sort()
    return razones[len(razones) // 2]


def _num(e: Mapping[str, object], clave: str) -> float | None:
    return numero(e, clave)


def _dist_cm(e: Mapping[str, object], factor: float) -> float | None:
    d = _num(e, "dist_cm")
    if d is None and (x := _num(e, "dist")) is not None:
        d = x * factor
    return d


def _carteles(lista: Sequence[Mapping[str, object]], factor: float = 1.0) -> str:
    partes: list[str] = []
    for e in lista:
        v, d = _num(e, "v_ms"), _dist_cm(e, factor)
        vel = "?" if v is None else f"{v / MPH:.0f} mph"
        dist = "?" if d is None else f"{d / 100:.0f} m"
        partes.append(f"{vel} a {dist}")
    return " · ".join(partes) or "ninguno"


def _semaforos(lista: Sequence[Mapping[str, object]], factor: float = 1.0) -> str:
    partes: list[str] = []
    for e in lista:
        a, d = _num(e, "aspecto"), _dist_cm(e, factor)
        nombre = "?" if a is None else ASPECTOS.get(int(a), str(int(a)))
        partes.append(f"{nombre} a {'?' if d is None else f'{d / 100:.0f} m'}")
    return " · ".join(partes) or "ninguno"


def analizar(ruta: Path) -> list[str]:
    cap = leer_captura(ruta)
    out = [
        f"Captura: {ruta}",
        f"Build del lab: {cap.inicio.get('build', '—')} · {len(cap.muestras)} muestras",
    ]
    if not cap.muestras:
        return [*out, "Sin muestras."]

    clases = {str(m.v["HUD.Ruta.Clase"]) for m in cap.muestras if "HUD.Ruta.Clase" in m.v}
    out.append(f"Widget de ruta: {', '.join(sorted(clases)) or 'NO encontrado'}")
    out.append("")
    out.append("Cuántas muestras traen cada lista (con 1 elemento / con 2 o más):")
    for nombre, campo in LISTAS.items():
        llegan = [x for m in cap.muestras if (x := _lista(m.v, campo)) is not None]
        uno = sum(1 for x in llegan if len(x) == 1)
        dos = sum(1 for x in llegan if len(x) >= 2)
        out.append(f"  {nombre:22} {len(llegan):5} llegan · {uno:5} con 1 · {dos:5} con 2+")

    # Unidades: el primer cartel del panel frente al siguiente del DriverAid.
    difs_v: list[float] = []
    difs_d: list[float] = []
    for m in cap.muestras:
        c = _lista(m.v, "HUD.Ruta.Carteles")
        v_da = numero(m.v, "DriverAid.Data.NextSpeedLimit")
        d_da = numero(m.v, "DriverAid.Data.DistanceToNextSpeedLimit")
        if not c or v_da is None or d_da is None:
            continue
        v0, d0 = _num(c[0], "v_ms"), _num(c[0], "dist_cm")
        if v0 is not None:
            difs_v.append(abs(v0 - v_da))
        if d0 is not None:
            difs_d.append(abs(d0 - d_da))
    out.append("")
    if difs_v:
        out.append(
            f"1.er cartel del panel frente al DriverAid ({len(difs_v)} muestras): "
            f"velocidad, diferencia máxima {max(difs_v):.3f} m/s; "
            f"distancia, {max(difs_d) if difs_d else float('nan'):.0f} cm"
        )
    else:
        out.append("1.er cartel del panel frente al DriverAid: sin muestras con los dos")

    hijos = any(_fuente(m.v, "Carteles") != "HUD.Ruta.Carteles" for m in cap.muestras)
    factor = (_factor_cm(cap.muestras) or 1.0) if hijos else 1.0
    if hijos:
        out.append(
            f"Hijos de la barra: 1 unidad de distancia = {factor:.3g} cm del DriverAid "
            "(mediana; 100 = metros, 1 = cm)"
        )
    tam = [m.v["HUD.Ruta.Tamanos"] for m in cap.muestras if "HUD.Ruta.Tamanos" in m.v]
    if tam:
        out.append(f"Tamaño de las listas del panel (GetArrayNum), última muestra: {tam[-1]}")
    inst = [m.v["HUD.Ruta.Instancias"] for m in cap.muestras if "HUD.Ruta.Instancias" in m.v]
    if inst:
        out.append(f"Instancias vivas (FindAllOf), última muestra: {inst[-1]}")
    paneles = [m.v["HUD.Ruta.Paneles"] for m in cap.muestras if "HUD.Ruta.Paneles" in m.v]
    if paneles:
        out.append(f"Paneles de ruta, última muestra: {paneles[-1]}")
    ganchos = [m.v["HUD.Ruta.Ganchos"] for m in cap.muestras if "HUD.Ruta.Ganchos" in m.v]
    if ganchos and isinstance(ganchos[-1], Mapping):
        out.append("Ganchos, última muestra:")
        for nombre, estado in cast("Mapping[str, object]", ganchos[-1]).items():
            out.append(f"  {nombre}: {estado}")

    out.append("")
    out.append("Cambios (hora · velocidad · carteles | semáforos; ganchos o marcas si los hay):")
    antes = None
    for m in cap.muestras:
        c = _lista(m.v, _fuente(m.v, "Carteles")) or []
        s = _lista(m.v, _fuente(m.v, "Semaforos")) or []
        # la firma ignora la distancia (cambia en cada muestra): velocidades y aspectos, y cuántos
        firma = (
            tuple(round((_num(e, "v_ms") or -1) / MPH) for e in c),
            tuple(_num(e, "aspecto") for e in s),
        )
        if firma == antes:
            continue
        antes = firma
        hora = m.v.get("Juego.Hora", f"t={m.t:.1f} s")
        v = numero(m.v, "Function.HUD_GetSpeed.Speed (ms)")
        vel = "—" if v is None else f"{v / MPH:4.0f} mph"
        out.append(f"  {hora} · {vel} · {_carteles(c, factor)} | {_semaforos(s, factor)}")
    return out


def main(argv: list[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("captura", nargs="?", type=Path)
    a = ap.parse_args(argv)
    ruta = a.captura or ultima_captura()
    if ruta is None:
        print("No hay capturas en trenes/*/investigacion/.", file=sys.stderr)
        return 1
    print("\n".join(analizar(ruta)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
