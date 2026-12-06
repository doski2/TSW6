# M3A (Metro-North, `RVM_NYH_MNR_M3a-A_C` / `-B_C`)

Qué se sabe del tren y dónde está. Lo que cambia por versión del juego va en `investigacion/`.

## Mando

- Palanca combinada `MasterController` (`IrregularLeverComponent`).
- FACT (usuario + captura `20261113T223008Z`, 2026-11-13): **tracción en 4 muescas** y **freno
  continuo de 0 a 100 %** (el HUD lo muestra sin muescas).

  | `CurrentInputValue` | `CurrentNotchID` | `CurrentOutputValue` | Qué es |
  | ------------------- | ---------------- | -------------------- | ------ |
  | 0,27 → 0,63 | 1 | −2,00 → −1,08 (lineal) | Freno continuo (máximo en 0,27) |
  | 0,64 | 2 | −1,05 | Freno mínimo |
  | 0,72 | 3 | 0 | Neutro |
  | 0,85 · 0,90 · 0,95 · 1,0 | 4 · 5 · 6 · 7 | +1 · +2 · +3 · +4 | Tracción 1–4 (corregido con el catálogo `20261205T221801Z`; antes ponía 0,80 · 0,88) |

  Cilindro de freno: 5,8 bar abs. en 0,27; ~2,5 bar en 0,64; 1,01 bar (suelto) en neutro.
- FACT (puente M2, `investigacion/20261205T220257Z_palanca/`, 2026-12-05): **escribir la palanca
  con el puente** (`CurrentInputValue`):
  - Cada orden la mueve **de un salto** (un ciclo, ~0,1 s): no hay velocidad de palanca.
  - **No cruza la muesca 0,64 de una vez**, en ningún sentido: 0,72 → 0,45 o 0,27 se queda en 0,64 y
    hace falta **una segunda orden**; 0,27/0,40 → 0,72 igual. Entre 0,27 y 0,64 va directa.
  - **Entre 0,64 y 0,72 no hay posiciones**: 0,68 vuelve sola a 0,72 y 0,66 a 0,64 (al extremo
    más cercano). El punto `[0.66, 0.30]` de `fisica.json` es en la práctica 0,64.
  - Lo que tarda es el cilindro: con 0,45 desde neutro, 63 % en ~1,4 s (101 → 414 kPa en ~3 s);
    con freno ya aplicado, 0,5–0,8 s. `BrakePos`: 0,64 → −1,15; 0,50 → −2,23; 0,45 → −2,62;
    0,40 → −3,01; 0,27 → −4,0; 0,72 → 0.
  - Con el puente `20261205m2b` (reaplica la orden, contrato § 7.2) cada cruce llega con **una
    orden** en 2 ciclos (~0,2 s); pedir 0,68 o 0,66 hace parpadear la palanca 5 ciclos y queda en
    0,72 / 0,64 (`saltos_3_reaplicar_m2b.jsonl`).
- FACT (puente `20261206m2d`, `humo_puente --suelto`, 2026-12-06): tras la orden «suelto» el jugador
  mueve la palanca con el teclado y el mod no la toca. **Mientras se mueve se leen posiciones de paso
  entre muescas** (0,65, 0,68, 0,705, 0,73) que luego se asientan (0,64, 0,72): una lectura suelta
  de `CurrentInputValue` no es por fuerza una posición estable.
- **Cómo guarda el juego las muescas** (SDK `cxxheaders-20261113-m3a`, `TS2Prototype.hpp`):
  `UIrregularLeverComponent` tiene `Notches: TArray<FIrregularLeverNotch>` con
  `{MinimumInputValue, MaximumInputValue, bBlocker}` y `ValueMap: TArray<{InputValue, OutputValue,
  LinearOutputValueInterval}>`. Una muesca con mínimo < máximo es una **zona continua**; con
  mínimo = máximo, un **punto**. Entre muescas no hay posiciones (`NotchSnapSensitivity` lleva al
  más cercano). `bBlocker` = la muesca para la palanca al cruzarla (FACT, abajo).
  `ULeverBaseComponent` da además `GetNotchCount()`, `GetNotchRange(i)`,
  `FindSurroundingNotchIndices(valor, bConstrainingOnly)`, `TargetInputValue`, `LeverConstraints`,
  `BlockedMin/MaxInputValue` y `LockLeverRange` (quizá lo que usa ACSES para limitar la palanca).
