"""Un semáforo en el simulador: cuándo está en rojo y lo que el HUD diría de él (ADR 0014)."""

from dataclasses import dataclass

from autopiloto.nucleo.medidas import ASPECTO_PARADA

VERDE = 0
CERCA_M = 100.0
"""Parado a menos de esto del rojo, empieza a contar ``espera_s``."""


@dataclass(frozen=True, slots=True)
class Semaforo:
    x_m: float
    espera_s: float = 20.0
    """Parado ante él, pasa a verde después de esto."""
    rojo_a_m: float = float("inf")
    """Se pone en rojo cuando faltan estos metros (por defecto, desde el principio)."""
    verde_a_m: float = float("-inf")
    """Pasa a verde con el tren en marcha cuando faltan estos metros (por defecto, no)."""
    vista_m: float = 1700.0
    """Desde dónde lo da el HUD."""
    origen_m: float = 0.0
    """Desde dónde mide el juego: metros por detrás de la cabeza (aún no se sabe, ADR 0014)."""


class SemaforoSim:
    def __init__(self, semaforo: Semaforo | None) -> None:
        self.semaforo = semaforo
        self.verde = False
        self.parado_a_m: float | None = None
        """Lo que faltaba, desde la cabeza, al parar ante el rojo (negativo: pasado)."""
        self.rebasado = False
        """La cabeza lo ha pasado en rojo."""
        self._parado_desde: float | None = None

    def genericos(self, t_s: float, x_m: float, v_ms: float) -> dict[str, object]:
        s = self.semaforo
        if s is None:
            return {}
        queda = s.x_m - x_m
        rojo = queda <= s.rojo_a_m and not self.verde
        if rojo and queda < s.verde_a_m:
            self.verde, rojo = True, False
        if rojo:
            self.rebasado = self.rebasado or queda < 0
            if v_ms == 0.0 and abs(queda) <= CERCA_M:
                self._parado_desde = t_s if self._parado_desde is None else self._parado_desde
                self.parado_a_m = queda
                if t_s - self._parado_desde >= s.espera_s:
                    self.verde, rojo = True, False
            else:
                self._parado_desde = None
        dist = queda + s.origen_m
        if not 0 < dist <= s.vista_m:
            return {}
        return {"aspecto_senal": ASPECTO_PARADA if rojo else VERDE, "dist_senal_m": dist}
