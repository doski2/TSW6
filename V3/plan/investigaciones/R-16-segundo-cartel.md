# R-16 — Segundo cartel y segundo semáforo

**Estado:** prueba preparada sin juego el 2026-12-09 (sesión 21, lab `20261209a`); falta hacerla en el juego.

## Por qué

Hoy V3 solo ve el **próximo** cartel (`DriverAid.Data.NextSpeedLimit`). Con 60 → 45 → 20 no sabe del 20
hasta pasar el 45, y puede no llegar (al usuario le pasa en la 323). Con el segundo cartel, el árbitro
elegiría solo el que más freno pide (sesión 19). El panel 2 ya tiene un hueco para él.

## Lo que se sabía

- FACT (R-14, UE4SS v3, 2026-11-13): `GetDriverAidData` rellena los campos sueltos, pero sus listas
  `NextSpeedLimits` y `NextSignals` llegan **vacías siempre**. INFERENCE: UE4SS no rellena un TArray
  dentro de un struct de salida.
- FACT (cabeceras del SDK, `HUDRouteInfoPanelWidget.hpp`): el panel de ruta del HUD,
  `UHUDRouteInfoPanelWidget_C`, guarda las listas en **propiedades**: `Next Speed Limits`
  (`TArray<FSpeedLimit>`, el nombre lleva espacios), `NextFoundSignals` (`TArray<FFoundSignalAspect>`)
  y `Stations` (`TArray<FStationDetail>`), además de `MaxShown` y `MaximumDistanceShown`.
- FACT (lab y puente): una propiedad TArray sí se recorre desde Lua (`runtime.Nodes`, `Notches`).
- `FSpeedLimit`: `Value.Value` (FSpeedQuantity; INFERENCE: m/s como `NextSpeedLimit`),
  `DistanceToNextSpeedLimit` (INFERENCE: cm), `RestrictionType`. `FFoundSignalAspect`: `Value`
  (0 verde, 1 anuncio, 2 rojo), `DistanceToNextSignal`.

## Qué prueba la build `20261209a` del lab

Solo lee. En la misma captura (Shift+F9, `trenes/m3a_mnr/lab/captura.txt`):

1. **Vía 1, otra vez:** `DriverAid.Data.NextSpeedLimits` y `NextSignals`, ahora con UE4SS v4.
2. **Vía 1b, nueva:** `HUD.Ruta.Carteles`, `Semaforos` y `Estaciones`, que son las propiedades del panel de ruta, más
   `HUD.Ruta.Clase` (qué widget encontró) y `MaxShown`, `MaximumDistanceShown`, `SpeedLimitVisible`
   y `NextSignalVisible`.

Si las dos fallan, la siguiente build prueba la vía 2: `RegisterHook` en
`UpdateSpeedLimitInfo(Distance, Speed, SpeedLimits, CurrentSpeedLimit)` del mismo widget. La vía 3
(HTTP) queda para el final, porque 0005 la deja fuera de la v1.

## La prueba en el juego (usuario)

Durante la prueba, V3 no conduce: solo puede estar activo un mod.

1. Con el juego cerrado: `powershell -ExecutionPolicy Bypass -File V3\herramientas\lab_instalar.ps1`
   (modo lab).
2. Abrir el juego con la M3A en un tramo con **dos carteles seguidos** (mejor si bajan, p. ej. 60 → 45 → 20)
   y algún semáforo. Con el **panel de ruta del HUD visible** (el que enseña los próximos límites).
3. Antes del tramo, **Shift+F9** (en `UE4SS.log` debe salir `[TSW6Lab]` con la captura empezada).
4. Conducir a mano pasando los dos carteles. Mientras tanto, **apuntar o hacer una foto** de lo
   que enseña el HUD (p. ej. «45 a 420 m, 20 a 930 m»), con la hora del juego.
5. Si se puede: ocultar el panel de ruta del HUD un rato y volver a mostrarlo (¿deja de actualizarse?).
6. **Shift+F9** para parar. Al terminar: `lab_instalar.ps1 -Modo puente` para volver a V3.

Claude lo analiza con `python -m autopiloto.herramientas.r16_listas` (la captura más reciente).

## Qué se decide con el resultado

| Resultado | Siguiente |
| --- | --- |
| El panel da 2+ carteles y coinciden con el HUD | Añadir `HUD.Ruta.Carteles` al puente (contrato) y a `campos.json`; después, el segundo objetivo (sesión 19, punto 3) |
| Solo con el HUD visible | Preguntar al usuario si le vale llevar el panel de ruta siempre a la vista |
| Vacías o sin widget | Build con la vía 2 (`RegisterHook`) |
| DriverAid ya llega con UE4SS v4 | Usar esa (no depende del HUD) |
