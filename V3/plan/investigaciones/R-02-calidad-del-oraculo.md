# R-02 — Calidad del oráculo: logs de V2 y replay

- **Estado:** Hecha (2026-12-05, sin juego). Primer paso de la **Fase 2**.
- **Pregunta:** ¿cuántos logs JSONL reales hay, de qué trenes y rutas, y los reproduce V2 al 100 %?
- **Desbloquea:** el arnés de replay de la Fase 2 y el criterio de «paridad» de las Fases 3 y 4
  ([0001](../decisiones/0001-desde-cero-con-oraculo.md), [arquitectura.md](../../docs/arquitectura.md)
  A1 y A4).
- **Método:** `V2/scripts/log_info.py` sobre cada log; `V2/scripts/regression_check.py` (replay
  contra las referencias aceptadas); y un script propio,
  [datos/R-02/replay_vs_vivo.py](datos/R-02/replay_vs_vivo.py), que **no modifica V2**. Compara tres
  cosas: el replay tal cual, el replay con el estado del andén bien leído y lo que V2 decidió en
  vivo (el `p1` grabado en cada tick). Salida completa en
  [datos/R-02/replay_vs_vivo.txt](datos/R-02/replay_vs_vivo.txt). Código de V2 en el commit
  `9a6d1c9`.

## Inventario (FACT)

27 logs en `logs/v2/` (474 MB, fuera de git). Todos se llaman `*_cross-city_station.jsonl`, también
los de la M3A: el nombre no dice la ruta (`log_info.py` la deduce de los ticks).

| Tren | Logs útiles | Duración | Ruta | Servicios | Fechas | Referencia aceptada |
| --- | --- | --- | --- | --- | --- | --- |
| M3A (`m3a_mnr`) | 20 | **4,4 h** (15 890 s) | `gct-mnr` | 500 (15), 2307 (4), sin dato (1) | 17–23 oct | 5 logs (22–23 oct) |
| Class 323 | 5 | 1,0 h (3 664 s) | `cross-city` | 2O02 | 23–24 oct | 4 logs |
| — | 2 | < 5 s | — | — | 20 nov, 5 dic | (sesiones vacías) |

- Unos **20 ticks por segundo** (8 337 ticks en 427 s).
- Cada log viene de un commit distinto de V2 (de `f7d548e` a `426b1f5`): lo que se decidió en vivo
  depende de la versión del código de ese día.

**Qué traen los ticks para el normalizador de V3** (sesión `20261020T211925Z`):

| Dato | En los logs de V2 |
| --- | --- |
| Velocidad, aceleración, pendiente, mando (`mc_input`, `lever`), cilindro | sí, 100 % |
| Límite y distancia al cartel (`lim_mph`, `lim_dist_m`) | 99 % |
| Distancia al andén (`stn_dist_m`) | 99 %, pero la calcula el plan de V2 (HTTP o `tsw_hud.db`), no `DistanciaParada` |
| Señal | solo «rojo sí o no» y distancia, en el 3 % de los ticks |
| Estado del andén (`stn_fsm`: `STOPPED`, `DEPARTING`) | 39 % |
| Masa, formación, `BrakePos`, `Cabeza` | **no**: el ACSES no se puede detectar y la precisión de parada no se puede medir con la distancia de V3 |

## Resultados

### 1. Contra las referencias aceptadas (FACT)

`regression_check.py` (lazo abierto, 1 min 11 s):

- **M3A: igual en los 5 logs** (70 867 ticks).
- **323: cambia en 2 726 de 55 903 ticks** (3 de 4 logs). La primera diferencia es siempre la
  misma: la referencia decía `B1` en el andén y el código de hoy dice `RELEASE` por `station_roll`.
  Las referencias son del 2026-10-24 01:55, y el código de V2 cambió después sin actualizarlas.

### 2. Fallo en el replay de V2 (FACT)

