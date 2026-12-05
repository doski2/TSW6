# R-14 — Qué datos necesita la v1 para frenar, parar y volver a salir

- **Estado:** Abierta (2026-11-13). Actualizada 2026-11-20: análisis sin juego de las capturas y build 20261120a por probar.
- **Pregunta del usuario (2026-11-13):** ¿con lo capturado ya se puede calcular una frenada óptima
  en semáforos, reducir en los límites y parar en estaciones? ¿Leer las puertas al frenar y abrir,
  y que el agente sepa cuándo soltar el freno para seguir? ¿Sacar la **distancia objetivo del HUD**
  desde la API y no por OCR como en V2? ¿Sirve la base de datos de servicios?
- **Fuentes:** captura M3A `20261113T223008Z` ([R-12](R-12-m3a-http-vs-lua.md)), cabeceras UE4SS
  (`Desktop\investigacion tsw 6\sdk\cxxheaders-20261113-m3a\TS2Prototype.hpp`), `tsw_hud.db` (V2).

## Respuesta corta

| Para… | ¿Tenemos los datos? | Qué falta |
| ----- | ------------------- | --------- |
| Física del freno (M3A) | **Base sí**: freno continuo y lineal, respuesta 0,1–0,6 s, ~0,7 m/s² | Más frenadas: varias presiones y velocidades, pendiente, freno dinámico (las dos ramas de R-12) |
| Semáforos y límites | **No en V3** todavía. V2 ya leía `GetDriverAidData` desde Lua | Añadirlo al lab y capturar |
| Parar en estaciones | **No**. Encontrada la vía (abajo) | Probar `GetTrackData` y `GetDistanceToObjective` |
| Puertas | **Parcial**: el catálogo ya ve 7 puertas | Capturar su estado al abrir y cerrar |
| Cuándo soltar el freno y salir | **No** | Enclavamiento de puertas + hora de salida + señal |

## Lo encontrado en las cabeceras (FACT, sin probar en el juego)

### Distancia objetivo del HUD (lo que V2 leía con OCR)

- `UTS2HUDObjectiveWidget::GetDistanceToObjective(float& OutDistance)` — el widget del HUD que
  muestra la distancia al objetivo. Se buscaría con `FindFirstOf("TS2HUDObjectiveWidget")`.
  UNKNOWN: unidades (cm o m) y si existe cuando el HUD está oculto.

### Estaciones y marcadores (V2 creía que solo había HTTP)

- `ATS2PrototypePlayerController::GetTrackData(FTS2TrackData& OutData)`: **el mismo controlador y la
  misma forma** que `GetDriverAidData`, que V2 ya llamaba desde Lua sin problemas.
- `FTS2TrackData` = `LastPlayerPosition`, `TrackHeights[]` (alturas de vía: sirve para la pendiente
  que viene y para el mapa de ruta, R-11), `Stations[]` y `Markers[]`.
- `FStationDetail` = `StationName`, **`DistanceToStationCM`**, **`PlatformLength`**, `MarkerType`,
  `MarkerName`.

### Semáforos y límites

- `GetDriverAidData(FTS2DriverAidData&)`: `SpeedLimit`, `NextSpeedLimit`,
  `DistanceToNextSpeedLimit`, `SignalAspectClass`, `DistanceToSignal`, `bSignalIsPermissive`,
  `Gradient`, y las listas `NextSpeedLimits[]` y `NextSignals[]`. V2 lo leía (lab F7 y probe).

### Puertas

- Cada puerta es un componente de mando (`RailVehicleDoorComponent` ← `UDoorV2Component` ←
  `UVirtualHIDComponent`): `CurrentInputValue` (posición), `TargetState`, `LockState` (`EDoorState`,
  `EDoorLockState`). El catálogo de la M3A ya encontró 7.
- `PlayerController:AreDoorsInFormationUnlocked(EDoorSide)` (Left = 1, Right = 2, Both = 3): estado
  de todo el tren.

### Cuándo se puede salir

- La M3A tiene **enclavamiento de tracción por puertas**: la referencia del actor
  `Simulation_HUD_IsInterlockSet_Result` (y `Enum_Interlock_Left/Right`). INFERENCE: mientras está
  puesto, el tren no admite tracción.
- Regla candidata para soltar el freno: puertas cerradas **y** enclavamiento libre **y** señal no
  en rojo **y** hora de salida cumplida (horario). UNKNOWN: si el juego expone «embarque
  terminado».

