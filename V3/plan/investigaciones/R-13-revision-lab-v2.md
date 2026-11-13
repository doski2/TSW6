# R-13 — Revisión del laboratorio Lua de V2 (`ApiExplorerMod`)

- **Estado:** Hecha (2026-11-13, sin juego). Primer paso de la **Fase L**.
- **Desbloquea:** diseño de `TSW6Lab` (V3), [R-12](R-12-m3a-http-vs-lua.md) paso 2.
- **Fuentes:** `mods/ApiExplorerMod/Scripts/` (12 módulos, ~2 520 líneas, build `20261006a`),
  `data/lab_exports/exports/` (27 sesiones, 323 y M3A), `docs/v2/PLAN_API_EXPLORER.md`,
  instalación de UE4SS en el PC.

## Qué es

Mod UE4SS que hace **fotos** del tren al pulsar una tecla y las guarda como JSON en
`data/lab_exports/exports/<sesión>/`.

| Tecla | Módulo | Qué captura |
| ----- | ------ | ----------- |
| F5 | `hud_batch.lua` | 16 funciones `HUD_Get*` del tren |
| F6 | `controls.lua` | Palancas (de una lista de nombres), puertas, pista de tipo de mando |
| F7 | `driver_aid.lua` | `GetDriverAidData`: límites, señales, pendiente |
| Shift+F5 | `formation.lua` | Intento de leer `Simulation` (presiones, ejes, tracción) |
| Shift+F6 | `reflect.lua` | Funciones y propiedades del actor y de `Simulation` |
| Shift+F7 | `modes.lua` | Marca de tiempo para cruzar con HTTP en Python |

Piezas comunes: `bridge.lua` (carpeta de sesión), `serialize.lua` (JSON propio), `config.lua`
(listas de nombres y rutas HTTP), `util.lua` (lecturas seguras), `context.lua` (controlador y tren).

## Qué funcionó (se conserva en V3)

- FACT: **HUD.** Las `HUD_Get*` se llaman con tablas de salida (`actor:HUD_GetSpeed(out)`) y
  devuelven bien velocidad, aceleración, agujas de freno, mandos, amperímetro… en la 323 y la M3A.
- FACT: **DriverAid.** `controller:GetDriverAidData(struct)` da límite actual y siguiente, señal,
  distancias y pendiente.
- FACT: **Palancas por nombre.** Si se conoce el nombre, `actor.MasterController` da un
  `IrregularLeverComponent` válido con `CurrentInputValue`, `CurrentNotchID` y la lista `Notches`.
- FACT: **Escribir fuera de Program Files.** El juego no puede escribir en el repo instalado; el lab
  usa un fichero puntero (`Documents\TSW6\lab_root.txt`) o `TSW6_LAB_DIR`. Buena idea, se mantiene.
- FACT: **Reglas de seguridad** que salieron caras: todo en `pcall`, `ExecuteInGameThread` para
  tocar UE, y **nunca** introspección (`GetClass`, `ForEachProperty`, `GetFullName`) sobre objetos
  con `IsValid() == false`: da `EXCEPTION_ACCESS_VIOLATION` nativo que `pcall` **no** captura
  (crash del juego en la sesión `20260830T205643Z`).

## Qué falló y por qué

1. **El catálogo depende de listas fijas.** Mandos (`CONTROL_PROBE_NAMES`, 17 nombres), puertas
   (16) y nodos de Simulation (9) están escritos a mano en `config.lua`. El lab solo encuentra lo que
   ya sabías. En la M3A encontró **3 palancas**; HTTP muestra **~100 componentes** de mando
   ([R-12](R-12-m3a-http-vs-lua.md)). `pairs()` sobre un objeto UE no enumera sus propiedades, así
   que el «barrido» por `pairs` no añade nada.
2. **El reflect del actor nunca funcionó.** En las 12 sesiones con Shift+F6, el actor del tren sale
   válido pero con **0 funciones y 0 propiedades**. En cambio `SimulationComponent` sí da 3
   funciones y 7 propiedades. UNKNOWN: por qué falla en la clase del tren (es una clase de
   Blueprint). Sin esto no hay catálogo real desde Lua.
3. **Simulation se buscó por el camino equivocado.** El lab pedía los nodos como si fueran
   propiedades (`sim["BrakeCylinder_1_1"]`): devuelve un objeto **no válido** sin campos. Además
   usaba nombres de la 323 en la M3A (allí son `BrakeCylinder_1`, no `BrakeCylinder_1_1`). El
   componente solo expone `GetAsset`, `GetSimulation` y `ResetSimulation`; los nodos viven dentro
   del grafo (`SimulationGraphInstance`, clase `SimulationRuntime`, **válido**), y nadie miró qué
   funciones tiene ese objeto. V2 cerró la vía («riesgo de crash; usar HTTP»).
