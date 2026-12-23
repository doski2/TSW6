"""El programa que mide un tren conduciéndolo (ADR 0015), contra un juego simulado."""

import gzip
import math
from collections.abc import Callable
from functools import cache
from pathlib import Path

import pytest

from autopiloto.adaptadores.mod import ficheros
from autopiloto.adaptadores.mod.contrato import Ciclo, MandoCompleto, config_para, tiene_vigilante
from autopiloto.adaptadores.mod.ficheros import TransporteFicheros
from autopiloto.agente.parar import Peticion
from autopiloto.config.carga import cargar
from autopiloto.config.muescas import Muescas, cargar_muescas
from autopiloto.herramientas.medir_tren import conducir, conductor_de, main, previas, siguiente
from autopiloto.medir.conductor import Conductor, Fase, PorNeutro, Tramo, Visto, cabe
from autopiloto.medir.juego_sim import LARGO_M, JuegoSim
from autopiloto.medir.numeros import Medicion, Viaje, medir, misma_formacion
from autopiloto.medir.palanca import NoSirve, Palanca, palanca_de
from autopiloto.medir.plan import Hecha, plan_curva, que_falta
from autopiloto.medir.programa import Fallo, Medidor, abrir_registro, tren_de
from autopiloto.nucleo.medidas import MPH_A_MS
from autopiloto.simulador.escenario import Escenario
from autopiloto.simulador.semaforo import Semaforo

CLASE = "RVM_NYH_MNR_M3a-A_C"
CFG = cargar("m3a_mnr")
MUESCAS = cargar_muescas("m3a_mnr")
M3A = Palanca("MasterController", 0.72, (0.27, 0.32, 0.45, 0.59, 0.64), (0.85, 0.9, 0.95, 1.0))


def _ruta(
    *limites: tuple[float, float], km: float = 40.0, semaforo: Semaforo | None = None
) -> Escenario:
    en_ms = tuple((x, mph * MPH_A_MS) for x, mph in (limites or ((0.0, 60.0),)))
    return Escenario("medir", 0.0, en_ms, km * 1000, semaforo=semaforo)


class Prueba:
    """Una sesión entera del programa con un ``JuegoSim``."""

    def __init__(
        self,
        juego: JuegoSim,
        carpeta: Path,
        km: float = 40.0,
        pruebas: int | None = None,
        parar: Callable[[], Peticion | None] = lambda: None,
        sin_saber: bool = True,
        anteriores: tuple[Viaje, ...] = (),
    ) -> None:
        self.juego, self.dichos, self.pitidos = juego, list[str](), 0
        self.medidor = Medidor(
            juego,
            decir=self.dichos.append,
            parar=parar,
            pitar=self._pitar,
            reloj=lambda: juego.t,
            dormir=lambda _: None,
        )
        tren = self.medidor.conectar()
        self.medidor.preparar()
        self.conductor = conductor_de(tren, anteriores, math.inf, km * 1000)
        if sin_saber:
            self.conductor.sabido = {}
        if pruebas is not None:
            del self.conductor.pruebas[pruebas:]
        self.carpeta = carpeta
        self.tren = tren
        self.anteriores = anteriores

    def _pitar(self) -> None:
        self.pitidos += 1

    def correr(self) -> str:
        conducir(self.medidor, self.tren, self.conductor, self.carpeta, self.anteriores)
        return self.medidor.motivo

    def v_max(self) -> float:
        return max(v for _, v, _ in self.juego.historia)


def _juego(ruta: Escenario | None = None, **extra: object) -> JuegoSim:
    return JuegoSim(CFG, MUESCAS, ruta or _ruta(), CLASE, **extra)  # type: ignore[arg-type]


# ---------------------------------------------------------------- palanca y plan


def _sin_puntos(_: object) -> dict[float, float]:
    return {}


def _sin_esperar(_: float) -> None:
    return None


def test_palanca_de_la_m3a() -> None:
    assert palanca_de(CFG, MUESCAS) == M3A
    assert M3A.seguro == 0.27 and M3A.tope == 1.0  # nunca la emergencia (0,0)