### ¿Parar o solo pasar? (comentario del usuario: en pasajeros casi siempre es parada)

- `UTS2GameHUDWidget.CurrentObjectiveAction` es el **objetivo actual** del HUD. Su clase lo dice:
  - `UObjectiveActionMoveToComponent`: ir a un punto. **Parar** si `bCheckForStoppingOnTrackMarker`
    / colocación `StopAt`; **pasar** si es un marcador `GoVia` (`bHasPassedThroughLocation`).
    `ConditionTest` (`EObjectiveActionMoveToCondition`: Overlap, Front, Back, Within,
    ContainedWithin) y `ConditionTolerance` dicen cuánto margen hay.
  - `UObjectiveActionCargoComponent`: intercambio de pasajeros, con `MinimumTime` (parada mínima),
    `CurrentTime` y **`bIsConditionMet`** → **cuándo se puede soltar el freno y salir**.
- En la base de datos, `STOP AT LOCATION` frente a `GO VIA LOCATION` dice lo mismo por horario.

### Desnivel

- En vivo bajo el tren: `Simulation/Axle_1_1.TrackGradient_YOVERX` / `_DEG` / `_RAD` (lab, ya en
  `captura.txt`). Por delante: `GetDriverAidData.Gradient` y `GetTrackData.TrackHeights[]`.
- Hace falta para la distancia de frenado: la deceleración medida en llano (R-12) cambia con la
  pendiente.

### Nombre del servicio

- `FTS2PlayerInfo.CurrentServiceName` existe en las cabeceras. UNKNOWN: qué función lo devuelve.

## Base de datos de servicios (`tsw_hud.db`, V2) — sí sirve

- `timetables` (136 743 servicios): `service_name`, `current_service_name`, ruta, formación,
  `start_time`.
- `timetable_entries` (760 875): por parada, `STOP AT LOCATION` con hora (`time1`/`time2`), andén,
  `LOAD/UNLOAD PASSENGERS` con **`waiting_time`** (tiempo de parada, p. ej. `00:02:00`).
- `car_stop_signs` (9 570): carteles de parada por andén con **`max_rail_vehicles`** (dónde parar
  según el número de coches) y posición en la vía.
- `track_markers`, `signals`, `route_markers` (con `platform_length`).
- Uso en V3: con el nombre del servicio se sabe **en qué estaciones parar, cuánto esperar y a qué
  hora salir**; el juego da la distancia en vivo. INFERENCE: la base es de V2 y puede tener huecos
  por ruta; se valida con lo que diga `GetTrackData`.

## Resultados en el juego (2026-11-13/14, M3A, servicio 508, lab `20261114a`–`c`)

Capturas en `trenes/m3a_mnr/investigacion/`: `20261113T230729Z` (4 min, sin parada) y
`20261113T231823Z/captura_231918.jsonl` (6 min 45 s, parada en North White Plains y señal en rojo).

- FACT: **DriverAid funciona en vivo**: límite actual y siguiente, distancia al límite, aspecto y
  distancia a la señal, `bSignalIsPermissive`, pendiente. Nombres reales con mayúscula
  (`DistanceToSignal`, `SpeedLimit`…). Aspecto (`ESignalAspectClass`): **0 = Clear, 1 = Approach,
  2 = Stop**.
- FACT: **listas vacías siempre**: `NextSignals`, `NextSpeedLimits` y `GetTrackData` (`Stations`,
  `Markers`, `TrackHeights`); `LastPlayerPosition` sí llega. INFERENCE: UE4SS no rellena TArray dentro
  de un struct de salida. Alternativas: `tsw_hud.db` por servicio y la posición del objetivo.
- FACT: **distancia objetivo del HUD = 0 siempre** (`GetDistanceToObjective`). Pendiente: probar
  `GetWorldLocation()` del objetivo frente a la posición del tren, o el widget visible correcto.
- FACT: **objetivo**: el HUD apunta al del servicio; bajando por `GetSubActionList()` se llega al
  paso. Servicio **`ServiceName = 508`**, texto «DETÉNGASE EN EL LUGAR», descripción «North White
  Plains, vía 3 - 06:36:00». Paso `ObjectiveAction_MoveToBP_C` con `bCheckForStoppingOnTrackMarker`
  = true (**parar**), `ConditionTolerance` 1000 y `PerfectAccuracyTolerance` 100 (INFERENCE: cm).
