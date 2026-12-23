# M7A (Metro-North, `RVM_NYH_MNR_M7a-A_C` / `-B_C`)

Fase T0 de [tren-nuevo.md](../../docs/tren-nuevo.md), sin juego (2026-12-08). Desde el 2026-12-21 está en `indice.txt` con ficha provisional, y
desde el 2026-12-22 V3 la conduce. Fuentes: cabeceras del SDK (`cxxheaders-20261113-m3a`) y el perfil `m7` de
tsw-controller-app.

**Ficha provisional (2026-12-21):** `tren.json`, `fisica.json`, `campos.json`, `formaciones.json` (10 coches) y la línea
en `indice.txt`, para medir con `Medir_Tren.bat`. Solo la palanca está medida (catálogo); el resto es de la M3A o
supuesto y lleva «SIN MEDIR». `Medir_Tren.bat --simular m7a_mnr` hace las 12 pruebas. El freno, medido el
2026-12-21 (`logs/medir/20261221T212914Z`) y pasado a `fisica.json` con techo 1,26 (usuario).
Probada con `Probar_Tren.bat` y, el 2026-12-22, conducida con `iniciar_v3.bat` (`logs/20261222T214909Z`).

## Mando

- FACT (SDK): palanca `MasterController`, del mismo tipo que la M3A (`IrregularLeverComponent`).
- INFERENCE (perfil `m7`): de 0,1 a 1, con posiciones en 0,1, 0,4, 0,5, 0,6 y 1 y tramos continuos entre 0,1 y
  0,4 (¿freno?) y entre 0,6 y 1 (¿tracción?); 0,5, ¿neutro? Si es así, vale la familia `curva`.
- FACT (catálogo del puente `20261220m2h`, 2026-12-21, `investigacion/20261221T210955Z_puente/`; `muescas.json`):
  `MasterController`, `ValueMap` entrada → salida: 0 → −2 (**emergencia**, única muesca con bloqueo), 0,1 → −1
  (**freno máximo**) lineal hasta 0,4 → −0,05 (**freno mínimo**), 0,5 → 0 (**neutro**), 0,6 → 0,05 lineal hasta 1 → 1
  (**tracción**). Se confirma lo que suponía el perfil `m7`. Tracción y freno en la misma palanca, como la M3A
  (V3 no la toca en `libre`, 0010).
- FACT: a diferencia de la M3A (bloqueos en 0,64 y 0,85, ADR 0009), entre freno y neutro no hay bloqueo: no hace
  falta reaplicar la orden para cruzar.
- INFERENCE: en `tren.json`, `freno.neutro` 0,5 y `fondo` 0,1; el freno mínimo, 0,4. Falta verlo moviendo la palanca.
- FACT (logs del 2026-12-21 y 22, 8 de 8): recién cargado el escenario no hay tracción hasta que la palanca ha estado una vez en
  neutro; después tira siempre, también del freno a la tracción de un salto. Medir y Probar pasan por neutro la primera vez.
- FACT: `SnowBrake` es una palanca (`SimpleLeverComponent`); en la M3A es un botón. Hay `EmergencyBrakeHandle_L/_R`
  y `ParkingBrakeLever`.

## Freno

- FACT (SDK): `BrakeCylinder_1`, interruptor `SnowBrake` (palanca; en la M3A, botón), `WheelSlip_Fuse` y
  `Axle_1_1.IsSlipping`: hay algo contra el patinaje que la M3A no muestra.
- FACT (Medir_Tren, 2026-12-21, 10 coches, 581 t, seco): frena el doble que la M3A: 0,4 → 0,36, 0,3 → 0,84,
  0,2 → 1,31, 0,1 → 1,80 m/s² (0,1 con una sola frenada). Por debajo de 8 mph frena menos (×0,82). El freno
  entra casi al instante (0,04 s, tau 0,44 s). Tracción hasta 1,5 m/s² a poca velocidad.
- FACT (32 cortes, logs del 2026-12-21, 9–72 mph): el motor tarda 2,14–2,25 s de toda la tracción a cero, y el
  freno no entra hasta entonces. `traccion` en `fisica.json` (ADR 0017).
- FACT (mismos logs): el freno sube a ~0,8 m/s² por segundo; a 0,1 tarda ~2,5 s en dar todo.
- FACT (mismos logs, medir y probar): a 0,1 hay 7 frenadas largas, no una, y dan 1,7–1,84 m/s² en marcha.
- FACT (2026-12-22): 0,1 repetida, 1,81 m/s² en marcha y 1,28 casi parado. El freno se va en ~0,9 s desde 0,3 y ~2 s desde 0,1.
- Techo `decel_max_servicio_ms2` 1,26 (usuario): lo de 0,1 casi parado, hasta repetir la de 0,1.

## Paradas

- FACT (sesión 20261222T214909Z): los campos `HUD.Objetivo.*` valen; 3 andenes a 0,9, 1,1 y 1,2 m antes del punto.

## Seguridad

- FACT (SDK): `BP_NYH_MNR_M7A_ACSES_ATC_V5` hereda de la misma clase que el de la M3A
  (`UACSES_ATC_Service_V5_C`): los mismos campos con otro nombre de componente.
- FACT (SDK): tiene `Acknowledge`, `BP_NYH_MNR_M7a_Alerter` y fusibles de ATC, ACSES, hombre muerto y alerta.
- FACT (misma sesión): el ATC baja de golpe y V3 cumple los 8 s: de 45 a 30 y de 30 a 15 mph en ~6 s, con nieve en el suelo. En las
  dos, la fuerza en la rueda cayó casi a cero un momento con ~1,1 m/s² pedidos. INFERENCE: patinaje.
- FACT (TSW 7, `20261223T191557Z`): ante un rojo, el ACSES cuenta atrás y frena si se llega en marcha a unos 30 m (saltó a 32 m y 7 mph).
  V3 para a 35 m (0014).

## Formaciones

- FACT (Medir_Tren, 2026-12-21 y 22): 10 coches (581 t) y 8 coches (460 t) frenan igual (±1 %): sin física propia.