def test_palanca_sin_fisica_reparte_la_zona(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("autopiloto.medir.palanca.puntos_de_freno", _sin_puntos)
    assert palanca_de(CFG, MUESCAS).frenos == (0.27, 0.39, 0.51, 0.63)


def test_la_zona_continua_de_traccion_da_varias_posiciones() -> None:
    """M7A: tracción continua de 0,6 a 1; si solo diera el tope, nunca iría suave."""
    p = tren_de("m7a_mnr").palanca
    assert p.tracciones == (0.73, 0.87, 1.0)
    assert p.frenos == (0.1, 0.2, 0.3, 0.4)
    assert p.tope == 1.0


def test_un_tren_con_la_traccion_en_otra_palanca_no_sirve() -> None:
    solo_freno = Muescas(tuple(m for m in MUESCAS["MasterController"].lista if m.maximo <= 0.72))
    with pytest.raises(NoSirve, match="no tiene tracción"):
        palanca_de(CFG, {"MasterController": solo_freno})


def test_el_plan_empieza_despacio_y_con_el_freno_maximo() -> None:
    plan = plan_curva(M3A)
    assert plan[0].freno == 0.27 and plan[0].v_ms == min(p.v_ms for p in plan)
    assert len(plan) == 15 and {p.traccion for p in plan} == {0, 1, 2, 3}
    for f in M3A.frenos:
        assert sum(p.freno == f for p in plan) == 3


def test_que_falta_no_cuenta_dos_veces_la_misma_frenada() -> None:
    plan = plan_curva(M3A)
    assert len(que_falta(plan, [Hecha(0.32, 26.0)], math.inf)) == 14
    hechas = [Hecha(0.32, 26.0), Hecha(0.32, 17.0), Hecha(0.32, 8.9)]
    assert not any(p.freno == 0.32 for p in que_falta(plan, hechas, math.inf))
    # La de soltar a mitad solo la cubre otra en la que se soltó.
    assert any(p.suelta and p.freno == 0.27 for p in que_falta(plan, [Hecha(0.27, 18.0)], math.inf))


def test_una_frenada_desde_40_no_cuenta_como_deprisa() -> None:
    # Las velocidades de la primera sesión en el juego (20261220T183606Z).
    media = [Hecha(0.27, 17.56, True), Hecha(0.32, 18.52), Hecha(0.45, 17.72, True)]
    media += [Hecha(0.59, 17.47), Hecha(0.64, 17.71)]
    falta = que_falta(plan_curva(M3A), [Hecha(f, 9.0) for f in M3A.frenos] + media, math.inf)
    assert [p.freno for p in falta] == list(M3A.frenos)
    assert all(math.isinf(p.v_ms) for p in falta)


# ---------------------------------------------------------------- la sesión entera


@cache
def _medida(carpeta: Path) -> tuple[Prueba, Viaje, Medicion]:
    p = Prueba(_juego(pendiente=lambda x: 0.6 * math.sin(x / 400)), carpeta)  # type: ignore[arg-type]
    assert p.correr() == "no quedan pruebas"
    viaje = previas(carpeta)[-1]
    return p, viaje, medir([viaje], 0.72, 0.27)


@pytest.fixture
def medida(tmp_path_factory: pytest.TempPathFactory) -> tuple[Prueba, Viaje, Medicion]:
    return _medida(tmp_path_factory.getbasetemp() / "medir_entera")


def test_hace_todas_las_pruebas_y_deja_el_tren_parado_y_frenado(
    medida: tuple[Prueba, Viaje, Medicion],
) -> None:
    p, viaje, _ = medida
    assert len(p.conductor.buenas) == 15 == len(viaje.hechas)
    _, v, palanca = p.juego.historia[-1]
    assert v == 0.0 and palanca == 0.27
    assert p.juego.rechazadas == 0
    assert {x for _, _, x in p.juego.historia} <= {*M3A.frenos, 0.72, *M3A.tracciones}


def test_saca_los_numeros_que_el_simulador_lleva_dentro(
    medida: tuple[Prueba, Viaje, Medicion],
) -> None:
    _, _, m = medida
    ficha = {0.64: 0.33, 0.59: 0.40, 0.45: 0.66, 0.32: 0.87, 0.27: 0.91}
    assert [c.posicion for c in m.curva] == sorted(ficha)
    for c in m.curva:
        assert c.decel_ms2 == pytest.approx(ficha[c.posicion], rel=0.02)
        assert c.frenadas >= 2
        assert c.baja_ms2 is not None
        assert c.baja_ms2 / c.decel_ms2 == pytest.approx(1.15, abs=0.04)
    assert m.deriva is not None and m.apretar is not None and m.soltar is not None
    assert m.deriva.k == pytest.approx(9.8, abs=0.4)
    assert (m.apretar.muerto_s, m.apretar.tau_s) == pytest.approx((0.55, 0.9), abs=0.12)
    assert (m.soltar.muerto_s, m.soltar.tau_s) == pytest.approx((0.1, 1.5), abs=0.2)
    assert m.traccion[1.0][5] == pytest.approx(0.8, abs=0.05)


@pytest.mark.parametrize("id_tren", ["m3a_mnr", "m7a_mnr", "class_323"])
def test_pasa_una_vez_por_neutro_antes_de_dar_traccion(tmp_path: Path, id_tren: str) -> None:
    """M7A, 2026-12-22: sin eso, recién cargado el escenario, el motor se queda a cero."""
    cfg = tren_de(id_tren).cfg
    clase = str(cfg.valor("tren.clase_ue"))
    juego = JuegoSim(cfg, cargar_muescas(id_tren), _ruta(), clase, pide_neutro=True)
    p = Prueba(juego, tmp_path, pruebas=2)
    p.correr()
    assert len(p.conductor.buenas) == 2
    neutro = p.tren.palanca.neutro
    lado = [(x > neutro) - (x < neutro) for _, _, x in juego.historia]
    primera = lado.index(1)
    assert 0.8 <= lado[:primera].count(0) * 0.1 <= 1.5  # y parado, solo esta vez
    parado = [s for (_, v, _), s in zip(juego.historia, lado, strict=True) if v == 0.0]
    assert parado.count(0) <= 15


def test_si_quitan_la_palanca_del_neutro_vuelve_a_contar() -> None:
    n = PorNeutro()
    assert not n.sigue(0.0)
    n.empieza(1.0)
    assert n.sigue(1.5) and n.sigue(4.0) and n.sigue(4.4)
    assert n.sigue(4.8) and not n.sigue(5.1) and n.hecho
    assert not n.sigue(9.0)


def test_no_escribe_en_el_tren_y_deja_la_propuesta_al_lado(
    medida: tuple[Prueba, Viaje, Medicion],
) -> None:
    p, _, _ = medida
    texto = next(p.carpeta.glob("*_medidas.md")).read_text("utf-8")
    assert "no se ha cambiado nada" in texto and "[0.27, 0.91]" in texto


def test_al_acabar_el_mod_se_queda_sin_permiso_para_dar_traccion(
    medida: tuple[Prueba, Viaje, Medicion],
) -> None:
    p, _, _ = medida
    config = p.juego._config  # pyright: ignore[reportPrivateUsage]
    assert config is not None and "vigilante" not in config
    assert config["mandos"]["freno"]["rango"] == [0.27, 0.72]  # type: ignore[index]
    assert p.juego._pedido is None  # pyright: ignore[reportPrivateUsage]


def test_al_abrirlo_otra_vez_sigue_con_lo_que_falta(tmp_path: Path) -> None:
    p = Prueba(_juego(), tmp_path, km=5)
    assert "se acaban los 5 km" in p.correr()
    hechas = len(p.conductor.buenas)
    assert 4 < hechas < 15
    otra = Prueba(_juego(), tmp_path, anteriores=tuple(previas(tmp_path)), sin_saber=False)
    assert otra.conductor.total == 15 - hechas


def test_si_se_cierra_la_ventana_lo_hecho_tambien_cuenta(tmp_path: Path) -> None:
    Prueba(_juego(), tmp_path, pruebas=2).correr()
    gz = next(tmp_path.glob("*.gz"))
    entero = gzip.decompress(gz.read_bytes())
    gz.unlink()  # como queda al matar el programa: sin comprimir y cortado a media línea
    gz.with_suffix("").write_bytes(entero + b'{"tipo":"medir","t":12')
    otra = Prueba(_juego(), tmp_path, anteriores=tuple(previas(tmp_path)), sin_saber=False)
    assert otra.conductor.total == 13


# ---------------------------------------------------------------- lo que no puede pasar nunca


CASOS = [
    pytest.param(1.0, 0.0, id="como la ficha"),
    pytest.param(0.75, 0.0, id="frena un 25 % menos"),
    pytest.param(0.85, -1.2, id="frena menos y cuesta abajo"),
    pytest.param(1.1, 1.0, id="frena más y cuesta arriba"),
]


@pytest.mark.parametrize(("factor", "cuesta"), CASOS)
@pytest.mark.parametrize("sin_saber", [True, False])
def test_nunca_pasa_del_limite_ni_de_los_km(
    tmp_path: Path, factor: float, cuesta: float, sin_saber: bool
) -> None:
    ruta = _ruta((0, 45), (1500, 80), (6000, 30), (7000, 70), (12000, 45), (14000, 80))
    juego = _juego(ruta, factor_real=factor, pendiente=lambda x: cuesta)  # type: ignore[arg-type]
    p = Prueba(juego, tmp_path, km=16, sin_saber=sin_saber)
    x = t = 0.0
    p.correr()
    for ahora, v, _ in juego.historia:
        x, t = x + v * (ahora - t), ahora
        assert v <= ruta.limite(x - 5) + 0.45, f"a {v / MPH_A_MS:.0f} mph en x={x:.0f}"
    assert juego.tren.x_m < 16000 and juego.tren.v_ms == 0
    assert len(p.conductor.buenas) >= 5


@pytest.mark.parametrize("x_rojo", [900.0, 2500.0, 5200.0])
@pytest.mark.parametrize("factor", [0.75, 1.0])
def test_nunca_pasa_un_rojo_y_sigue_cuando_se_abre(
    tmp_path: Path, x_rojo: float, factor: float
) -> None:
    ruta = _ruta(semaforo=Semaforo(x_rojo, espera_s=30.0))
    p = Prueba(_juego(ruta, factor_real=factor), tmp_path, km=12)
    p.correr()
    s = p.juego.semaforo
    assert not s.rebasado
    if s.parado_a_m is not None and s.parado_a_m < 100:
        assert s.parado_a_m > 20
    else:  # se quedó esperando más lejos: el simulador solo lo abre con el tren cerca
        assert any("semáforo en rojo" in d for d in p.dichos)


# ---------------------------------------------------------------- lo que puede salir mal


def test_si_mueves_la_palanca_el_tren_es_tuyo(tmp_path: Path) -> None:
    juego = _juego(mano=lambda t: 0.72 if 15 <= t <= 15.05 else None)  # type: ignore[arg-type]
    p = Prueba(juego, tmp_path)
    motivo = p.correr()
    assert "has movido tú la palanca" in motivo and "con tracción" in motivo  # iba acelerando
    antes = juego.tren.palanca
    assert not any("dando tracción" in d for d in p.dichos)
    juego.mano = lambda t: 0.9
    for _ in range(50):
        juego.leer_ciclo()
    assert juego.tren.palanca == 0.9 and antes == 0.72  # nadie se la quita


def test_si_al_soltar_la_palanca_sigue_tirando_avisa(tmp_path: Path) -> None:
    juego = _juego(mano=lambda t: 0.9 if 15 <= t <= 15.05 else None)  # type: ignore[arg-type]
    p = Prueba(juego, tmp_path)
    p.correr()
    assert any("dando tracción" in d for d in p.dichos) and p.pitidos >= 2


def test_un_rojo_que_no_se_abre_no_se_espera_siempre(tmp_path: Path) -> None:
    p = Prueba(_juego(_ruta(semaforo=Semaforo(400.0))), tmp_path)
    assert "no se abre" in p.correr()
    assert p.v_max() == 0 and 300 < p.juego.t < 340


def test_f8_frena_hasta_parar_y_acaba(tmp_path: Path) -> None:
    juego = _juego()
    p = Prueba(juego, tmp_path, parar=lambda: Peticion("tecla F8", True) if juego.t > 20 else None)
    assert "parado por ti (tecla F8)" in p.correr()
    assert all(x <= 0.64 for t, _, x in juego.historia if t > 20.5)
    assert juego.tren.v_ms == 0


def test_ctrl_c_deja_el_freno_puesto(tmp_path: Path) -> None:
    juego = _juego()

    def parar() -> Peticion | None:
        if juego.t > 20:
            raise KeyboardInterrupt
        return None

    p = Prueba(juego, tmp_path, parar=parar)
    assert "Ctrl+C" in p.correr()
    assert juego.tren.palanca == 0.27


def test_si_el_programa_falla_deja_el_freno_puesto(tmp_path: Path) -> None:
    juego = _juego()

    def parar() -> Peticion | None:
        if juego.t > 20:
            raise RuntimeError("fallo")
        return None

    p = Prueba(juego, tmp_path, parar=parar)
    with pytest.raises(RuntimeError):
        p.correr()
    assert juego.tren.palanca == 0.27


def test_si_se_cuelga_frena_el_mod_y_no_vuelve_a_dar_traccion(tmp_path: Path) -> None:
    juego = _juego()
    colgado = False

    def parar() -> Peticion | None:
        nonlocal colgado
        if juego.t > 20 and not colgado:
            colgado = True
            for _ in range(30):  # 3 s de juego sin que el programa responda
                juego.leer_ciclo()
            assert juego.tren.palanca == 0.27
        return None

    p = Prueba(juego, tmp_path, parar=parar)
    assert "ha frenado el mod" in p.correr()
    assert all(x <= 0.64 for t, _, x in juego.historia if t > 23.5)


@pytest.mark.parametrize("lo_dice", [True, False])
def test_si_el_tren_frena_solo_acaba(tmp_path: Path, lo_dice: bool) -> None:
    p = Prueba(_juego(tren_frena_desde_s=20.0, lo_dice=lo_dice), tmp_path)
    assert "frena por su cuenta" in p.correr()
    assert all(x <= 0.64 for t, _, x in p.juego.historia if t > 21)


def test_sin_aire_en_el_cilindro_no_sale(tmp_path: Path) -> None:
    p = Prueba(_juego(sin_aire=True), tmp_path)
    assert "sin aire" in p.correr()
    assert p.v_max() == 0


def test_si_el_freno_no_entra_en_marcha_avisa(tmp_path: Path) -> None:
    juego = _juego(sin_freno_desde_s=20.0)
    p = Prueba(juego, tmp_path)
    # El tren no se para nunca: se corta a los 2 minutos.
    p.medidor.parar = lambda: None if juego.t < 120 else _corta()
    p.correr()
    assert any("¡FRENA TÚ!" in d for d in p.dichos) and p.pitidos > 10


def _corta() -> Peticion | None:
    raise KeyboardInterrupt


def test_si_la_palanca_no_obedece_avisa_para_que_frenes_tu(tmp_path: Path) -> None:
    class Atascado(JuegoSim):
        def _escribir(self, destino: float) -> None:
            if self.t < 15:
                super()._escribir(destino)

    juego = Atascado(CFG, MUESCAS, _ruta(), CLASE)
    p = Prueba(juego, tmp_path)
    assert "FRENA TÚ" in p.correr() and p.pitidos


def test_en_pausa_no_corre_el_reloj() -> None:
    c = Conductor(M3A, plan_curva(M3A), decir=lambda _: None)
    t = 0.0
    while c.fase is not Fase.ACELERA:
        t += 0.1
        c.decide(Visto(t, 0.0, 20.0))
    tira = c.decide(Visto(t + 0.1, 5.0, 20.0))
    recorrido = c.recorrido_m
    for i in range(1000):
        assert c.decide(Visto(t + 0.2 + i / 10, 5.0, 20.0, pausa=True)) == tira
    assert c.recorrido_m == recorrido and c.fase is Fase.ACELERA


def _en_marcha(v: float = 15.0) -> tuple[Conductor, float]:
    c = Conductor(M3A, plan_curva(M3A)[5:], {0.27: 0.9}, decir=lambda _: None)
    t = 0.0
    while c.fase is not Fase.ACELERA:
        t += 0.1
        c.decide(Visto(t, 0.0, 30.0))
    assert c.decide(Visto(t + 0.1, v, 30.0)) > 0.72
    return c, t + 0.1


def test_en_exceso_del_atc_frena_a_fondo() -> None:
    c, t = _en_marcha()
    assert c.decide(Visto(t + 0.1, 15.0, 13.0, atc_exceso=True)) == 0.27


@pytest.mark.parametrize(
    ("z", "motivo"),
    [
        (Visto(99.0, None), "velocidad"),
        (Visto(99.0, 15.0, 30.0, atras=True), "hacia atrás"),
        (Visto(99.0, 15.0, 30.0, frenan=frozenset({"ATC/ACSES"})), "ATC/ACSES"),
    ],
)
def test_ante_la_duda_frena_y_no_sigue(z: Visto, motivo: str) -> None:
    c, _ = _en_marcha()
    assert c.decide(z) == 0.27
    assert c.fase is Fase.ASEGURA and motivo in c.motivo
    assert c.decide(Visto(99.1, 15.0, 30.0)) == 0.27


def test_sin_limite_leido_va_despacio(tmp_path: Path) -> None:
    class SinLimite(JuegoSim):
        def leer_ciclo(self) -> Ciclo | None:
            c = super().leer_ciclo()
            assert c is not None
            v = {k: (1e25 if k.endswith("SpeedLimit") else x) for k, x in c.v.items()}
            return Ciclo(c.seq, c.t, c.config, v, {}, 1.0, c.orden)

    p = Prueba(SinLimite(CFG, MUESCAS, _ruta(), CLASE), tmp_path, pruebas=12)
    p.correr()
    assert p.v_max() < 22 * MPH_A_MS


def test_cabe_cuenta_la_reaccion() -> None:
    # 20² / (2·0,5) = 400 m de frenada y 60 de reacción.
    assert cabe(20, 0.5, [Tramo(461, 0)], 60) and not cabe(20, 0.5, [Tramo(459, 0)], 60)


# ---------------------------------------------------------------- empezar


def test_con_un_mod_sin_vigilante_no_empieza() -> None:
    assert tiene_vigilante("3.4") and tiene_vigilante("3.10") and not tiene_vigilante("3.3")
    juego = _juego(contrato="3.3")
    with pytest.raises(Fallo, match="no sabe frenar solo"):
        Medidor(juego, reloj=lambda: juego.t, dormir=lambda _: None).conectar()


def test_con_el_tren_en_marcha_no_empieza() -> None:
    juego = _juego()
    juego.tren.v_ms, juego.tren.palanca = 10.0, 0.72
    m = Medidor(juego, reloj=lambda: juego.t, dormir=lambda _: None)
    m.conectar()
    with pytest.raises(Fallo, match="parado"):
        m.preparar()


def test_no_hay_traccion_sin_vigilante() -> None:
    normal = config_para(CFG, 1)
    assert "vigilante" not in normal
    c = config_para(CFG, 1, completo=MandoCompleto(tope=1.0, seguro=0.27))
    assert c["mandos"]["freno"]["rango"] == [0.27, 1.0]  # type: ignore[index]
    assert c["vigilante"] == {"plazo_s": 2.0, "ejes": {"freno": 0.27}}


def test_ve_si_otro_programa_manda(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    t = TransporteFicheros(tmp_path)
    assert not t.otro_manda()
    orden = tmp_path / "orden.json"
    orden.write_text("{}", "utf-8")
    monkeypatch.setattr(ficheros.time, "sleep", _sin_esperar)
    assert not t.otro_manda()  # el fichero que dejó uno que ya no está
    veces = iter(range(2, 9))

    def otro(_: float) -> None:
        import os

        os.utime(orden, (next(veces), 1))

    monkeypatch.setattr(ficheros.time, "sleep", otro)
    assert t.otro_manda()


def test_otra_formacion_no_vale_para_lo_que_falta() -> None:
    seis = Viaje("", (), (), 6.0, 330e3, LARGO_M)
    assert misma_formacion(seis, Viaje("", (), (), 6.0, 345e3))
    assert not misma_formacion(seis, Viaje("", (), (), 8.0, 460e3))


def test_la_herramienta_simula_de_principio_a_fin(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--simular", "m3a_mnr", "--km", "3", "--vmax", "30"]) == 0
    assert "Propuesta para `fisica.json`" in capsys.readouterr().out


def test_el_registro_es_solo_suyo(tmp_path: Path) -> None:
    juego = _juego()
    m = Medidor(juego, reloj=lambda: juego.t, dormir=lambda _: None)
    m.conectar()
    assert m.saludo is not None
    r = abrir_registro(tmp_path, tren_de("m3a_mnr"), m.saludo)
    r.cerrar()
    assert previas(tmp_path) == []  # sin puntos no cuenta


def test_al_acabar_dice_el_paso_siguiente() -> None:
    assert "otra vez" in siguiente("m3a_mnr", True)
    hecho = siguiente("m3a_mnr", False)
    assert (
        "trenes/m3a_mnr/fisica.json" in hecho and "Probar_Tren.bat" in hecho and "--todo" in hecho
    )