- FACT (catálogo del puente `20261205m2c`, `investigacion/20261205T221801Z/catalogo.json`): las
  muescas y el mapa de `MasterController` salen del juego. `NotchSnapSensitivity` = 1. (El
  explorador de V2 leyó 7 de 8: recorría el `TArray` desde 0 y en UE4SS empieza en 1.)

  | Índice (`CurrentNotchID`) | Entrada | `bBlocker` | Salida (`ValueMap`) | Qué es |
  | --- | --- | --- | --- | --- |
  | 0 | 0 | no | −3 | Emergencia |
  | 1 | 0,27 – 0,63 | no | −2 → lineal (intervalo 0,01) | Freno continuo |
  | 2 | 0,64 | **sí** | −1,05 | Freno mínimo: para la palanca al cruzarla |
  | 3 | 0,72 | no | 0 | Neutro |
  | 4 | 0,85 | **sí** | +1 | Tracción 1: también para la palanca |
  | 5 · 6 · 7 | 0,90 · 0,95 · 1,0 | no | +2 · +3 · +4 | Tracción 2–4 |

  Al cargar el tren la palanca está en 0 (emergencia), fuera del rango del freno de la v1.
- **La emergencia (0) no se usa** (usuario, 2026-12-05): una vez aplicada, el tren frena del todo
  aunque se suelte la palanca. Lo confirma la prueba: de 0 a 0,27 con el puente, el cilindro siguió
  en **6,2 bar**, por encima de los ~5,7 del máximo de servicio, con `BrakePos` −4. Nunca se pide
  (está fuera del rango del freno) y `humo_puente`, si la encuentra, pide el fondo y no suelta.
  **Rearme** (usuario): hay que volver a llenar el depósito de aire (INFERENCE: el botón
  `BrakeCharging`, «cargar frenos»). Rearmada, palanca en 0,72 y cilindro a 1,01 bar.
  UNKNOWN: qué campo dice que la emergencia está activa y cuánto tarda en cargar el aire.

- Los B1/B2/B3 de V2 (0,64 · 0,45 · 0,27, en `data/vehicles/m3a_mnr.json`) eran tres puntos de esa
  zona continua. En V3 el freno de la M3A se trata como **eje analógico**.
- FACT/INFERENCE (R-12): **freno híbrido** reostático + aire; la palanca pide **deceleración**
  (0,64 → ~0,39 m/s² … 0,455 → ~0,80, una sola frenada en llano). El cilindro compensa al eléctrico,
  así que la presión no es función de la palanca en marcha.
- **Modelo del freno** (4 capturas, `herramientas.analisis_freno`, R-14 § Análisis sin juego,
  2026-11-20):
  - `A-23 Braking Computer.BrakePos` = −6,07 + 7,68 · palanca: **−1 en 0,66, −4 en 0,27**.
  - Deceleración pedida ≈ **0,30 m/s² por unidad de `BrakePos`** (máximo de servicio ≈ 1,2 m/s², el
    mismo que usa ACSES). Casi independiente de la velocidad entre 0 y 25 m/s.
  - Respuesta desde neutro: tiempo muerto 0,5–0,6 s, 63 % a 1,2–1,55 s. Con freno ya aplicado:
    0–0,3 s y 0,4–0,8 s.
  - Deriva: resistencia ≈ 0,0144 + 0,000036·v² m/s²; pendiente media bajo el tren (≈ 260–312 m)
    con coeficiente ≈ −7,5 m/s² por unidad (INFERENCE, por confirmar con la longitud de la
    formación). `DriverAid.Gradient` = 100 × pendiente del eje; positiva = subida.
