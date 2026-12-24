"""ADR 0016: probar la ruta con V3 frenando, y la lista de lo comprobado y lo pendiente."""

import dataclasses
import gzip
import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from autopiloto.adaptadores.ficheros.sesion import leer
from autopiloto.agente.parar import Peticion
from autopiloto.agente.replay import repetir
from autopiloto.config.muescas import cargar_muescas
from autopiloto.herramientas import probar_tren
from autopiloto.herramientas.casos import Caso, casos, ficheros, texto
from autopiloto.medir.conductor import Fase
from autopiloto.medir.juego_sim import JuegoSim
from autopiloto.medir.probar import ConductorProbar
from autopiloto.medir.programa import Medidor, tren_de
from autopiloto.nucleo.medidas import MPH_A_MS
from autopiloto.simulador.escenario import Escenario

TREN = "m3a_mnr"


def _probar(
    tmp_path: Path, ruta: Escenario, km: float, sin_v3: bool = False, id_tren: str = TREN
) -> tuple[JuegoSim, ConductorProbar, list[str]]:
    cfg = tren_de(id_tren).cfg
    juego = JuegoSim(
        cfg,
        cargar_muescas(id_tren),
        ruta,
        str(cfg.valor("tren.clase_ue")),
        pendiente=lambda x: 1.2 * math.sin(x / 700),
        pide_neutro=True,
    )
    dicho: list[str] = []
    medidor = Medidor(juego, decir=dicho.append, reloj=lambda: juego.t, dormir=lambda _: None)
    tren = medidor.conectar()
    z = medidor.preparar()
    c = probar_tren.conductor_de(tren, z, math.inf, km * 1000)
    if sin_v3:  # V3 no ve nada que frenar: solo queda la red de seguridad
        c.piezas = dataclasses.replace(c.piezas, politicas=())
    probar_tren.conducir(medidor, tren, c, tmp_path)
    return juego, c, dicho


