# Deuda técnica

Atajos tomados a sabiendas (mantenimiento.md § 8, M3). Cada uno con fecha, motivo y qué lo
desbloquea. Si es pequeño, basta un `# DEUDA:` en el código; la revisión de cada fase los busca con
`grep -rn "DEUDA:" src mods`.

| Desde | Qué | Por qué | Se paga cuando… |
| --- | --- | --- | --- |
| 2026-12-05 | `mods/TSW6Lab/Scripts/ue.lua` pasa del aviso (571 de 400) | Es el lab de la Fase L | Lo sustituye `TSW6Bridge` (M2) |
| 2026-12-05 | `PREGUNTAS.md` pasa del aviso (461 de 400) | Las secciones A–K siguen abiertas en parte | Archivar las secciones cerradas como SESIONES |
| 2026-12-05 | Los nombres genéricos de `campos.json` no tienen un vocabulario cerrado | Solo hay un tren | Al añadir el segundo tren (323): lista común en `esquemas/` |
| 2026-12-05 | Logs del agente: cuánto se guarda y si se comprime (~165 MB/h con todos los campos) | Aún no hay registro | Al escribir el registro de sesiones (Fase 3), mantenimiento.md § 6 |
| 2026-12-05 | Qué campos son lentos está en Python (`contrato.LENTOS`, `TREN_RAPIDOS`) y en Lua (`comun_nombres`) | El contrato pone `lento` en la config, pero quien sabe lo que cuesta leer es el mod | Un test de Lua (`contrato_spec`) comprueba que coinciden; si crece, que el mod lo diga en el `saludo` (contrato 3.1) |
| 2026-12-05 | La config de la M3A se suscribe a todos los campos de `campos.json` | Aún no hay políticas que digan qué necesitan | Fase 3: cada política declara sus campos |
| 2026-12-05 | El mod rechaza un eje fuera de `[min, max]` sin margen: la palanca en reposo se lee `0.7200000286` (float32) y pedir ese valor se rechaza | «Rechaza, no recorta» (contrato) | Python redondea antes de pedir (`humo_puente` ya lo hace, a 4 decimales); el núcleo, al escribir la `Orden`, recorta a `[min, max]` y redondea. Si vuelve a pasar: margen de float32 en `contrato.evaluar_orden` |
| 2026-12-05 | La palanca de la M3A no cruza la muesca 0,64 con una orden (se queda en ella) y entre 0,64 y 0,72 no hay posiciones (`trenes/m3a_mnr/NOTAS.md` § Mando). Hoy solo pasa por los reintentos de la orden (C4) | Medido en el juego el 2026-12-05 tras la prueba de humo | Decidir quién cruza la muesca (mod o adaptador) y cómo dice `fisica.json` que hay un hueco; ver SESIONES 2026-12-05 (3) |
| 2026-12-05 | `ciclo.fallos` siempre dice `ausente`: `lectura` no distingue «no está» de «error» | `lectura.leer` traga los errores de cada campo | Cuando un campo falle de verdad en el juego: separar `error` en `lectura` |
| 2026-12-05 | Lo lento lo decide `lectura` (por su caché), no el `lento` de la config | Es lo que ya funciona en el lab | Coinciden hoy (test de Lua); si hace falta otro reparto, que `lectura` use el `lento` de la suscripción |
