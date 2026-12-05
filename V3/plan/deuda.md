# Deuda técnica

Atajos tomados a sabiendas (mantenimiento.md § 8, M3). Cada uno con fecha, motivo y qué lo
desbloquea. Si es pequeño, basta un `# DEUDA:` en el código; la revisión de cada fase los busca con
`grep -rn "DEUDA:" src mods`.

| Desde | Qué | Por qué | Se paga cuando… |
| --- | --- | --- | --- |
| 2026-12-05 | `mods/TSW6Lab/Scripts/ue.lua` pasa del aviso (591 de 400; +`lista_structs` para las muescas) | Es el lab de la Fase L | Lo sustituye `TSW6Bridge` (M2) |
| 2026-12-05 | `PREGUNTAS.md` pasa del aviso (461 de 400) | Las secciones A–K siguen abiertas en parte | Archivar las secciones cerradas como SESIONES |
| 2026-12-05 | Los nombres genéricos de `campos.json` no tienen un vocabulario cerrado | Solo hay un tren | Al añadir el segundo tren (323): lista común en `esquemas/` |
| 2026-12-05 | Logs del agente: cuánto se guarda y si se comprime (~165 MB/h con todos los campos) | Aún no hay registro | Al escribir el registro de sesiones (Fase 3), mantenimiento.md § 6 |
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
| 2026-12-06 | Al soltar, V3 deja de mandar, pero el mod sigue reaplicando la última orden (hasta 5 veces) si el jugador mueve la palanca | El contrato no tiene una orden «suelto» (§ 7.2) | Antes de la Fase 5: `orden` sin ejes o `id` 0 = no reaplicar (contrato 3.1) |
