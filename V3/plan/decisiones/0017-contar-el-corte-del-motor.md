# 0017 — V3 cuenta lo que el motor sigue empujando al quitar la tracción

- **Estado:** Aceptada (usuario: sí, 2026-12-22). **Hecha en el simulador; sin probar en el juego.**
- **Fecha:** 2026-12-22
- **Pregunta de origen:** sesión 31 (Probar llegó a 62,8 mph con un 60 mientras V3 ya frenaba)

## Contexto

- **FACT** (32 cortes, logs de la M7A del 2026-12-21, de 9 a 72 mph): con la palanca a tope, el motor baja a cero en línea recta en
  2,14–2,25 s, vaya la palanca al neutro o al freno. Al acelerar sube igual de despacio (7 veces).
- **FACT** (las frenadas de V3 desde tracción): el freno no entra hasta que el motor llega a cero, aunque la palanca ya esté en él. La
  bitácora decía «~1 s de palanca».
- **FACT:** en la M3A el motor se corta casi al pasar por el neutro; desde la orden gana 0,18 m/s como mucho.
- **FACT** (simulador con ese motor, jugador a tope hasta que V3 frena, 414 casos): V3 pasaba 59 carteles por más de 1 mph, el peor por
  2,9. Casi todos (56) son bajadas pequeñas: V3 empieza a menos de 2 mph por encima del cartel. Los andenes salían bien.
- **INFERENCE:** con menos tracción el corte dura menos, en proporción. Solo se ha medido desde 1,0.

## Decisión

1. **Ficha:** `fisica.json` → `traccion`: `corte_s` (de toda la tracción a cero) y `tope` (la posición con toda). Es opcional: sin ella no
   cambia nada. La M7A, 2,15 s; la M3A no la lleva.
2. **Núcleo** (`nucleo/motor.py`): el mundo estima por la palanca leída qué parte de la tracción lleva el motor (`EstadoTren.motor_s`, lo que
   le queda). El árbitro calcula lo necesario desde donde estará el tren, y a la velocidad que llevará, cuando el motor llegue a cero. Lo
   que empuja sale de la aceleración medida y la cuesta, no de la ficha.
3. **Un cartel cuenta aunque el tren vaya por debajo de su límite**, si con lo que el motor aún empuja lo va a pasar. Con la palanca
   cedida al jugador, no.
4. **Mando:** mientras el motor empuja no se corrige la curva: no hay freno que medir, y la corrección subía a tope.
5. **La zona no cambia:** pasarse del límite vigente acelerando sigue siendo cosa del jugador hasta +0,5 mph.

## Opciones consideradas

1. **Sumar 2 s al tiempo muerto del freno.** Más simple, pero frenaría pronto también en neutro, que es lo normal.
2. **Leer la fuerza del motor** (`fuerza_motor_eje_n`). Más directo, pero no dice cuánto tardará, y no está en todos los trenes.
3. **Estimarlo por la palanca (elegida).**

## Consecuencias

- Mismos 414 casos: 0 carteles pasados, el peor a +0,8 mph. A tope, V3 empieza a frenar unos 33 m antes (mediana).
- La M3A da lo mismo que antes en el simulador, número por número.
- **Simulador:** el tren simulado tiene ese motor. Se arregló además que el conductor llevara la palanca al neutro de golpe mientras V3 la
  bajaba poco a poco: V3 creía que la había movido el jugador y se la cedía. Con las dos cosas la M7A pasa de 156 a 198 paradas de 198.
- **Pendiente:** el freno de la M7A sube a ~0,8 m/s² por segundo, así que en frenadas fuertes tarda más que la `tau_s` de la ficha
  (1,8 m/s² en ~2,5 s). En las normales de V3 (~0,45) no se nota. No está en la ficha.
- **Pendiente, en el juego:** `Probar_Tren.bat` con la M7A y carteles que bajan yendo rápido.