- FACT: **secuencia de parada**: `bIsWithinToleranceRange` → true al entrar en la zona (t = 92 s);
  `HasReachedLocation` → true al parar (146,2 s); el servicio pasa a «CARGAR VIAJEROS» (147,8 s);
  puerta FR 0 → 1 en 1,7 s (148,9–150,6 s), cierra en 174–176 s; arranque 179 s.
- UNKNOWN: **«embarque terminado»**: «CARGAR VIAJEROS» está en el servicio sin paso, no se ve
  `bIsConditionMet`, y el objetivo no cambió hasta 322 s. Buscar en los componentes de carga de
  pasajeros de cada coche (`UPassengerCargoModelComponent`).
- FACT: **freno híbrido medido**: a 75 km/h, motor −3 kN + zapatas +2,7 kN (eje 1) y −490 A; por
  debajo de ~15 km/h solo zapatas.
- FACT: **ACSES (activo en el tren, confirmado por el usuario) frena dos veces**: ante la señal en
  rojo (t = 233 s, a ~55 m, `A-23 BrakePos` = −4 con la palanca en freno mínimo y luego en neutro;
  1,1–1,25 m/s²; para a **27,7 m** de la señal) y al bajar el límite de 80 a 56 km/h yendo a ~60
  (t = 390 s, ~1,0–1,1 m/s²). Mientras actúa, la palanca no manda.
- Decisión de alcance (2026-11-14): **ACSES no se modela, pero el agente debe no provocarlo y
  detectar cuándo actúa** (`A-23 Braking Computer.BrakePos` = −4 sin que la palanca lo pida).
- FACT: coste del lab tras el arreglo: p50 1 ms, p95 9 ms (antes 67 ms por `FindAllOf` en cada
  muestra).

## Resultados con lab `20261114d` (captura `20261113T233734Z/captura_233821.jsonl`, 9 min)

- FACT: **distancia al punto de parada** (`HUD.Objetivo.DistanciaParada`, línea recta entre
  `GetFarLocation` del tren y `GetWorldLocation` del objetivo): baja de forma continua desde 529,6 m
  (NWP) y 1 980 m (White Plains). Sustituye a `GetDistanceToObjective` (siempre 0).
- **Corrección (2026-11-14):** en un primer análisis se dijo que llegaba a 0,0 m al parar. **Era un
  error del script** (convertía «sin dato» en 0 cuando el objetivo desaparece). Valores reales al
  dar el juego la parada por buena: **13,6 m** en NWP y **5,2 m** en White Plains.
- INFERENCE: se mide desde el **centro del coche de cabina** (origen del actor), no desde la cabeza
  del tren. Medio coche de la M3A ≈ 13 m: en NWP la cabeza quedó casi en el punto; en White Plains
  ~8 m pasada, dentro de la tolerancia del juego (`ConditionTolerance` 1000 cm = ±10 m).
  Falta: restar la distancia centro → cabeza (longitud del coche) y dar signo (la línea recta nunca
  es negativa: usar `bHasPassedThroughLocation` o el sentido de la marcha).
- Pregunta del usuario: ¿hace falta el punto de parada según el número de coches si ya tenemos el
  objetivo? **No mientras haya objetivo**: el `MoveTo` ya coloca el punto para la formación
  (`bUseStopMarkerPosition`, `CachedStopAtPlacement`). `car_stop_signs` de `tsw_hud.db` queda solo
  como respaldo sin objetivo (conducción libre).
- FACT: **pasajeros** (`Carga.*`, coche de cabina): NWP, puertas a la **derecha**, suben 35 en ~51 s
  (t = 155–206 s); White Plains, puertas a la **izquierda**, bajan 6 y suben 2. **70 kg por
  pasajero** (`Carga.Masa` +2 450 kg).
- FACT: **hora del juego** (`Juego.Hora`) = `2019.11.14-06.31.35` (`AAAA.MM.DD-HH.MM.SS`).
- FACT: **cuándo salir**: el paso «CARGAR VIAJEROS» acaba y el objetivo pasa al siguiente
  `MoveTo` **a la hora de salida del horario**: NWP llega 06:34:01 (adelantado), sale el objetivo a
  06:37:06 (horario 06:37:00); White Plains llega 06:39:55 (25 s tarde), objetivo a 06:40:36
  (horario 06:40:00; INFERENCE: tiempo mínimo de parada ~40 s si se llega tarde).
