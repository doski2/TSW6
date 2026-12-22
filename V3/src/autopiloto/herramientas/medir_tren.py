"""Conduce solo un tren para medirlo: acelera, rueda y frena (ADR 0015). Es ``Medir_Tren.bat``.

Uso, desde V3/::

    .venv/Scripts/python -m autopiloto.herramientas.medir_tren                     # en el juego
    .venv/Scripts/python -m autopiloto.herramientas.medir_tren --km 8 --vmax 60
    .venv/Scripts/python -m autopiloto.herramientas.medir_tren --ver m3a_mnr       # qué le falta
    .venv/Scripts/python -m autopiloto.herramientas.medir_tren --simular m3a_mnr   # sin juego

**Da tracción**: es el único programa de V3 que lo hace. Tú cargas el escenario y dejas el tren
listo, parado, con las puertas cerradas y el inversor adelante; el Acknowledge y el hombre muerto
son tuyos. No para en las estaciones.

Mira qué falta por medir en las sesiones anteriores y hace solo eso. Al acabar enseña los números y
los deja al lado de la grabación, en ``trenes/<tren>/logs/medir/``; en ``fisica.json`` no escribe.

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
from autopiloto.config.errores import ErrorDeConfig
from autopiloto.config.esquemas import RAIZ_V3
from autopiloto.config.muescas import cargar_muescas
from autopiloto.herramientas.consola import salida_utf8
from autopiloto.medir.conductor import Conductor
from autopiloto.medir.juego_sim import JuegoSim
from autopiloto.medir.medidas_texto import texto
from autopiloto.medir.numeros import Viaje, leer, medir, misma_formacion
from autopiloto.medir.palanca import NoSirve, puntos_de_freno
from autopiloto.medir.plan import Prueba, plan_curva, que_falta
from autopiloto.medir.programa import Fallo, Medidor, Tren, abrir_registro, tren_de
from autopiloto.nucleo.medidas import MPH_A_MS
from autopiloto.nucleo.mundo import EstadoMundo
from autopiloto.simulador.escenario import Escenario

KM = 7.0


def carpeta_de(tren: str, juego: str | None = None) -> Path:
    return carpeta_logs(RAIZ_V3, tren, juego) / "medir"


def previas(carpeta: Path) -> list[Viaje]:
    viajes = (leer(f) for f in sorted(carpeta.glob("*_tecnico.jsonl*")))
    return [v for v in viajes if v is not None and v.puntos]


def como_este(viajes: Sequence[Viaje], z: EstadoMundo) -> list[Viaje]:
    """Los del mismo tren de coches: con otro largo u otra carga puede frenar distinto."""
    coches = z.medidas.valor("coches")
    este = Viaje("", (), (), coches if isinstance(coches, float) else None, z.medidas.masa_kg)
    return [v for v in viajes if misma_formacion(v, este)]


def conductor_de(
    tren: Tren, viajes: Sequence[Viaje], v_max_ms: float, metros: float, todo: bool = False
) -> Conductor:
    """El conductor con las pruebas que faltan y lo que ya se sabe del freno."""
    p = tren.palanca
    pruebas = plan_curva(p)
    if not todo:
        pruebas = que_falta(pruebas, [h for v in viajes for h in v.hechas], v_max_ms)
    sabido = puntos_de_freno(tren.cfg)
    if viajes:
        sabido |= {c.posicion: c.minimo for c in medir(viajes, p.neutro, p.seguro).curva}
    return Conductor(p, pruebas, sabido, v_max_ms, metros)


def siguiente(tren: str, faltan: bool) -> str:
    """El paso siguiente: medir → decidir la ficha → probar (0016) → iniciar_v3."""
    if faltan:
        return "Siguiente: ábrelo otra vez y sigue con las que faltan."
    return (
        "Siguiente: decide qué números van a la ficha "
        f"(trenes/{tren}/fisica.json y formaciones.json; no se cambian solos)\n"
        "y después prueba V3 con ellos en una ruta con andenes: Probar_Tren.bat.\n"
        "Para repetir las pruebas, o hacer las de seguridad (F8, mover la palanca, cerrar\n"
        "esta ventana): --todo"
    )


def lista(pruebas: Sequence[Prueba]) -> str:
    return "\n".join(f"  - {p.texto()}" for p in pruebas) or "  nada: ya está todo"


def numeros(tren: Tren, viajes: Sequence[Viaje]) -> str:
    if not viajes:
        return "No hay nada medido."
    m = medir(viajes, tren.palanca.neutro, tren.palanca.seguro)
    return texto(viajes, m, puntos_de_freno(tren.cfg))


def conducir(
    medidor: Medidor, tren: Tren, conductor: Conductor, carpeta: Path, viajes: Sequence[Viaje]
) -> Path:
    """Las pruebas, los números y dónde han quedado."""
    assert medidor.saludo is not None
    registro = abrir_registro(carpeta, tren, medidor.saludo)
    motivo = ""
    try:
        motivo = medidor.correr(conductor, registro)
    finally:
        registro.conduccion({"tipo": "fin", "motivo": motivo, "buenas": len(conductor.buenas)})
        gz = registro.cerrar()
    medidor.contar(
        f"\nFIN: {motivo}. Pruebas buenas: {len(conductor.buenas)} de {conductor.total}."
    )
    if conductor.pruebas:
        medidor.contar(f"Faltan (ábrelo otra vez y sigue):\n{lista(conductor.pruebas)}")
    este = None if gz is None else leer(gz)
    salida = numeros(tren, [*viajes, *([este] if este is not None and este.puntos else [])])
    ruta = carpeta / f"{registro.nombre}_medidas.md"
    ruta.write_text(salida + "\n", encoding="utf-8", newline="\n")
    medidor.contar(f"\n{salida}\n\n{siguiente(tren.id, bool(conductor.pruebas))}")
    return ruta


def simular(id_tren: str, v_max_ms: float, km: float, carpeta: Path) -> Path:
    """Todo el programa contra un tren simulado, como si de él no se supiera nada."""
    cfg = tren_de(id_tren).cfg
    clase = str(cfg.valor("tren.clase_ue"))
    limites = ((0.0, 60 * MPH_A_MS), (km * 500, 80 * MPH_A_MS))
    juego = JuegoSim(
        cfg,
        cargar_muescas(id_tren),
        Escenario("medir", 0.0, limites, km * 1000),
        clase,
        pendiente=lambda x: 0.6 * math.sin(x / 400),
    )
    medidor = Medidor(
        juego,
        decir=lambda t: print(f"{juego.t:7.1f}  {t}" if not t.startswith(("\n", "F")) else t),
        reloj=lambda: juego.t,
        dormir=lambda _: None,
    )
    tren = medidor.conectar()
    medidor.preparar()
    conductor = conductor_de(tren, (), v_max_ms, km * 1000)
    conductor.sabido = {}
    return conducir(medidor, tren, conductor, carpeta, ())


def _kilometros() -> float:
    print(
        "\nV3 no ve dónde acaba la vía, y con este programa NO PARA EN LAS ESTACIONES.\n"
        "Deja el tren PARADO, con las puertas cerradas y el inversor adelante."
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
    assert medidor.saludo is not None
    carpeta = carpeta_de(tren.id, medidor.saludo.juego)
    viajes = como_este(previas(carpeta), z)
    conductor = conductor_de(tren, viajes, v_max_ms, km * 1000, a.todo)
    print(f"\nTren: {tren.cfg.valor('tren.nombre')}. Por medir:\n{lista(conductor.pruebas)}")
    if not conductor.pruebas:
        print(f"\n{numeros(tren, viajes)}\n\n{siguiente(tren.id, False)}")
        return
    print(
        "\nCuando pite, pulsa el Acknowledge o el hombre muerto: si no, el tren frena solo.\n"
        f"Para pararlo: {a.tecla} (frena hasta parar) o mueve tú la palanca.\n"
        "VUELVE AL JUEGO: el tren sale solo en unos segundos.\n"
    )
    print(f"\nGuardado en {conducir(medidor, tren, conductor, carpeta, viajes)}")


def main(argv: Sequence[str] | None = None) -> int:
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--km", type=float, help="vía libre por delante; sin ella, lo pregunta")
    ap.add_argument("--vmax", type=float, help="no pasar de estas mph")
    ap.add_argument("--todo", action="store_true", help="repetir también lo ya medido")
    ap.add_argument("--ver", metavar="TREN", help="qué le falta y lo medido, sin juego")
    ap.add_argument("--juego", help="con --ver: el juego (tsw7); sin él, TSW 6")
    ap.add_argument("--simular", metavar="TREN", help="sin juego, con un tren simulado")
    ap.add_argument("--carpeta", type=Path, default=carpeta_por_defecto(), help="la del puente")
    ap.add_argument("--tecla", default=TECLA, help=f"para pararlo (F1–F12 o Pausa; {TECLA})")
    a = ap.parse_args(argv)
    v_max = math.inf if a.vmax is None else a.vmax * MPH_A_MS
    try:
        if a.ver:
            tren = tren_de(a.ver)
            viajes = previas(carpeta_de(tren.id, a.juego))
            viajes = [v for v in viajes if misma_formacion(v, viajes[-1])]
            c = conductor_de(tren, viajes, v_max, math.inf, a.todo)
            print(f"{tren.cfg.valor('tren.nombre')}. Por medir:\n{lista(c.pruebas)}\n")
            print(numeros(tren, viajes))
        elif a.simular:
            with tempfile.TemporaryDirectory() as d:
                simular(a.simular, v_max, a.km or 30.0, Path(d))
        else:
            en_el_juego(a, v_max)
    except (Fallo, NoSirve, ErrorDeConfig, ValueError) as e:
        print(f"No se puede medir: {e}")
        return 1
    except (KeyboardInterrupt, EOFError):
        print("Parado.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
