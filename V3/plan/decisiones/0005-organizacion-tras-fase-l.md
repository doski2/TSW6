# 0005 — Organización de V3 tras la Fase L (punto 4)

- **Estado:** Aceptada (2026-11-20, «ok a todas» las de PREGUNTAS § I). Valores de I.2 e I.5
  corregidos por [0006](0006-freno-m3a-tras-lab-20261120a.md) (2026-12-05)
- **Fecha:** 2026-11-20
- **Pregunta de origen:** PLAN_DE_TRABAJO, Fase L punto 4; SESIONES 2026-11-14 (temas propuestos)
- **Investigaciones relacionadas:** R-12, R-13, R-14
- **Revisa:** [0003](0003-estructura-por-tren-y-familia.md) y [0004](0004-el-mod-lee-todo-python-elige.md)
  (no las sustituye: las concreta)

## Contexto

Lo aprendido en la Fase L (2026-11-13/14 en el juego, 2026-11-20 analizando sin juego):

- FACT (R-13, R-14): **casi todo se lee desde Lua**: física (Simulation), mandos, DriverAid,
  objetivo del HUD, puertas, pasajeros, hora y, por probar, formación y clima. HTTP solo daba
  `TrackData` con listas, y desde Lua llegan vacías; se sustituye por `tsw_hud.db` + el objetivo.
- FACT (R-14 § Análisis sin juego): en la M3A, la palanca **pide deceleración**: `BrakePos` lineal
  (−1 en 0,66, −4 en 0,27), ≈ 0,30 m/s² por unidad, casi sin depender de la velocidad. Tiempo muerto
  0,5–0,6 s.
- FACT (V2, `data/vehicles/class_323.json`): la 323 se describe como **muescas × fracción de la
  deceleración máxima** (B1 0,51 · B2 0,78 · B3 1,0 × 1,071 m/s²). Es la misma idea, pero en puntos
  sueltos.
- FACT: el lab ya hace dos de los tres niveles de 0004: el **catálogo** (F9) y la **suscripción**
  (`lab/captura.txt` = lista de nombres canónicos que se leen en cada muestra, con lo caro a 1 Hz).
- FACT: hoy hay nombres canónicos que no son rutas HTTP: `HUD.Objetivo.*`, `Carga.*`, `Juego.*` y,
  desde 20261120a, `Tren.*` y `Clima.*`. H.10 decía «la misma forma que la ruta HTTP».
- FACT: ACSES está activo en el tren del usuario; frena con `BrakePos` = −4 (freno máximo).
- FACT: la regla de salida medida es: el objetivo pasa a la siguiente parada (a la hora del horario)
  + puertas cerradas + señal no en Stop.
- FACT: `herramientas/analisis_freno.py` lleva los nombres de los campos de la M3A dentro del código.

## Opciones consideradas

1. **Dejar 0003/0004 como están** y empezar la Fase 1 tal cual. Es poco trabajo, pero deja sin
   resolver lo que la Fase L ha cambiado (HTTP, familias de mando, nombres).
2. **Concretar 0003/0004 con lo aprendido (propuesta)**: siete cambios pequeños, uno por pregunta
   (I.1–I.7), que el usuario acepta o cambia uno a uno.
3. **Rehacer la estructura** (p. ej. quitar las familias). No hay datos que lo pidan: lo medido
   encaja en 0003.

## Decisión

