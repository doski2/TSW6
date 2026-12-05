# Deuda técnica

Atajos tomados a sabiendas (mantenimiento.md § 8, M3). Cada uno con fecha, motivo y qué lo
desbloquea. Si es pequeño, basta un `# DEUDA:` en el código; la revisión de cada fase los busca con
`grep -rn "DEUDA:" src mods herramientas`.

| Desde | Qué | Por qué | Se paga cuando… |
| --- | --- | --- | --- |
| 2026-12-05 | `herramientas/*.py` (análisis del lab) siguen fuera del paquete y sin tipos | Son de la Fase L y funcionan | Se pasan a `autopiloto.herramientas` en la Fase 2 (E3) |
| 2026-12-05 | `linea_base.py` pasa del aviso de líneas (444 de 400) | Métricas y CLI en el mismo módulo | Se parte en métricas y CLI al añadirle algo más |
| 2026-12-05 | `mods/TSW6Lab/Scripts/ue.lua` pasa del aviso (571 de 400) | Es el lab de la Fase L | Lo sustituye `TSW6Bridge` (M2) |
| 2026-12-05 | `PREGUNTAS.md` pasa del aviso (461 de 400) | Las secciones A–K siguen abiertas en parte | Archivar las secciones cerradas como SESIONES |
| 2026-12-05 | Los nombres genéricos de `campos.json` no tienen un vocabulario cerrado | Solo hay un tren | Al añadir el segundo tren (323): lista común en `esquemas/` |
| 2026-12-05 | Esquemas de los mensajes del contrato (`saludo`, `ciclo`, `orden`…) | Van con el formato compartido Lua/Python | Mod M1 (`shared/`) |
| 2026-12-05 | Logs del agente: cuánto se guarda y si se comprime (~165 MB/h con todos los campos) | Aún no hay registro | Al escribir el registro de sesiones (Fase 3), mantenimiento.md § 6 |
