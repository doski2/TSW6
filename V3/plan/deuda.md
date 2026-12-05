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
| 2026-12-05 | Entre 0,64 y 0,72 la palanca de la M3A no tiene posiciones (0,68 → 0,72; 0,66 → 0,64) y `fisica.json` tiene el punto `[0.66, 0.30]` y `continua: true`. Si Python pide un valor del hueco, el mod lo reaplica 5 veces (la palanca parpadea ~0,5 s) y queda en el extremo | La muesca ya la cruza el mod (build `20261205m2b`); el hueco es otro cambio | `fisica.json` (y su esquema) dice el hueco y el núcleo nunca pide dentro; el punto 0,66 pasa a 0,64. Mejor aún: que el catálogo lea `Notches` (con `bBlocker`) y `ValueMap` de cada `IrregularLeverComponent` (NOTAS § Mando) y las muescas salgan del juego, para cualquier tren |
| 2026-12-05 | `ciclo.fallos` siempre dice `ausente`: `lectura` no distingue «no está» de «error» | `lectura.leer` traga los errores de cada campo | Cuando un campo falle de verdad en el juego: separar `error` en `lectura` |
| 2026-12-05 | Lo lento lo decide `lectura` (por su caché), no el `lento` de la config | Es lo que ya funciona en el lab | Coinciden hoy (test de Lua); si hace falta otro reparto, que `lectura` use el `lento` de la suscripción |
