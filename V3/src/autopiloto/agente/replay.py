"""Volver a pasar una sesión por ``paso()`` con lo que guardó el log técnico (Fase 5, paso 2).

El técnico guarda la config resuelta y las muescas (línea ``config``) y, en cada ciclo, lo que entró
en ``paso()`` (``valores``, ``fallos``, ``respuesta``). Con eso se montan las mismas piezas y se
repite la sesión: si sale lo mismo, el log basta para reproducir un fallo; si no, ``diferencias``
dice en qué ciclo y en qué. Para depurar, ``trazas`` deja cada ciclo repetido.

Los logs de antes del paso 2 no traen ``valores``: no se pueden repetir (``ErrorDeReplay``).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import cast

from autopiloto.adaptadores.ficheros.sesion import Linea, SesionLeida
from autopiloto.config.capas import ConfigResuelta
from autopiloto.config.muescas import Muescas
from autopiloto.montaje import montar
from autopiloto.nucleo.envio import RespuestaOrden
from autopiloto.nucleo.paso import Lectura, MemoriaNucleo, Piezas, paso
from autopiloto.nucleo.traza import Traza, linea

COMPARA = ("decision", "orden", "envio")
"""Lo que tiene que salir igual. ``mundo`` y ``propuestas`` salen de lo mismo: si estos coinciden,
también."""


class ErrorDeReplay(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Diferencia:
    seq: int
    campo: str
    en_log: object
    ahora: object


@dataclass
class Replay:
    ciclos: int = 0
    diferencias: list[Diferencia] = field(default_factory=list[Diferencia])
    trazas: list[Traza] = field(default_factory=list[Traza])

    @property
    def igual(self) -> bool:
        return self.ciclos > 0 and not self.diferencias


def piezas_de(config: Linea) -> Piezas:
    valores: object = config.get("valores")
    if not isinstance(valores, Mapping):
        raise ErrorDeReplay("la línea «config» no trae los valores")
    filas = cast("Mapping[str, Sequence[Mapping[str, object]]]", config.get("muescas") or {})
    muescas = {k: Muescas.de_lista(v) for k, v in filas.items()}
    return montar(ConfigResuelta(cast("Mapping[str, object]", valores), {}), muescas)


def lectura_de(x: Linea) -> Lectura:
    if "valores" not in x:
        raise ErrorDeReplay(f"el ciclo {x.get('seq')} no trae «valores» (log anterior al paso 2)")
    r = x.get("respuesta")
    respuesta = None
    if isinstance(r, Mapping):
        d = cast("Mapping[str, object]", r)
        respuesta = RespuestaOrden(
            int(cast("int", d["id"])),
            str(d["estado"]),
            cast("Mapping[str, float]", d.get("leidos") or {}),
            cast("str | None", d.get("motivo")),
            cast("Mapping[str, float]", d.get("antes") or {}),
        )
    return Lectura(
        int(cast("int", x["seq"])),
        float(cast("float", x["t_s"])),
        cast("Mapping[str, object]", x["valores"]),
        cast("Mapping[str, str]", x.get("fallos") or {}),
        respuesta,
        cast("int | None", x.get("retoma")),
    )


def _igual(en_log: object, ahora: object) -> bool:
    """Iguales; un campo que el log (más viejo) no tiene vale si ahora es ``None``."""
    if isinstance(en_log, Mapping) and isinstance(ahora, Mapping):
        a, b = cast("Mapping[str, object]", en_log), cast("Mapping[str, object]", ahora)
        return all(k in b for k in a) and all(
            _igual(a[k], v) if k in a else v is None for k, v in b.items()
        )
    if isinstance(en_log, list) and isinstance(ahora, list):
        x, y = cast("list[object]", en_log), cast("list[object]", ahora)
        return len(x) == len(y) and all(_igual(p, q) for p, q in zip(x, y, strict=True))
    return en_log == ahora


def repetir(sesion: SesionLeida, guardar_trazas: bool = False) -> Replay:
    config = sesion.config
    if config is None:
        raise ErrorDeReplay("el log técnico no tiene la línea «config»")
    piezas = piezas_de(config)
    memoria = MemoriaNucleo()
    salida = Replay()
    for x in sesion.ciclos:
        memoria, _, traza = paso(memoria, lectura_de(x), piezas)
        salida.ciclos += 1
        if guardar_trazas:
            salida.trazas.append(traza)
        nueva = linea(traza)
        for campo in COMPARA:
            if not _igual(x.get(campo), nueva.get(campo)):
                seq = int(cast("int", x["seq"]))
                salida.diferencias.append(Diferencia(seq, campo, x.get(campo), nueva.get(campo)))
    return salida
