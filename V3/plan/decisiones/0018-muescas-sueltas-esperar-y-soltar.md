# 0018 — Con muescas sueltas, V3 espera a la muesca y suelta antes

- **Estado:** Propuesta (2026-12-23). **Hecha en el simulador; sin probar en el juego.**
- **Fecha:** 2026-12-23
- **Pregunta de origen:** sesión 37, la ficha de la Class 323 (Fase 4)

## Contexto

- **FACT** (logs de V2, 1 h): la palanca de la 323 (`PowerBrakeHandle`) solo frena en −0,2, −0,4 y −0,6: 0,52, 0,82 y 1,07 m/s². La M3A y la
  M7A tienen una zona continua.
- **FACT** (simulador, con el mando de la M3A tal cual): V3 empieza a frenar cuando hacen falta 0,447 m/s² y la muesca da 0,52. Frena de
  más, suelta y vuelve a frenar tres veces por llegada; 170 paradas de 198 a ±2 m, la peor 4,2 m antes del punto.
- **FACT** (código): el mando ya va de muesca en muesca, una por ciclo. V2 no saltaba peldaños en este tren (R-10).

## Decisión

1. `fisica.curva_freno.continua: false` cambia la elección de la posición (`mando/curva/escalones.py`). El núcleo no cambia, ni la M3A ni la M7A.
2. **Esperar** en el neutro, sin tracción, hasta que lo necesario llega al 92 % de lo que da la primera muesca. La zona y el ATC no
   esperan: piden siempre lo mismo. A menos de 3 s de un cartel, tampoco.
3. **Soltar** al neutro si lo necesario baja del 70 % de la primera muesca, solo para parar en un punto.
4. A menos de 1 m/s, ni espera ni suelta.
5. **Sesgo** en vez de factor de corrección: lo que el tren frena de más o de menos, que empieza en lo que dice la cuesta.
6. **Modo `entrada`**, como los otros trenes: el modo `peldaño` del contrato (§ 7.2) solo se hace si en el juego la palanca no obedece.

## Opciones consideradas

1. **La muesca que frena al menos lo pedido** (lo que había): 170 de 198.
2. **Solo esperar:** 148 de 198; una frenada larga acaba sobrando y el árbitro suelta tarde, ya despacio.
3. **Esperar y soltar sin la regla de paso de hombre:** casi todas a ±2 m, pero la mitad acababa a fondo en el último metro.
4. **Las cuatro reglas (elegida).**

## Consecuencias

- **Simulador:** 195 de 198 a ±2 m (de 2,15 m antes a 0,35 m después; mediana, 1,2 m antes), 0 carteles pasados y ningún exceso.
- **No cumple A.5 del todo:** queda una `emergencia` de 0,4 s en un episodio de V2. V3 suelta ya por debajo del límite nuevo y el conductor
  simulado vuelve a dar toda la tracción a 1 s del cartel. Lo pasa a 15,64 m/s con un límite de 15,65. No se ha tocado nada para taparlo.
- Los umbrales salen de una rejilla en el simulador (INFERENCE), con la −0,6 medida una sola vez: repasarlos con `Medir_Tren.bat`.

## Con el freno medido en TSW 7 (2026-12-23)

Lo de arriba se calculó con la ficha provisional. `Medir_Tren.bat` da **0,36, 0,68 y 0,94 m/s²** (dos frenadas por muesca).

- **FACT** (simulador): 164 de 198 a ±2 m; de 4,28 m antes a 0,58 m antes, mediana 1,45 m antes. Ninguna se pasa del punto, 0 carteles
  pasados, ningún exceso y ningún frenazo. Las 34 que fallan son todas a −1,5 %, y todas se quedan cortas.
- **FACT** (simulador): la `emergencia` corta (0,2–0,3 s) sale ahora en 3 episodios; es el mismo caso, el conductor simulado acelera
  justo antes del cartel.
- **INFERENCE:** la primera muesca (0,36) ya no llega a los 0,447 en que V3 empieza a frenar: «esperar» casi no actúa en llano. Y a −1,5 %
  quedan 0,21 y 0,53: V3 pasa de una a otra y suelta varias veces (5 frenadas por llegada de media).
- **FACT** (rejilla de 24 combinaciones de los cuatro umbrales): la mejor da 187 de 198, con más frenadas por llegada (6,7) y una
  `emergencia` más. No se han cambiado.
- **Pendiente, antes de quitar `solo_mirar`:** otra regla para llegar cuesta abajo. El caso está en `tests/test_escalones.py` como fallo conocido.
