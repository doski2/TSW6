# R-12 — M3A: qué expone el juego por HTTP y qué alcanza Lua

- **Estado:** Pasos 1 y 2 hechos (2026-11-13). Falta el paso 3 (clasificar).
- **Desbloquea:** catálogo y suscripción de la M3A ([0004](../decisiones/0004-el-mod-lee-todo-python-elige.md)),
  paquete `trenes/m3a/` ([0003](../decisiones/0003-estructura-por-tren-y-familia.md)), diseño del
  laboratorio V3, R-03 (latencia), R-11 (mapa de ruta).
- **Necesita juego:** el paso 1 no; los pasos 2 y 3 sí.

## Pregunta

La HTTPAPI del juego (vía RailBridge) enseña muchísimo, pero llega con retraso y no es fluida para
conducir. ¿Qué de eso se puede leer **desde Lua**, que es más rápido y fiable? Primero ver qué
expone; luego decidir qué interesa (v1: solo frenar).

## Método (paso 1, sin juego)

Se cruzan dos fuentes ya grabadas:

| Fuente | Qué es | Fecha |
| ------ | ------ | ----- |
| Volcados HTTP (RailBridge) | `Desktop\investigacion tsw 6\trenes\m3a mta\` — 8 ficheros, ~64 000 campos (todos los coches) | 2026-10-03 |
| Laboratorio Lua de V2 (ApiExplorerMod) | `data/lab_exports/exports/20261005T210550Z/` | 2026-10-05 |

Script: [datos/R-12/cruce_http_lua.py](datos/R-12/cruce_http_lua.py). Solo lee ficheros. Saca:

- `datos/R-12/todo.csv`: 9 515 campos del coche de cabina (`CurrentDrivableActor`), `DriverAid` y
  `DriverInput`. **No va a git** (1,3 MB); se regenera con el script.
- [datos/R-12/freno_v1.csv](datos/R-12/freno_v1.csv): **966 campos** que responden por HTTP y tienen
  pinta de servir para frenar. Columnas: grupo, componente, ruta HTTP, estado, valor, qué pasó en
  Lua.

## Resultados

### Resumen por grupo (solo campos de freno, `freno_v1.csv`)

| Grupo | Campos | ¿Lua lo intentó? |
| ----- | -----: | ---------------- |
| `Simulation/*` (aire, cilindros, zapatas, ejes, válvulas) | 276 | 30 sí, **falló**; 246 nunca |
| Otros componentes (`BrakeCharging`, `DeadmanFootSwitch`, `AlerterV2`, cut-outs, freno de mano…) | 244 | Nunca |
| `DriverInput` (espejo de los mandos) | 251 | Solo el MasterController, leído en el actor |
| Seguridad ACSES/ATC (`BP_NYH_MNR_M3A_ACSES_ATC_V5`) — *fuera de alcance* | 143 | Nunca |
| Mando `MasterController` | 24 | Sí, algunas propiedades |
| HUD (`HUD_Get*`) | 13 | Sí, 9 leídos (los otros 4 son de vapor/alerter) |
| Referencias a Simulation en el actor (`Property.Simulation_*`) | 7 | Nunca |
| `DriverAid` | 3 | `Data` sí; **`TrackData` solo HTTP** |

### Hallazgos

- FACT: **el HUD va mejor por Lua que por HTTP.** RailBridge salta todas las `HUD_Get*`
  (`SKIPPED_UNSAFE`); Lua leyó 16 (velocidad, aceleración, agujas de freno, mandos, amperímetro…).
- FACT: **la aguja roja del HUD es la presión del cilindro de freno.** `HUD_GetBrakeGauge_1.RedNeedle`
  (Lua) = 101 305,8 Pa, igual que `Simulation/BrakeCylinder_1.Pressure` (HTTP) en reposo. Para frenar
  puede bastar el HUD. (INFERENCE: hay que confirmarlo con freno aplicado; los dos datos son de días
  distintos.)
- FACT: **Lua no pudo leer `Simulation/*`.** Encuentra el componente y los nodos, pero el nodo hijo
  sale no válido y sin campos. Por HTTP sí: `BrakeCylinder_1/2`, `BrakeCylinder_Direct_P`,
  `BrakeCylinderEMG`, `BP (AirPipe)`, `MR (AirPipe)`, `Reservoir (MR)` con `Pressure_BAR`, y un nodo
  `A-23 Braking Computer`.
- FACT (**pista nueva**): el propio tren guarda **referencias** a Simulation como propiedades del
  actor, p. ej. `Property.Simulation_BrakeCylinder_1_Pressure` =
  `{nodeReference:{componentName:"Simulation", nodeName:"BrakeCylinder_1"}, parameterReference:{name:"Pressure"}}`.
  Hay 24 así (cilindro, válvula de emergencia, aceleración del HUD, patinaje, motores…).
  INFERENCE: el blueprint lee Simulation **a través de estas referencias**; si Lua consigue usar
  la misma vía (una función que reciba la referencia), se abre la puerta que en V2 estaba cerrada.
  UNKNOWN: qué función es; hay que buscarla en el paso 2.
- **Fuera de alcance (usuario, 2026-11-13): ACSES/ATC.** Aparece en el volcado
  (`BP_NYH_MNR_M3A_ACSES_ATC_V5`, 143 campos), pero el usuario indica que es parte de la app y no
  de la física del tren. **Por ahora solo interesa la física del tren.** Se clasifica como
  `descartado` (motivo: fuera de alcance) y no se prueba en el paso 2.
- FACT: **`DriverAid.TrackData` (paradas y alturas de vía) sigue siendo solo HTTP.** Es lo que
  necesita el mapa de ruta ([R-11](README.md)). Como no hace falta en cada ciclo, puede quedarse en
  HTTP y pedirse despacio.
- FACT: **mandos**: `MasterController` es un `IrregularLeverComponent` con 7 muescas leídas desde Lua
  (coincide con `data/vehicles/m3a_mnr.json`). En el actor hay además `Enum_Brake = 3`,
  `Enum_Throttle = 2`, `Enum_BrakeCharging = 8`, que parecen índices de función de mando. UNKNOWN:
  qué significan.
- FACT: muchos campos HTTP dan `INVALID` o `SKIPPED_UNSAFE` (~45 % del coche de cabina): el
  crawler no los evalúa por seguridad. Que HTTP no lo dé **no** quiere decir que no exista.

## Siguiente paso

**Paso 2 (en el juego, con el laboratorio V3):**

1. Volcado HTTP nuevo al empezar (los de octubre pueden estar viejos tras actualizaciones).
2. Desde Lua, **solo física del tren**, en este orden: (a) las referencias `Property.Simulation_*`
   (buscar la función que las resuelve), (b) los nodos de aire y freno de `Simulation/*`
   (cilindros, `BP`, `MR`, `Reservoir`, `A-23 Braking Computer`), (c) `BrakeCharging` y `Enum_*`.
3. Grabar a la vez HTTP y Lua con hora de cada lectura, en cinco posturas: parado neutro, B1, B2, B3
   y en marcha frenando. Comparar valores y medir retraso (también cierra parte de R-03).

## Resultado del paso 2 (2026-11-13, lab V3 build `20261113b`)

Catálogo: 58 mandos, 105 nodos, 864 parámetros de Simulation leídos desde Lua, 0 errores, 10 ms
(detalle en [R-13](R-13-revision-lab-v2.md)). Captura `20261113T223008Z/captura_223400.jsonl`:
1 872 muestras a 10 Hz, 0 fallos, ≤ 2 ms por muestra (21 campos). Vista en el panel
(`herramientas/lab_panel.py`). La comparación simultánea con HTTP queda pendiente: con Lua basta
para la física del freno.

- FACT: **la aguja roja del HUD = presión del cilindro.** `BrakeCylinder_1`, `BrakeCylinder_2`,
  `BrakeCylinder_Direct_P` y `HUD_GetBrakeGauge_1.RedNeedle` coinciden en toda la serie.
- FACT: **mando** (con el usuario): tracción en 4 muescas, freno **continuo 0–100 %** en la palanca
  0,27–0,64 (`CurrentOutputValue` −2,00 → −1,05, lineal); neutro 0,72. Ver
  `trenes/m3a_mnr/NOTAS.md`.
- FACT: **curva de freno lineal**: palanca 0,27 → 5,8 bar abs.; 0,63 → 2,7 bar; neutro 1,01 bar.
- FACT: **respuesta rápida**: pasos pequeños t63 = 0,1–0,6 s; soltar a neutro ~3 s. Resolución
  limitada por el muestreo (100 ms).
- FACT: **la tubería de freno (BP) no baja al frenar** (va igual que MR). INFERENCE: la M3A manda el
  cilindro directamente (electroneumático), no por reducción de BP.
- FACT: deceleración con freno hasta ~0,8 m/s², con **dos ramas** en presión → deceleración.
- FACT (usuario + captura): **freno híbrido** (reostático + aire). Con la palanca quieta en 0,495
  (t = 129–133 s) la deceleración se mantiene en ~0,69 m/s² mientras el cilindro **sube solo** de
  1,97 a 2,46 bar al bajar la velocidad; con la palanca quieta en 0,64 (t = 116–118 s) el cilindro
  **baja** mientras la deceleración sube. El aire compensa al eléctrico. Eso explica las dos ramas.
- INFERENCE: **en la M3A la palanca pide deceleración, no presión.** En esta frenada (vía casi
  llana): 0,64 → ~0,39 m/s² · 0,59 → ~0,47 · 0,545 → ~0,57 · 0,495 → ~0,69 · 0,455 → ~0,80
  (casi lineal). Hay que confirmarlo con más frenadas y con pendiente.
- FACT: `A-23 Braking Computer.*DynamicBrakeForce` ≈ 0 en toda la frenada: el eléctrico no se ve ahí.
  Se añaden a la captura las fuerzas en la rueda (`Axle_1_1.PowertrainForceAtWheel` frente a
  `FrictionForceAtWheel`), el reostático (`BrakingController_1`, `Min_Braking_Resistor_1`, amperios)
  y el desnivel (`Axle_1_1.TrackGradient_*`).
- FACT: pico de −0,93 m/s² al pararse (golpe final de la parada).

**Paso 3:** clasificar cada campo (`usado` / `candidato` / `descartado` / `desconocido`) según
[README § Después de recoger datos](README.md#después-de-recoger-datos) y analizar a fondo los
candidatos.