- Regla candidata para soltar el freno y salir: **objetivo pasa a la siguiente parada + puertas
  cerradas + señal no en Stop** (en NWP la señal estuvo en Stop hasta 06:36:29).
- FACT: `herramientas/servicio.py 508` reproduce el horario del juego (texto del HUD «North White
  Plains, vía 3 - 06:36:00» = `tsw_hud.db`).
- UNKNOWN: **lado de las puertas** en cada parada (derecha en NWP, izquierda en White Plains): no está
  en `tsw_hud.db`; buscar en el andén (`UPlatformComponent`) o en el objetivo.
- FACT: coste p50 3 ms, máx 90 ms (un pico aislado).

## Datos que faltan para el frenado

Pregunta del usuario (2026-11-14): ¿qué más ofrece el modelo de la M3A que sirva para frenar?
Valores del catálogo `20261113T233734Z` (tren parado, freno aplicado).

| Dato | Dónde | Valor visto | Para qué | Estado |
| ---- | ----- | ----------- | -------- | ------ |
| **Demanda de freno 0..1** | `DirectBrakeControlPowered.BrakeInputSignal`, `A-23 Braking Computer.Result` | 0,83 | Lo que el tren pide de verdad (también cuando frena ACSES): mejor que la palanca | En captura |
| **Retardo inicial del freno** | `BrakingInitialNotchDelay.Result` | 1 | Tiempo muerto entre palanca y freno (R-12 midió 0,1–0,6 s) | En captura |
| **Adherencia** | `Axle_1_1.CurrentTrackAdhesion`; `StaticFriction`/`KineticFrictionCoefficient` (base 0,25, mínimo 0,15–0,16) | 1 | Con lluvia u hojas baja y cae la deceleración posible | En captura |
| **Rueda patinando al frenar** | `Axle_1_1.SpeedAtRail_MS` frente a `SpeedAtGround_MS`, `IsSlipping` | iguales | Rueda más lenta que el tren = se pasa de freno | En captura |
| **Zapatas mojadas** | `BrakePad_1_1.BrakeMoisture` (eficacia mínima 0,2) | 0 | Con lluvia las zapatas frenan menos al principio | En captura |
| **Curvas** | `Axle_1_1.TrackCurvature_M-1` / `TrackRadius_M` | 0 | Resistencia extra en curva | En captura |
| Masa por eje / bogie | `Axle_1_1.AxleStaticLoad` 114 961 N (≈ 11,7 t), `Bogie_1.BogieStaticLoad` | — | Masa del coche (≈ 47 t) + pasajeros (70 kg) | Constante (`NOTAS.md`) |
| Resistencia a la rodadura | `Axle_1_1.RollingResistanceCoefficient` 0,0004 | — | Comparar con los ~0,02 m/s² medidos (incluye aire) | Constante |
| Fuerza de las zapatas | `BrakeRigging_1.ForceMultiplier` 1,75; `BrakePad_1_1.ZeroVelocityFrictionEffort_N` 10 390 N; `DirectBrakeMaxPressure` 5,84 bar; `LimitingValve.MaximumPressure` 6,18 bar | — | Modelo de fuerza de freno según presión | Constante |
| **Masa y longitud de la formación** | `URailVehicleComponent`: `GetFormationMassInKg`, `GetFormationLength`, `GetFormation` (`Tren.*`) | — | Masa total para la distancia de frenado; dónde parar según nº de coches | Código en **20261120a**, por probar |
| **Clima** | `AWeatherManager2` vía `GameState.WeatherManager` (`Clima.*`) | — | Lluvia → adherencia y zapatas | Código en **20261120a**, por probar |
| Distancia desde la **cabeza** del tren | Proyección sobre `GetForwardVector` del coche − media `GetLength`; signo con `GetForwardsVelocity` (`HUD.Objetivo.Cabeza`) | 13,6 m al parar en NWP | La distancia actual es desde el centro del coche (~13 m de error) | Código en **20261120a**, por probar |
| Dónde parar según el nº de coches | `MoveTo.CachedStopAtPlacement`; `tsw_hud.db` `car_stop_signs` | — | Ya lo resuelve el objetivo; solo como respaldo sin objetivo | No prioritario |
| Confort | `GetTargetMaxComfortableDeceleration(true)` (`Tren.DecelConfort`); V2 por HTTP: 0,447 m/s² | — | Frenar suave en servicio normal | Código en **20261120a**, por probar |

