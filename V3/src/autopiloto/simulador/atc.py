"""ATC simulado: exceso con la histéresis medida en la M3A y el plazo hasta que frena (ADR 0012).

No frena: solo dice si habría saltado.
"""

from dataclasses import dataclass

from autopiloto.nucleo.medidas import MPH_A_MS

PLAZO_S = 8.0


@dataclass(slots=True)
class AtcSim:
    tramos: tuple[tuple[float, float], ...]
    """(desde x en m, lo que permite en m/s); vacío: el tren no tiene ATC."""
    exceso: bool = False
    desde_s: float = 0.0
    salta: bool = False

    def genericos(self, t_s: float, x_m: float, v_ms: float) -> dict[str, object]:
        """Avanza hasta ``t_s`` y da los campos del ATC."""
        if not self.tramos:
            return {}
        limite = [lim for desde, lim in self.tramos if x_m >= desde][-1]
        if not self.exceso and v_ms > limite + MPH_A_MS:
            self.exceso, self.desde_s = True, t_s
        elif self.exceso and v_ms < limite - MPH_A_MS:
            self.exceso = False
        if self.exceso and t_s - self.desde_s >= PLAZO_S:
            self.salta = True
        return {"atc_limite_ms": limite, "atc_exceso": self.exceso}
