"""El agente en vivo: sin ``--mandar`` solo mira (Fase 5, paso 1); con ``--mandar`` frena (paso 3).

Uso, desde V3/, con el juego abierto, ``TSW6Bridge`` activo (``-Modo puente``) y el tren cargado::

    .venv/Scripts/python -m autopiloto.agente              # solo mira, hasta Ctrl+C
    .venv/Scripts/python -m autopiloto.agente --segundos 600
    .venv/Scripts/python -m autopiloto.agente --mandar     # manda el freno

Con ``--mandar``, **F8** (aunque el juego tenga el foco) suelta la palanca: se queda donde está,
vuelve a ser tuya y el agente sigue solo mirando; **otra F8 le devuelve el mando**. Un fichero
``PARAR`` en la carpeta del puente o Ctrl+C también sueltan, sin vuelta. También suelta si
una orden no se confirma y al terminar.

En la consola sale una línea por segundo y los eventos; en ``trenes/<tren>/logs/`` quedan el log de
conducción y el técnico (comprimido al terminar). El **panel** (solo lectura) está en
http://localhost:8765/: ábrelo en la segunda pantalla. ``--panel-red`` para verlo desde el móvil;
``--sin-panel`` para no arrancarlo. Si el puerto está ocupado, el agente sigue sin panel.
"""

import argparse
from pathlib import Path

from autopiloto.adaptadores.ficheros.registro import comprimir_pendientes, pendientes
from autopiloto.adaptadores.mod.ficheros import TransporteFicheros, carpeta_por_defecto
from autopiloto.agente.parar import FICHERO, TECLA, Parar
from autopiloto.agente.vivo import Agente
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.herramientas.consola import salida_utf8
from autopiloto.panel.estado import EstadoPanel
from autopiloto.panel.servidor import PUERTO, Servidor


def recoger_logs(carpeta: Path) -> None:
    """Comprime lo que quedó de cerrar la ventana de golpe. Tarda: antes de conducir."""
    rutas = pendientes(carpeta)
    if not rutas:
        return
    print(f"comprimiendo {len(rutas)} log(s) de otra vez, que no se cerraron con Ctrl+C…")
    _, fallidos = comprimir_pendientes(rutas)
    for f in fallidos:
        print(f"AVISO: no se ha podido comprimir {f.name}; sigue como estaba")


def main(argv: list[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--carpeta", type=Path, default=carpeta_por_defecto(), help="la del puente")
    ap.add_argument("--segundos", type=float, default=None, help="sin esto, hasta Ctrl+C")
    ap.add_argument("--logs", type=Path, default=None, help="por defecto, trenes/<tren>/logs/")
    ap.add_argument("--mandar", action="store_true", help="manda el freno (paso 3)")
    ap.add_argument("--tecla", default=TECLA, help=f"para soltar (F1–F12 o Pausa; {TECLA})")
    ap.add_argument("--panel", type=int, default=PUERTO, metavar="PUERTO", help=f"({PUERTO})")
    ap.add_argument("--sin-panel", action="store_true", help="no arrancar el panel")
    ap.add_argument("--panel-red", action="store_true", help="panel visible en la red local")
    a = ap.parse_args(argv)
    try:
        parar = Parar(a.carpeta / FICHERO, a.tecla)
    except ValueError as e:
        ap.error(str(e))
    transporte = TransporteFicheros(a.carpeta)
    if transporte.otro_manda():
        print("Ya hay otro programa mandando (otro agente, o Medir_Tren): ciérralo antes.")
        return 1
    recoger_logs(a.logs or RAIZ_V3 / "trenes")
    panel, servidor = None, None
    if not a.sin_panel:
        panel = EstadoPanel()
        servidor = Servidor(panel, a.panel, red=a.panel_red)
        try:
            print(f"panel en {servidor.arrancar()}")
        except OSError as e:
            print(f"AVISO: el panel no arranca ({e}); el agente sigue sin panel")
            panel, servidor = None, None
    agente = Agente(transporte, logs=a.logs, mandar=a.mandar, parar=parar, panel=panel)
    print(f"esperando al mod en {a.carpeta}… (Ctrl+C para terminar)")
    if a.mandar:
        tecla = f"{a.tecla} (otra vez: vuelve a mandar), " if parar.con_tecla else ""
        print(f"MANDA EL FRENO. Para soltar: {tecla}fichero {parar.fichero} o Ctrl+C")
    try:
        agente.correr(a.segundos)
    finally:
        if servidor is not None:
            servidor.parar()
    return 1 if agente.errores else 0


if __name__ == "__main__":
    raise SystemExit(main())