## Análisis sin juego de las cuatro capturas (2026-11-20)

Herramienta nueva: `herramientas/analisis_freno.py --tren m3a_mnr` (Python puro, repetible con
capturas nuevas). Capturas `20261113T223008Z`, `…230729Z`, `…231823Z` y `…233734Z` (13 792 muestras).

- FACT: `HUD_GetAcceleration` = dv/dt de `HUD_GetSpeed` (correlación 0,991, sesgo 0,002 m/s²).
  Sirve como medida directa de la deceleración.
- FACT: `DriverAid.Data.Gradient` = 100 × `Axle_1_1.TrackGradient_YOVERX`: es la misma pendiente,
  en %. **Positiva = subida** (frena el tren).
- FACT (ajuste con 4 913 muestras en deriva): **resistencia al avance** ≈ 0,0144 + 0,000036·v² m/s²
  (≈ 0,03 m/s² a 20 m/s). Error del modelo: 0,006 m/s².
- INFERENCE: la pendiente que cuenta es la **media bajo todo el tren**, no la del eje 1. Con la del
  eje, el coeficiente sale −5,5; promediando los últimos 260–312 m recorridos sale −7,5/−7,8 y el
  error baja a la mitad. Falta confirmarlo con `Tren.LongitudFormacion` (20261120a). La diferencia
  hasta −9,81 puede ser la inercia de las partes que giran (factor ≈ 1,3) o un tren más largo.
- FACT: **curva palanca → deceleración** (en régimen, deriva restada, ACSES excluido):

  | Palanca | Deceleración (m/s²) | `BrakePos` | Velocidad (m/s) | Muestras |
  | ------- | ------------------- | ---------- | --------------- | -------- |
  | 0,64 | 0,33 | −1,15 | 0,3–20 | 324 |
  | 0,59 | 0,40 | −1,52 | 9–18 | 188 |
  | 0,54 | 0,56 | −1,87 | 7–8 | 22 |
  | 0,49 | 0,68 | −2,26 | 3–5 | 32 |
  | 0,45 · 0,36 | 0,82 · 0,95 | −2,59 · −3,31 | < 1,5 (final de parada) | 9 · 12 |

  Recta: **decel ≈ 1,80 − 2,32 · palanca** (error 0,03 m/s²; cero en 0,78).
- FACT: **`A-23 Braking Computer.BrakePos` es lineal con la palanca**: −6,07 + 7,68 · palanca →
  **−1 en 0,66 (freno mínimo) y −4 en 0,27 (freno máximo)**. Además, **decel ≈ 0,30 · |BrakePos|**
  (−4 → 1,18 m/s²).
- INFERENCE: cuando ACSES pone `BrakePos` = −4 está pidiendo **el freno de servicio máximo**, y por
  eso frenaba a 1,1–1,25 m/s². Para el agente: **la deceleración máxima de servicio es ≈ 1,2 m/s²**.
- FACT: la deceleración **casi no depende de la velocidad** (con 0,64: 0,31–0,37 m/s² entre 0 y
  25 m/s; con 0,59: 0,39–0,46). El aire compensa al reostático (R-12). El agente puede tratar la
  palanca como «pide deceleración».
- FACT: **respuesta a la palanca**, de neutro a freno: **tiempo muerto 0,5–0,6 s, 63 % a 1,2–1,55 s**.
  Con el freno ya aplicado: tiempo muerto 0–0,3 s y 63 % a 0,4–0,8 s (8 escalones).
- Falta (en el juego): frenadas fuertes (0,27–0,45) **en marcha** (hoy solo las hay por debajo de
  1,5 m/s), frenadas con **pendiente** marcada, con **lluvia**, y la formación (masa y longitud)
  para comprobar la pendiente media.

## Build 20261120a (escrito sin juego; probado el 2026-12-05, ver abajo)

Lo que el lab intenta leer de nuevo (los nombres están en `lab/captura.txt` y el detalle en `ue.lua`):