**Aceptada (2026-11-20): opción 2**, los siete puntos. Cada punto se corresponde con una pregunta de [PREGUNTAS § I](../preguntas/h-k.md#i-organización-tras-la-fase-l):

1. **I.1 — Una sola familia de freno: la «curva de mando».** En lugar de `mando/muescas/` y
   `mando/analogico/` como código separado, un único modelo: **lista de puntos (posición del mando →
   deceleración pedida)** más `continua: true|false`. La 323 son 3–4 puntos sueltos (muescas); la
   M3A son dos puntos y se interpola. Lo que sí cambia entre familias se queda en datos:
   `tiempo_muerto_s`, `tau_s`, si el freno depende de la velocidad. `mando/` solo separa lo que no es
   curva: freno independiente, dinámico aparte (más adelante).
2. **I.2 — `campos.json` = la suscripción, con el mismo formato que `lab/captura.txt` + un nombre
   genérico.** Cada línea une un nombre genérico del núcleo con un nombre canónico del catálogo:

   ```json
   {
     "velocidad":        "Function.HUD_GetSpeed.Speed (ms)",
     "aceleracion":      "Function.HUD_GetAcceleration.Acceleration (ms2)",
     "mando_freno":      "MasterController.Property.CurrentInputValue",
     "demanda_freno":    "Simulation/A-23 Braking Computer.BrakePos",
     "cilindro_pa":      "Simulation/BrakeCylinder_1.Pressure",
     "aspecto_senal":    "DriverAid.Data.SignalAspectClass",
     "dist_senal_cm":    "DriverAid.Data.DistanceToSignal",
     "limite":           "DriverAid.Data.SpeedLimit",
     "limite_siguiente": "DriverAid.Data.NextSpeedLimit",
     "dist_limite_cm":   "DriverAid.Data.DistanceToNextSpeedLimit",
     "pendiente_pct":    "DriverAid.Data.Gradient",
     "dist_parada_m":    "HUD.Objetivo.Cabeza",
     "parar_aqui":       "HUD.Objetivo.Property.bCheckForStoppingOnTrackMarker",
     "parado_ok":        "HUD.Objetivo.Property.HasReachedLocation",
     "embarque_ok":      "HUD.Objetivo.Carga.Property.bIsConditionMet",
     "puertas_lado":     "Tren.LadoDesbloqueado",
     "masa_kg":          "Tren.MasaFormacion",
     "longitud_m":       "Tren.LongitudFormacion",
     "hora":             "Juego.Hora"
   }
   ```

   Las unidades van en el nombre genérico (`_cm`, `_pct`, `_pa`) hasta que haya un tipo en el núcleo.
   La lista de nombres genéricos es **común a todos los trenes** (vive en el núcleo). Un tren que no
   tenga un dato no lo pone, y la política que lo necesita no se activa.
3. **I.3 — Nombres canónicos: dos familias.** (a) **Rutas del tren** con la forma HTTP (H.10, igual
   que hoy) y (b) **datos calculados o de fuera del tren** con prefijo propio: `HUD.Objetivo.*`,
   `Carga.*`, `Tren.*`, `Clima.*`, `Juego.*`. Las de (b) las define `mods/shared/comun_nombres.lua` y
   se documentan en una tabla de `documentacion/mod-lua.md`.
4. **I.4 — HTTP fuera de la v1.** El contrato 3.0 no tiene adaptador HTTP. HTTP queda como
   herramienta de laboratorio (comparar con Lua) si un tren nuevo lo necesita. Si un tren solo da
   algo por HTTP, se abre una investigación antes de añadirlo.
5. **I.5 — Seguridad y salida como datos.**
   - `tren.json` → `"seguridad": [{"sistema": "ACSES", "detectar": {"campo": "demanda_freno",
     "igual": -4, "sin_mando": true}}]`. El núcleo no conoce ACSES: sabe que «un sistema del tren
     está frenando» (y deja de mandar mientras tanto). Además, la política usa como techo **la
     deceleración máxima de servicio** del tren (≈ 1,2 m/s² en la M3A) para no provocarlo.
   - Perfil de servicio (`servicio/cercanias`) → regla de salida: `objetivo_siguiente` y
     `puertas_cerradas` y `señal != Stop`. La v1 solo frena: la regla dice **cuándo soltar el
     freno**, no cuándo traccionar.
6. **I.6 — El lab es el embrión del mod.** `TSW6Bridge` (Fase 2) **reutiliza** `mods/shared/` y
   `TSW6Lab/Scripts/{ue,lectura,valor,pasos}.lua` (catálogo + suscripción ya probados) y añade solo
   el transporte (IPC) y los comandos. El lab se queda como mod aparte para la introspección
   profunda (H.9c), con el mismo código común.
7. **I.7 — Herramientas parametrizadas por tren de verdad.** `analisis_freno.py` y las siguientes
   leen los nombres de `trenes/<id>/campos.json` (I.2) en vez de llevarlos dentro. Hasta que exista
   `campos.json`, el diccionario `CAMPOS` de cada herramienta se marca como «M3A».

`fisica.json` de la M3A, primer borrador con lo medido (escrito en `trenes/m3a_mnr/fisica.json`):

```json
{
  "curva_freno": { "continua": true, "puntos": [[0.66, 0.30], [0.27, 1.18]], "neutro": 0.72 },
  "tiempo_muerto_s": 0.55, "tau_s": 0.9,
  "decel_max_servicio": 1.18,
  "deriva": { "c0": 0.0144, "c2": 0.000036, "k_pendiente": 7.5 },
  "fuente": "R-14 § Análisis sin juego (2026-11-20), 4 capturas"
}
```

## Consecuencias

- Más fácil: la 323 y la M3A comparten el mismo código de frenado (una curva); un tren nuevo de
  freno continuo o por muescas es solo datos; el mod de la Fase 2 parte de código ya probado en el
  juego; desaparece un adaptador (HTTP).
- Más difícil: la «curva de mando» tiene que cubrir casos raros (muescas con deceleración que
  depende de la velocidad, freno que no pide deceleración sino presión). Si aparece uno, se añade
  un campo a la curva o una familia nueva en `mando/`, con ADR.
- A revisar: los valores de `fisica.json` salen de pocas frenadas fuertes en marcha (R-14 § Falta).
  Con I.2 y I.3 hay que actualizar H.10 y `mod-lua.md`.
