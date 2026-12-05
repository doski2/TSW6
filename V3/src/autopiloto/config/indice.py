"""``trenes/indice.txt``: de la clase UE al id del tren (estructura.md § 3)."""

from pathlib import Path

from autopiloto.config.esquemas import RAIZ_V3


def tren_de_clase(clase: str | None, raiz: Path = RAIZ_V3) -> str | None:
    """Id del tren para una clase UE (``RVM_NYH_MNR_M3a-B_C``). Gana el prefijo más largo."""
    if not clase:
        return None
    mejor: tuple[int, str] | None = None
    for linea in (raiz / "trenes" / "indice.txt").read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "|" not in linea:
            continue
        prefijo, tren = (p.strip() for p in linea.split("|", 1))
        if clase.startswith(prefijo) and (mejor is None or len(prefijo) > mejor[0]):
            mejor = (len(prefijo), tren)
    return mejor[1] if mejor else None
