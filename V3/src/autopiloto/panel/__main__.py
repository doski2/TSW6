"""Demo del panel sin juego: el simulador conduce la M3A y el panel lo enseña en vivo.

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.panel                # abre http://localhost:8765/
    .venv/Scripts/python -m autopiloto.panel --rapido 4     # cuatro veces más deprisa
    .venv/Scripts/python -m autopiloto.panel --jugador      # el jugador toma la palanca (paso 4)

Una llegada: en marcha a 50 mph, dos carteles seguidos (35 y 20 mph) y una parada; se repite
hasta Ctrl+C. Es lo mismo que verás con ``agente --panel`` en el juego, pero con datos del
simulador. La comparación entre sesiones sí es de verdad: la de los logs de
``trenes/m3a_mnr/logs/`` (``--logs`` para otra).
"""

import argparse
import time
import webbrowser
from datetime import datetime
from pathlib import Path

from autopiloto.adaptadores.ficheros.conduccion import MemoriaConduccion, observar
from autopiloto.config.carga import cargar
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.config.muescas import cargar_muescas
from autopiloto.herramientas.consola import salida_utf8
from autopiloto.montaje import montar
from autopiloto.nucleo.traza import Traza
from autopiloto.panel.estado import EstadoPanel
from autopiloto.panel.servidor import PUERTO, Servidor
from autopiloto.simulador.bucle import DT_S, simular
from autopiloto.simulador.escenario import Escenario, Parada
from autopiloto.simulador.tren import FisicaSim

TREN = "m3a_mnr"


def escenario(jugador: bool) -> Escenario:
    return Escenario(
        "demo",
        22.35,
        ((0.0, 22.35), (900.0, 15.65), (1080.0, 8.94), (1400.0, 15.65)),
        3600.0,
        Parada(2600.0, "Demo (simulador)", embarque_s=15.0),
        jugador=(2420.0, 0.6) if jugador else None,  # para ~5 m pasado y embarca
    )


def main(argv: list[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--puerto", type=int, default=PUERTO)
    ap.add_argument("--rapido", type=float, default=1.0, help="veces el tiempo real")
    ap.add_argument("--jugador", action="store_true", help="el jugador toma la palanca")
    ap.add_argument("--no-abrir", action="store_true", help="no abrir el navegador")
    ap.add_argument("--logs", type=Path, default=RAIZ_V3 / "trenes" / TREN / "logs")
    a = ap.parse_args(argv)

    cfg = cargar(TREN)
    piezas = montar(cfg, cargar_muescas(TREN))
    fisica = FisicaSim.de_config(cfg)
    estado = EstadoPanel()
    servidor = Servidor(estado, a.puerto)
    url = servidor.arrancar()
    print(f"panel en {url} (Ctrl+C para terminar)")
    if not a.no_abrir:
        webbrowser.open(url)

    cabecera = {"tren": TREN, "clase": "simulador", "contrato": "—", "build": "demo"}
    try:
        while True:
            estado.empezar(cabecera, cfg, piezas.campos, "demo: conduce el simulador", a.logs)
            memoria = MemoriaConduccion()

            def al_ciclo(t: Traza) -> None:
                nonlocal memoria
                memoria, lineas = observar(t, datetime.now().strftime("%H:%M:%S"), memoria)
                estado.ciclo(t, lineas, ms=0.0, latido_edad_s=0.0)
                time.sleep(DT_S / a.rapido)

            simular(escenario(a.jugador), piezas, fisica, al_ciclo=al_ciclo)
            time.sleep(3.0)
    except KeyboardInterrupt:
        print("parado con Ctrl+C")
    finally:
        servidor.parar()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