| Nombre | Fuente (cabeceras) | Para qué |
| ------ | ------------------ | -------- |
| `Tren.Longitud`, `.LongitudFormacion`, `.MasaFormacion`, `.MasaCoche`, `.Coches`, `.IndiceCabina` | `ARailVehicle.RailVehiclePhysicsComponent` (`URailVehicleComponent`): `GetLength`, `GetFormationLength`, `GetFormationMassInKg(true)`, `GetFormation(FrontToBack)` | Masa y longitud reales, pendiente media, dónde va la cabina |
| `Tren.DecelConfort` | `GetTargetMaxComfortableDeceleration(true)` | Deceleración «de confort» del propio juego |
| `Tren.DistanciaFrenado`, `.DistanciaFrenado2` | `GetStoppingDisplacement(true)` / `2` | **Distancia de frenado que calcula el juego**, para compararla con la nuestra |
| `Tren.VelocidadAdelante` | `GetForwardsVelocity` | Velocidad con signo (sentido respecto al eje del coche) |
| `Tren.LadoDesbloqueado`, `.PuertasDesbloqueadas` | `GetDoorSidesForDoorLockState(Unlocked)`, `AreDoorsInFormationUnlocked(Both)` | Lado de las puertas abiertas en la formación |
| `Tren.EnAnden`, `.AndenDentro`, `.AndenLado` | `GetOccupiedPlatformMarkerData` (salidas por referencia) | **Lado del andén** antes de abrir. `config.LEER_ANDEN = false` lo apaga si da problemas |
| `HUD.Objetivo.Longitudinal`, `.Lateral` | (objetivo − centro del coche) proyectado sobre `GetForwardVector` | Distancia con signo; la lateral ≈ 0 si el objetivo está en la vía |
| `HUD.Objetivo.Cabeza` | longitudinal × sentido de la marcha − media longitud del coche | **Distancia desde la cabeza del tren**, negativa si se ha pasado |
| `HUD.Objetivo.Precision`, `.Puntuacion`, `.EnMarcador`, `.RangoPrecision` | `MoveTo`: `GetStopAtPlacementAccuracy`, `GetStopAtPlacementScorePercentage`, `IsVehicleIntersectingNetworkMarker`, `CachedStopAtPlacement` | **Cómo puntúa el juego la parada**: el objetivo del agente |
| `HUD.Objetivo.Pasos` | `GetSubActionList()` del servicio (2 niveles; solo se escribe cuando cambia) | Ver la lista de pasos y encontrar «cargar viajeros» |
| `HUD.Objetivo.Carga.*` | siguiente `UObjectiveActionCargoComponent`: `bIsConditionMet`, `DoorSide`, `CurrentTime`, `MinimumTime`, `WaitTime` | **Embarque terminado** y lado de las puertas desde el objetivo |
| `Clima.Lluvia`, `.Humedad`, `.Temperatura`, `.NieveSuelo`, `.Tormenta` | `AWeatherManager2` (`GameState.WeatherManager`) | Lluvia → adherencia y zapatas mojadas |

El catálogo (F9) guarda además `contexto.formacion` (coche a coche), `contexto.pasos` (3 niveles),
`contexto.paso_carga`, `contexto.parada`, `contexto.tren`, `contexto.tren_marcha` y `contexto.clima`.

UNKNOWN que debería resolver la primera captura: las unidades de `GetLength` (se supone cm), si el
origen del actor es el centro del coche, si `GetFormation` devuelve la lista, cómo devuelve UE4SS las
salidas por referencia que no son struct, y si «CARGAR VIAJEROS» es un `Cargo` dentro de la lista
del servicio.

## Resultados con lab `20261120a` (2026-12-05, M3A, servicio 508)

Sesión `20261205T082829Z`: `catalogo.json`, `captura_083757.jsonl` (95 s: embarque en North White
Plains y salida) y `captura_084118.jsonl` (4 min 15 s: dos paradas completas y frenadas fuertes).
UE4SS v3.0.1. Sin cuelgues; `LEER_ANDEN = true` no da problemas. Muestreo: mediana 102 ms, lectura
~10 ms. Herramientas: `analisis_parada.py <captura>` y `analisis_freno.py --tren m3a_mnr`.

**Catálogo (F9), FACT:**

- `contexto.formacion`: 6 coches A-B-A-B-A-B, 25,51 m (25,91 entre topes), 4 ejes; A 49,5 t, B 58,2 t.
  `GetFormation` sí devuelve la lista.
- `contexto.tren`: formación 155,48 m, 323,2 t vacía; `DecelConfort` −0,447 m/s² (= 1 mph/s);
  `IndiceCabina` 1. **Longitudes en metros** (se suponían cm).
