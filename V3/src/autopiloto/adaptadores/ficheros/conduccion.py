"""El log de conducción: lo que ve el agente, en pocas líneas (0007 § Enmienda).

Sale de la ``Traza`` de cada ciclo, sin I/O: ``observar`` devuelve las líneas que tocan este ciclo.

- ``estado``: una por segundo (reloj del mod): velocidad, límite, cartel siguiente, parada, señal,
  palanca, modo, objetivo y qué pediría el agente.
- ``evento``: cuando cambia algo que se ve: el modo, el objetivo, una parada (con su error en
  metros), los campos que fallan, lo que falta para conducir, el envío de la orden, el tiempo
  (``tiempo``: si llueve o nieva, al empezar y cuando cambia) y los patinazos (``patina``).

Cada línea lleva ``seq`` y ``t_s`` (los del log técnico, para saltar de uno a otro), la hora local y
un ``texto`` para leerla sin herramientas. Números en SI con la unidad en el nombre; los textos, en
mph (el juego de la M3A los da así).
"""

from collections.abc import Iterable
from dataclasses import dataclass

from autopiloto.nucleo.envio import EstadoEnvio
from autopiloto.nucleo.medidas import MPH_A_MS
from autopiloto.nucleo.tipos import Modo
from autopiloto.nucleo.traza import Traza

VERSION = 1
PERIODO_S = 1.0
V_PARADO_MS = 0.1
"""Por debajo, el tren está parado."""
V_EN_MARCHA_MS = 1.0
"""Por encima, vuelve a estar en marcha (histéresis: una parada se cuenta una vez)."""
PARADA_CERCA_M = 50.0
"""Parado a menos de esto del punto de parada: es una parada en el andén y se da su error."""
MOJADO = ("lluvia", "nieve_suelo")
MOJADO_SI, MOJADO_NO = 0.05, 0.02
"""Con histéresis: la lluvia sube y baja poco a poco (sesión 20261220T222054Z, en 3 minutos)."""
ULTIMA_PARADA_S = 2.0
"""El juego quita la distancia a la parada justo al parar (por debajo de ~0,1 m/s; Fase 5, paso 1):
se usa la última vista si es de hace menos de esto."""


@dataclass(frozen=True, slots=True)
class MemoriaConduccion:
    t_estado_s: float | None = None
    modo: Modo | None = None
    objetivo: tuple[str, float] | None = None
    """(política, velocidad objetivo redondeada): cambia con el objetivo, no con la distancia."""
    parado: bool = False
    fallos: frozenset[str] = frozenset()
    faltan: frozenset[str] = frozenset()
    envio_perdido: bool = False
    ultima_parada: tuple[float, float] | None = None
    """(``t_s``, distancia) de la última vez que el juego dio la distancia a la parada."""
    mojado: bool | None = None
    """Llueve o nieva; ``None``: aún no se sabe (el tren no da el tiempo)."""
    patina: bool = False


def mph(v_ms: float | None) -> str:
    return "—" if v_ms is None else f"{v_ms / MPH_A_MS:.0f} mph"


def metros(d_m: float | None) -> str:
    return "—" if d_m is None else f"{d_m:.0f} m"


def _objetivo_texto(t: Traza) -> str:
    g = t.decision.ganador
    if g is None:
        return ""
    o = g.objetivo
    if o.politica == "anden":
        return f"andén a {metros(o.distancia_m)}"
    if o.politica == "senal":
        return f"semáforo rojo a {metros(o.distancia_m)}"
    if o.politica == "zona":
        return f"zona: bajar a {mph(o.v_obj_ms)}"
    if o.politica == "atc":
        que = "bajar a" if o.holgura_ms > 0 else "mantener"
        return f"ATC: {que} {mph(o.v_obj_ms + o.holgura_ms)}"
    # El del cartel, no el objetivo con su margen debajo (``holgura_ms``).
    return f"{o.politica} {mph(o.v_obj_ms + o.holgura_ms)} a {metros(o.distancia_m)}"


