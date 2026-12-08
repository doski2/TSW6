# Deuda técnica

Atajos tomados a sabiendas (mantenimiento.md § 8, M3). Cada uno con fecha, motivo y qué lo
desbloquea. Si es pequeño, basta un `# DEUDA:` en el código; la revisión de cada fase los busca con
`grep -rn "DEUDA:" src mods`.

| Desde | Qué | Por qué | Se paga cuando… |
| --- | --- | --- | --- |
| 2026-12-05 | `mods/TSW6Lab/Scripts/ue.lua` pasa del aviso (591 de 400) | El lab se queda (usuario, 2026-12-06) y funciona | Cuando haya que tocarlo: partirlo |
| 2026-12-08 | `herramientas/humo_puente.py` (436) y `tests/test_agente_mandar.py` (431) pasan del aviso (400) | Por poco | Cuando crezcan: partir comprobaciones y CLI; partir por tema |
| 2026-12-08 | `plan/sesiones/2026-12.md` pasa del aviso (481 de 400) | Es un archivo cerrado: lo nuevo va a `2026-12-b.md` | No hace falta |
| 2026-12-05 | Los nombres genéricos de `campos.json` no tienen un vocabulario cerrado | Solo hay un tren | Al añadir el segundo tren (323): lista común en `esquemas/` |
| 2026-12-06 | Logs del agente: el técnico se comprime al cerrar y se guardan los 20 últimos (`registro.MANTENER_TECNICOS`); el de conducción, todos | Medido (paso 1, 10 min): conducción ~2,4 MB/h, técnico comprimido ~4,5 MB/h (más desde el paso 2, que guarda también los `valores` crudos para el replay); 20 técnicos ≈ 90–150 MB si son de una hora | Si el disco molesta: menos técnicos o un `estado` de conducción más corto |
| 2026-12-05 | Qué campos son lentos está en Python (`contrato.LENTOS`, `TREN_RAPIDOS`) y en Lua (`comun_nombres`) | El contrato pone `lento` en la config, pero quien sabe lo que cuesta leer es el mod | Un test de Lua (`contrato_spec`) comprueba que coinciden; si crece, que el mod lo diga en el `saludo` (contrato 3.1) |
| 2026-12-05 | La config de la M3A se suscribe a todos los campos de `campos.json` | Las políticas ya dicen qué necesitan (`necesita`), pero el resto sirve para los logs | Si el ciclo del mod se alarga (hoy 3–4 ms) |
| 2026-12-05 | El mod rechaza un eje fuera de `[min, max]` sin margen: la palanca en reposo se lee `0.7200000286` (float32) y pedir ese valor se rechaza | «Rechaza, no recorta» (contrato) | Python redondea antes de pedir (`humo_puente` ya lo hace, a 4 decimales); el núcleo, al escribir la `Orden`, recorta a `[min, max]` y redondea. Si vuelve a pasar: margen de float32 en `contrato.evaluar_orden` |
| 2026-12-05 | `ciclo.fallos` siempre dice `ausente`: `lectura` no distingue «no está» de «error» | `lectura.leer` traga los errores de cada campo | Cuando un campo falle de verdad en el juego: separar `error` en `lectura` |
| 2026-12-05 | Lo lento lo decide `lectura` (por su caché), no el `lento` de la config | Es lo que ya funciona en el lab | Coinciden hoy (test de Lua); si hace falta otro reparto, que `lectura` use el `lento` de la suscripción |
| 2026-12-06 | `nucleo/envio`: tras 3 reenvíos, `perdida`, y Python no conduce hasta reiniciar; sin aviso claro ni forma de recuperarse | Medido (sesiones 11–13): 957 órdenes confirmadas en 1–2 ciclos, ningún reenvío; los 8 ciclos sobran | Si alguna vez se pierde una |
| 2026-12-06 | El simulador: conductor que acelera hasta el límite vigente (tracción 0,8 m/s² y 12 W/kg), `D_MIN_M` 1 m y `V_ARRASTRE_MS` 2 m/s (0010) | INFERENCE. Medido (sesiones 11–13, pocas muestras): a 16–32 m/s el tren real acelera menos que el simulado (p. ej. 0,42 frente a 0,55); se deja, es lo peor para V3 | Fase 5: comparar con sesiones reales; si el jugador conduce distinto, otro modelo de conductor en `simulador/tren.py` |
| 2026-12-06 | El ACSES no está simulado: se aproxima con «no pasar del límite + 1 mph» | No se sabe cuándo salta (0005 I.5) | Con juego: provocarlo y medir; después, una regla en el simulador |
| 2026-12-06 | `nucleo/jugador`: tolerancia 0,01 y «hacia lo pedido» (0011) | Medido (sesiones 11–13): 8 tomas; 7 al salir del andén y una en un cartel, sin señal de ser falsa | Falta tomarla a media frenada hacia el andén y la emergencia |
| 2026-12-08 | `fisica.json`: el refuerzo por debajo de 4 m/s (1,15) se midió a fondo; con la palanca en 0,55–0,64 el juego da ~1,05 o menos, y 0,64 frena ~0,28–0,30 a más de 8 m/s, no 0,33 | Por eso V3 para a 0,5 m y no a 0,9 como dice el simulador. Corregirlo cambia también dónde para V3, y hoy para bien. Con 1,0 en la física simulada, A.5 sigue en 198/198 | Junto con `margen_parada_m`, con más paradas |
| 2026-12-08 | `arbitro`: en los 2 últimos metros lo pedido baila (p. ej. 0,55 → 0,30 → 0,53 → 0,32) y la palanca va de 0,56 a 0,64 y vuelve | Alterna la regla normal (con retardo) y `_sostener` (sin él); INFERENCE. El tren apenas lo nota: 0,51 → 0,42 m/s² | Si el usuario nota el tirón |
