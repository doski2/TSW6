# R-16 — Segundo cartel y segundo semáforo

**Estado:** ✅ **se leen** (3.ª prueba, lab `20261220a`, 2026-12-20): los ganchos dan la lista entera de carteles y
semáforos. Los carteles ya van en el puente y en V3 ([0013](../decisiones/0013-carteles-por-delante.md)), por probar en el
juego. El segundo semáforo, todavía no.

## Por qué

Hoy V3 solo ve el **próximo** cartel (`DriverAid.Data.NextSpeedLimit`). Con 60 → 45 → 20 no sabe del 20
hasta pasar el 45, y puede no llegar (al usuario le pasa en la 323). Con el segundo cartel, el árbitro
elegiría solo el que más freno pide (sesión 19). El panel 2 ya tiene un hueco para él.

## Cuánto mejoraría (simulador, 2026-12-20)

`python -m autopiloto.herramientas.segundo_cartel [--mph 60 45 20]`: el V3 de hoy frente a una política de prueba que
también ve los carteles de detrás (hasta 1500 m, como la barra del HUD). 9 casos por separación: pendiente
−1,5 / 0 / +1,5 % y un tren que frena 0,85 / 1 / 1,15 de lo medido. El conductor acelera siempre que V3 no frena.
Casos que cruzan el **último** cartel a más de 1 mph por encima, y el peor:

| Entre los dos carteles | 60→45→20, hoy | 70→60→45, hoy | 90→75→25, hoy | Con el segundo (las tres) |
| --- | --- | --- | --- | --- |
| 150 m | 8 de 9 (+14,2 mph) | 9 de 9 (+6,8) | 9 de 9 (+44,5) | 0 de 9 |
| 200 m | 3 de 9 (+8,8) | 3 de 9 (+3,5) | 9 de 9 (+42,0) | 0 de 9 |
| 250 m | 1 de 9 (+2,7) | 0 de 9 | 9 de 9 (+39,3) | 0 de 9 |
| 300–400 m | 0 de 9 | 0 de 9 | 9 de 9 (+36,5 a +30,6) | 0 de 9 |
| 500 m | 0 de 9 | 0 de 9 | 7 de 9 (+24,0) | 0 de 9 |
| 600 m | 0 de 9 | 0 de 9 | 3 de 9 (+16,5) | 0 de 9 |
| 800 m | 0 de 9 | 0 de 9 | 0 de 9 | 0 de 9 |

- Con el segundo cartel, ninguna `emergencia`, y la deceleración máxima es 0,64 m/s² (0,77 en 90→75→25); hoy llega a 1,20.
- Cuesta tiempo solo cuando hace falta: en 60→45→20, de 14 s (a 150 m) a 0 s (a 800 m).
- No hace falta tocar el árbitro: basta un objetivo más por cartel (confirma la INFERENCE de la sesión 19).
- Límites: distancias exactas y solo simulador. V3 no ha cambiado: falta leer el dato en el juego y el sí del
  usuario, porque toca los carteles.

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

## Resultado de la 1.ª prueba (lab `20261209a`, captura `20261209T222153Z/captura_222303`)

5392 muestras (9 min), M3A, de día, hacia Crestwood. Foto del usuario a las 07:37:48: semáforo verde a
1618 ft, cartel de 40 a 1799 ft y en la barra de ruta 40 y 35.

- FACT: se encuentra el widget `HUDRouteInfoPanelWidget_C` y sus propiedades sueltas se leen:
  `MaxShown` = 7, `MaximumDistanceShown` = 1500 (INFERENCE: m; la barra enseña «1 MI»),
  `SpeedLimitVisible` y `NextSignalVisible` = true.
- FACT: las tres listas del panel (`Next Speed Limits`, `NextFoundSignals`, `Stations`) llegan **vacías
  siempre** (`{}`), y también las de `GetDriverAidData` con UE4SS v4. Los sueltos del DriverAid
  sí: `NextSpeedLimit` 60 / 45 / 40 mph y `NextSpeedLimitPosition`.
- INFERENCE: el blueprint usa esas listas solo mientras dibuja (variables de paso) o UE4SS no las
  recorre. No se sabe cuál de las dos: lo dirá `GetArrayNum` en la 2.ª prueba.

## 2.ª prueba (lab `20261209b`)

Cabeceras: cada marca de la barra es un widget hijo con sus datos, dentro de las capas `NextSpeeds` y
`NextSignals` del panel: `UHUDRouteInfoSpeedLimitWidget_C` (`Speed Quant`,
`DistanceToNextSpeedLimit`, `RestrictionType`, `Range`) y `UHUDRouteInfoSignaleWidget_C`
(`AspectClass`, `DistanceToNextSpeedLimit`). La build lee:

- `HUD.Ruta.CartelesHUD` y `SemaforosHUD`: los hijos de cada capa (`GetAllChildren`), con si son visibles;
- `HUD.Ruta.Tamanos`: `GetArrayNum` de las listas del panel (¿vacías de verdad?);
- `HUD.Ruta.Instancias`: cuántos widgets vivos de cada clase (`FindAllOf`, a 1 Hz).

`r16_listas` deduce las unidades de la distancia de los hijos comparando con `DistanceToNextSpeedLimit`
(cm) del DriverAid. Los pasos son los mismos de abajo.

### Resultado de la 2.ª prueba (captura `20261209T223945Z/captura_224024`, 5911 muestras, 10 min)

- FACT: `GetArrayNum` de las listas del panel = 0 siempre: están **vacías de verdad**, no es que no
  se puedan recorrer.