def _texto_modo(t: Traza, previo: Modo | None) -> str:
    d = t.decision
    obj = _objetivo_texto(t)
    pide = "" if d.a_pedida_ms2 is None else f" (pide {d.a_pedida_ms2:.2f} m/s²)"
    match d.modo:
        case Modo.FRENAR:
            return f"frena: {obj}{pide}" if obj else f"frena{pide}"
        case Modo.EMERGENCIA:
            return f"EMERGENCIA: {d.motivo}"
        case Modo.PARADO:
            return "retiene el tren parado"
        case Modo.CEDER if not t.mundo.seguridad.activos:
            return "cede: la palanca es del jugador"
        case Modo.CEDER:
            return f"cede: frena {', '.join(sorted(t.mundo.seguridad.activos))}"
        case Modo.SIN_DATOS:
            return f"sin datos: {d.motivo}"
        case Modo.PAUSA:
            return "PAUSA: el juego no avanza; la palanca se queda como está"
        case Modo.LIBRE | Modo.VIGILAR if previo in (Modo.FRENAR, Modo.EMERGENCIA, Modo.PARADO):
            return "suelta el freno"
        case Modo.VIGILAR:
            return f"vigila: {obj}" if obj else "vigila"
        case _:
            return "libre"


def estado(t: Traza, hora: str) -> dict[str, object]:
    m, d = t.mundo, t.decision
    g = d.ganador
    pide = t.orden.ejes.get("freno")
    palanca = m.tren.mando_freno
    texto = (
        f"{mph(m.tren.v_ms)} (límite {mph(m.via.limite_ms)}) · parada {metros(m.parada.dist_m)} · "
        f"{d.modo.value}"
        + (f" · {_objetivo_texto(t)}" if g else "")
        + (f" · palanca {palanca:.2f}" if palanca is not None else "")
        + (f" → {pide:.2f}" if pide is not None else "")
    )
    return {
        "tipo": "estado",
        "seq": t.seq,
        "t_s": t.t_s,
        "hora": hora,
        "v_ms": m.tren.v_ms,
        "decel_ms2": m.tren.decel_ms2,
        "limite_ms": m.via.limite_ms,
        "limite_siguiente_ms": m.via.limite_siguiente_ms,
        "dist_limite_m": m.via.dist_limite_m,
        "pendiente_pct": m.via.pendiente_pct,
        "senal_roja": m.via.senal_roja,
        "dist_senal_m": m.via.dist_senal_m,
        "parada_m": m.parada.dist_m,
        "parada_fuente": m.parada.fuente,
        "estacion": m.parada.estacion,
        "parar_aqui": m.parada.parar_aqui,
        "embarque_ok": m.parada.embarque_ok,
        "atc_limite_ms": None if m.atc is None else m.atc.limite_ms,
        "palanca": palanca,
        "palanca_pedida": pide,
        "modo": d.modo.value,
        "a_pedida_ms2": d.a_pedida_ms2,
        "objetivo": None if g is None else g.objetivo.politica,
        "v_obj_ms": None if g is None else g.objetivo.v_obj_ms,
        "dist_obj_m": None if g is None else g.objetivo.distancia_m,
        "a_nec_ms2": None if g is None else g.a_nec_ms2,
        "seguridad": sorted(m.seguridad.activos),
        "texto": texto,
    }


def _evento(t: Traza, hora: str, evento: str, texto: str, **datos: object) -> dict[str, object]:
    return {
        "tipo": "evento",
        "seq": t.seq,
        "t_s": t.t_s,
        "hora": hora,
        "evento": evento,
        **datos,
        "texto": texto,
    }


def _lista(nombres: Iterable[str]) -> str:
    return ", ".join(sorted(nombres))


def _mojado(t: Traza, previo: bool | None) -> bool | None:
    agua = [x for x in (t.mundo.medidas.valor(n) for n in MOJADO) if isinstance(x, float)]
    if not agua:
        return previo
    return max(agua) > (MOJADO_NO if previo else MOJADO_SI)