`parity_jsonl.py` (que usa también `regression_check.py`) pasa a la decisión
`station_fsm=t.get("fsm")`, pero **ningún log tiene `fsm`: todos lo guardan como `stn_fsm`**. El
replay decide siempre como si el tren no estuviera en el andén. La decisión lo pasa a seis
evaluaciones y lo usa para decidir si se suelta el freno parado (`decision.py:248`).

Con la clave buena, el replay cambia en el **0–15 % de los ticks en la M3A** y en el **15–37 % en la
323**. Las referencias de la M3A salen «igual» porque se generaron con el mismo fallo.

### 3. El replay no es lo que hizo V2 en vivo (FACT)

El bucle real (`loop.py:829`) hace cosas que el replay no hace:

- recalcula el estado del andén con `_station_gate` y puede apagar la frenada de andén
  (`suppress_station_brake`);
- pasa el estado del episodio `platform_bleed` (`platform_bleed_episode`, `b1_confirmed`);
- sustituye la decisión por el freno de puertas (`dwell_cmd`) cuando toca.

Ticks en los que el **motivo** del replay (con la clave buena) no coincide con el grabado en vivo:

| Logs | Motivo distinto | Con o sin orden distinto |
| --- | --- | --- |
| M3A, 17–22 oct (16 logs) | 13–67 % | 3–42 % |
| M3A, 23 oct (4 logs) | **0–2 %** | 0–1 % |
| 323, 23–24 oct (5 logs) | 9–17 % (25–54 % sin arreglar la clave) | 4–16 % |

En la sesión `20261022T203644Z`, el 89 % de las diferencias son un solo caso: el replay frena en el
andén (`APPLY` por `platform_bleed`) donde en vivo no había plan. `platform_bleed` existe desde el
2026-09-24, antes de esa sesión. INFERENCE: la diferencia viene del contexto del bucle que el
replay no tiene, no de que el código fuera más viejo.

INFERENCE: las 4 sesiones del 23 oct casi coinciden porque apenas hay paradas en el andén
(`stn_fsm` vacío en el 82–100 % de los ticks).

## Conclusiones

1. **Datos hay de sobra para la M3A**: 4,4 h en una ruta, con dos servicios. Para la 323, 1 h.
2. **«V2 reproduce sus logs al 100 %» es cierto solo para su propio replay, y ese replay no es V2**:
   le falta el estado del andén (por el fallo de la clave) y el contexto del bucle. En la entrada y
   salida de las paradas, que es justo donde se juega la métrica de ±2 m (A.5), el replay y lo que
   pasó en el juego no coinciden.
3. **La paridad tick a tick tampoco encaja con la arquitectura de V3**: el árbitro por deceleración
   necesaria (A1) decide de otra forma a propósito. Habría diferencias en casi todas las frenadas,
   y clasificarlas una a una no dice si V3 conduce mejor o peor.
4. Lo que sí sirve de los logs de V2:
   - **Entradas** para el normalizador de V3 (A4): velocidad, mando, límites, pendiente, andén.
   - **Resultados de lo que pasó en el juego** con V2 conduciendo: dónde se paró respecto al punto,
     si pasó un cartel por encima del límite, cuánto frenó. Es la **línea base** con la que comparar
     a V3 en las métricas de A.5.
   - **Episodios**: tramos concretos (una llegada al andén, un cartel) para tests de V3 del tipo «con
     estas entradas, empieza a frenar en estos metros y no pasa de esta deceleración».

## Línea base de V2 en la M3A (2026-12-05)

