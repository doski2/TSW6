# Bitácora de sesiones (planificación V3)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba.

---

## 2026-12-05 (2) — Cierre de la Fase 0

**Hecho:**

1. **Respuestas del usuario** a la planificación de la sesión anterior (con preguntas en la sesión y
   notas suyas en PREGUNTAS): A.4 uso **personal**; A.5 las cuatro métricas (±2 m el 95 %, nunca
   pasar un cartel, nunca provocar ACSES, 2 h sin cuelgues); **M3A primero**, después la 323;
   recomendaciones en bloque (A.1, A.2, B.2–B.4, D.1, D.2, D.4, D.5, E.1, F.1–F.5, G.2); C.1–C.4 y
   E.2 marcadas como decididas en la práctica. Solo queda G.1 (no bloquea).
2. **«Pensar en grande»** (comentario del usuario): muchos trenes, rutas y configuraciones, que se
   puedan modificar, con datos claros y algún gráfico. Aclarado: la v1 sigue solo frenando; la
   configuración va en ficheros por capas y el panel la muestra y deja cambiar lo habitual →
   [0007](decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md) `Aceptada` (capas
   servicio → formación → tren → ruta → usuario, `rutas/<id>/`, panel web local).
3. [0006](decisiones/0006-freno-m3a-tras-lab-20261120a.md) `Aceptada`: techo anti-ACSES **0,91 m/s²**,
   `dist_parada_m` = `DistanciaParada` (desde lejos) y `dist_parada_cabeza_m` = `Cabeza` (cerca),
   refuerzo a baja velocidad. `campos.json` y `analisis_parada.py` cambiados (probado con la captura
   `092942`).
