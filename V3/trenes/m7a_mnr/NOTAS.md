# M7A (Metro-North, `RVM_NYH_MNR_M7a-A_C` / `-B_C`)

Fase T0 de [tren-nuevo.md](../../docs/tren-nuevo.md), sin juego (2026-12-08). Aún no está en `indice.txt`: V3 no
la conduce. Fuentes: cabeceras del SDK (`cxxheaders-20261113-m3a`) y el perfil `m7` de
tsw-controller-app. **Nada medido en el juego.**

## Mando

- FACT (SDK): palanca `MasterController`, del mismo tipo que la M3A (`IrregularLeverComponent`).
- INFERENCE (perfil `m7`): de 0,1 a 1, con posiciones en 0,1, 0,4, 0,5, 0,6 y 1 y tramos continuos entre 0,1 y
  0,4 (¿freno?) y entre 0,6 y 1 (¿tracción?); 0,5, ¿neutro? Si es así, vale la familia `curva`.
- UNKNOWN: muescas con bloqueo. Salen del catálogo (T1).

## Freno

- FACT (SDK): `BrakeCylinder_1`, interruptor `SnowBrake` (palanca; en la M3A, botón), `WheelSlip_Fuse` y
  `Axle_1_1.IsSlipping`: hay algo contra el patinaje que la M3A no muestra.
- UNKNOWN: toda la física (T2). No copiar la de la M3A: tracción de alterna.

## Paradas

- UNKNOWN (T3). Los campos `HUD.Objetivo.*` son del juego, no del tren: deberían valer.

## Seguridad

- FACT (SDK): `BP_NYH_MNR_M7A_ACSES_ATC_V5` hereda de la misma clase que el de la M3A
  (`UACSES_ATC_Service_V5_C`): los mismos campos con otro nombre de componente.
- FACT (SDK): tiene `Acknowledge`, `BP_NYH_MNR_M7a_Alerter` y fusibles de ATC, ACSES, hombre muerto y alerta.

## Formaciones

- UNKNOWN.