Calculada con `autopiloto.herramientas.linea_base` (0008) sobre las 20 sesiones (4,4 h). Resultado
completo en `trenes/m3a_mnr/linea_base_v2.json`. Uso, desde `V3\`:
`.venv\Scripts\python -m autopiloto.herramientas.linea_base --tren m3a_mnr ..\logs\v2\*.jsonl`.

| Métrica (A.5) | V2 en la M3A | Notas |
| --- | --- | --- |
| Excesos (> límite vigente + 1 mph) | **0** | Margen máximo sobre el límite: +0,10 a +0,91 mph (V2 apunta a +0,9) |
| Frenadas del tren solo (INFERENCE: ACSES o penalización) | **5 tramos en 2 sesiones** | Ver abajo |
| Emergencias de V2 (motivo `emergency`) | **5 tramos en 4 sesiones** | Hasta 26 s seguidos a 32 m/s (`205735Z`) |
| Tiempo por encima del techo (0,91; 1,05 bajo 4 m/s) | 0–24,7 s por sesión | Casi todo en las emergencias |
| Huecos de más de 1 s entre muestras | **0** | 20 Hz sin cortes en 4,4 h |
| Paradas en andén | 66 | 1 parada más fuera del andén (Crestwood, a 474 m) |
| Parada a ±2 m **según V2** | 31 de 66 (47 %); mediana 3,0 m; p95 60 m | Distancia **de V2**, no del juego (R-02 § Inventario): no sirve como medida de precisión |

**Frenadas del tren solo** (FACT: deceleración por encima del techo con una palanca que, en los 2 s
anteriores, pedía menos de la mitad):

| Sesión | t | Duración | v máx | Decel. máx | Palanca |
| --- | --- | --- | --- | --- | --- |
| `20261018T203040Z` | 2157 s | 2,1 s | 18,3 m/s | 1,00 | 0,72–0,77 (neutro/tracción) |
| `20261022T212139Z` | 298 s | 7,7 s | 22,3 m/s | 1,03 | 0,72–0,78 |
| `20261022T212139Z` | 344 s | 3,9 s | 16,0 m/s | 0,98 | 0,72–0,83 |
| `20261022T212139Z` | 810 s | 2,7 s | 14,7 m/s | 0,93 | 0,64 (≈ 0,33 m/s²) |
| `20261022T212139Z` | 849 s | 2,2 s | 7,6 m/s | 1,05 | 0,64–0,72 |

INFERENCE: así se ve el ACSES en logs que no tienen `BrakePos`: el tren frena a ~1 m/s² sin que V2 lo
pida. Corrige lo que decía el inventario («el ACSES no se puede detectar»): se detecta **en parte**,
cuando frena fuerte con la palanca suelta.

**Cuidado con los datos:**

- Un tramo de la sesión `20261023T204855Z` trae aceleraciones de hasta −74 m/s² con caídas bruscas de
  velocidad (INFERENCE: choque o reinicio del juego). Los valores por encima de 5 m/s² no se cuentan
  (364 muestras).
- La detección del tren frenando solo tiene en cuenta que el aire tarda en vaciarse (2 s): sin eso,
  soltar el freno después de una emergencia salía como falso positivo.

## Propuesta y decisión

✅ **Decidido (2026-12-05):** K.1 resultados + episodios, K.2 y K.3 arreglar y actualizar →
[0008](../decisiones/0008-oraculo-por-resultados-y-episodios.md) `Aceptada`. Las referencias de V2
ya están actualizadas (`regression_check.py` sin cambios tras `--update`).

- **K.1** Cambiar el criterio de 0001: en lugar de **paridad tick a tick con el replay de V2**,
  comparar **resultados** (métricas de A.5) con la línea base de V2 en el juego, más **episodios**
  sacados de sus logs como tests. Afecta a la salida de las Fases 2, 3 y 4 del plan.
- **K.2** ¿Arreglar `fsm` → `stn_fsm` en `V2/scripts/parity_jsonl.py`? V2 está congelada (solo
  arreglos críticos), pero es una línea en una herramienta, no en la conducción. Al arreglarla,
  cambian las referencias de los dos trenes (`regression_check.py --update`).
- **K.3** ¿Actualizar las referencias de la 323, desfasadas desde el 2026-10-24?