def observar(
    t: Traza, hora: str, memoria: MemoriaConduccion
) -> tuple[MemoriaConduccion, list[dict[str, object]]]:
    """Las líneas del log de conducción de este ciclo (puede no haber ninguna)."""
    lineas: list[dict[str, object]] = []
    m, d = t.mundo, t.decision

    g = d.ganador
    objetivo = None if g is None else (g.objetivo.politica, round(g.objetivo.v_obj_ms, 1))
    if objetivo is not None and objetivo != memoria.objetivo:
        lineas.append(
            _evento(t, hora, "objetivo", f"objetivo: {_objetivo_texto(t)}", objetivo=objetivo[0])
        )

    if t.jugador:
        que, _, texto = t.jugador.partition(": ")
        lineas.append(_evento(t, hora, "jugador", texto, cambio=que))

    if d.modo is not memoria.modo:
        texto = _texto_modo(t, memoria.modo)
        lineas.append(_evento(t, hora, "modo", texto, modo=d.modo.value, motivo=d.motivo))

    ultima = memoria.ultima_parada
    if m.parada.dist_m is not None:
        ultima = (t.t_s, m.parada.dist_m)
    parado = memoria.parado
    v = m.tren.v_ms
    if v is not None and not parado and v < V_PARADO_MS:
        parado = True
        dist = m.parada.dist_m
        if dist is None and ultima is not None and 0 <= t.t_s - ultima[0] <= ULTIMA_PARADA_S:
            dist = ultima[1]
        if dist is not None and abs(dist) <= PARADA_CERCA_M:
            error = -dist
            lado = "pasado del punto" if error > 0 else "antes del punto"
            texto = f"parado {abs(error):.1f} m {lado}"
            if m.parada.estacion:
                texto += f" ({m.parada.estacion})"
            lineas.append(_evento(t, hora, "parada", texto, error_m=error))
        else:
            lineas.append(_evento(t, hora, "parado", f"parado (parada a {metros(dist)})"))
    elif v is not None and parado and v > V_EN_MARCHA_MS:
        parado = False

    fallos = frozenset(t.fallos)
    if fallos != memoria.fallos:
        nuevos, vuelven = fallos - memoria.fallos, memoria.fallos - fallos
        partes = [f"falla {_lista(nuevos)}"] if nuevos else []
        partes += [f"vuelve {_lista(vuelven)}"] if vuelven else []
        lineas.append(
            _evento(t, hora, "fallos", "campos: " + "; ".join(partes), fallos=sorted(fallos))
        )

    faltan = m.calidad.faltan
    if faltan != memoria.faltan:
        texto = f"falta para conducir: {_lista(faltan)}" if faltan else "ya no falta nada"
        lineas.append(_evento(t, hora, "faltan", texto, faltan=sorted(faltan)))

    mojado = _mojado(t, memoria.mojado)
    if mojado is not None and mojado != memoria.mojado:
        texto = "llueve o nieva" if mojado else "seco"
        lineas.append(_evento(t, hora, "tiempo", texto, mojado=mojado))

    patina = m.tren.patina
    if patina != memoria.patina:
        texto = f"las ruedas patinan a {mph(v)}: V3 afloja" if patina else "las ruedas agarran"
        lineas.append(_evento(t, hora, "patina", texto, patina=patina))

    perdido = t.envio is EstadoEnvio.PERDIDA
    if perdido and not memoria.envio_perdido:
        texto = f"la orden no se confirma: deja de mandar ({t.motivo_envio})"
        lineas.append(_evento(t, hora, "orden_perdida", texto))

    t_estado = memoria.t_estado_s
    if t_estado is None or t.t_s - t_estado >= PERIODO_S or t.t_s < t_estado:
        lineas.append(estado(t, hora))
        t_estado = t.t_s

    return (
        MemoriaConduccion(
            t_estado, d.modo, objetivo, parado, fallos, faltan, perdido, ultima, mojado, patina
        ),
        lineas,
    )