- `contexto.clima`: se lee (−3,4 °C; lluvia, nubes, viento 0).
- Textos con tilde («North White Plains, vía 3») se guardan bien en UTF-8.

**Paradas (`captura_084118`), FACT:**

| | Parada 1 | Parada 2 |
| --- | --- | --- |
| `HUD.Objetivo.Cabeza` al parar | **+51,2 m** (corto) | **−2,1 m** (pasado) |
| `DistanciaParada` (centro del 1.er coche) | 64,0 m | 10,6 m |
| Nota del juego (`Precision` / `Puntuacion`) | 0,9 / **88,6 %** | 1,0 / **100 %** |
| Puertas (`DoorSide` = `LadoDesbloqueado`) | lado 2; se abren a los 18 s | lado 2; a los 2 s |

- `DistanciaParada` − `Cabeza` = 12,75 m = medio coche: las dos miden lo mismo cerca de la parada.
- **`Cabeza` y `Longitudinal` solo valen cerca de la parada**: son proyección en línea recta sobre el
  eje del coche; a 2–3 km, en curva, crecen aunque el tren avance. `DistanciaParada` sí baja con lo
  recorrido (2956 → 2583 m en ~375 m de marcha). INFERENCE: para frenar desde lejos usar
  `DistanciaParada` y pasar a `Cabeza` en los últimos cientos de metros; por confirmar dónde se separan.
- La nota es generosa: 51 m corto todavía da 88,6 %.
- Lado de puertas: **1 = izquierda, 2 = derecha** (FACT: con lado 2 se abren `FR`/`BR` y con lado 1
  `FL`/`BL`; confirmado por el usuario en la sesión v4: derecha, derecha, izquierda).

**Embarque, FACT** (`ObjectiveAction_CargoBP_C`, dos paradas):

- Mientras dura el paso de carga existen `HUD.Objetivo.Carga.*` y no los del `MoveTo`; al acabar, al
  revés. Por eso salen ~15 campos vacíos por muestra: no son fallos de lectura.
- Secuencia: `State` 4 → `bIsConditionMet` = **true** y `State` 5 → `State` 8 (0,4 s) → puertas
  bloqueadas y nuevo `MoveTo`. En la parada 1 la puerta se cerró 1,7 s **antes** de
  `bIsConditionMet`. `Carga.Pasajeros` sube durante el embarque (24 → 44).
- `HUD.Objetivo.Pasos` solo trae el paso en curso (no el árbol entero); el `Cargo` aparece al
  llegar a la estación, no antes (`contexto.paso_carga` = null en marcha).

**Distancia de frenado del juego, FACT:** `Tren.DistanciaFrenado` = v²/(2·0,447) en metros, la
distancia **a deceleración de confort** (10 m/s → 111,8 m). Frenando de verdad (0,7–0,86 m/s²) el
tren para en la mitad. Sirve de referencia de «frenada cómoda», no de límite.

**Freno (6 capturas de la M3A), FACT con la salvedad indicada:**

| Palanca | Decel. (m/s²) | v (m/s) | BrakePos |
| --- | --- | --- | --- |
| 0,32 | 0,87 | 10–18 | −3,61 |
| 0,43 | 0,70 | 0,3–25 | −2,77 |
| 0,59 | 0,40 | 9–18 | −1,52 |
| 0,64 | 0,33 | 0–20 | −1,15 |

- `BrakePos` = −6,07 + 7,68·palanca se repite exacto (−1 en 0,66, −4 en 0,27).
- Ajuste lineal: decel = 0,057 + 0,239·|BrakePos| → 1,0 m/s² en −4. **Choca** con el ACSES medido en
  noviembre (−4 → 1,1–1,25 m/s²). INFERENCE: la curva se empina cerca del máximo, o el ACSES suma
  algo más. Falta una frenada a **0,27** en marcha para cerrarlo (hecha: ver § Con UE4SS v4).
- A baja velocidad frena más (0,36 a < 1,5 m/s → 0,95 m/s²): zapatas.
- Respuesta con el freno ya aplicado: 63 % en 0,2–0,8 s (desde neutro, 1,2–1,5 s).
- Deriva con 6 capturas: a = −0,0148 − 0,000029·v² − 7,7·pendiente (media 260 m).

