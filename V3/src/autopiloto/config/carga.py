"""Carga de la configuración de una sesión: lee, valida, comprueba y resuelve (estructura.md § 5).

Capas, de la más concreta a la más general::

    sesión → formación → tren → ruta → usuario → defecto

Uso::

    config = cargar("m3a_mnr", "gct_mnr", sesion={"coches": 8, "servicio": "508"})
    config.numero("fisica.decel_max_servicio_ms2"), config.origen("frenado.estilo")
"""

import itertools
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from autopiloto.config.capas import Aporte, Capa, ConfigResuelta, leer_claves, resolver
from autopiloto.config.defecto import DEFECTO
from autopiloto.config.errores import ErrorDeConfig
from autopiloto.config.esquemas import RAIZ_V3, como_dict, leer_json, leer_toml
from autopiloto.config.muescas import Muescas, cargar_muescas


def _sin_esquema(d: Mapping[str, object]) -> dict[str, object]:
    return {k: v for k, v in d.items() if k != "esquema"}


def _num(x: object) -> float | None:
    return None if isinstance(x, bool) or not isinstance(x, int | float) else float(x)


def elegir_formacion(
    formaciones: Mapping[str, object], coches: int, masa_t: float | None, fichero: Path | str
) -> tuple[str, dict[str, object]]:
    """La formación con esos coches; si hay varias, la que tiene la masa en su rango."""
    candidatas: list[tuple[str, dict[str, object]]] = []
    for nombre, x in formaciones.items():
        d = como_dict(x)
        if not nombre.startswith("_") and d is not None and d.get("coches") == coches:
            candidatas.append((nombre, d))
    if len(candidatas) > 1 and masa_t is not None:
        dentro: list[tuple[str, dict[str, object]]] = []
        for nombre, d in candidatas:
            rango = cast("list[object]", d.get("masa_t") or [])
            lo, hi = (_num(rango[0]), _num(rango[1])) if len(rango) == 2 else (None, None)
            if lo is not None and hi is not None and lo <= masa_t <= hi:
                dentro.append((nombre, d))
        candidatas = dentro
    if len(candidatas) != 1:
        nombres = ", ".join(n for n, _ in candidatas) or "ninguna"
        motivo = f"{coches} coches y {masa_t} t no dan una sola formación ({nombres})"
        raise ErrorDeConfig(fichero, "formaciones", motivo)
    return candidatas[0]


def _puntos(fisica: Mapping[str, object]) -> list[tuple[float, float]]:
    curva = como_dict(fisica.get("curva_freno")) or {}
    salida: list[tuple[float, float]] = []
    for p in cast("list[list[float]]", curva.get("puntos") or []):
        salida.append((float(p[0]), float(p[1])))
    return salida


def _comprobar_posiciones(
    palanca: Muescas,
    curva: Mapping[str, object],
    puntos: list[tuple[float, float]],
    f_fisica: Path,
    control: str,
) -> None:
    """El neutro y cada punto de la curva son posiciones donde la palanca puede quedarse (0009)."""
    posiciones = [("curva_freno.neutro", _num(curva.get("neutro")))]
    posiciones += [(f"curva_freno.puntos.{i}", p) for i, (p, _) in enumerate(puntos)]
    for clave, p in posiciones:
        if p is not None and not palanca.valida(p):
            motivo = (
                f"{p} no es una posición de {control} (muescas.json): el juego la lleva a "
                f"{palanca.ajustar(p)}"
            )
            raise ErrorDeConfig(f_fisica, clave, motivo)


