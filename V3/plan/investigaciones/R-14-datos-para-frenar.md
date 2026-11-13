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

## Siguiente paso

1. Ampliar el lab: leer `GetDriverAidData`, `GetTrackData`, `GetDistanceToObjective`, las puertas y
   el enclavamiento (nuevos tipos de nombre en H.10, p. ej. `Controller.GetTrackData.Stations`).
2. Captura en el juego **llegando a una estación**: frenar, parar, abrir, cerrar, salir.
3. Varias frenadas a distintas presiones y velocidades para la física (R-12, dos ramas).