- Nodos del reostático: `TractionBrakingContactor`, `BrakingController_1/2`, `Min_Braking_Resistor_1/2`,
  `TM_1_1…2_2` (motores DC).
- UNKNOWN: cómo pasa el juego de la palanca al % del HUD. Se añade
  `HUD_GetTrainBrakeHandle` a la captura para medirlo.
- `BrakeCharging` (botón de cargar frenos).

## Seguridad (ACSES/ATC)

- El usuario lo lleva **activo**. Frena solo ante rojo y al bajar el límite con exceso
  (R-14): `A-23 Braking Computer.BrakePos` = −4 y la palanca deja de mandar; 1,1–1,25 m/s².
- El agente no lo modela, pero **no debe provocarlo** y debe **detectar** cuándo actúa.

## Física (Simulation)

- Nodos de aire: `BrakeCylinder_1/2`, `BrakeCylinder_Direct_P`, `BrakeCylinderEMG`,
  `BP (AirPipe)`, `MR (AirPipe)`, `Reservoir (MR)`, y `A-23 Braking Computer`.
- Se leen desde Lua con `SimulationRuntime:GetNodePinFloatParameter` (R-13 § paso 0).

## Freno medido (7 capturas, hasta 2026-12-05)

- `BrakePos` = −6,07 + 7,69·palanca (−1 en 0,66, −4 en 0,27). Decel. en marcha: 0,64 → 0,33 ·
  0,59 → 0,40 · 0,45 → 0,66 · 0,32 → 0,87 · **0,27 (máximo) → 0,91 m/s²**. Valores en `fisica.json`.
- **Freno combinado**: eléctrico de los motores con tope ~3,3 kN/eje + aire. 50 % eléctrico a 0,65,
  14 % a 0,27. **Por debajo de ~4 m/s el eléctrico se apaga** y el aire sobrecompensa: con la misma
  palanca frena ~15 % más al final (0,27: 1,05–1,10). Aflojar en los últimos 4 m/s.
- Masa: 8 coches y 460 t frenan un 6–9 % menos que 6 coches y 330 t con la misma palanca: el tren
  compensa casi toda la carga (R-14 § Con UE4SS v4).
- Con el freno ya aplicado responde en 0,2–0,8 s (63 %); desde neutro, 1,2–1,5 s.
- `Tren.DistanciaFrenado` del juego = v²/(2·0,447): distancia a deceleración **de confort**.

## Parada y embarque (lab 20261120a, 2026-12-05)

- Formación de 6 coches A-B-A-B-A-B, 155,48 m, 323 t vacía; coche 25,51 m (A 49,5 t, B 58,2 t).
  Las longitudes del lab van **en metros**.
- Distancia a la parada: `HUD.Objetivo.DistanciaParada` (por la vía, vale desde lejos) y
  `HUD.Objetivo.Cabeza` (cabeza del tren, con signo; solo vale cerca: es línea recta).
- Nota del juego: `Precision`/`Puntuacion`. 51 m corto → 88,6 %; 2 m pasado → 100 %.
- Embarque terminado: `HUD.Objetivo.Carga.Property.bIsConditionMet` (`CargoBP`, `State` 4 → 5 → 8).
  Lado: `Carga.Property.DoorSide` = `Tren.LadoDesbloqueado` = `Tren.AndenLado` (este último antes
  de abrir; solo con UE4SS v4): **1 izquierda, 2 derecha** (confirmado con las puertas `FL`/`FR`).
- También hay servicios de 8 coches (308): 207,3 m, 431 t vacía + viajeros.
- No llegan a Lua: `Tren.AndenDentro`/`AndenLado`, `VelMaxFormacion`, `Carga.MinimumTime`/`WaitTime`.

## Constantes del modelo (catálogo 2026-11-14)

