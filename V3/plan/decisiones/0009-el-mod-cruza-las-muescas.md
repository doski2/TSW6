# 0009 — El mod cruza las muescas reaplicando la orden

- **Estado:** Aceptada (2026-12-05)
- **Fecha:** 2026-12-05
- **Pregunta de origen:** prueba de humo de M2 en el juego ([SESIONES 2026-12-05 (3)](../SESIONES.md))
- **Investigaciones relacionadas:** `trenes/m3a_mnr/NOTAS.md` § Mando, capturas en
  `trenes/m3a_mnr/investigacion/20261205T220257Z_palanca/`
- **Revisa:** [contrato-mod.md](../../docs/contrato-mod.md) § 7.2 (modo `entrada`) y § 7.3

## Contexto

FACT (puente `20261205m2` en el juego, M3A):

- Cada escritura de `CurrentInputValue` mueve la palanca de un salto (~0,1 s): no hay velocidad de
  palanca.
- **No cruza la muesca 0,64 de una vez**, en ningún sentido: 0,72 → 0,45 se queda en 0,64 y hace
  falta otra escritura. Entre 0,27 y 0,64 va directa.
- Entre 0,64 y 0,72 no hay posiciones: 0,68 vuelve a 0,72 y 0,66 a 0,64.

Con el contrato 3.0 tal cual, el mod escribe una vez por `id` y la orden solo llegaba gracias a los
reintentos de Python (C4), medio segundo por reintento.

## Opciones consideradas

1. **El mod reaplica (elegida):** si lo leído tras escribir no es lo pedido, el mod vuelve a escribir
   lo mismo en los ciclos siguientes, con un tope. No necesita saber dónde están las muescas.
2. **El adaptador de Python manda dos órdenes:** no toca el mod, pero cada tren tendría que declarar
   sus muescas y Python tardaría un ciclo de ida y vuelta más por cada cruce.

## Decisión

**Aceptada (2026-12-05, usuario): opción 1.**

- Modo `entrada`: si lo leído en el ciclo anterior se aleja de lo pedido más de 0,005, el mod
  reescribe **el mismo valor**, una vez por ciclo y como mucho 5 veces por orden
  (`puente_config.lua`). `ciclo.orden.ejes.<eje>.reaplicada` dice cuántas. Una orden nueva empieza
  la cuenta.
- El mod sigue sin decidir: no cambia el valor ni sabe de muescas.
- Si tras las 5 no llega, lo resuelve Python como hasta ahora (§ 7.3, C4).

## Consecuencias

- Probado en el juego (build `20261205m2b`): 0,72 ↔ 0,45 y 0,72 ↔ 0,27 llegan con una orden en
  2 ciclos (~0,2 s).
- Sirve para otros trenes con muescas sin cambiar nada en Python.
- Pedir una posición que el juego no admite (0,68 en la M3A) hace parpadear la palanca 5 ciclos.
  Por eso Python sabe las posiciones válidas: `trenes/<id>/muescas.json`, sacado del catálogo
  (`Notches`, `bBlocker`), con `config.muescas.Muescas` (`valida`, `ajustar`, `bloqueos_entre`).
  La carga rechaza una curva con puntos entre muescas (el 0,66 de la M3A pasó a 0,64).
- Si el jugador o ACSES mueven la palanca justo después de una orden, el mod podría devolverla a lo
  pedido durante como mucho 5 ciclos (0,5 s). Desde [0011](0011-el-jugador-toma-la-palanca.md)
  (contrato 3.2) Python lo nota con `antes` y manda «suelto» en uno o dos ciclos.
