"""Mensajes del contrato 3.5 con ``TSW6Bridge`` (docs/contrato-mod.md), lado Python.

- Lo que manda el mod (``saludo``, ``evento``, ``ciclo``) se valida con ``esquemas/contrato/`` y se
  convierte en tipos de Python con :func:`leer_mensaje`.
- Lo que manda Python (``config``, ``orden``) se construye con :func:`config_para` y :func:`orden`.

El transporte (ficheros en ``%TEMP%\\TSW6BridgeV3\\``) no está aquí: es el paso M2. Los mismos
mensajes están en ``mods/shared/fixtures/contrato/`` y los prueban Lua y Python (mod M1).
"""

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from autopiloto.config.capas import ConfigResuelta
from autopiloto.config.esquemas import RAIZ_V3, como_dict, validar_con

VERSION = "3.5"
MAYOR = 3
MENOR_VIGILANTE = 4
"""Desde el 3.4 el mod frena solo si Python deja de responder (§ 8.1), si la config lo trae."""

BASICOS = ("Function.HUD_GetSpeed.Speed (ms)", "DriverAid.Data.SpeedLimit", "Juego.Hora")
"""Lo que el mod publica sin config (§ 4.3, C2). Igual que ``contrato.BASICOS`` en Lua."""

FAMILIA_RUTA = "HUD.Ruta"
"""Contrato 3.3: lo que pinta la barra de ruta del HUD, con un gancho (R-16)."""

LENTOS = ("HUD.Objetivo.", "DriverAid.TrackData.", "Clima.", "Juego.", "Tren.")
"""Prefijos de los campos caros, que se leen 1 de cada ``lento_cada`` vueltas (§ 5)."""

TREN_RAPIDOS = frozenset(
    {"Tren.VelocidadAdelante", "Tren.DistanciaFrenado", "Tren.DistanciaFrenado2"}
    | {"Tren.DistanciaRecorrida"}
)
"""Los ``Tren.*`` que cambian con la marcha (``DATOS_TREN_RAPIDO`` de ``comun_nombres.lua``; un test
de Lua comprueba que las dos listas coinciden con el fixture)."""


class ErrorDeContrato(Exception):
    """Un mensaje que no cumple el contrato, o de otra versión MAYOR: no se conduce."""


def mayor(version: object) -> int | None:
    if not isinstance(version, str):
        return None
    partes = version.split(".")
    if len(partes) != 2 or not all(p.isdigit() for p in partes):
        return None
    return int(partes[0])


def tiene_vigilante(version: str) -> bool:
    """¿Entiende ``vigilante`` un mod con este contrato? Uno anterior lo ignora sin decir nada."""
    return mayor(version) == MAYOR and int(version.split(".")[1]) >= MENOR_VIGILANTE


def validar_mensaje(
    datos: object, fichero: Path | str = "?", raiz: Path = RAIZ_V3
) -> dict[str, object]:
    """Valida un mensaje con el esquema de su ``tipo``. Lanza ``ErrorDeConfig`` si no cumple."""
    tipo = (como_dict(datos) or {}).get("tipo")
    if tipo not in ("saludo", "evento", "ciclo", "config", "orden"):
        raise ErrorDeContrato(f"{fichero}: tipo de mensaje desconocido: {tipo!r}")
    return validar_con(datos, raiz / "esquemas" / "contrato" / f"{tipo}.v3.json", fichero)


# ------------------------------------------------------------------ mensajes del mod


@dataclass(frozen=True, slots=True)
class Saludo:
    contrato: str
    build: str
    sesion: str
    clase: str
    familias: tuple[str, ...]
    modos_escritura: tuple[str, ...]
    max_campos: int
    ue4ss: str | None = None
    hora_utc: str | None = None
    juego: str | None = None
    """``tsw6``, ``tsw7``…, desde el 3.5. Sin él, un puente anterior: TSW 6."""


@dataclass(frozen=True, slots=True)
class Evento:
    evento: str
    t: float
    datos: Mapping[str, object] = field(default_factory=dict[str, object])


@dataclass(frozen=True, slots=True)
class EjeOrden:
    pedido: float | None
    leido: float | None
    reaplicada: int = 0
    """Veces que el mod la ha vuelto a escribir porque una muesca paró la palanca (§ 7.2)."""
    antes: float | None = None
    """Contrato 3.2: lo que tenía el mando al empezar el ciclo, antes de escribir (§ 7.3)."""