- Carga por eje `AxleStaticLoad` 114 961 N (≈ 11,7 t; 4 ejes ≈ 47 t por coche); pasajero 70 kg.
- Rueda 0,393 m de radio; rodadura 0,0004; fricción rueda-carril base 0,25 (mínimo 0,15–0,16).
- Zapatas: `ForceMultiplier` 1,75, `ZeroVelocityFrictionEffort_N` 10 390 N, eficacia mínima con
  lluvia 0,2; cilindro máx. 5,84 bar (`DirectBrakeMaxPressure`), limitadora 6,18 bar.
- Horario de ejemplo: servicio 508, Harlem Line (`python -m autopiloto.herramientas.horario 508`).

## Paquete del tren (ADR 0005)

- `campos.json`: nombre genérico → nombre canónico (I.2). Lo leen las herramientas (I.7).
- `fisica.json`: curva de freno, tiempo muerto, deceleración máxima y deriva (I.1). Borrador.
  El primer punto es `[0.64, 0.33]` (medido); antes `[0.66, 0.30]`, de la recta de `BrakePos`.
- `muescas.json`: muescas de cada palanca, generado con `herramientas.muescas` desde el catálogo
  `20261205T221801Z` (0009). La carga comprueba que el neutro y cada punto de la curva son
  posiciones válidas; `humo_puente` ajusta `--freno` y avisa si el juego cambia las muescas.

## Laboratorio

- `lab/candidatos.txt`: parámetros de Simulation que dio HTTP (generado con
  `autopiloto.herramientas.lab_candidatos`). El catálogo (F9) los comprueba desde Lua.
- `lab/captura.txt`: lo que se lee en cada muestra (Shift+F9).
- `investigacion/<sesión>/`: catálogos y capturas. **Fuera de git** (D.6c).

## Investigaciones

[R-05](../../plan/investigaciones/R-05-catalogo-de-mandos.md) ·
[R-12](../../plan/investigaciones/R-12-m3a-http-vs-lua.md) ·
[R-13](../../plan/investigaciones/R-13-revision-lab-v2.md)

## Agente en vivo, solo mirando (Fase 5, paso 1, 2026-12-06)

Sesión `logs/20261206T003442Z_*` (fuera de git), conduce el usuario hasta el andén:

- **Límite siguiente 0 y distancia 0:** el juego los da cuando no sabe cuál es el cartel siguiente
  (parado al cargar y en marcha a 10 mph). No es un cartel: la política lo ignora (antes pedía
  `emergencia`).
- **La distancia a la parada desaparece al parar:** por debajo de ~0,1 m/s fallan `HUD.Objetivo.Cabeza`
  y `DistanciaParada`. El log de conducción usa la última vista (≤ 2 s). Última: 0,35 m a 0,12 m/s →
  parada ~0,3 m antes del punto. Ojo para retener en el andén (paso 3): sin distancia, la política
  del andén ya no ve la parada.
- Tras parar fallan también `HasReachedLocation` y `bCheckForStoppingOnTrackMarker`, y vuelve
  `Carga.bIsConditionMet`.
- 32 s con todo congelado (velocidad, distancias) y la parada sin dato: el usuario dice que es normal
  al empezar la ruta en la cochera (el juego aún no da datos); no es un fallo.
- Sesión `20261206T003926Z` (tres estaciones, conduce el usuario): el cartel siguiente se ve a
  ~1 km (35 mph a 1049 m, 65 mph a 962 m). Paradas del usuario: 0,3 m antes, 9,3 m pasado y 1,1 m
  antes. En sombra, las `emergencia` del agente salen cuando el usuario frena más tarde que su plan
  (calcula desde la trayectoria del usuario): no dicen cómo habría parado el agente.
- **Curva frente al juego:** en la tercera, palanca 0,53 → 0,46–0,52 m/s² medidos; la curva pide
  0,55 para 0,47. El tren frena algo más de lo que dice la curva (para el paso 5).

