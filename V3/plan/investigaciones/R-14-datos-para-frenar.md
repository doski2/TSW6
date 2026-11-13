# R-14 — Qué datos necesita la v1 para frenar, parar y volver a salir

- **Estado:** Abierta (2026-11-13). Búsqueda en cabeceras hecha; falta probar en el juego.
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
| **Masa y longitud de la formación** | Formación del juego o `tsw_hud.db` (`formations`: `length_m`, `car_count`) | — | Masa total para la distancia de frenado; dónde parar según nº de coches | **Necesita código** |
| **Clima** | `WeatherManager` (HTTP lo tenía); en Lua, por buscar | — | Lluvia → adherencia y zapatas | **Necesita código** |
| Distancia desde la **cabeza** del tren | Longitud del coche de cabina y posición de su centro; signo con `bHasPassedThroughLocation` | 13,6 m al parar en NWP | La distancia actual es desde el centro del coche (~13 m de error) | **Necesita código** |
| Dónde parar según el nº de coches | `MoveTo.CachedStopAtPlacement`; `tsw_hud.db` `car_stop_signs` | — | Ya lo resuelve el objetivo; solo como respaldo sin objetivo | No prioritario |
| Confort | `RailVehiclePhysicsComponent0.MaxComfortableDeceleration` 0,447 m/s² (V2, HTTP) | — | Frenar suave en servicio normal | Por leer en Lua |

## Siguiente paso

1. Ampliar el lab: leer `GetDriverAidData`, `GetTrackData`, `GetDistanceToObjective`, las puertas y
   el enclavamiento (nuevos tipos de nombre en H.10, p. ej. `Controller.GetTrackData.Stations`).
2. Captura en el juego **llegando a una estación**: frenar, parar, abrir, cerrar, salir.
3. Varias frenadas a distintas presiones y velocidades para la física (R-12, dos ramas).
