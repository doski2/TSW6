"""Qué muesca de freno, cuando la palanca no tiene zona continua (``curva_freno.continua: false``).

La Class 323 solo frena a tres fuerzas (0,36, 0,68 y 0,94 m/s²). Pedir «la que frena al menos eso»,
como en una zona continua, empieza pronto y frena de más: V3 soltaba y volvía a frenar tres veces
por llegada, y se quedaba corto en las lentas (simulador, 2026-12-23). Aquí:

- **Esperar**: con un punto donde llegar, lo necesario crece solo. La palanca espera en el neutro
  (sin tracción) hasta que lo necesario llega a ``ESPERAR`` de lo que da la primera muesca. Lo que
  pide una deceleración sin punto (la zona, el ATC) no crece: frena ya.
- **Soltar** con velocidad si sobra mucho freno (``SOLTAR``), y volver a esperar. A paso de hombre
  (``LLEGANDO_MS``) ni se espera ni se suelta, salvo que lo diga el árbitro.
  Un cartel no: no hay que clavar el punto, y se entraría justo por encima (``CERCA_S``).
- **Subir y bajar** con histéresis: sube si lo pedido pasa de ``SUBIR`` veces lo que da la muesca, y
  baja si la de debajo ya basta.
- **Sesgo**: lo que el tren frena de más o de menos que la curva (cuesta, carga, lluvia). Empieza en
  lo que dice la pendiente y se aprende con la palanca quieta. La corrección de la zona continua
  compara con lo pedido, y aquí la muesca nunca da justo lo pedido.
"""

from collections.abc import Sequence

ESPERAR = 0.92
"""Los cuatro umbrales, INFERENCE: de una rejilla en el simulador con la ficha provisional. Con el
freno medido, ninguna combinación arregla las llegadas cuesta abajo (ADR 0018)."""
SUBIR = 1.08
BAJAR = 0.97
SOLTAR = 0.7
"""Por debajo de esta parte de la muesca más suave, al neutro. El árbitro suelta mucho más tarde, ya
despacio, y en subida el tren se paraba hasta 4 m antes del punto."""
SESGO_POR_S = 1.0
"""INFERENCE: qué parte de la diferencia se aprende por segundo."""
SESGO_MAX_MS2 = 0.4
"""INFERENCE: una cuesta del 3 % son 0,3."""
FUERZA_MIN_MS2 = 0.05
CERCA_S = 3.0
"""A menos de esto de un cartel no se espera: lo necesario crece más deprisa que el freno."""
LLEGANDO_MS = 1.0
"""Más despacio ni se espera ni se suelta: el freno tarda en entrar y el tren se pasaba."""


def acotar(sesgo: float) -> float:
    return min(max(sesgo, -SESGO_MAX_MS2), SESGO_MAX_MS2)


def aprender(sesgo: float, medida_ms2: float, nominal_ms2: float, dt: float) -> float:
    """El sesgo tras un ciclo con la palanca quieta en una muesca que da ``nominal_ms2``."""
    return acotar(sesgo + min(SESGO_POR_S * dt, 1.0) * (medida_ms2 - nominal_ms2 - sesgo))


def elegir(
    a_ms2: float,
    fuerzas: Sequence[float],
    sesgo: float,
    actual: int,
    espera: bool,
    suelta: bool = True,
) -> int:
    """La muesca (1 = la más suave; 0 = neutro) para ``a_ms2``, estando en ``actual``.

    ``fuerzas``: lo que da cada una en llano, de menos a más. ``espera``: hay un punto donde llegar.
    ``suelta``: al neutro si sobra mucho freno.
    """
    reales = [max(f + sesgo, FUERZA_MIN_MS2) for f in fuerzas]
    if actual <= 0 and espera and a_ms2 < ESPERAR * reales[0]:
        return 0
    if actual > 0 and espera and suelta and a_ms2 < SOLTAR * reales[0]:
        return 0
    holgura = SUBIR if espera else 1.0
    basta = next((i for i, f in enumerate(reales, 1) if a_ms2 <= f * holgura), len(reales))
    if basta >= actual:
        return basta
    # Para bajar tiene que sobrar: si no, se alternaría entre dos muescas.
    return next((i for i in range(basta, actual) if a_ms2 <= BAJAR * reales[i - 1]), actual)
