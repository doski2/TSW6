"""El único error de la configuración: dice fichero, clave y motivo (estructura.md § 1, regla 7)."""

from pathlib import Path


class ErrorDeConfig(Exception):
    """Un dato que no vale. Para la sesión: nunca se cambia por un valor por defecto en silencio."""

    def __init__(self, fichero: Path | str | None, clave: str | None, motivo: str) -> None:
        self.fichero = None if fichero is None else str(fichero)
        self.clave = clave
        self.motivo = motivo
        partes = [p for p in (self.fichero, clave) if p]
        super().__init__(": ".join([*partes, motivo]))
