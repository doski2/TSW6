"""La capa «defecto»: lo que nadie más define (estructura.md § 5).

Solo valores neutros o preferencias. La física de un tren nunca tiene un valor por defecto: si falta
en sus ficheros, la carga para (regla 7).
"""

from collections.abc import Mapping

DEFECTO: Mapping[str, object] = {
    "fisica": {"factor_freno": 1.0},
    "frenado": {
        "estilo": "normal",
        "margen_parada_m": 1.0,
        "margen_cartel_ms": 0.447,  # 1 mph (V2: llegar al cartel siguiente a su límite − 1 mph)
        "margen_cartel_m": 10.0,
        "margen_zona_ms": 0.22,  # 0,5 mph (V2); el juego penaliza a partir de +1 mph
        "retener_m": 10.0,  # la tolerancia de parada del juego es ±10 m (R-14)
        "para_en_rojo": False,  # 0014: hasta probarlo en el juego
        "margen_senal_m": 20.0,  # usuario (2026-12-20): como en TSC
    },
    "panel": {"puerto": 8765},
}