**Sin valor nunca (7 campos):** `Tren.AndenDentro`, `Tren.AndenLado` (las salidas por referencia de
`GetOccupiedPlatformMarkerData` no llegan a Lua), `Tren.VelMaxFormacion`, `Carga.MinimumTime`,
`Carga.WaitTime`, y `bIsConditionMet`/`CurrentTime` en el `MoveTo` (no los tiene). Con UE4SS v4
`AndenDentro`/`AndenLado` **sí llegan** (abajo).
`HUD.Objetivo.LongitudFormacion` está en **cm** y vale la formación − 5,2 m (15 028 con 6 coches /
155,48 m; 20 212 con 8 / 207,30 m).

### Con UE4SS v4.0.0 (2026-12-05, sesión `20261205T091138Z`, servicio 308, 8 coches)

Instalación limpia (`Win64\ue4ss\`), mismos ajustes (motor 4.26, dx11). Captura
`captura_092942.jsonl` (5,5 min, 3 paradas, frenadas a 0,45, 0,36 y **0,27**).

- **Igual que la v3**: 864 lecturas de Simulation en el catálogo, 0 errores; periodo 100 ms de
  mediana (p95 0,12 s), lectura 4 ms. Catálogo en 19 ms (v3: 90 ms).
- **Nuevo con la v4**: `Tren.AndenDentro`/`AndenLado` llegan (las salidas por referencia que no son
  struct ya pasan a Lua). Quedan 5 campos sin valor nunca.
- Formación de 8 coches: 207,3 m, 431 t vacía + 40 t de viajeros (`MasaFormacion` cambia con la carga).
- Paradas: cabeza −2,5 m → 100 %; +38,8 m → 92,2 %; −109 m → 79,3 %.

**Freno a fondo (palanca 0,27, BrakePos −4), FACT:** 0,87–0,91 m/s² en marcha (10–25 m/s), 1,0 a
4–8 m/s y 1,05–1,10 por debajo de 4 m/s. Cierra la duda del máximo: **0,91 en marcha**. El ACSES de
noviembre (1,1–1,25) queda sin explicar; INFERENCE: se midió a baja velocidad.
Corrección en `analisis_freno.py`: antes descartaba todo BrakePos −4 como ACSES; ahora solo si la
palanca no está a fondo.

**Freno combinado (eje 1 del coche de cabina), FACT:**

| Palanca | % eléctrico en marcha | Aire (kN/eje) | Decel. |
| --- | --- | --- | --- |
| 0,65 | 45–50 % | 3–4 | 0,32 |
| 0,60 | 30–34 % | 5–6 | 0,39 |
| 0,45 | 18–24 % | 11–12 | 0,63 |
| 0,27 | 14 % | 19–20 | 0,89 |

- El freno eléctrico (`PowertrainForceAtWheel`, `A-23 … DynamicBrakeForce`) tiene un **tope de
  ~3,3 kN por eje**; el aire pone el resto.
- **Se apaga por debajo de ~4 m/s** y el aire lo sobrecompensa (cilindro 0,45: 3,2 → 4,0 bar): con la
  misma palanca el tren frena **~15 % más** al final. La v1 debe aflojar en los últimos 4 m/s.
- INFERENCE: con las fuerzas de un solo eje no cuadra la deceleración del tren (24 ejes × fuerza /
  masa = 1,4 frente a 0,87); los otros coches reparten distinto.

**Masa, FACT con pocas muestras:** con la misma palanca, 8 coches y 460 t frenan un 6–9 % menos que
6 coches y 330 t (0,45: 0,64 frente a 0,70; 0,65: 0,31 frente a 0,33), con un 40 % más de masa.
INFERENCE: el tren compensa casi toda la carga (pesaje de carga); la curva sirve para las dos
formaciones con un pequeño ajuste.

## Siguiente paso

0. ~~Probar el build 20261120a en el juego~~ ✅ 2026-12-05 (arriba).
0b. ~~Frenada a 0,27 en marcha~~ ✅ 2026-12-05. Falta con lluvia.
1. Ampliar el lab: leer `GetDriverAidData`, `GetTrackData`, `GetDistanceToObjective`, las puertas y
   el enclavamiento (nuevos tipos de nombre en H.10, p. ej. `Controller.GetTrackData.Stations`).
2. Captura en el juego **llegando a una estación**: frenar, parar, abrir, cerrar, salir.
3. Varias frenadas a distintas presiones y velocidades para la física (R-12, dos ramas).
