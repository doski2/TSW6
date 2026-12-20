# 0013 — Carteles por delante: V3 frena también para los de detrás del siguiente

- **Estado:** Aceptada (usuario: sí, 2026-12-20). Lista leída en el juego (`20261220T165348Z`); carteles seguidos que bajan, por probar.
- **Fecha:** 2026-12-20
- **Pregunta de origen:** sesión 19, punto 3: con 60 → 45 → 20, V3 no sabe del 20 hasta pasar el 45
- **Investigaciones relacionadas:** [R-16](../investigaciones/R-16-segundo-cartel.md)

## Contexto

- **FACT** (captura `20261220T163049Z`): un gancho en `UpdateSpeedLimitInfo` del panel de ruta del HUD da todos los carteles por
  delante; el siguiente cuadra con el DriverAid (1,4 m de mediana).
- **FACT** (simulador, 60 → 45 → 20): viendo solo el siguiente, con 250 m o menos entre carteles se pasa el 20; a 150 m, en 8 de 9
  casos y hasta +14 mph.
- **FACT** (misma captura): el juego perdió un cartel 8 s, en la lista y en el DriverAid.

## Decisión

1. **Mod** (contrato 3.3): el puente pone ese gancho si la config lo pide y manda la lista, solo con los cambios de velocidad.
2. **Mundo:** pone la lista a la distancia de ahora con el cartel siguiente del DriverAid, y **recuerda 10 s** un cartel que
   desaparece, descontando lo que avanza el tren.
3. **Política `cartel`:** un objetivo por cada cartel más bajo que todos los de antes, con los márgenes de siempre. El árbitro no
   cambia: gana el que más freno pide.
4. **Sin la lista** (HUD oculto, gancho apagado, mod viejo), V3 hace lo mismo que antes.

## Consecuencias

- 60 → 45 → 20 en el simulador, de 150 a 800 m: 0 de 81 casos pasan el último cartel (antes, 12), sin emergencias. A.5 igual: 198/198.
- Con carteles muy juntos llega antes a la velocidad baja: hasta 14 s más lento en ese tramo.
- El puente pone ganchos en el juego durante toda la sesión. Se apaga con `M.GANCHOS = false` (`puente_config.lua`).
- **Riesgo:** si el juego quita un cartel porque cambia la ruta, V3 puede frenar por él hasta 10 s. INFERENCE: es mejor que
  olvidar uno de verdad; los 10 s salen de un solo caso.
- **FACT** (sesión `20261220T165348Z`, 11 min): el gancho cuesta el 0,3 % del tiempo, sin errores.
- UNKNOWN: si la lista llega con el panel de ruta oculto y qué pasa al cambiar de partida.

## Enmienda (2026-12-20, sesión 26): el cartel del juego puede ser falso

- **FACT:** el DriverAid dio «45 mph a 203,36 m» durante 8 min con el tren en marcha, y V3 frenó por él. La lista daba el cartel bueno.
- Si el tren avanza 10 m sin que cambie esa distancia, el cartel no vale: se usa el primero de la lista y, sin lista, ninguno.
- El mismo panel da los semáforos (`GanchoSemaforos`): solo informan en el panel; V3 no frena por ellos.
