"""Validación con los JSON Schema de ``V3/esquemas/`` (estructura.md § 1, regla 7).

Cada fichero de datos dice su esquema y versión en ``"esquema"`` (``"tsw6-tren/1"``), que se busca
en ``esquemas/tren.v1.json``. Una versión nueva es un fichero nuevo: los viejos siguen valiendo
hasta que se migren los datos.
"""

import json
import re
import tomllib
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Any, cast

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from autopiloto.config.errores import ErrorDeConfig

RAIZ_V3 = Path(__file__).resolve().parents[3]
"""La carpeta ``V3/`` (el paquete se instala editable, D.3)."""

_ID = re.compile(r"^tsw6-([a-z]+)/([0-9]+)$")


def como_dict(x: object) -> dict[str, object] | None:
    """Un objeto JSON como diccionario con claves de texto; ``None`` si no lo es."""
    if not isinstance(x, dict):
        return None
    return {str(k): v for k, v in cast("dict[object, object]", x).items()}


def fichero_de_esquema(id_esquema: str, raiz: Path = RAIZ_V3) -> Path:
    """``"tsw6-tren/1"`` → ``V3/esquemas/tren.v1.json``."""
    m = _ID.match(id_esquema)
    if m is None:
        raise ErrorDeConfig(None, "esquema", f"«{id_esquema}» no es un id de esquema (tsw6-x/N)")
    return raiz / "esquemas" / f"{m.group(1)}.v{m.group(2)}.json"


@cache
def _validador(ruta: Path) -> Draft202012Validator:
    if not ruta.exists():
        raise ErrorDeConfig(ruta, None, "no existe ese esquema")
    esquema = json.loads(ruta.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(esquema)
    return Draft202012Validator(esquema)


def validar(datos: object, fichero: Path | str, raiz: Path = RAIZ_V3) -> dict[str, object]:
    """Valida ``datos`` con el esquema que declaran. Devuelve el dict o lanza el 1.er error."""
    d = como_dict(datos)
    if d is None:
        raise ErrorDeConfig(fichero, None, "no es un objeto JSON")
    id_esquema = d.get("esquema")
    if not isinstance(id_esquema, str):
        raise ErrorDeConfig(fichero, "esquema", "falta o no es texto")
    return validar_con(d, fichero_de_esquema(id_esquema, raiz), fichero)


def validar_con(datos: object, esquema: Path, fichero: Path | str) -> dict[str, object]:
    """Valida ``datos`` con un esquema concreto (los mensajes del contrato no dicen su esquema)."""
    d = como_dict(datos)
    if d is None:
        raise ErrorDeConfig(fichero, None, "no es un objeto JSON")
    validador = _validador(esquema)
    encontrados: list[ValidationError] = list(
        validador.iter_errors(cast("Mapping[str, Any]", d))  # pyright: ignore[reportUnknownMemberType]
    )
    errores = sorted(encontrados, key=lambda e: [str(p) for p in e.absolute_path])
    if errores:
        e = errores[0]
        clave = ".".join(str(p) for p in e.absolute_path) or None
        mas = f" (y {len(errores) - 1} más)" if len(errores) > 1 else ""
        raise ErrorDeConfig(fichero, clave, f"{e.message}{mas}")
    return d


def leer_json(ruta: Path, raiz: Path = RAIZ_V3) -> dict[str, object]:
    """Lee y valida un fichero JSON de datos."""
    try:
        datos: object = json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ErrorDeConfig(ruta, None, "no existe") from None
    except json.JSONDecodeError as e:
        raise ErrorDeConfig(ruta, None, f"JSON mal formado (línea {e.lineno}): {e.msg}") from None
    return validar(datos, ruta, raiz)


def leer_toml(ruta: Path, raiz: Path = RAIZ_V3) -> dict[str, object]:
    """Lee y valida un fichero TOML (``config/usuario.toml``)."""
    try:
        datos = tomllib.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ErrorDeConfig(ruta, None, "no existe") from None
    except tomllib.TOMLDecodeError as e:
        raise ErrorDeConfig(ruta, None, f"TOML mal formado: {e}") from None
    return validar(datos, ruta, raiz)
