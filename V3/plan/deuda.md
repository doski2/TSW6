# Deuda técnica

Atajos tomados a sabiendas (mantenimiento.md § 8, M3). Cada uno con fecha, motivo y qué lo
desbloquea. Si es pequeño, basta un `# DEUDA:` en el código; la revisión de cada fase los busca con
`grep -rn "DEUDA:" src mods`.

| Desde | Qué | Por qué | Se paga cuando… |
| --- | --- | --- | --- |
| 2026-12-05 | `mods/TSW6Lab/Scripts/ue.lua` pasa del aviso (591 de 400; +`lista_structs` para las muescas) | Es el lab de la Fase L | Lo sustituye `TSW6Bridge` (M2) |
| 2026-12-05 | `PREGUNTAS.md` pasa del aviso (461 de 400) | Las secciones A–K siguen abiertas en parte | Archivar las secciones cerradas como SESIONES |
| 2026-12-05 | Los nombres genéricos de `campos.json` no tienen un vocabulario cerrado | Solo hay un tren | Al añadir el segundo tren (323): lista común en `esquemas/` |
| 2026-12-06 | Logs del agente: el técnico se comprime al cerrar y se guardan los 20 últimos (`registro.MANTENER_TECNICOS`); el de conducción, todos | Medido (paso 1, 10 min): conducción ~2,4 MB/h, técnico comprimido ~4,5 MB/h (más desde el paso 2, que guarda también los `valores` crudos para el replay); 20 técnicos ≈ 90–150 MB si son de una hora | Si el disco molesta: menos técnicos o un `estado` de conducción más corto |
| 2026-12-05 | Qué campos son lentos está en Python (`contrato.LENTOS`, `TREN_RAPIDOS`) y en Lua (`comun_nombres`) | El contrato pone `lento` en la config, pero quien sabe lo que cuesta leer es el mod | Un test de Lua (`contrato_spec`) comprueba que coinciden; si crece, que el mod lo diga en el `saludo` (contrato 3.1) |
| 2026-12-05 | La config de la M3A se suscribe a todos los campos de `campos.json` | Aún no hay políticas que digan qué necesitan | Fase 3: cada política declara sus campos |
| 2026-12-05 | El mod rechaza un eje fuera de `[min, max]` sin margen: la palanca en reposo se lee `0.7200000286` (float32) y pedir ese valor se rechaza | «Rechaza, no recorta» (contrato) | Python redondea antes de pedir (`humo_puente` ya lo hace, a 4 decimales); el núcleo, al escribir la `Orden`, recorta a `[min, max]` y redondea. Si vuelve a pasar: margen de float32 en `contrato.evaluar_orden` |
| 2026-12-05 | `ciclo.fallos` siempre dice `ausente`: `lectura` no distingue «no está» de «error» | `lectura.leer` traga los errores de cada campo | Cuando un campo falle de verdad en el juego: separar `error` en `lectura` |
| 2026-12-05 | Lo lento lo decide `lectura` (por su caché), no el `lento` de la config | Es lo que ya funciona en el lab | Coinciden hoy (test de Lua); si hace falta otro reparto, que `lectura` use el `lento` de la suscripción |
| 2026-12-06 | `nucleo/envio`: 8 ciclos para confirmar y 3 reenvíos; tras ellos `perdida` y Python no conduce hasta reiniciar | INFERENCE: 5 reaplicaciones del mod + margen; no hay aún aviso al usuario ni forma de recuperarse | Con el bucle real (Fase 5): medir cuántos ciclos tarda en confirmar y decidir cómo se avisa y se recupera |
| 2026-12-06 | `mando/curva`: corrección con ganancia 0,5/s, entre 0,7 y 1,5, y ritmo 1,0/s | INFERENCE: no medidos; el simulador cumple A.5 con ellos (también con el tren un 15 % más o menos frenón) | Una frenada en el juego (Fase 5): comparar la corrección con la del simulador |
| 2026-12-05 | `nucleo/mundo.CERCA_PARADA_M` = 150 m: por debajo se usa la distancia desde la cabeza (0006) | 0006 dice que dónde se cambia es UNKNOWN | Medirlo con capturas (R-14 § Falta) y pasarlo a `fisica.json` o `ruta.json` |
| 2026-12-06 | El simulador: conductor que acelera hasta el límite vigente (tracción 0,8 m/s² y 12 W/kg), `D_MIN_M` 1 m y `V_ARRASTRE_MS` 2 m/s (0010) | INFERENCE: salen del simulador | Fase 5: comparar con sesiones reales; si el jugador conduce distinto, otro modelo de conductor en `simulador/tren.py` |
| 2026-12-06 | El ACSES no está simulado: se aproxima con «no pasar del límite + 1 mph» | No se sabe cuándo salta (0005 I.5) | Con juego: provocarlo y medir; después, una regla en el simulador |
| 2026-12-06 | `nucleo/mundo.V_ESTIMAR_PARADA_MS` = 1 m/s: por debajo, sin distancia del juego, se estima desde la última vista (paso 3) | INFERENCE: el juego la quita por debajo de ~0,1 m/s; 1 m/s deja margen | Con juego: ver en el técnico cuánto dura la `estimada` y cuánto se desvía de la parada real |
| 2026-12-06 | La generación de la config del agente es siempre 1 (`agente.vivo.GENERACION`): si cambian los ficheros del tren sin recargarlo, el mod sigue con la config anterior | Bastaba para solo mirar | Una generación nueva en cada arranque del agente (el replay no la usa) |

| 2026-12-06 | `nucleo/jugador`: tolerancia 0,01 y «hacia lo pedido» para no tomar por el jugador la palanca acabando la orden de V3 (0011) | INFERENCE: del simulador y del salto de ~0,1 s medido con el puente | Con juego: tomas falsas o tardías en el técnico; si otro sistema (¿emergencia?) mueve la palanca, distinguirlo |