def comprobar_tren(
    id_tren: str,
    tren: Mapping[str, object],
    fisica: Mapping[str, object],
    campos: Mapping[str, object],
    carpeta: Path,
    muescas: Mapping[str, Muescas] | None = None,
) -> None:
    """Lo que un esquema no puede ver: que los ficheros del tren cuadran entre sí."""
    f_tren, f_fisica = carpeta / "tren.json", carpeta / "fisica.json"
    if tren.get("id") != id_tren:
        raise ErrorDeConfig(f_tren, "id", f"«{tren.get('id')}» no es el de su carpeta ({id_tren})")
    freno = como_dict((como_dict(tren.get("mandos")) or {}).get("freno")) or {}
    curva = como_dict(fisica.get("curva_freno")) or {}
    puntos = _puntos(fisica)
    if freno.get("neutro") != curva.get("neutro"):
        raise ErrorDeConfig(f_tren, "mandos.freno.neutro", "no coincide con fisica.json")
    if puntos and freno.get("fondo") != puntos[-1][0]:
        raise ErrorDeConfig(f_tren, "mandos.freno.fondo", "no es el último punto de fisica.json")
    neutro = _num(curva.get("neutro")) or 0.0
    for (p0, d0), (p1, d1) in itertools.pairwise(puntos):
        if abs(p1 - neutro) <= abs(p0 - neutro) or d1 <= d0:
            motivo = "los puntos deben alejarse del neutro y frenar cada vez más"
            raise ErrorDeConfig(f_fisica, "curva_freno.puntos", motivo)
    palanca = (muescas or {}).get(str(freno.get("control")))
    if palanca is not None:
        _comprobar_posiciones(palanca, curva, puntos, f_fisica, str(freno.get("control")))
    for i, s in enumerate(cast("list[object]", tren.get("seguridad") or [])):
        detectar = como_dict((como_dict(s) or {}).get("detectar"))
        donde = f"seguridad.{i}.detectar"
        while detectar is not None:
            campo = detectar.get("campo")
            if campo not in campos:
                motivo = f"el campo «{campo}» no está en campos.json"
                raise ErrorDeConfig(f_tren, f"{donde}.campo", motivo)
            detectar, donde = como_dict(detectar.get("respaldo")), f"{donde}.respaldo"
    if "atc" in tren:
        for campo in ("atc_limite_ms", "atc_exceso"):
            if campo not in campos:
                raise ErrorDeConfig(f_tren, "atc", f"el campo «{campo}» no está en campos.json")


def cargar(
    tren: str,
    ruta: str | None = None,
    sesion: Mapping[str, object] | None = None,
    raiz: Path = RAIZ_V3,
    usuario: Path | None = None,
) -> ConfigResuelta:
    """La configuración resuelta de una sesión. Cualquier dato que no vale lanza ``ErrorDeConfig``.

    ``sesion``: lo leído al empezar (``coches``, ``masa_t``, ``servicio``…). Con ``coches`` se elige
    la formación; sin ``coches`` no hay capa de formación.
    """
    sesion = dict(sesion or {})
    claves = leer_claves(leer_json(raiz / "esquemas" / "claves.json", raiz))
    aportes: list[Aporte] = [Aporte(Capa.DEFECTO, None, DEFECTO)]

    f_usuario = usuario or raiz / "config" / "usuario.toml"
    if f_usuario.exists():
        datos = _sin_esquema(leer_toml(f_usuario, raiz))
        aportes.append(Aporte(Capa.USUARIO, str(f_usuario), datos))

    if ruta is not None:
        f_ruta = raiz / "rutas" / ruta / "ruta.json"
        d_ruta = leer_json(f_ruta, raiz)
        if d_ruta.get("id") != ruta:
            raise ErrorDeConfig(f_ruta, "id", f"«{d_ruta.get('id')}» no es el de su carpeta")
        aportes.append(Aporte(Capa.RUTA, str(f_ruta), {"ruta": _sin_esquema(d_ruta)}))

    carpeta = raiz / "trenes" / tren
    if not carpeta.is_dir():
        raise ErrorDeConfig(carpeta, None, "no hay carpeta para ese tren")
    d_tren = leer_json(carpeta / "tren.json", raiz)
    d_fisica = leer_json(carpeta / "fisica.json", raiz)
    d_campos = leer_json(carpeta / "campos.json", raiz)
    comprobar_tren(tren, d_tren, d_fisica, d_campos, carpeta, cargar_muescas(tren, raiz))
    for nombre, d in (("tren", d_tren), ("fisica", d_fisica), ("campos", d_campos)):
        aportes.append(
            Aporte(Capa.TREN, str(carpeta / f"{nombre}.json"), {nombre: _sin_esquema(d)})
        )

    coches = sesion.get("coches")
    f_form = carpeta / "formaciones.json"
    if isinstance(coches, int) and f_form.exists():
        formaciones = como_dict(leer_json(f_form, raiz).get("formaciones")) or {}
        nombre, d = elegir_formacion(formaciones, coches, _num(sesion.get("masa_t")), f_form)
        sesion["formacion"] = nombre
        cambios = como_dict(d.get("fisica"))
        if cambios:
            aportes.append(Aporte(Capa.FORMACION, f"{f_form} ({nombre})", {"fisica": cambios}))

    if sesion:
        aportes.append(Aporte(Capa.SESION, None, {"sesion": sesion}))
    return resolver(aportes, claves)