@dataclass(frozen=True, slots=True)
class EstadoOrden:
    id: int
    estado: str
    """``aplicada``, ``en_curso``, ``rechazada`` o ``fallo`` (§ 7.3)."""
    ejes: Mapping[str, EjeOrden]
    motivo: str | None = None


@dataclass(frozen=True, slots=True)
class Ciclo:
    seq: int
    t: float
    config: int
    """Generación de la config que tiene el mod; 0 = ninguna (solo campos básicos)."""
    v: Mapping[str, object]
    """Valores crudos por nombre canónico (H.3)."""
    fallos: Mapping[str, str]
    ms: float | None = None
    orden: EstadoOrden | None = None
    latido_ultimo: int | None = None
    latido_edad_s: float | None = None


type Mensaje = Saludo | Evento | Ciclo


def _f(x: object) -> float | None:
    return None if isinstance(x, bool) or not isinstance(x, int | float) else float(x)


def _entero(x: object) -> int:
    return x if isinstance(x, int) and not isinstance(x, bool) else 0


def _textos(x: object) -> tuple[str, ...]:
    return tuple(str(v) for v in cast("list[object]", x or []))


def leer_mensaje(datos: object, fichero: Path | str = "?", raiz: Path = RAIZ_V3) -> Mensaje:
    """Un mensaje del mod, validado. Un ``saludo`` de otra versión MAYOR: ``ErrorDeContrato``."""
    d = validar_mensaje(datos, fichero, raiz)
    tipo = d["tipo"]
    if tipo == "saludo":
        if mayor(d["contrato"]) != MAYOR:
            raise ErrorDeContrato(
                f"el mod habla el contrato {d['contrato']} y V3 el {VERSION}: no se conduce"
            )
        cap = como_dict(d["capacidades"]) or {}
        ue4ss, hora, juego = d.get("ue4ss"), d.get("hora_utc"), d.get("juego")
        return Saludo(
            contrato=str(d["contrato"]),
            build=str(d["build"]),
            sesion=str(d["sesion"]),
            clase=str(d["clase"]),
            familias=_textos(cap.get("familias")),
            modos_escritura=_textos(cap.get("modos_escritura")),
            max_campos=int(cast("int", cap["max_campos"])),
            ue4ss=ue4ss if isinstance(ue4ss, str) else None,
            hora_utc=hora if isinstance(hora, str) else None,
            juego=juego if isinstance(juego, str) else None,
        )
    if tipo == "evento":
        resto = {k: v for k, v in d.items() if k not in ("tipo", "evento", "t")}
        return Evento(str(d["evento"]), _f(d["t"]) or 0.0, resto)
    if tipo == "ciclo":
        o = como_dict(d.get("orden"))
        estado = None
        if o is not None:
            ejes = {
                k: EjeOrden(
                    _f(e.get("pedido")),
                    _f(e.get("leido")),
                    _entero(e.get("reaplicada")),
                    _f(e.get("antes")),
                )
                for k, x in (como_dict(o.get("ejes")) or {}).items()
                if (e := como_dict(x)) is not None
            }
            motivo = o.get("motivo")
            estado = EstadoOrden(
                int(cast("int", o["id"])),
                str(o["estado"]),
                ejes,
                motivo if isinstance(motivo, str) else None,
            )
        latido = como_dict(d.get("latido")) or {}
        ultimo = latido.get("ultimo")
        return Ciclo(
            seq=int(cast("int", d["seq"])),
            t=_f(d["t"]) or 0.0,
            config=int(cast("int", d["config"])),
            v=como_dict(d["v"]) or {},
            fallos={k: str(v) for k, v in (como_dict(d.get("fallos")) or {}).items()},
            ms=_f(d.get("ms")),
            orden=estado,
            latido_ultimo=ultimo if isinstance(ultimo, int) else None,
            latido_edad_s=_f(latido.get("edad_s")),
        )
    raise ErrorDeContrato(f"{fichero}: «{tipo}» lo manda Python, no el mod")


# ------------------------------------------------------------------ mensajes de Python


def es_lento(nombre: str) -> bool:
    return nombre.startswith(LENTOS) and nombre not in TREN_RAPIDOS


