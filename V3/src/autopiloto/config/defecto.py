"""La capa «defecto»: lo que nadie más define (estructura.md § 5).

Solo valores neutros o preferencias. La física de un tren nunca tiene un valor por defecto: si falta
en sus ficheros, la carga para (regla 7).
"""

from collections.abc import Mapping

DEFECTO: Mapping[str, object] = {
    "fisica": {"factor_freno": 1.0},
    "frenado": {"estilo": "normal", "margen_parada_m": 1.0},
    "panel": {"puerto": 8765},
}
