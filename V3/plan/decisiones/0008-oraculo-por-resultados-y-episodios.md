# 0008 — V2 como oráculo: resultados y episodios, no paridad tick a tick

- **Estado:** Aceptada (2026-12-05)
- **Fecha:** 2026-12-05
- **Pregunta de origen:** [PREGUNTAS § K](../preguntas/h-k.md#k-el-oráculo-tras-r-02) (K.1–K.3)
- **Investigaciones relacionadas:** [R-02](../investigaciones/R-02-calidad-del-oraculo.md)
- **Revisa:** [0001](0001-desde-cero-con-oraculo.md) (se mantiene «desde cero con V2 como oráculo»;
  cambia **cómo** se usa el oráculo)

## Contexto

R-02 (FACT):

- Hay 4,4 h de logs de la M3A (20 sesiones, `gct-mnr`) y 1 h de la 323.
- El replay de V2 (`parity_jsonl.py`, `regression_check.py`) **no es lo que hizo V2 en el juego**.
  Por un fallo de clave no veía el estado del andén (`fsm` en lugar de `stn_fsm`). Además, le falta
  el contexto del bucle real: `_station_gate`, `suppress_station_brake`, el episodio
  `platform_bleed` y el freno de puertas.
- En la M3A, el motivo del replay no coincide con lo grabado en vivo en el 13–67 % de los ticks de
  las sesiones del 17–22 oct (0–2 % en las del 23 oct, casi sin paradas). Las diferencias se
  concentran en las paradas, que es donde se mide la métrica de ±2 m (A.5).
- V3 decide distinto a propósito: árbitro por deceleración necesaria ([arquitectura.md](../../docs/arquitectura.md)
  A1).

## Opciones consideradas

1. **Paridad tick a tick** (0001 tal cual): V3 contra el replay de V2, clasificando cada diferencia.
   Se compara contra algo que V2 no hizo en el juego, y con A1 habría diferencias en casi todas las
   frenadas. Clasificarlas no dice si V3 conduce mejor.
2. **Resultados y episodios (elegida).**

## Decisión

**Aceptada (2026-12-05): opción 2.**

1. **Línea base de V2**: de los logs de V2 en el juego se sacan las métricas de A.5 (dónde paró
   respecto al punto, cartel pasado por encima del límite, deceleración máxima, ACSES si se puede
   saber). V3 tiene que **igualarlas o mejorarlas**, primero en el simulador y después en el juego.
2. **Episodios**: tramos de los logs de V2 (una llegada al andén, un cartel, una señal) pasan a ser
   tests de V3 con entradas reales y criterios del tipo «empieza a frenar antes de X m», «no pasa de
   Y m/s²», «no pasa del límite». No se exige que V3 decida lo mismo que V2.
3. **Normalizador de logs de V2** (A4): los ticks de V2 entran en V3 como `Medidas`; vale para los
   episodios y para comparar en el panel.
4. **K.2 y K.3**: el fallo de `parity_jsonl.py` se arregla en V2 (lee `stn_fsm`) y se actualizan las
   referencias aceptadas de los dos trenes. Hecho el 2026-12-05: `regression_check.py` sin cambios
   después de `--update`.

## Consecuencias

- Más fácil: V3 se juzga por lo que importa (A.5), y el árbitro nuevo no genera miles de
  «diferencias» que revisar.
- Más difícil: hay que escribir el cálculo de la línea base (las métricas de A.5 a partir de los
  logs de V2) y elegir bien los episodios. La distancia al andén de los logs de V2 no es
  `DistanciaParada`: la precisión de parada de la línea base es aproximada (R-02).
- Cambia la salida de las Fases 2, 3 y 4 del plan y la fila «Replay de V2» de arquitectura.md § 7.