4. **Las rutas HTTP eran supuestas.** `http_guess` inventa la ruta HTTP equivalente
   (`CurrentFormation/0/Function.HUD_GetSpeed`) sin comprobarla. Se mezclan datos medidos con
   supuestos.
5. **Fotos sueltas, no series.** Cada tecla guarda un JSON que **sobrescribe** el anterior
   (`hud_batch.json`; la plantilla de notas pide renombrarlo a mano). Hora con precisión de
   segundos. No sirve para comparar con HTTP en el mismo instante ni para ver cómo evoluciona la
   presión al frenar.
6. **Listas duplicadas con el probe** («mantener en sync con TelemetryProbeMod»).
7. **Sin tests.** Nada de `serialize`, `bridge` o lecturas se prueba fuera del juego.

## Pistas nuevas (no se probaron en V2)

1. **Volcado de cabeceras de UE4SS (`Ctrl+H`).** El mod `Keybinds` ya está activo en tu
   `mods.txt`: `Ctrl+H` genera las cabeceras C++ de todas las clases cargadas
   (`Win64\CXXHeaderDump\`). Ahí estarían, **sin tocar nada en vivo**: las funciones de
   `SimulationRuntime`, la estructura de las referencias `Simulation_*` del actor, las librerías de
   funciones de simulación y todos los componentes de mando de la M3A. Es la forma segura de saber
   qué llamar antes de llamarlo. En V2 nunca se hizo.
2. **Reflejar `SimulationRuntime`** (el objeto vivo del grafo, que **sí** es válido) en vez de los
   nodos sueltos.
3. **Las referencias `Property.Simulation_*` del actor** ([R-12](R-12-m3a-http-vs-lua.md)): el
   propio blueprint lee el grafo con ellas. Con las cabeceras se sabrá qué función las resuelve.
4. **Enumerar componentes de verdad** (p. ej. `GetComponentsByClass` del actor), que devuelve
   objetos válidos, en vez de adivinar nombres.

## Qué se lleva V3 (requisitos de `TSW6Lab`)

| # | Requisito | Viene de |
| - | --------- | -------- |
| 1 | Catálogo por **enumeración** (componentes, propiedades, funciones), no por listas de nombres | Fallos 1 y 2 |
| 2 | Antes de cualquier reflect, `IsValid()`; nunca tocar nodos no válidos | Regla de V2 |
| 3 | Simulation solo por la vía que digan las cabeceras (runtime o referencias), nunca por nombre de nodo | Fallo 3 |
| 4 | Captura **continua** a JSONL con hora fina (`os.clock` + hora del juego), Lua y HTTP a la vez | Fallo 5, H.12 |
| 5 | Nombres canónicos estilo ruta HTTP (H.10); la ruta HTTP se **comprueba**, no se supone | Fallo 4 |
| 6 | Sin listas por tren en Lua; lo que haga falta llega del paquete del tren | Fallo 6, 0004 |
| 7 | Tests con busted para formato, puente y nombres | Fallo 7, H.5 |
| 8 | Se mantiene: puntero a carpeta de salida, `pcall`, `ExecuteInGameThread`, teclas con antirrebote | Lo que funcionó |

## Siguiente paso

**Paso 0 (en el juego, 1 minuto, lo hace el usuario):** con la M3A cargada y en cabina, pulsar
**`Ctrl+H`** y esperar a que termine (puede congelar unos segundos). Después, Claude analiza
`Win64\CXXHeaderDump\` sin juego. Con eso se diseña la parte de Simulation del lab V3 sabiendo qué
funciones existen.

Después: escribir `TSW6Lab` mínimo con los requisitos de arriba.

## Resultado del paso 0 — volcado de cabeceras (2026-11-13)

`Ctrl+H` en cabina de la M3A: `SDK generated in 1.07 seconds`, 1 048 ficheros (6,9 MB). Copia en
`Desktop\investigacion tsw 6\sdk\cxxheaders-20261113-m3a\` (el siguiente `Ctrl+H` borra la del
juego). No va a git: es código generado del juego. Ficheros clave: `TS2Prototype.hpp` (motor del
juego, 20 444 líneas) y `RVM_NYH_MNR_M3a.hpp` (la clase de la M3A).

### Por qué V2 no podía leer Simulation

- FACT: los nodos son **estructuras** (`FSimulationNode_BrakeCylinder`, `FSimulationNode_AirPipe`…),
  guardadas en `USimulationRuntime.Nodes` (`TArray<FSimulationRuntimeNode>`). No son objetos UE, así
  que `sim["BrakeCylinder_1"]` nunca podía devolver algo válido.

### Cómo se lee (dos vías, ninguna toca objetos no válidos)

1. FACT: **`USimulationRuntime`** (se obtiene con `actor.Simulation:GetSimulation()`, válido según
   V2) tiene:

   ```cpp
   float GetNodePinFloatParameter(FName NodeName, FName ParameterName, int32 PinIndex);
   int32 GetNodePinIntParameter(FName NodeName, FName ParameterName, int32 PinIndex);
   bool  GetNodePinBooleanParameter(FName NodeName, FName ParameterName, int32 PinIndex);
   TMap<FName, int32> CachedNodeIndexMap;   // lista de nodos por nombre
   ```

   Argumentos simples: nombre del nodo, nombre del parámetro y pin (las referencias del actor usan
   `PinIndex = -1`). **Es la vía recomendada para el lab.**
2. FACT: **`UPhysicsFunctionLibrary`** (librería de Blueprint) tiene
   `GetSimulationNodeParameterAsFloat(WorldContextObject, FSimulationComponentParameterReference)`,
   `DoesSimulationNodeExist(...)` y `BindFloatSimulationNodeParameterChangedEvent(...)` (aviso cuando
   cambia un valor, sin leer en cada tick). Es lo que usa el blueprint de la M3A con sus 24
   referencias `Simulation_*`.

### Catálogo

- Nodos: de `CachedNodeIndexMap` / `Nodes[i].Name` del runtime.
- Parámetros de cada nodo: **no** están en las cabeceras (viven en los pines). INFERENCE: se toman
  del volcado HTTP ([R-12](R-12-m3a-http-vs-lua.md): `Pressure`, `Pressure_BAR`, `PistonForce`…) y
  el lab comprueba uno a uno si Lua devuelve lo mismo.
- Mandos: todos son `UVirtualHIDComponent` (palancas: `UIrregularLeverComponent`). Se enumeran con
  `actor:K2_GetComponentsByClass(VirtualHIDComponent)`: objetos válidos, sin listas de nombres.
- `Enum_Brake`, `Enum_Throttle`… de la M3A son índices del enum `E_US_BBM122` (mensajes del panel),
  no datos de física → `descartado`.

### Primer catálogo en el juego (2026-11-13, build `20261113a`, M3A-B)

- FACT: **Simulation se lee desde Lua.** 105 nodos (`runtime.Nodes`), 864 candidatos `ok`,
  520 `sin_nodo` (los subnodos tipo `Axle_1_1/Axle`), 0 errores, **9 ms** el catálogo entero.
- FACT: valores coherentes con freno aplicado: `BrakeCylinder_1.Pressure` = 581 940 Pa
  (`Pressure_BAR` 5,819; `Pressure_BAR_G` 4,806 = 5,819 − 1,013), `PistonForce` 24 496 N,
  `A-23 Braking Computer.BrakePos` = −4.
- FACT: **`Pressure_BAR` es parámetro del grafo**, no conversión de la HTTPAPI (UNKNOWN 2 cerrado).
- FACT: `FName("…")` funciona desde Lua (UNKNOWN 3, parte 1).
- FACT: `K2_GetComponentsByClass` devuelve una **tabla Lua**, no un TArray con `:ForEach` → 0 mandos.
  Corregido en build `20261113b` (`ue.recorrer` acepta las dos formas).
- FACT (build `20261113b`, 22:30): **58 mandos** sin listas de nombres (V2 encontraba 3):
  35 `PushButtonComponent`, 9 `IrregularLeverComponent`, 7 `RailVehicleDoorComponent`,
  5 `SimpleLeverComponent`, `DeadmanFootSwitch` y `HandbrakeCrank`. `MasterController` en
  `CurrentInputValue` 0,27 (B3 según V2), `CurrentNotchID` 1, `CurrentOutputValue` −2.
- INFERENCE: 286 de los 864 `ok` valen 0. Un parámetro inexistente podría devolver 0 en vez de
  error: hay que distinguirlo comparando con HTTP y con la captura (si nunca cambia).

### UNKNOWN (a comprobar en el lab, en este orden)

1. Que `GetNodePinFloatParameter("BrakeCylinder_1", "Pressure", -1)` devuelva lo mismo que HTTP.
2. Si `Pressure_BAR` es un parámetro real del grafo o una conversión que hace la HTTPAPI.
3. Cómo pasar un `FName` y un `TSubclassOf` desde Lua en UE4SS 3.0.1 (`FName("…")`,
   `StaticFindObject("/Script/TS2Prototype.VirtualHIDComponent")`).
