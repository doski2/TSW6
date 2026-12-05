"""Resolución de capas (estructura.md § 5): de la más concreta a la más general gana la primera.

Las claves son rutas dentro del árbol de la configuración (``fisica.curva_freno.neutro``).
``esquemas/claves.json`` dice qué capas pueden definir cada una; manda el prefijo declarado más
largo. Los objetos se mezclan clave a clave; números, textos y listas se sustituyen enteros. Las
claves que empiezan por ``_`` son comentarios y no pasan a la configuración resuelta.
"""

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import cast

from autopiloto.config.errores import ErrorDeConfig
from autopiloto.config.esquemas import como_dict

type Ruta = tuple[str, ...]


class Capa(StrEnum):
    SESION = "sesion"
    FORMACION = "formacion"
    TREN = "tren"
    RUTA = "ruta"
    USUARIO = "usuario"
    DEFECTO = "defecto"


ORDEN: tuple[Capa, ...] = tuple(Capa)
"""De la más concreta a la más general."""


@dataclass(frozen=True, slots=True)
class Origen:
    capa: Capa
    fichero: str | None


@dataclass(frozen=True, slots=True)
class Aporte:
    """Lo que una capa pone en el árbol (un fichero, o lo leído al empezar)."""

    capa: Capa
    fichero: str | None
    datos: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class Clave:
    ruta: Ruta
    capas: frozenset[Capa]
    panel: bool
    unidades: str | None = None
    doc: str | None = None


def partir(clave: str | Ruta) -> Ruta:
    return tuple(clave.split(".")) if isinstance(clave, str) else clave


def leer_claves(datos: Mapping[str, object]) -> dict[Ruta, Clave]:
    """``esquemas/claves.json`` (ya validado) → registro de claves."""
    salida: dict[Ruta, Clave] = {}
    for nombre, x in (como_dict(datos.get("claves")) or {}).items():
        d = como_dict(x) or {}
        capas = cast("list[str]", d.get("capas", []))
        unidades, doc = d.get("unidades"), d.get("doc")
        ruta = partir(nombre)
        salida[ruta] = Clave(
            ruta=ruta,
            capas=frozenset(Capa(c) for c in capas),
            panel=d.get("panel") is True,
            unidades=unidades if isinstance(unidades, str) else None,
            doc=doc if isinstance(doc, str) else None,
        )
    return salida


def hojas(datos: Mapping[str, object], prefijo: Ruta = ()) -> Iterator[tuple[Ruta, object]]:
    """Las hojas del árbol, sin comentarios. Un objeto vacío cuenta como hoja."""
    for k, v in datos.items():
        if k.startswith("_"):
            continue
        d = como_dict(v)
        if d is not None and any(not c.startswith("_") for c in d):
            yield from hojas(d, (*prefijo, k))
        else:
            yield (*prefijo, k), ({} if d is not None else v)


def clave_que_manda(ruta: Ruta, claves: Mapping[Ruta, Clave]) -> Clave | None:
    for n in range(len(ruta), 0, -1):
        c = claves.get(ruta[:n])
        if c is not None:
            return c
    return None


def _como_mapping(x: object) -> Mapping[str, object] | None:
    if isinstance(x, MappingProxyType | dict):
        return cast("Mapping[str, object]", x)
    return None


def _congelar(x: object) -> object:
    d = como_dict(x)
    if d is not None:
        return MappingProxyType({k: _congelar(v) for k, v in d.items()})
    if isinstance(x, list):
        return tuple(_congelar(v) for v in cast("list[object]", x))
    return x


@dataclass(frozen=True, slots=True)
class ConfigResuelta:
    """La configuración de una sesión: inmutable, cada hoja con su origen (capa y fichero)."""

    valores: Mapping[str, object]
    origenes: Mapping[Ruta, Origen]

    def valor(self, clave: str | Ruta) -> object:
        x: object = self.valores
        ruta = partir(clave)
        for i, parte in enumerate(ruta):
            nodo = _como_mapping(x)
            if nodo is None or parte not in nodo:
                hasta = ".".join(ruta[: i + 1])
                raise KeyError(f"la configuración no tiene «{hasta}»")
            x = nodo[parte]
        return x

    def tiene(self, clave: str | Ruta) -> bool:
        try:
            self.valor(clave)
        except KeyError:
            return False
        return True

    def numero(self, clave: str | Ruta) -> float:
        x = self.valor(clave)
        if isinstance(x, bool) or not isinstance(x, int | float):
            raise TypeError(f"«{clave}» no es un número: {x!r}")
        return float(x)

    def texto(self, clave: str | Ruta) -> str:
        x = self.valor(clave)
        if not isinstance(x, str):
            raise TypeError(f"«{clave}» no es un texto: {x!r}")
        return x

    def origen(self, clave: str | Ruta) -> Origen:
        """Origen de una hoja; de un objeto, el de la capa más concreta que puso algo dentro."""
        ruta = partir(clave)
        if ruta in self.origenes:
            return self.origenes[ruta]
        dentro = [o for r, o in self.origenes.items() if r[: len(ruta)] == ruta]
        if not dentro:
            raise KeyError(f"la configuración no tiene «{'.'.join(ruta)}»")
        return min(dentro, key=lambda o: ORDEN.index(o.capa))


def _poner(arbol: dict[str, object], ruta: Ruta, valor: object) -> None:
    nodo = arbol
    for parte in ruta[:-1]:
        hijo = como_dict(nodo.get(parte))
        if hijo is None:
            hijo = {}
        nodo[parte] = hijo
        nodo = hijo
    nodo[ruta[-1]] = valor


def resolver(aportes: Sequence[Aporte], claves: Mapping[Ruta, Clave]) -> ConfigResuelta:
    """Comprueba que cada capa solo pone lo que puede; mezcla de lo más general a lo concreto."""
    hojas_de: list[tuple[Aporte, list[tuple[Ruta, object]]]] = []
    for ap in aportes:
        lista = list(hojas(ap.datos))
        for ruta, _ in lista:
            nombre = ".".join(ruta)
            clave = clave_que_manda(ruta, claves)
            if clave is None:
                raise ErrorDeConfig(
                    ap.fichero, nombre, "clave no declarada en esquemas/claves.json"
                )
            if ap.capa is not Capa.DEFECTO and ap.capa not in clave.capas:
                permitidas = ", ".join(sorted(clave.capas))
                motivo = f"la capa «{ap.capa}» no puede definirla (solo: {permitidas})"
                raise ErrorDeConfig(ap.fichero, nombre, motivo)
        hojas_de.append((ap, lista))

    arbol: dict[str, object] = {}
    origenes: dict[Ruta, Origen] = {}
    for ap, lista in sorted(hojas_de, key=lambda x: -ORDEN.index(x[0].capa)):
        for ruta, valor in lista:
            if valor == {} and any(r[: len(ruta)] == ruta and r != ruta for r in origenes):
                continue  # un objeto vacío se mezcla: no borra lo que ya hay dentro
            for r in [r for r in origenes if r[: len(ruta)] == ruta or ruta[: len(r)] == r]:
                del origenes[r]  # una hoja que pisa un objeto entero, o al revés
            _poner(arbol, ruta, valor)
            origenes[ruta] = Origen(ap.capa, ap.fichero)
    valores = _congelar(arbol)
    return ConfigResuelta(cast("Mapping[str, object]", valores), MappingProxyType(origenes))
