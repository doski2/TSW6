# M3A (Metro-North, `RVM_NYH_MNR_M3a-A_C` / `-B_C`)

Qué se sabe del tren y dónde está. Lo que cambia por versión del juego va en `investigacion/`.

## Mando

- Palanca combinada `MasterController` (`IrregularLeverComponent`), 7 muescas. Freno en la parte
  baja del recorrido (V2: neutro 0,72 · B1 0,64 · B2 0,45 · B3 0,27; ver
  `data/vehicles/m3a_mnr.json` en V2).
- `BrakeCharging` (botón de cargar frenos).

## Física (Simulation)

- Nodos de aire: `BrakeCylinder_1/2`, `BrakeCylinder_Direct_P`, `BrakeCylinderEMG`,
  `BP (AirPipe)`, `MR (AirPipe)`, `Reservoir (MR)`, y `A-23 Braking Computer`.
- Se leen desde Lua con `SimulationRuntime:GetNodePinFloatParameter` (R-13 § paso 0).

## Laboratorio

- `lab/candidatos.txt`: parámetros de Simulation que dio HTTP (generado con
  `herramientas/lab_candidatos.py`). El catálogo (F9) los comprueba desde Lua.
- `lab/captura.txt`: lo que se lee en cada muestra (Shift+F9).
- `investigacion/<sesión>/`: catálogos y capturas. **Fuera de git** (D.6c).

## Investigaciones

[R-05](../../plan/investigaciones/R-05-catalogo-de-mandos.md) ·
[R-12](../../plan/investigaciones/R-12-m3a-http-vs-lua.md) ·
[R-13](../../plan/investigaciones/R-13-revision-lab-v2.md)
