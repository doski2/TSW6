"""Las baterías del simulador y su resumen frente a A.5 y la línea base de V2 (0008).

- **Andenes**: llegadas sintéticas cruzando velocidad de entrada, límite, pendiente, un tren real
  que frena distinto del modelo (``factor_real``) y ruido en la deceleración medida. También
  **lentas** (4–8 m/s), con el límite justo por encima para que el conductor no acelere: la primera
  frenada en el juego falló a 4 m/s y la batería, que empezaba en 10, no lo veía.
- **Episodios de V2**: cada episodio arranca como su primera muestra (velocidad, límite, cartel
  siguiente y su distancia, pendiente) y el conductor simulado acelera hasta el límite vigente.
"""

import itertools
import json
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from autopiloto.adaptadores.ficheros.log_v2 import leer_log_v2
from autopiloto.nucleo.paso import Piezas
from autopiloto.simulador.bucle import TOLERANCIA_CARTEL_MS, Resultado, simular
from autopiloto.simulador.escenario import Escenario, Parada, desde_episodio
from autopiloto.simulador.tren import FisicaSim

PRECISION_PARADA_M = 2.0
"""A.5: parar a ±2 m el 95 % de las veces."""
OBJETIVO_PARADAS = 0.95
MARGEN_LIMITE_LENTA_MS = 0.47
"""En las llegadas lentas, el límite por encima de la velocidad de entrada (9 → 10 mph)."""


def andenes(completa: bool = True) -> Iterator[tuple[Escenario, float]]:
    """(escenario, ruido de la deceleración medida en m/s²)."""
    velocidades = (10.0, 15.0, 20.0, 25.0) if completa else (10.0, 20.0)
    limites = (13.4, 22.35, 26.8) if completa else (22.35,)
    ruidos = (0.0, 0.05) if completa else (0.05,)
    for v0, lim, pend, fac, ruido in itertools.product(
        velocidades, limites, (-1.5, 0.0, 1.5), (0.85, 1.0, 1.15), ruidos
    ):
        if v0 > lim:
            continue
        nombre = f"andén v0={v0:g} lím={lim:g} pend={pend:+g}% factor={fac:g} ruido={ruido:g}"
        esc = Escenario(
            nombre, v0, ((0.0, lim),), 3000.0, Parada(2000.0), pendiente_pct=pend, factor_real=fac
        )
        yield esc, ruido
    for v0, pend, fac, ruido in itertools.product(
        (4.0, 6.0, 8.0) if completa else (4.0,), (-1.5, 0.0, 1.5), (0.85, 1.0, 1.15), ruidos
    ):
        lim = v0 + MARGEN_LIMITE_LENTA_MS
        nombre = f"andén lenta v0={v0:g} pend={pend:+g}% factor={fac:g} ruido={ruido:g}"
        esc = Escenario(
            nombre, v0, ((0.0, lim),), 1500.0, Parada(500.0), pendiente_pct=pend, factor_real=fac
        )
        yield esc, ruido


def episodios_v2(carpeta: Path) -> Iterator[Escenario]:
    for f in sorted(carpeta.glob("*.jsonl")):
        primera = next(iter(leer_log_v2(f)), None)
        esc = None if primera is None else desde_episodio(f.stem, primera.medidas)
        if esc is not None:
            yield esc


@dataclass(frozen=True, slots=True)
class Resumen:
    resultados: tuple[Resultado, ...]

    @property
    def paradas(self) -> list[Resultado]:
        return [r for r in self.resultados if r.escenario.startswith("andén")]

    @property
    def paradas_ok(self) -> int:
        return sum(
            1
            for r in self.paradas
            if r.error_parada_m is not None and abs(r.error_parada_m) <= PRECISION_PARADA_M
        )

    @property
    def carteles_pasados(self) -> list[Resultado]:
        return [r for r in self.resultados if r.pasa_cartel]

    @property
    def excesos(self) -> list[Resultado]:
        return [r for r in self.resultados if r.excede]

    @property
    def emergencias(self) -> list[Resultado]:
        return [r for r in self.resultados if r.modos.get("emergencia", 0) > 0]

    @property
    def frenazos(self) -> list[Resultado]:
        """Llegadas que acaban pidiendo el máximo: se informa, no entra en ``cumple`` (A.5)."""
        return [r for r in self.paradas if r.frenazo]

    @property
    def decel_max_ms2(self) -> float:
        return max((r.decel_max_ms2 for r in self.resultados), default=0.0)

    @property
    def exceso_max_ms(self) -> float:
        return max((r.exceso_max_ms for r in self.resultados), default=0.0)

    def cumple(self) -> bool:
        n = len(self.paradas)
        return (
            (n == 0 or self.paradas_ok / n >= OBJETIVO_PARADAS)
            and not self.carteles_pasados
            and not self.excesos
            and not self.emergencias
        )

    def a_json(self) -> dict[str, object]:
        errores = sorted(r.error_parada_m for r in self.paradas if r.error_parada_m is not None)
        return {
            "simulaciones": len(self.resultados),
            "paradas": len(self.paradas),
            "paradas_a_2m": self.paradas_ok,
            "error_parada_m": {
                "min": errores[0] if errores else None,
                "mediana": errores[len(errores) // 2] if errores else None,
                "max": errores[-1] if errores else None,
            },
            "carteles_pasados": [r.escenario for r in self.carteles_pasados],
            "excesos": [r.escenario for r in self.excesos],
            "exceso_max_ms": self.exceso_max_ms,
            "tolerancia_ms": TOLERANCIA_CARTEL_MS,
            "emergencias": [r.escenario for r in self.emergencias],
            "frenazos": [r.escenario for r in self.frenazos],
            "decel_max_ms2": self.decel_max_ms2,
            "cumple": self.cumple(),
        }


def correr(
    piezas: Piezas,
    fisica: FisicaSim,
    escenarios: Sequence[tuple[Escenario, float]],
) -> Resumen:
    return Resumen(tuple(simular(e, piezas, fisica, ruido, semilla=1) for e, ruido in escenarios))


def linea_base(fichero: Path) -> dict[str, float]:
    """Lo comparable de ``linea_base_v2.json``: lo peor de todas las sesiones de V2 en el juego."""
    d = json.loads(fichero.read_text(encoding="utf-8"))
    ss = d["sesiones"]
    return {
        "horas": sum(s["duracion_s"] for s in ss) / 3600,
        "excesos": sum(len(s["excesos"]) for s in ss),
        "exceso_max_ms": max(s["margen_max_ms"] for s in ss),
        "decel_max_ms2": max(s["deceleracion"]["max_ms2"] for s in ss),
        "s_sobre_techo": sum(s["deceleracion"]["s_sobre_techo"] for s in ss),
        "emergencias_v2": sum(len(s["emergencias_v2"]) for s in ss),
    }