- FACT: los hijos del panel (`CartelesHUD`, `SemaforosHUD`) no llegan nunca (falla la lectura).
- FACT: **hay 2 paneles de ruta vivos**; el lab usa el primero que encuentra. Los widgets de marca sí
  viven y cambian con la marcha: 3–4 de cartel (`HUDRouteInfoSpeedLimitWidget_C`) y 5–8 de semáforo.
- INFERENCE: el primer panel no es el de la pantalla (el otro sería el del HUD que se ve).

## 3.ª prueba (lab `20261220a`: lo de la `20261209c` y los ganchos)

Las dos vías van en la misma captura: así basta una sesión de juego.

### Marcas vivas (de la `20261209c`, que no se llegó a probar)

- `HUD.Ruta.MarcasCarteles` y `MarcasSemaforos`: **todos** los widgets de marca vivos (`FindAllOf`, 1 Hz),
  cada uno con nombre, si se ve, padre, velocidad o aspecto, distancia y rango. No pasa por el panel.
- `HUD.Ruta.Paneles`: por cada panel vivo, nombre, si se ve, tamaño de sus listas y cuántos hijos tiene
  cada capa (o el error).

`r16_listas` usa, por orden: ganchos, marcas vivas y visibles, hijos y listas del panel. Los pasos son los mismos.

### Ganchos (vía 2, `mods/TSW6Lab/Scripts/ganchos.lua`)

`RegisterHook` en cuatro funciones del HUD, solo mientras dura la captura. Cada una deja una lista:

| Función | Campo | Qué recibe |
| --- | --- | --- |
| Panel `UpdateSpeedLimitInfo` | `HUD.Ruta.GanchoCarteles` | La lista entera de carteles |
| Panel `UpdateNextSignalInfo` | `HUD.Ruta.GanchoSemaforos` | La lista entera de semáforos |
| Marca `SetSpeed` | `HUD.Ruta.GanchoMarcasCarteles` | Un cartel por llamada: velocidad, distancia, tipo |
| Marca `SetSignalColor` | `HUD.Ruta.GanchoMarcasSemaforos` | Un semáforo por llamada: aspecto, distancia |

- Las dos últimas están por si UE4SS tampoco da las listas en un gancho (UNKNOWN): sus datos son valores sueltos.
- `HUD.Ruta.Ganchos` (1 Hz): si cada gancho está puesto, cuántas veces ha llamado el juego y el último error. Con
  0 llamadas, el HUD no usa esa función; con llamadas y sin lista, UE4SS no la da.
- Copia un fotograma de cada 100 ms y no guarda objetos del juego.
- **Si el juego se cierra o va a tirones al empezar la captura:** `M.GANCHOS = false` en `config.lua` del lab y
  volver a instalar; lo demás se captura igual.
- Si funciona, llevarlo al puente es otro paso: hoy el puente no pone ganchos en el juego.

### Resultado de la 3.ª prueba (captura `20261220T163049Z/captura_163643`, 546 muestras, 57 s)

M3A, límite de 60. Foto del usuario a las 06:39:53: 45 mph a 1635 ft (498 m), semáforo verde a 1915 ft (584 m); en la
barra, 45, 60 y 75.

- FACT: los **cuatro ganchos funcionan**, sin errores: 545 de 546 muestras con datos (~47 llamadas por segundo).
  UE4SS sí da las listas dentro de un gancho.
- FACT: cuadra con la foto. Dentro de ese mismo segundo: 45 a 481 m, 60 a 1383 m, 75 a 1441 m y semáforo a 566 m (los
  18 m menos, iguales en los dos, son lo que el tren recorre en 0,7 s).
- FACT: cuadra con el DriverAid: el mismo cartel siguiente, a 1,4 m de mediana; el semáforo, a 1,3 m. Una muestra
  discrepa, al cambiar la lista. Distancias en **cm**, velocidades en m/s, ordenadas de cerca a lejos.
- FACT: la lista **repite** cada cartel de la misma velocidad (45, 45, 45…) y llenó siempre el tope de 24 del lab, que
  en el peor caso llegaba a ~1740 m. En el puente: quedarse solo con los **cambios** de velocidad antes de cortar.
- FACT: las marcas (`SetSpeed`) llegan sin repetir, pero solo lo que cabe en la barra. Mejor la lista entera.
- FACT: **la lista puede perder un cartel un rato.** Al pasar el 45 (06:40:11) desapareció el de 60 a ~900 m y volvió a
  los 8 s, ya a 699 m. El DriverAid hizo lo mismo: es del juego, no del gancho. UNKNOWN: por qué, y si pasa con uno
  que baja. V3 lo recuerda 10 s (0013).
- FACT: los semáforos llegan hasta ~7 km con su aspecto (10–11).
- La captura no es más lenta que sin ganchos (10 ms de mediana, 11 antes); eso no mide lo que tarda el propio gancho.
- Sin probar: carteles seguidos **que bajan** (aquí, 45 → 60 → 75), con el panel de ruta oculto y una sesión larga.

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
| Los hijos de la barra dan los carteles | Leerlos en el puente (1 Hz basta para el 2.º cartel) |
| Solo los ganchos dan los carteles | Llevar al puente el gancho que funcione (contrato) y medir lo que cuesta |
| Nada, tampoco los ganchos | La vía 3 (HTTP): preguntar antes |
| DriverAid ya llega con UE4SS v4 | Usar esa (no depende del HUD) |
