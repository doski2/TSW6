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
  | 0,80 · 0,88 · 0,95 · 1,0 | 4 · 5 · 6 · 7 | +1 · +2 · +3 · +4 | Tracción 1–4 |

  Cilindro de freno: 5,8 bar abs. en 0,27; ~2,5 bar en 0,64; 1,01 bar (suelto) en neutro.
- Los B1/B2/B3 de V2 (0,64 · 0,45 · 0,27, en `data/vehicles/m3a_mnr.json`) eran tres puntos de esa
  zona continua. En V3 el freno de la M3A se trata como **eje analógico**.
- FACT/INFERENCE (R-12): **freno híbrido** reostático + aire; la palanca pide **deceleración**
  (0,64 → ~0,39 m/s² … 0,455 → ~0,80, una sola frenada en llano). El cilindro compensa al eléctrico,
  así que la presión no es función de la palanca en marcha.
- **Modelo del freno** (4 capturas, `herramientas/analisis_freno.py`, R-14 § Análisis sin juego,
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

## Constantes del modelo (catálogo 2026-11-14)

- Carga por eje `AxleStaticLoad` 114 961 N (≈ 11,7 t; 4 ejes ≈ 47 t por coche); pasajero 70 kg.
- Rueda 0,393 m de radio; rodadura 0,0004; fricción rueda-carril base 0,25 (mínimo 0,15–0,16).
- Zapatas: `ForceMultiplier` 1,75, `ZeroVelocityFrictionEffort_N` 10 390 N, eficacia mínima con
  lluvia 0,2; cilindro máx. 5,84 bar (`DirectBrakeMaxPressure`), limitadora 6,18 bar.
- Horario de ejemplo: servicio 508, Harlem Line (`herramientas/servicio.py 508`).

## Paquete del tren (ADR 0005)

- `campos.json`: nombre genérico → nombre canónico (I.2). Lo leen las herramientas (I.7).
- `fisica.json`: curva de freno, tiempo muerto, deceleración máxima y deriva (I.1). Borrador.

## Laboratorio

- `lab/candidatos.txt`: parámetros de Simulation que dio HTTP (generado con
  `herramientas/lab_candidatos.py`). El catálogo (F9) los comprueba desde Lua.
- `lab/captura.txt`: lo que se lee en cada muestra (Shift+F9).
- `investigacion/<sesión>/`: catálogos y capturas. **Fuera de git** (D.6c).

## Investigaciones

[R-05](../../plan/investigaciones/R-05-catalogo-de-mandos.md) ·
[R-12](../../plan/investigaciones/R-12-m3a-http-vs-lua.md) ·
[R-13](../../plan/investigaciones/R-13-revision-lab-v2.md)
