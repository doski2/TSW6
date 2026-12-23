"""Si V3 para ante un semáforo en rojo con este tren (ADR 0014)."""

from autopiloto.config.capas import ConfigResuelta


def para_en_rojo(config: ConfigResuelta) -> bool:
    """``tren.senal.para_en_rojo`` si el tren lo dice; si no, ``frenado.para_en_rojo``."""
    for clave in ("tren.senal.para_en_rojo", "frenado.para_en_rojo"):
        if config.tiene(clave):
            return config.valor(clave) is True
    return False