def generacion_nueva(anterior: int = 0, ahora: float | None = None) -> int:
    """Una generación de ``config`` que el mod no tiene: los milisegundos Unix de ``ahora`` (o la
    anterior + 1, si ya era esa o mayor).

    El mod relee ``config.json`` cuando una ``orden`` trae una generación distinta de la suya y la
    aplica si no la ha visto ya (§ 5, § 7.1). Con una fija, un agente nuevo con los ficheros del
    tren cambiados seguiría con la config de antes. Milisegundos y no segundos: dos arranques en el
    mismo segundo no la repiten. Unos 1,8·10¹², de sobra en un entero de Lua 5.4 (64 bits).
    """
    t = time.time() if ahora is None else ahora
    return max(anterior + 1, int(t * 1000))


def id_al_mod(id_orden: int, base: int) -> int:
    """El ``id`` de una orden en ``orden.json``: el del núcleo más la base del arranque.

    El mod no aplica una orden con el mismo ``id`` que la última que vio (§ 7.1) y solo lo olvida
    con otro tren. Un agente nuevo (o tras ``humo_puente``) empezaría otra vez en 1 y su primera
    orden se ignoraría. Con la base (la generación, en milisegundos) los ``id`` de un arranque son
    mayores que todos los del anterior. El 0 sigue siendo «todavía nada que pedir».
    """
    return 0 if id_orden == 0 else base + id_orden


def id_del_mod(id_mod: int, base: int) -> int:
    """Al revés, para ``ciclo.orden``: un ``id`` de otro arranque da -1, que el núcleo no usa."""
    return id_mod - base if id_mod > base else -1


@dataclass(frozen=True, slots=True)
class MandoCompleto:
    """Para medir un tren (ADR 0015): la palanca también en tracción, y el vigilante que lo permite.

    Van juntos a propósito: no hay config con tracción y sin vigilante.
    """

    tope: float
    """Hasta dónde puede llegar la palanca (M3A: 1,0)."""
    seguro: float
    """Lo que escribe el mod si Python deja de responder: el freno máximo de servicio."""
    plazo_s: float = 2.0


def config_para(
    cfg: ConfigResuelta,
    generacion: int,
    periodo_ms: int = 100,
    lento_cada: int = 10,
    ancho: bool = False,
    familias: Sequence[str] = (),
    completo: MandoCompleto | None = None,
) -> dict[str, object]:
    """La ``config`` (§ 5) para la configuración resuelta: todos los campos del tren y su freno.

    Los nombres canónicos salen de ``campos.json`` (C3: el mod no conoce los genéricos).

    ``familias``: las del saludo. Un mod anterior al 3.3 no entiende ``HUD.Ruta`` y rechazaría la
    config entera: se le pide sin ella y V3 conduce como antes, solo con el cartel siguiente.

    ``completo``: solo lo da el programa de medir. Sin él, el rango es el del freno y el mod rechaza
    cualquier orden de tracción.
    """
    campos = cast("Mapping[str, object]", cfg.valor("campos"))
    nombres = {v for v in campos.values() if isinstance(v, str)} | set(BASICOS)
    if familias and FAMILIA_RUTA not in familias:
        nombres = {n for n in nombres if not n.startswith(f"{FAMILIA_RUTA}.")}
    freno = cast("Mapping[str, object]", cfg.valor("tren.mandos.freno"))
    neutro, fondo = float(cast("float", freno["neutro"])), float(cast("float", freno["fondo"]))
    minimo, maximo = min(neutro, fondo), max(neutro, fondo)
    vigilante: dict[str, object] = {}
    if completo is not None:
        minimo, maximo = min(minimo, completo.tope), max(maximo, completo.tope)
        ejes = {"freno": completo.seguro}
        vigilante = {"vigilante": {"plazo_s": completo.plazo_s, "ejes": ejes}}
    return {
        "tipo": "config",
        "contrato": VERSION,
        "generacion": generacion,
        "periodo_ms": periodo_ms,
        "lento_cada": lento_cada,
        "suscripcion": [
            {"nombre": n, "lento": True} if es_lento(n) else {"nombre": n} for n in sorted(nombres)
        ],
        "mandos": {
            "freno": {
                "componente": freno["control"],
                "modo": freno["modo"],
                "rango": [minimo, maximo],
            }
        },
        "ancho": {"activo": ancho},
        **vigilante,
    }


def orden(latido: int, config: int, id_orden: int, ejes: Mapping[str, float]) -> dict[str, object]:
    """La ``orden`` (§ 7). ``latido`` sube al escribir; ``id_orden``, solo si cambia lo pedido."""
    return {
        "tipo": "orden",
        "latido": latido,
        "config": config,
        "id": id_orden,
        "ejes": dict(sorted(ejes.items())),
    }
