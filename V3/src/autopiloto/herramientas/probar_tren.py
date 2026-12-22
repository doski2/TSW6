"""Prueba V3 en la ruta: el programa acelera y V3 frena (ADR 0016). Es ``Probar_Tren.bat``.

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.probar_tren                    # en el juego
    .venv/Scripts/python -m autopiloto.herramientas.probar_tren --km 12 --vmax 60
    .venv/Scripts/python -m autopiloto.herramientas.probar_tren --ver m3a_mnr      # qué falta
    .venv/Scripts/python -m autopiloto.herramientas.probar_tren --simular m3a_mnr  # sin juego

**Da tracción**, como ``Medir_Tren.bat``: cuando V3 no frena, el programa acelera hasta el límite.
Cuando V3 frena (carteles, ATC, andenes), manda V3. Un rojo y el final de los km los para el
programa. Las puertas, el Acknowledge y el hombre muerto son tuyos: en los andenes, abre y cierra;
con las puertas cerradas y el embarque hecho, sale solo.

Al acabar enseña **lo comprobado y lo pendiente** con todos los logs del tren. La grabación va a
``trenes/<tren>/logs/probar/``, con el formato del agente: el informe y el replay sirven igual.

Para pararlo: F8 o Ctrl+C (frena hasta parar), o mueve tú la palanca (el tren es tuyo). Si se
cuelga o se cierra la ventana, frena el mod a los 2 segundos.
"""

import argparse
import math
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from autopiloto.adaptadores.ficheros.registro import carpeta_logs
from autopiloto.adaptadores.mod.ficheros import TransporteFicheros, carpeta_por_defecto
from autopiloto.agente.parar import FICHERO, TECLA, Parar
from autopiloto.config.capas import ConfigResuelta
from autopiloto.config.carga import cargar
from autopiloto.config.errores import ErrorDeConfig
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.config.muescas import cargar_muescas
from autopiloto.herramientas.casos import atc_de, casos, ficheros, texto
from autopiloto.herramientas.consola import salida_utf8
from autopiloto.medir.juego_sim import JuegoSim
from autopiloto.medir.palanca import NoSirve
from autopiloto.medir.probar import MODO, ConductorProbar
from autopiloto.medir.programa import Fallo, Medidor, Tren, abrir_registro, tren_de
from autopiloto.montaje import montar
from autopiloto.nucleo.medidas import MPH_A_MS
from autopiloto.nucleo.mundo import EstadoMundo
from autopiloto.simulador.escenario import Escenario, Parada
from autopiloto.simulador.semaforo import Semaforo

KM = 10.0


def carpeta_de(tren: str, raiz: Path = RAIZ_V3, juego: str | None = None) -> Path:
    return carpeta_logs(raiz, tren, juego) / MODO


def config_de(tren: Tren, z: EstadoMundo, raiz: Path = RAIZ_V3) -> ConfigResuelta:
    """La ficha de su formación, como el agente; si no hay una para esos coches, la general."""
    coches = z.medidas.valor("coches")
    if not isinstance(coches, float):
        return tren.cfg
    sesion: dict[str, object] = {"coches": int(coches)}
    if z.medidas.masa_kg is not None:
        sesion["masa_t"] = z.medidas.masa_kg / 1000
    try:
        return cargar(tren.id, sesion=sesion, raiz=raiz)
    except ErrorDeConfig:
        return tren.cfg


def conductor_de(
    tren: Tren, z: EstadoMundo, v_max_ms: float, metros: float, raiz: Path = RAIZ_V3
) -> ConductorProbar:
    cfg = config_de(tren, z, raiz)
    muescas = cargar_muescas(tren.id, raiz)
    rojo = cfg.tiene("frenado.para_en_rojo") and cfg.valor("frenado.para_en_rojo") is True
    return ConductorProbar(
        tren.palanca,
        montar(cfg, muescas),
        muescas,
        cfg.valores,
        a_confort_ms2=cfg.numero("fisica.decel_confort_juego_ms2"),
        a_max_ms2=cfg.numero("fisica.decel_max_servicio_ms2"),
        para_en_rojo=rojo,
        v_max_ms=v_max_ms,
        metros=metros,
    )


def lista(tren: str, raiz: Path = RAIZ_V3, juego: str | None = None) -> str:
    logs = ficheros(carpeta_logs(raiz, tren, juego))
    return texto(casos(logs, *atc_de(tren, raiz)), len(logs))


def conducir(medidor: Medidor, tren: Tren, conductor: ConductorProbar, carpeta: Path) -> str:
    assert medidor.saludo is not None
    registro = abrir_registro(carpeta, tren, medidor.saludo, MODO)
    motivo = ""
    try:
        motivo = medidor.correr(conductor, registro)
    finally:
        registro.conduccion({"tipo": "fin", "motivo": motivo})
        registro.cerrar()
    medidor.contar(f"\nFIN: {motivo}. Recorridos {conductor.recorrido_m / 1000:.1f} km.")
    return registro.nombre