4. [0001](decisiones/0001-desde-cero-con-oraculo.md) `Aceptada`. [PREGUNTAS § J](PREGUNTAS.md#j-cierre-de-la-fase-0)
   con el resumen. PLAN: Fases L y 0 cerradas; **Fase 3 = núcleo + M3A, Fase 4 = 323**; la Fase 1
   incluye rutas y capas de configuración; la fila «Publicación» de la Fase 7+ pasa a «Más rutas y
   trenes».

**Fase 1 cerrada (misma sesión):** tres documentos aprobados por el usuario.

- [docs/estructura.md](../docs/estructura.md): E1 **identificadores en español** (corrige F.5); E2
  reconocer la ruta → R-15; E3 herramientas al paquete en la Fase 2; E4 `usuario.toml` en git; E5 ids
  de ruta `snake_case`.
- [docs/contrato-mod.md](../docs/contrato-mod.md): contrato 3.0 por ficheros en
  `%TEMP%\TSW6BridgeV3\` (`saludo`, `catalogo`, `config`, `ciclo`, `orden`, eventos); C1 10 Hz; C2
  campos básicos sin config; C3 genéricos solo en Python; C4 reintentos como V2; C5 hoja del mod con
  la M3A primero (M2 = M3A `entrada`, M3 = 323 `peldaño`).
- [docs/arquitectura.md](../docs/arquitectura.md): núcleo puro `paso()`, 8 etapas, políticas →
  árbitro por **deceleración necesaria** (A1) → mando por curva con corrección; A2 el árbitro pide
  m/s²; A3 `Orden.acciones` vacío; A4 normalizador propio para logs de V2; A5 un proceso + panel en
  hilo; A6 simulador en la Fase 3.

**Fase 2 empezada (misma sesión): R-02 hecha** → [R-02](investigaciones/R-02-calidad-del-oraculo.md):
4,4 h de logs de la M3A (20 sesiones, `gct-mnr`) y 1 h de la 323. El replay de V2 no es lo que V2
hizo en el juego: fallo de clave (`fsm` en lugar de `stn_fsm`) y falta el contexto del bucle; en las
paradas no coincide con lo grabado en vivo. Decisión del usuario (§ K) →
[0008](decisiones/0008-oraculo-por-resultados-y-episodios.md): V3 se compara con V2 por
**resultados (A.5) y episodios**, no tick a tick. Fallo arreglado en `V2/scripts/parity_jsonl.py` y
referencias de V2 actualizadas (los dos trenes). PLAN: salidas de las Fases 2–4 cambiadas.

**Paquete creado (misma sesión):** `V3/pyproject.toml` y `src/autopiloto/` (nombre elegido por el
usuario: `tsw6` chocaba con el legacy; estructura.md E6), con las capas de arquitectura.md § 2 vacías
y `nucleo/` en lugar de `core/`. ruff, pyright estricto (`-p pyproject.toml`: si no, coge el
`pyrightconfig.json` de la raíz), 5 contratos de import-linter, pytest (3 tests) y busted: todo en
verde. CI en `.github/workflows/v3.yml` (Linux 3.12/3.13 y Windows 3.13; busted en Linux), **sin
probar en GitHub** (no hay push). Entorno: `V3\.venv` creado con el CPython 3.13.7 de `uv`, porque
el **Python 3.13 del sistema tiene `Lib\json\__init__.py` recortado** (17 líneas, 2026-03-10) y pip
no puede leer PyPI. Avisado al usuario; no se ha tocado.

**Arnés de V2, primera parte (misma sesión):** `nucleo/medidas.py` (`Medidas`, SI),
`adaptadores/ficheros/log_v2.py` (ticks de V2 → `Medidas` + `DatosV2`; la distancia al andén de V2 no
pasa a `dist_parada_m`) y `herramientas/linea_base.py` (24 tests en verde). Línea base de la M3A en
`trenes/m3a_mnr/linea_base_v2.json` y en [R-02 § Línea base](investigaciones/R-02-calidad-del-oraculo.md#línea-base-de-v2-en-la-m3a-2026-12-05):
**0 excesos** (margen máx. +0,91 mph), **5 frenadas del tren solo** (palanca suelta y ~1 m/s²:
INFERENCE ACSES; se ve aunque no haya `BrakePos`), **5 emergencias de V2**, 0 huecos, 66 paradas
(precisión no medible: la distancia es de V2).

**Arnés de V2, segunda parte (misma sesión):** decisión del usuario: episodios **solo de carteles,
emergencias de V2 y frenadas del tren solo**; **sin llegadas al andén** (la distancia de V2 no es la
del juego: esas se medirán con `DistanciaParada` cuando V3 corra). `herramientas/episodios.py`
recorta 40 s antes y 10 s después (30 s antes en las frenadas) a 10 Hz, con solo los campos que lee
`log_v2.py`: **46 episodios** de la M3A (36 carteles, 5 emergencias, 5 tren solo; 5,1 MB) en
`trenes/m3a_mnr/tests/episodios_v2/` con `indice.json`. Cada uno es un log de V2 válido. Tests: el
extractor (`tests/test_episodios.py`) y los fixtures (`trenes/m3a_mnr/tests/test_episodios_v2.py`:
legibles, dentro de su ventana y V2 respeta cada cartel: peor caso +0,1 mph). pyright incluye ya
`trenes/`. `techo_del_tren`, `curva_del_tren` y `tren_de_clase` de `linea_base.py` pasan a públicas.
111 tests en verde.

**Siguiente sesión — empezar por aquí (Fase 2, cimientos):**

1. Revisar y aprobar el **plan de mantenimiento** ([docs/mantenimiento.md](../docs/mantenimiento.md)).
2. Cuando haya push: comprobar que la CI pasa en GitHub (sobre todo busted en Linux).
3. `esquemas/` (JSON Schema de `tren.json`, `fisica.json`, `campos.json`, `formaciones.json`,
   `ruta.json`, mensajes del contrato) y `src/autopiloto/config/` (resolución de capas) con tests.
4. Mod: M1 (`shared/` con el formato del contrato y fixtures compartidos Lua/Python), después M2
   (`TSW6Bridge` mínimo con la M3A; necesita juego).
5. Con juego, cuando toque: lab con `LoopInGameThreadWithDelay`, lluvia, frenadas con 6 y 8 coches,
   dónde se separan `DistanciaParada` y `Cabeza` (0006), nombre de la ruta (R-15).

---

## 2026-12-05 — Prueba del lab 20261120a en el juego (M3A, servicios 508 y 308) y UE4SS v4 instalada

**Hecho:**

1. **UE4SS v4.0.0 revisada** (sale el 12-11). Seguimos en **v3.0.1** (confirmado en `UE4SS.log`).
   Qué nos tocaría al actualizar: instalación en `Win64\ue4ss\` (mods en `ue4ss\Mods`);
   `LoopAsync` en desuso (sigue funcionando; sustituto `LoopInGameThreadWithDelay`); `FName(texto)`
   crea el nombre si no existe (inofensivo); `UEHelpers` v3. Lo demás que usamos no cambia.
   `lab_instalar.ps1` ya detecta las dos estructuras por dónde está `UE4SS.dll` (`-Mods` para fijarla).
2. Alerta Dependabot 1 (`katex`, vía `markdownlint`, solo desarrollo) descartada: no se usa.
3. **Lab 20261120a probado**: sin cuelgues, `LEER_ANDEN` no da problemas. Sesión
   `20261205T082829Z` (catálogo + 2 capturas). Resultados en
   [R-14 § Resultados con lab 20261120a](investigaciones/R-14-datos-para-frenar.md#resultados-con-lab-20261120a-2026-12-05-m3a-servicio-508)
   y `trenes/m3a_mnr/NOTAS.md`; `fisica.json` actualizado. Lo principal:
   - Formación, masa, longitudes (**en metros**), clima y la nota del juego se leen bien.
   - `Cabeza` vale al parar (51 m corto → 88,6 %; 2 m pasado → 100 %) pero no desde lejos;
     `DistanciaParada` sí sirve desde lejos.
   - Embarque terminado = `Carga.bIsConditionMet`; el paso `Cargo` solo existe en la estación.
   - Distancia de frenado del juego = distancia **de confort** (v²/(2·0,447)).
   - Freno hasta 0,32 → 0,87 m/s². El máximo no está claro: ajuste lineal 1,0 m/s² frente a ACSES
     1,1–1,25. Falta una frenada a 0,27.
   - 7 campos no llegan nunca (andén, `VelMaxFormacion`, tiempos de la carga).
4. Herramientas: `analisis_freno.py --tren X <ficheros>` ya no duplica capturas (con ficheros usa
   solo esos); `analisis_parada.py` dice metros. Nombre genérico `longitud_cm` → **`longitud_m`**
   (`campos.json`, ADR 0005 I.2, ejemplo).
5. **UE4SS v4.0.0 instalada** (decisión del usuario: instalación limpia y adaptar V2). Copia de la
   v3 en `Documents\TSW6\ue4ss_v3_backup_20261205`. Ajustes conservados: motor 4.26, dx11; `mods.txt`
   con los mismos activos (la v4 trae CheatManagerEnabler, BPModLoader y BPML encendidos: apagados).
   Mods de V2 copiados a `ue4ss\Mods` (apagados). V2 adaptada: `install_ue4ss_probe.bat` e
   `install_ue4ss_explorer.bat` eligen `ue4ss\Mods` o `Win64\Mods`; `lua_probe_perf.py` busca
   `UE4SS.log` en `ue4ss\` (3 tests nuevos).
6. **Prueba con la v4** (sesión `20261205T091138Z`, servicio 308, 8 coches): carga bien, lecturas
   iguales que la v3, catálogo 19 ms (v3: 90 ms) y `Tren.AndenDentro`/`AndenLado` **ya llegan**.
   Detalle en [R-14 § Con UE4SS v4](investigaciones/R-14-datos-para-frenar.md#con-ue4ss-v400-2026-12-05-sesión-20261205t091138z-servicio-308-8-coches).
   - **Freno a fondo (0,27) = 0,91 m/s² en marcha** (1,05 por debajo de 4 m/s). Cierra el máximo.
   - **Freno combinado**: eléctrico con tope ~3,3 kN/eje + aire; se apaga por debajo de ~4 m/s y el
     tren frena ~15 % más al final con la misma palanca.
   - Masa: 8 coches/460 t frenan un 6–9 % menos que 6/330 t: el tren compensa casi toda la carga.
   - Lado de puertas confirmado: 1 izquierda, 2 derecha. `LongitudFormacion` del objetivo = cm − 5,2 m.
7. `analisis_freno.py`: secciones nuevas **4. Freno combinado** y **5. Por formación**; ya no
   descarta la palanca a fondo como si fuera ACSES; salta líneas a medias. `campos.json`: `coches`,
   `freno_dinamico`, `fuerza_aire_eje_n`, `fuerza_motor_eje_n`.

**Notas de la prueba:** con la v3, el primer Shift+F9 no se registró y la captura empezó en el
andén; la segunda se paró en marcha. Conviene mirar el log tras cada Shift+F9.

**Planificación de V3:** Claude propuso cerrar la Fase 0 (preguntas pendientes, ADR 0006 y orden de
trenes); el usuario la revisó en la sesión siguiente (arriba).

---

## 2026-11-20 — Trabajo sin juego (el usuario, fuera): lab 20261120a, análisis del freno, punto 4

> El usuario salió unas horas y pidió avanzar sin juego hasta que hiciera falta probar en él.
> Rama `v3/plan-mod-y-m3a`, commits locales, sin push.

**Hecho:**

1. **Lab build `20261120a`** (escrito sin juego, **por probar**). Lo que faltaba en R-14 § Datos
   que faltan, buscado en las cabeceras UE4SS:
   - `Tren.*` desde `ARailVehicle.RailVehiclePhysicsComponent` (`URailVehicleComponent`):
     longitud y masa del coche y de la formación, nº de coches y posición de la cabina,
     deceleración de confort, **distancia de frenado que calcula el juego**
     (`GetStoppingDisplacement`), velocidad con signo, lado de las puertas desbloqueadas y del andén.
   - `HUD.Objetivo.Cabeza`: **distancia desde la cabeza del tren con signo** (proyección sobre el
     eje del coche − medio coche; negativa si se ha pasado). Y `Precision`/`Puntuacion`: cómo
     **puntúa el juego la parada** (`GetStopAtPlacementAccuracy`/`ScorePercentage` del `MoveTo`).
   - `HUD.Objetivo.Pasos` (lista de pasos del servicio, solo cuando cambia) y
     `HUD.Objetivo.Carga.*` (siguiente «cargar viajeros»: `bIsConditionMet` = **embarque
     terminado**, `DoorSide`, tiempos).
   - `Clima.*` desde `AWeatherManager2`.
   - El catálogo (F9) guarda formación coche a coche, árbol de pasos, parada, tren y clima.
   - `config.LEER_ANDEN`: apaga la única llamada arriesgada (salidas por referencia de tipo objeto).
   - **70 tests busted** en verde (antes 48). `lab/captura.txt`: 123 campos, todos válidos.
   - Detalle: [R-14 § Build 20261120a](investigaciones/R-14-datos-para-frenar.md#build-20261120a-escrito-sin-juego-por-probar).
2. **Análisis de las 4 capturas existentes** (herramienta nueva `herramientas/analisis_freno.py`,
   Python puro y repetible). Resultados en
   [R-14 § Análisis sin juego](investigaciones/R-14-datos-para-frenar.md#análisis-sin-juego-de-las-cuatro-capturas-2026-11-20)
   y en `trenes/m3a_mnr/NOTAS.md`:
   - `BrakePos` lineal con la palanca: **−1 en 0,66 y −4 en 0,27**; deceleración ≈ **0,30 m/s² por
     unidad** (máx. ≈ 1,2 m/s²). **ACSES (−4) = freno de servicio máximo.**
   - La deceleración casi no depende de la velocidad (0–25 m/s).
   - Respuesta desde neutro: tiempo muerto 0,5–0,6 s, 63 % a 1,2–1,55 s.
   - Deriva: 0,0144 + 0,000036·v² m/s². `DriverAid.Gradient` = 100 × pendiente del eje (positiva =
     subida). INFERENCE: cuenta la pendiente media bajo el tren (~260–312 m).
3. **Fase L, punto 4 — propuesta** en [decisiones/0005](decisiones/0005-organizacion-tras-fase-l.md)
   (`Propuesta`) y [PREGUNTAS § I](PREGUNTAS.md#i-organización-tras-la-fase-l) (I.1–I.7): una sola
   «curva de mando» para la 323 y la M3A, `campos.json` con nombres genéricos, nombres canónicos en
   dos familias, HTTP fuera de la v1, ACSES y la regla de salida como datos, el mod de la Fase 2 parte
   del lab, y herramientas que leen `campos.json`.

**No hecho (necesita el juego o al usuario):** probar 20261120a; responder I.1–I.7; la 323.

**Respondido después (mismo día):** «ok a todas las de la I» → [0005](decisiones/0005-organizacion-tras-fase-l.md)
`Aceptada`. Aplicado: 0003 (familia `mando/curva/`), H.10 y `mod-lua.md` (tabla de nombres
canónicos, HTTP fuera de la v1), `trenes/m3a_mnr/campos.json` y `fisica.json` (borrador), y
`analisis_freno.py`/`analisis_parada.py` leen `campos.json` y `fisica.json`. Con esto, la **Fase L
queda cerrada** salvo probar 20261120a y clasificar campos.

**Siguiente sesión — empezar por aquí:**

> **Acordado con el usuario (2026-11-20): lo PRIMERO de la próxima sesión es probar el lab
> 20261120a en el juego** (el usuario no podía en ese momento). Nada más antes de esto.

1. ~~El usuario responde PREGUNTAS § I~~ ✅ «ok a todas».
2. **PRIMERO — Probar el lab 20261120a en el juego** (guion de abajo). Claude revisa el catálogo y la
   captura y pasa `herramientas/analisis_freno.py --tren m3a_mnr` y
   `herramientas/analisis_parada.py <captura>` (paradas: centro/cabeza/nota del juego, puertas,
   embarque, salida; distancia de frenado del juego frente a la medida).
3. Después: clasificar campos (R-12 paso 3) y el lab en la 323.

**Guion de prueba en el juego (M3A, ~15 min):**

1. Con el juego cerrado: `powershell -ExecutionPolicy Bypass -File V3\herramientas\lab_instalar.ps1`
   (modo lab; copia el lab nuevo). Abrir el juego. En `UE4SS.log` debe salir
   `[TSW6Lab] cargado (build 20261120a, …)`.
2. En cabina de la M3A (servicio con paradas, p. ej. el 508): **F9**. Avisar: Claude mira en
   `catalogo.json` `contexto.formacion`, `tren`, `clima`, `pasos` y `paso_carga`.
3. **Shift+F9** (captura) y conducir hasta una estación: frenar, parar, abrir, esperar, cerrar y
   salir. Por el camino, si es seguro:
   - **Frenadas fuertes en marcha** (lo que más falta): a 15–20 m/s, palanca a **0,45** durante
     ≥ 3 s; otra vez a **0,36**; y una a **0,27** (máximo). Soltar a neutro entre una y otra.
   - Si hay una cuesta marcada, una frenada en ella.
   - Anotar la hora aproximada de cada cosa (o decirla al terminar).
4. **Shift+F9** para parar. Pasar la ruta de la carpeta de la sesión.
5. Opcional: otra captura **con lluvia** (ajustes de clima del escenario) con una frenada a 0,59.
6. **Si el juego se cuelga o se cierra al pulsar F9 o Shift+F9:** poner `M.LEER_ANDEN = false` en
   `V3\mods\TSW6Lab\Scripts\config.lua`, reinstalar (paso 1) y repetir. Avisar a Claude con el final
   de `UE4SS.log`.
7. Para volver a V2: `lab_instalar.ps1 -Modo v2` y reiniciar el juego.

---

## 2026-11-14 — Fase L: laboratorio en el juego (M3A, servicio 508)

> Continuación de la sesión del 13 (pasó medianoche). Rama `v3/plan-mod-y-m3a`, sin subir a GitHub.

**Estado de la Fase L:**

| Punto | Estado |
| ----- | ------ |
| 1. Revisar el lab de V2 ([R-13](investigaciones/R-13-revision-lab-v2.md)) | ✅ |
| 2. `TSW6Lab` (V3) | ✅ build `20261114d`, 48 tests busted, ≤ 3 ms por muestra |
| 3. Panel (`herramientas/lab_panel.py`) | ✅ |
| 4. Revisar la organización de V3 con lo aprendido | **Pendiente → siguiente sesión** |

**Lo que el lab ya lee en la M3A (todo desde Lua, sin HTTP ni OCR):**

- Física del freno (Simulation vía `SimulationRuntime:GetNodePinFloatParameter`): cilindros, aire,
  freno híbrido (fuerza del motor frente a zapatas, reostático, amperios), pendiente bajo el eje.
- Mando: 58 componentes (palanca, puertas…). Freno **continuo**; la palanca pide **deceleración**.
- `GetDriverAidData`: límite actual/siguiente y distancia, aspecto (0 Clear · 1 Approach · 2 Stop) y
  distancia a la señal, pendiente por delante.
- Objetivo del HUD: servicio (**508**), paso (parar/pasar), texto, `HasReachedLocation`,
  **distancia al punto de parada** (calculada: centro del coche de cabina frente a objetivo;
  falta pasarla a la cabeza del tren, ver abajo).
- Puertas, enclavamiento, **pasajeros y masa** del coche de cabina, **hora del juego**.
- `herramientas/servicio.py`: horario del servicio desde `tsw_hud.db` (coincide con el juego).

**Hallazgos clave** (detalle en [R-12](investigaciones/R-12-m3a-http-vs-lua.md),
[R-14](investigaciones/R-14-datos-para-frenar.md) y `trenes/m3a_mnr/NOTAS.md`):

- Freno híbrido: a 75 km/h motor −3 kN + zapatas +2,7 kN y −490 A; por debajo de 15 km/h solo zapatas.
- ACSES (activo en el tren) frena solo a 1,1–1,25 m/s² ante rojo y al bajar el límite con exceso;
  el agente **no lo modela, pero no debe provocarlo y debe detectarlo** (`A-23 BrakePos` = −4).
- **Cuándo salir**: el objetivo pasa a la siguiente parada a la hora de salida del horario (+ puertas
  cerradas + señal no en Stop).
- No funciona desde Lua: listas dentro de structs de salida (`NextSignals`, `Stations` de
  `GetTrackData`) y `GetDistanceToObjective` (= 0). Sustituidos por la distancia calculada y la base.

**Capturas** (fuera de git, `trenes/m3a_mnr/investigacion/`): `20261113T223008Z` (zona de freno,
parado y una frenada), `20261113T230729Z` (pendiente, sin parada), `20261113T231823Z` (parada NWP,
señal roja, ACSES), `20261113T233734Z` (NWP + White Plains con distancia, pasajeros y hora).

**Pregunta del usuario al cerrar:** ¿qué más datos del modelo de la M3A sirven para frenar? →
[R-14 § Datos que faltan](investigaciones/R-14-datos-para-frenar.md#datos-que-faltan-para-el-frenado).
Los de Simulation ya están en `captura.txt` (79 campos, sin tocar código).

**Siguiente sesión — empezar por aquí:**

> **Orden acordado con el usuario (2026-11-14):** primero **seguir investigando los datos pendientes**
> (punto 2 de abajo y la tabla de R-14 § Datos que faltan); después, con todo delante, el punto 1.

1. **Fase L, punto 4: revisar la organización de V3** con lo aprendido. Temas propuestos:
   - Paquete del tren: nombres genéricos (`speed`, `brake_demand`, `cyl_bar`, `signal_aspect`,
     `dist_signal`, `dist_stop`, `limit`, `next_limit`, `dist_limit`, `gradient`, `doors`,
     `objective_kind`, `can_depart`, `acses_active`…) unidos a campos del catálogo
     (`campos.json`, 0004).
   - Familia de mando «analógico con freno continuo que pide deceleración» (M3A) frente a muescas
     (323) en la 0003.
   - Regla de salida y detección de ACSES como datos del servicio y del tren, no del núcleo.
   - ¿Sigue haciendo falta HTTP? Hoy solo para lo que Lua no da (casi nada).
2. Pendientes de datos (en paralelo, en el juego):
   - Captura con los campos nuevos (adherencia, demanda de freno, zapatas mojadas) y, si se puede,
     **con lluvia** y con **varias frenadas a distinta fuerza y velocidad** (curva palanca →
     deceleración, R-12).
   - Masa y longitud de la **formación entera** y clima (necesitan código en el lab).
   - **Distancia a la parada desde la cabeza del tren** (hoy desde el centro del coche: 13,6 m al
     parar en NWP) y con signo. El punto según el nº de coches ya lo da el objetivo (usuario).
   - Lado de las puertas en cada parada; comparar la distancia calculada con la del HUD.
   - Probar el lab en la **323** (familia de muescas).
3. Para volver a V2: `V3\herramientas\lab_instalar.ps1 -Modo v2` y reiniciar el juego (ahora
   `mods.txt` está en modo lab).

---

## 2026-11-13 (3) — A.3 y revisión de `mod-lua.md`

**Respondido:** A.3. La v1 **solo frena** el tren (carteles, andén, semáforos, señales).

**Comentario del usuario sobre el mod:** que lea todo lo posible y luego se decida qué usa cada
tren, porque cada tren lo describe de forma distinta. Si hace falta reformar Lua, se reforma.

**Clasificado:**

- Decisión → [decisiones/0004](decisiones/0004-el-mod-lee-todo-python-elige.md) (`Propuesta`):
  catálogo al cargar + suscripción en el ciclo + canal ancho lento.
- Diseño → `mod-lua.md`: principio 9, mensaje `catalog` y suscripción en `vehicle_config`.
- Dudas → [PREGUNTAS § H.9](PREGUNTAS.md#h9-el-mod-lee-todo-lo-posible) (H.9a–c) y nota de A.3 en
  H.8.

**Respondido después:** «ok» a H.9a–c → [0004](decisiones/0004-el-mod-lee-todo-python-elige.md)
`Aceptada`. Acordado también: los datos de investigación se **clasifican** (`usado` / `candidato` /
`descartado` / `desconocido`, y para qué trenes) y se **analizan a fondo** antes de usarlos. El
proceso está en [investigaciones/README](investigaciones/README.md#después-de-recoger-datos).

**Idea del usuario:** mapa de ruta por escenario (paradas, semáforos, desnivel), útil para frenar
mejor y, más adelante, para PPO/BC. Va a [ideas/](ideas/README.md) y abre la investigación
[R-11](investigaciones/README.md).

**Fuente nueva (usuario):** [tsw-controller-app](https://github.com/LiahMartens/tsw-controller-app).
Sus 140 perfiles dan el nombre real de cada palanca/eje por tren. Extracto de los mandos de freno en
[R-05](investigaciones/R-05-catalogo-de-mandos.md) (`En curso`). Sin licencia: solo se citan datos,
no se copian ficheros.

**M3A (usuario):** empezar a investigar la M3A. HTTP (RailBridge) va con retraso; probar los mismos
nombres desde Lua. El laboratorio se hace **nuevo en V3** (H.6).

- Paso 1 hecho sin juego → [R-12](investigaciones/R-12-m3a-http-vs-lua.md): cruce de los volcados
  HTTP del 2026-10-03 con el lab Lua del 2026-10-05. Hallazgos: HUD mejor por Lua; la aguja roja del
  HUD = cilindro de freno; `Simulation/*` falla en Lua pero el actor tiene **referencias** a
  Simulation (pista nueva); `TrackData` solo HTTP.
- **Alcance (usuario):** ACSES/ATC es de la app, no del juego → fuera. **Por ahora solo la física
  del tren.**
- 0003 actualizada con `campos.json`, `catalogo/` e `investigacion/` por tren.

**Antes de escribir el laboratorio V3 falta:**

1. Aceptar 0003 (D.6a–d).
2. H.10 (nombre canónico de cada campo), H.11 (convivencia con V2 + ruta de UE4SS), H.12 (qué
   guarda una sesión de lab y dónde).
3. H.5: versión de Lua del UE4SS y si se instala `busted`.

**Siguiente:** el usuario responde esas preguntas; después se escribe `TSW6Lab` mínimo para la M3A.

**Respondido después (mismo día):**

- ACSES/ATC fuera de alcance; por ahora solo la física del tren (R-12 actualizado).
- Ruta de UE4SS: `...\TS2Prototype\Binaries\Win64\` (v3.0.1 Beta, Lua 5.4), mods en `Win64\Mods\` (H.11).
- **«ok a todos»:** D.6a–d, H.1–H.5, H.7, H.8, H.10–H.12 con su recomendación. ADR **0002** y
  **0003** pasan a `Aceptada`.
- Instalado en el PC: Lua 5.4.6 + luarocks, WinLibs (MinGW) y **busted 2.3.0** (H.5).

**Cambio de orden (usuario):** primero el **laboratorio** hasta obtener datos, con un **panel**
para verlos entre los dos; después, si hace falta, se reorganiza V3. → PLAN_DE_TRABAJO, **Fase L**.

~~**Siguiente sesión — empezar por aquí:** escribir el **`TSW6Lab` mínimo para la M3A** (R-12 paso 2)
con la estructura de 0003: `V3/mods/shared/`, `V3/mods/TSW6Lab/`, `V3/mods/tests/` (busted) y
`V3/trenes/m3a_mnr/`. Primero el catálogo (qué expone el tren, con nombres H.10) y las referencias
`Property.Simulation_*`.~~ Va dentro de la Fase L, después de revisar el lab de V2 (R-13).

**R-13 hecha** ([revisión del lab V2](investigaciones/R-13-revision-lab-v2.md)): HUD, DriverAid y
palancas por nombre funcionan; fallan el catálogo (listas fijas, reflect del actor = 0), Simulation
(buscado por nombre de nodo) y las capturas (fotos que se sobrescriben). Requisitos para `TSW6Lab`.
**Pista nueva:** volcado de cabeceras UE4SS (`Ctrl+H`, nunca hecho) para saber qué funciones tiene
`SimulationRuntime` sin tocar nada en vivo.

**Paso 0 hecho:** `Ctrl+H` → 1 048 cabeceras (copia en `Desktop\investigacion tsw 6\sdk\`).
Encontrado **cómo leer Simulation desde Lua**: `SimulationRuntime:GetNodePinFloatParameter(nodo,
parámetro, pin)` y `PhysicsFunctionLibrary.GetSimulationNodeParameterAsFloat`. Los nodos son
estructuras, no objetos (por eso V2 fallaba). Mandos: `K2_GetComponentsByClass(VirtualHIDComponent)`.
Detalle en R-13 § Resultado del paso 0.

**`TSW6Lab` escrito** (`V3/mods/TSW6Lab/`, README dentro):

- F9 = catálogo (mandos por `K2_GetComponentsByClass`, nodos del runtime, 1 384 candidatos de
  Simulation desde `trenes/m3a_mnr/lab/candidatos.txt`). Shift+F9 = captura continua JSONL cada
  100 ms de `lab/captura.txt` (22 campos de freno).
- Todo lo que toca el juego está en `ue.lua`; el resto se prueba con un UE falso: **27 tests
  busted en verde**. `main.lua` y `ue.lua` compilan, pero solo se prueban en el juego.
- `herramientas/lab_instalar.ps1` (modo lab / v2, copia de `mods.txt`), probado contra una copia.
- `herramientas/lab_candidatos.py` genera los candidatos desde el volcado HTTP.

**Hecho en el juego (mismo día):** catálogo con 58 mandos, 105 nodos y 864 parámetros de
Simulation desde Lua; captura de 1 872 muestras en la M3A; **panel** (`herramientas/lab_panel.py`).
Resultados en [R-12 § paso 2](investigaciones/R-12-m3a-http-vs-lua.md). El usuario da el
**laboratorio por bueno por ahora**.

**Pregunta del usuario:** ¿basta con estos datos para frenar en semáforos, límites y estaciones,
leer puertas y saber cuándo salir? ¿Distancia objetivo del HUD sin OCR? → [R-14](investigaciones/R-14-datos-para-frenar.md).
Respuesta: física del freno con base, el resto no está capturado aún, pero las cabeceras dan la vía
desde Lua (`GetTrackData`, `GetDistanceToObjective`, puertas, enclavamiento). `tsw_hud.db` sirve
(horarios, tiempos de parada, carteles de parada por nº de coches).

**Siguiente sesión — empezar por aquí:** Fase L, punto 4: **revisar la organización de V3** con lo
aprendido (p. ej. la M3A tiene freno analógico; el HUD da la presión del cilindro; Simulation se lee
barato). Pendientes abiertos: clasificar campos (R-12 paso 3), las dos ramas de la deceleración,
probar el lab en la 323.

~~**Siguiente — en el juego (usuario):**~~

1. `powershell -ExecutionPolicy Bypass -File V3\herramientas\lab_instalar.ps1` y reiniciar el juego.
2. En cabina de la M3A: **F9** (catálogo) y avisar. Claude revisa `catalogo.json`.
3. Si el catálogo lee Simulation: **Shift+F9**, las cinco posturas de R-12 (neutro, B1, B2, B3,
   frenando en marcha), **Shift+F9** para parar.
4. Después: panel para ver los datos (Fase L, punto 3).

---

## 2026-11-13 (2) — revisión de R-10

**Comentario del usuario:** estructurar antes de construir. Cada tren con su carpeta (perfil,
física, tests, logs, herramientas) y el código común separado por tipos de tren (muescas,
mercancías/pasajeros, cercanías/larga distancia, maniobras). Frenar en paradas, semáforos y señales.

**Clasificado:**

- Decisión → [decisiones/0003](decisiones/0003-estructura-por-tren-y-familia.md) (`Propuesta`).
- Dudas → [PREGUNTAS § D.6](PREGUNTAS.md#d6-carpeta-por-tren-y-código-común-por-familias) (D.6a–d) y
  nota en A.3 (falta confirmar si la v1 es solo frenado).
- Orden → PLAN_DE_TRABAJO, Fase 1: la estructura (`docs/estructura.md`) va antes que el contrato
  con el mod.

**Siguiente sesión — empezar por aquí:**

1. El usuario responde (vale «ok» o un cambio por número):
   - ~~**A.3:** ¿la v1 es *solo frenado*?~~ ✅ Respondida: **la v1 solo frena el tren** (carteles,
     andén, semáforos, señales). Sin tracción ni modo asistente.
   - **D.6a–d:** familias en dos ejes (mando × servicio), herramientas comunes, logs fuera de git,
     familias solo cuando haya un tren que las use.
   - **H.1–H.8:** mod Lua. En H.5 hacen falta datos: versión de Lua del UE4SS y si se instala
     `busted`.
   - ¿Algún dato de R-10 está mal?
2. Con las respuestas: ADR 0003 (y 0002 si procede) pasa a `Aceptada`, y se marcan las preguntas
   como respondidas.
3. Si 0003 se acepta, se redacta `V3/docs/estructura.md` (primer entregable de la Fase 1). Después
   vienen `mod-lua.md` y el contrato.

**Pendiente:**

- Decidir qué se hace con el PR #4.

---

## 2026-11-13

**Hecho:**

- Se creó `V3/` en este repo para la base nueva desde cero (PREGUNTAS § D.3 respondida).
- Los documentos del PR #4 (`claude/project-thread-nc3odx`, que los dejaba en `plan/` en la raíz)
  se copiaron a `V3/plan/`. El PR sigue abierto en GitHub: queda por decidir si se cierra o se
  actualiza.
- Se decidió **empezar por el mod Lua** (propuesta del usuario). Documentos nuevos:
  - [investigaciones/R-10-revision-mod-lua.md](investigaciones/R-10-revision-mod-lua.md): qué hay
    en el mod de V2, lecciones y problemas a largo plazo.
  - [documentacion/mod-lua.md](documentacion/mod-lua.md): visión del mod V3 (contrato versionado,
    `hello`/`vehicle_config`/`tick`/`cmd`, hoja de ruta M0–M7).
  - [decisiones/0002-empezar-por-el-mod-lua.md](decisiones/0002-empezar-por-el-mod-lua.md):
    `Propuesta`.
  - [PREGUNTAS § H](PREGUNTAS.md#h-mod-lua): H.1–H.8.
- Rutas actualizadas a `V3/` en el README, el PLAN_DE_TRABAJO y `documentacion/README.md`.

**Acordado: forma de trabajar.** Se revisa documento a documento. El usuario comenta (citando la
sección o en texto libre) y Claude clasifica cada cosa:

| Tipo                       | Destino              |
| -------------------------- | -------------------- |
| Decisión                   | `decisiones/`        |
| Duda u opción              | `PREGUNTAS.md`       |
| Medir o probar en el juego | `investigaciones/`   |
| Idea futura                | `ideas/`             |
| Diseño de documentación    | `documentacion/`     |
| Orden o fases              | `PLAN_DE_TRABAJO.md` |
| Corrección de un hecho     | R-10 (o el documento que corresponda) |

**Orden de lectura:**

1. R-10.
2. `mod-lua.md`.
3. PREGUNTAS § H.
4. El resto de PREGUNTAS y el PLAN_DE_TRABAJO.

**Siguiente sesión:** el usuario lee **R-10** y comenta. Se empieza por ahí.

**Pendiente:** ~~sin commit~~ (V3/ ya está en `main`, commit `3d007db`). El PR #4 sigue abierto
(ver la sesión siguiente).
