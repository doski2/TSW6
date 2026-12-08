# 0006 — Freno de la M3A corregido con el lab 20261120a

- **Estado:** Aceptada (2026-12-05)
- **Fecha:** 2026-12-05
- **Pregunta de origen:** [PREGUNTAS § J.2](../preguntas/h-k.md#j2-correcciones-a-la-0005-con-lo-medido-el-2026-12-05)
- **Investigaciones relacionadas:** R-14
- **Revisa:** [0005](0005-organizacion-tras-fase-l.md) I.2 e I.5 (no la sustituye: corrige tres
  valores con lo medido)

## Contexto

La 0005 se escribió el 2026-11-20 con cuatro capturas de noviembre. El 2026-12-05 se probó el lab
`20261120a` en el juego (sesiones `20261205T082829Z` con UE4SS v3 y `20261205T091138Z` con v4,
servicios 508 y 308, 6 y 8 coches). Detalle en
[R-14](../investigaciones/R-14-datos-para-frenar.md) y `trenes/m3a_mnr/NOTAS.md`.

- FACT: **freno a fondo (palanca 0,27, `BrakePos` −4) = 0,91 m/s² en marcha** y 1,05 m/s² por debajo
  de 4 m/s. La 0005 suponía ≈ 1,2 m/s² (ajuste lineal de noviembre).
- FACT: el ACSES midió 1,1–1,25 m/s² en noviembre. Sin explicar (INFERENCE: frenadas a baja
  velocidad, donde el aire refuerza).
- FACT: **freno combinado**: el eléctrico tiene un tope (~3,3 kN por eje) y el aire pone el resto.
  Por debajo de ~4 m/s el eléctrico se apaga y, con la misma palanca, el tren frena ~15 % más.
- FACT: con 8 coches y 460 t frena un 6–9 % menos que con 6 coches y 330 t. El tren compensa casi
  toda la carga.
- FACT: `HUD.Objetivo.Cabeza` vale cerca de la parada (es la distancia con signo desde la cabeza del
  tren), pero desde lejos crece en las curvas aunque el tren avance (proyección en línea recta).
  `HUD.Objetivo.DistanciaParada` baja con lo recorrido desde 3 km. Cerca de la parada se diferencian
  en medio coche (12,75 m).

## Opciones consideradas

1. **Dejar la 0005 como está** y corregirlo al escribir el núcleo. Así el error (1,2 frente a 0,91)
   se arrastra a la Fase 1 y a los tests.
2. **Corregir ahora los tres puntos (elegida).** Son datos, no cambian la organización de la 0005.

## Decisión

**Aceptada (2026-12-05): opción 2.**

1. **Techo para no provocar ACSES (0005 I.5): 0,91 m/s² en marcha**, en lugar de 1,2. Es la
   deceleración máxima de servicio medida (`fisica.json` → `decel_max_servicio_ms2`). La política
   sigue frenando con la de confort (0,447 m/s², `Tren.DecelConfort`) y deja el máximo para
   emergencias.
2. **Distancia a la parada (0005 I.2), en dos campos:**
   - `dist_parada_m` → `HUD.Objetivo.DistanciaParada` (centro del primer coche, en línea recta).
     Vale desde lejos.
   - `dist_parada_cabeza_m` → `HUD.Objetivo.Cabeza` (desde la cabeza, negativa si se ha pasado).
     Solo vale cerca de la parada.
   - La política de andén usa `dist_parada_m` desde lejos y pasa a `dist_parada_cabeza_m` cerca de la
     parada. **Dónde se cambia es UNKNOWN**: se mide en la próxima captura (R-14 § Falta).
     **Enmienda (2026-12-08):** medido en las sesiones 11–13. Por debajo de 200 m la diferencia es siempre
     12,75 m: se cambia a 150 m y a `dist_parada_m` se le quitan (`tren.json` → `parada`).
   - `dist_parada_centro_m` desaparece (ya está en `campos.json` y `analisis_parada.py`).
3. **Curva de mando (0005 I.1) con dos datos más**, ya en `trenes/m3a_mnr/fisica.json`:
   - `refuerzo_baja_v`: por debajo de `v_ms` (4 m/s), la deceleración se multiplica por `factor`
     (1,15). La curva sigue siendo una lista de puntos; esto es un dato opcional de la familia
     `curva`, no una familia nueva.
   - Masa: por ahora una nota (−6 a −9 % de 330 a 460 t). Pasa a ser un dato cuando haya más
     frenadas iguales con 6 y 8 coches.

## Consecuencias

- Más fácil: los tests y el núcleo de la Fase 3 parten de valores medidos y no de un ajuste.
- Más difícil: la política de andén tiene que manejar dos fuentes de distancia y el cambio entre
  ellas.
- A revisar: el ACSES de 1,1–1,25 m/s² (¿solo a baja velocidad?), la lluvia y el efecto de la
  masa. Cuando la 323 tenga sus datos, comprobar si `refuerzo_baja_v` le sirve o es solo de la M3A.