def ruta_simulada(km: float) -> Escenario:
    """Un poco de todo: dos carteles que bajan seguidos, el ATC por debajo del cartel, un rojo que
    se abre y un andén al final."""
    m = km * 1000
    limites = (
        (0.0, 60 * MPH_A_MS),
        (0.2 * m, 45 * MPH_A_MS),
        (0.26 * m, 30 * MPH_A_MS),
        (0.35 * m, 60 * MPH_A_MS),
    )
    atc = ((-1e6, 60 * MPH_A_MS), (0.45 * m, 45 * MPH_A_MS), (0.55 * m, 60 * MPH_A_MS))
    return Escenario(
        "probar",
        0.0,
        limites,
        m,
        parada=Parada(0.85 * m, "Andén simulado", embarque_s=20.0),
        atc=atc,
        semaforo=Semaforo(0.68 * m, espera_s=30.0),
    )


def simular(id_tren: str, v_max_ms: float, km: float, carpeta: Path) -> str:
    """Todo el programa contra el juego simulado."""
    cfg = tren_de(id_tren).cfg
    juego = JuegoSim(
        cfg,
        cargar_muescas(id_tren),
        ruta_simulada(km),
        str(cfg.valor("tren.clase_ue")),
        pendiente=lambda x: 1.2 * math.sin(x / 700),
    )
    medidor = Medidor(
        juego,
        decir=lambda t: print(f"{juego.t:7.1f}  {t}" if not t.startswith(("\n", "F")) else t),
        reloj=lambda: juego.t,
        dormir=lambda _: None,
    )
    tren = medidor.conectar()
    z = medidor.preparar()
    conductor = conductor_de(tren, z, v_max_ms, km * 1000)
    conductor.hora = lambda: f"{int(juego.t // 60):02d}:{juego.t % 60:04.1f}"
    return conducir(medidor, tren, conductor, carpeta)


def _kilometros() -> float:
    print(
        "\nV3 no ve dónde acaba la vía. Deja el tren PARADO, con las puertas cerradas y el\n"
        "inversor adelante. En los andenes, abre y cierra las puertas tú: con el embarque hecho,\n"
        "sale solo."
    )
    while True:
        dicho = input(f"¿Cuántos km de vía libre hay por delante? (Intro = {KM:g}) ").strip()
        try:
            km = float(dicho.replace(",", ".")) if dicho else KM
        except ValueError:
            continue
        if 0 < km < 1000:
            return km


def _pitar() -> None:
    if sys.platform == "win32":
        import winsound

        winsound.Beep(1200, 200)


def en_el_juego(a: argparse.Namespace, v_max_ms: float) -> None:
    parar = Parar(a.carpeta / FICHERO, a.tecla)
    medidor = Medidor(TransporteFicheros(a.carpeta), parar=parar, pitar=_pitar)
    tren = medidor.conectar()
    km = a.km or _kilometros()
    z = medidor.preparar()
    conductor = conductor_de(tren, z, v_max_ms, km * 1000)
    print(
        f"\nTren: {tren.cfg.valor('tren.nombre')}. Frena V3; acelera este programa.\n"
        "Cuando pite, pulsa el Acknowledge o el hombre muerto: si no, el tren frena solo.\n"
        f"Para pararlo: {a.tecla} (frena hasta parar) o mueve tú la palanca.\n"
        "VUELVE AL JUEGO: el tren sale solo en unos segundos.\n"
    )
    assert medidor.saludo is not None
    juego = medidor.saludo.juego
    carpeta = carpeta_de(tren.id, juego=juego)
    nombre = conducir(medidor, tren, conductor, carpeta)
    print(f"\nGuardado en {carpeta / nombre}_*\n\n{lista(tren.id, juego=juego)}")


def main(argv: Sequence[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--km", type=float, help="vía libre por delante; sin ella, lo pregunta")
    ap.add_argument("--vmax", type=float, help="no pasar de estas mph")
    ap.add_argument("--ver", metavar="TREN", help="lo comprobado y lo pendiente, sin juego")
    ap.add_argument("--juego", help="con --ver: el juego (tsw7); sin él, TSW 6")
    ap.add_argument("--simular", metavar="TREN", help="sin juego, con un tren simulado")
    ap.add_argument("--carpeta", type=Path, default=carpeta_por_defecto(), help="la del puente")
    ap.add_argument("--tecla", default=TECLA, help=f"para pararlo (F1–F12 o Pausa; {TECLA})")
    a = ap.parse_args(argv)
    v_max = math.inf if a.vmax is None else a.vmax * MPH_A_MS
    try:
        if a.ver:
            print(lista(a.ver, juego=a.juego))
        elif a.simular:
            with tempfile.TemporaryDirectory() as d:
                simular(a.simular, v_max, a.km or KM, Path(d))
        else:
            en_el_juego(a, v_max)
    except (Fallo, NoSirve, ErrorDeConfig, ValueError) as e:
        print(f"No se puede probar: {e}")
        return 1
    except (KeyboardInterrupt, EOFError):
        print("Parado.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