@pytest.fixture(scope="module")
def ruta(
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[JuegoSim, ConductorProbar, list[str], Path]:
    carpeta = tmp_path_factory.mktemp("probar")
    juego, c, dicho = _probar(carpeta, probar_tren.ruta_simulada(5.0), 5.0)
    return juego, c, dicho, carpeta


def test_recorre_la_ruta_y_acaba_antes_de_los_km(
    ruta: tuple[JuegoSim, ConductorProbar, list[str], Path],
) -> None:
    juego, c, dicho, _ = ruta
    assert c.motivo == "se acaban los 5 km que me diste"
    assert juego.tren.x_m < 5000 - 150 and juego.tren.v_ms == 0.0
    assert juego.rechazadas == 0
    assert not juego.semaforo.rebasado
    assert juego.semaforo.parado_a_m is not None and 20 < juego.semaforo.parado_a_m < 100
    assert juego.puertas_abiertas == 1
    assert any("cierra las puertas" in x for x in dicho)
    v_max = max(v for _, v, _ in juego.historia)
    assert v_max <= 60 * MPH_A_MS  # nunca pasa del límite más alto de la ruta


def test_la_lista_de_casos_sale_del_log_de_probar(
    ruta: tuple[JuegoSim, ConductorProbar, list[str], Path],
) -> None:
    *_, carpeta = ruta
    logs = sorted(carpeta.glob("*_conduccion.jsonl"))
    assert len(logs) == 1
    lista = {x.nombre: x for x in casos(logs)}
    for nombre in (
        "Parada en andén",
        "Cartel que baja",
        "Dos carteles seguidos que bajan",
        "Probar: el programa para ante un rojo y sigue",
    ):
        assert lista[nombre].estado == "BIEN", lista[nombre].texto()
    assert lista["Vigilante del mod"].estado == "FALTA"
    assert all(x.estado != "MAL" for x in lista.values()), texto(list(lista.values()), 1)


def test_el_log_de_probar_se_repite_igual(
    ruta: tuple[JuegoSim, ConductorProbar, list[str], Path],
) -> None:
    *_, carpeta = ruta
    sesion = leer(next(carpeta.glob("*_conduccion.jsonl")))
    assert sesion.cabecera["modo_agente"] == "probar"
    r = repetir(sesion)
    assert r.igual and r.ciclos > 1000


def test_la_m7a_sale_porque_pasa_por_neutro(tmp_path: Path) -> None:
    """Logs del 2026-12-22: del freno a la tracción de un salto, el motor se quedaba a cero."""
    juego, c, dicho = _probar(tmp_path, probar_tren.ruta_simulada(3.0), 3.0, id_tren="m7a_mnr")
    assert "salgo" in dicho and juego.tren.x_m > 1000, c.motivo
    primera = next(i for i, (_, _, p) in enumerate(juego.historia) if p > c.palanca.neutro)
    antes = [p for _, _, p in juego.historia[:primera]]
    assert antes[-1] == c.palanca.neutro
    assert max(v for _, v, _ in juego.historia[:primera]) == 0.0  # no se mueve mientras


def test_sin_saber_de_las_puertas_no_sale(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """TSW 7, 2026-12-22: el juego no daba ``puertas_lado`` y contaba como cerradas."""
    monkeypatch.setattr("autopiloto.medir.probar.PUERTAS", "no_existe")
    cfg = tren_de(TREN).cfg
    clase = str(cfg.valor("tren.clase_ue"))
    juego = JuegoSim(cfg, cargar_muescas(TREN), probar_tren.ruta_simulada(3.0), clase)
    dicho: list[str] = []

    def parar() -> Peticion | None:
        return Peticion("basta", False) if juego.t > 60 else None

    medidor = Medidor(
        juego, decir=dicho.append, parar=parar, reloj=lambda: juego.t, dormir=lambda _: None
    )
    tren = medidor.conectar()
    c = probar_tren.conductor_de(tren, medidor.preparar(), math.inf, 3000)
    probar_tren.conducir(medidor, tren, c, tmp_path)
    assert juego.tren.x_m == 0.0 and "salgo" not in dicho
    assert any("no sé si las puertas" in x for x in dicho)


def test_si_v3_no_frena_salta_la_red(tmp_path: Path) -> None:
    ruta = probar_tren.ruta_simulada(5.0)
    juego, c, dicho = _probar(tmp_path, dataclasses.replace(ruta, semaforo=None), 5.0, True)
    assert c.fase is Fase.FIN and c.motivo.startswith("V3 frena tarde para el cartel")
    assert any(x.startswith("paro: V3 frena tarde") for x in dicho)
    exceso = max(
        v - ruta.limite(x) for (_, v, _), x in zip(juego.historia, _xs(juego), strict=True)
    )
    assert exceso < 5 * MPH_A_MS  # el freno máximo llega casi a tiempo


def _xs(juego: JuegoSim) -> list[float]:
    """La posición de cada ciclo, sacada de la velocidad (la historia no la guarda)."""
    x, t0, salida = 0.0, 0.0, list[float]()
    for t, v, _ in juego.historia:
        x += v * (t - t0)
        t0 = t
        salida.append(x)
    return salida


# ---------------------------------------------------------------- la lista, con logs inventados


def _log(carpeta: Path, nombre: str, modo: str, lineas: Sequence[Mapping[str, object]]) -> Path:
    f = carpeta / f"{nombre}_conduccion.jsonl"
    todas: list[Mapping[str, object]] = [{"tipo": "cabecera", "modo_agente": modo}, *lineas]
    f.write_text("\n".join(json.dumps(x) for x in todas) + "\n{cortada", "utf-8")
    return f


def _estado(t: float, v_mph: float, lim_mph: float, **mas: object) -> Mapping[str, object]:
    return {
        "tipo": "estado",
        "t_s": t,
        "hora": f"t{t:g}",
        "v_ms": v_mph * MPH_A_MS,
        "limite_ms": lim_mph * MPH_A_MS,
        **mas,
    }


def test_casos_con_v3_al_mando_y_sin_el(tmp_path: Path) -> None:
    manda = {"tipo": "evento", "evento": "manda", "t_s": 0}
    toma = {"tipo": "evento", "evento": "jugador", "cambio": "toma", "t_s": 5}
    parada = {"tipo": "evento", "evento": "parada", "t_s": 30, "error_m": -0.6, "hora": "h"}
    mala = {"tipo": "evento", "evento": "parada", "t_s": 200, "error_m": 3.5, "hora": "h2"}
    frena = {"tipo": "evento", "evento": "modo", "modo": "parado", "t_s": 199}
    libre = {"tipo": "evento", "evento": "modo", "modo": "libre", "t_s": 199}
    _log(tmp_path, "1", "mirar", [frena, parada])  # solo mirando: no cuenta
    _log(tmp_path, "2", "mandar", [manda, toma, frena, parada])  # el jugador tocó la palanca
    _log(tmp_path, "3", "mandar", [manda, frena, mala])
    _log(tmp_path, "4", "mandar", [manda, libre, parada])  # V3 no frenaba: la paró el jugador
    lista = {x.nombre: x for x in casos(ficheros(tmp_path))}
    assert lista["Parada en andén"].estado == "MAL"
    assert lista["Parada en andén"].mal == ["3 h2: 3.5 m pasado"]
    assert lista["Parada en andén"].bien == []


def test_cartel_que_baja_y_dos_seguidos(tmp_path: Path) -> None:
    lineas: list[Mapping[str, object]] = [{"tipo": "evento", "evento": "manda", "t_s": 0}]
    lineas += [_estado(t, 58, 60) for t in range(0, 20)]
    lineas += [_estado(20, 44.6, 45), _estado(21, 44, 45)]  # entra bien
    lineas += [_estado(60, 32, 30)]  # 40 s después: se pasa 2 mph
    _log(tmp_path, "s", "mandar", lineas)
    lista = {x.nombre: x for x in casos(ficheros(tmp_path))}
    assert lista["Cartel que baja"].bien and lista["Cartel que baja"].mal
    assert lista["Dos carteles seguidos que bajan"].estado == "MAL"
    assert lista["Frenada desde más de 50 mph"].estado == "BIEN"


def test_atc_mantener_y_corregir(tmp_path: Path) -> None:
    atc = {"objetivo": "atc", "modo": "frenar"}
    lineas: list[Mapping[str, object]] = [{"tipo": "evento", "evento": "manda", "t_s": 0}]
    lineas += [_estado(t, 45.6, 60, v_obj_ms=45 * MPH_A_MS, **atc) for t in range(3)]
    lineas += [_estado(4, 44, 60)]
    # La cabina baja a 30: apunta a 28 y tiene 8 s para quedar a menos de 31 mph.
    lineas += [_estado(10 + t, 45 - 2.5 * t, 60, v_obj_ms=28 * MPH_A_MS, **atc) for t in range(9)]
    lineas += [_estado(30, 29, 60)]
    _log(tmp_path, "s", "mandar", lineas)
    lista = {x.nombre: x for x in casos(ficheros(tmp_path))}
    assert lista["ATC: mantener lo que pide la cabina"].estado == "BIEN"
    corregir = lista["ATC: la cabina baja de golpe (corregir)"]
    assert corregir.estado == "BIEN" and "en 6 s" in corregir.bien[0]


@pytest.mark.parametrize(
    ("t", "v_mph", "estado"),
    [(6.1, 14.6, "BIEN"), (6.1, 16.6, "MAL"), (9.0, 14.6, "MAL")],
    ids=["llega al soltar", "suelta sin llegar", "se ve tarde"],
)
def test_atc_la_llegada_se_ve_al_soltar(
    tmp_path: Path, t: float, v_mph: float, estado: str
) -> None:
    """M7A, 2026-12-22 23:22: de 30 a 15 mph en 6 s, y la lista decía «sin llegar»."""
    atc = {"objetivo": "atc", "modo": "frenar", "v_obj_ms": 13 * MPH_A_MS}
    lineas: list[Mapping[str, object]] = [{"tipo": "evento", "evento": "manda", "t_s": 0}]
    bajando = (30.0, 28.5, 25.1, 21.0, 18.8, 16.6)
    lineas += [_estado(i, w, 60, **atc) for i, w in enumerate(bajando)]
    lineas += [_estado(t, v_mph, 60)]
    _log(tmp_path, "s", "mandar", lineas)
    lista = {x.nombre: x for x in casos(ficheros(tmp_path))}
    assert lista["ATC: la cabina baja de golpe (corregir)"].estado == estado


@pytest.mark.parametrize("donde", ["conduccion", "tecnico", "tecnico.gz"])
@pytest.mark.parametrize(
    ("ahora_mph", "t", "estado"),
    [(90, 3.0, "FALTA"), (45, 3.0, "MAL"), (90, 9.0, "MAL")],
    ids=["retira la orden", "la sigue pidiendo", "la retira fuera de plazo"],
)
def test_atc_que_retira_la_orden_no_es_un_fallo(
    tmp_path: Path, donde: str, ahora_mph: float, t: float, estado: str
) -> None:
    """M7A, 2026-12-23 20:30: de 66 a 45 mph, y a los 3 s la cabina vuelve a 90."""
    atc = {"objetivo": "atc", "modo": "frenar", "v_obj_ms": 43 * MPH_A_MS}
    pide = ahora_mph * MPH_A_MS
    lineas: list[Mapping[str, object]] = [{"tipo": "evento", "evento": "manda", "t_s": 0}]
    lineas += [_estado(i, w, 75, **atc) for i, w in enumerate((66.1, 64.2, 61.1))]
    mas = {"atc_limite_ms": pide} if donde == "conduccion" else {}
    lineas += [_estado(t, 57.7, 75, objetivo="anden", modo="frenar", seq=90, **mas)]
    _log(tmp_path, "s", "mandar", lineas)
    ciclos = [
        {"tipo": "ciclo", "seq": n, "mundo": {"atc": {"limite_ms": x}}}
        for n, x in ((9, 45 * MPH_A_MS), (90, pide))
    ]
    texto = "\n".join(json.dumps(c, separators=(",", ":")) for c in ciclos)
    if donde == "tecnico":
        (tmp_path / "s_tecnico.jsonl").write_text(texto, "utf-8")
    elif donde == "tecnico.gz":
        (tmp_path / "s_tecnico.jsonl.gz").write_bytes(gzip.compress(texto.encode()))
    lista = {x.nombre: x for x in casos(ficheros(tmp_path))}
    assert lista["ATC: la cabina baja de golpe (corregir)"].estado == estado


def test_seguridad_sale_de_medir_y_probar(tmp_path: Path) -> None:
    def dicho(x: str) -> Mapping[str, object]:
        return {"tipo": "texto", "texto": x}

    _log(tmp_path, "m", "medir", [dicho("paro: parado por ti (F8)")])
    parado = dicho("has movido tú la palanca (a 0.30): el tren es tuyo")
    tirando = dicho("has movido tú la palanca (a 0.50, con tracción): el tren es tuyo")
    _log(tmp_path, "p", "probar", [parado])
    lista = {x.nombre: x for x in casos(ficheros(tmp_path))}
    assert lista["Mover la palanca con tracción (medir o probar)"].estado == "FALTA"
    _log(tmp_path, "p", "probar", [tirando])
    lista = {x.nombre: x for x in casos(ficheros(tmp_path))}
    assert lista["F8 con tracción (medir o probar)"].estado == "BIEN"
    assert lista["Mover la palanca con tracción (medir o probar)"].estado == "BIEN"
    assert lista["Vigilante del mod"].estado == "FALTA"


def test_texto_de_un_caso() -> None:
    assert Caso("X").texto() == "FALTA  X"
    assert Caso("X", ["a"], ["b"]).texto() == "MAL    X: 1 mal (y 1 bien); la última, b"
