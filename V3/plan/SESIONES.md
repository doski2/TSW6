# Bitácora de sesiones (planificación V3)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba. Los meses anteriores
están en [sesiones/](sesiones/) (se archivan al pasar de 300 líneas, mantenimiento.md § 6):
[2026-11](sesiones/2026-11.md), [2026-12](sesiones/2026-12.md).

---

## 2026-12-07 (13) — Seguridades: V3 frena por el ATC (sin juego); sesión `224017Z`

**Sesión `20261206T224017Z`** (28 min): una parada, 0,5 m antes; carteles bien. **Los campos del ATC llegan
todos.** Tres frenadas del sistema: una del ACSES (23:59, V3 ya frenaba para el cartel de 40; paró el tren) y
dos del ATC (00:03 y 00:06).

**Decidido y hecho sin juego → [0012](decisiones/0012-seguridades-atc.md):** detección con el dato directo,
política `atc` y ceder sin dejar el freno puesto. El simulador tiene ATC (`Escenario.atc`). A.5 igual
(198/198). El replay de `224017Z` ya no sale igual: con el falso ACSES de 482 s, V3 ahora quita su freno.

**Usuario:** no mezclar los límites de velocidad con el ACSES; los carteles se quedan como están.

**Siguiente — empezar por aquí:**

**Con juego** (`V3\iniciar_v3.bat`; el mod no cambia, no hay que reinstalarlo). Pasar después los dos logs.

1. **ATC** (lo primero, sin probar): al sonar el aviso, pulsar Acknowledge y dejar la palanca. La consola debe
   decir «ATC: bajar a …», V3 frenar y soltar 1–2 mph por debajo. En llano llega si hay que bajar ≤ 12 mph.
2. **Señal antes del andén:** frena por el ATC y sigue hasta parar en el punto.
3. **Si frena el sistema:** V3 no manda; al soltar, con el tren en marcha, su palanca vuelve a neutro.
4. **Tomar la palanca a media frenada** (paso 4), emergencia y recarga de aire.
5. **En observación:** el cartel fantasma (sesión 12) y el ACSES en un cartel con mucha bajada (23:59).
6. **Con nieve, solo tras debatir las ruedas bloqueadas:** comparar `velocidad_caja_ms` con la del HUD.
7. **Sesiones normales:** hacen falta 10 con A.5 cumplido (paso 7); propuesta: contar desde la 12.

**Sin juego:**

1. **Tirones de la zona** (23:43, a 10 mph frena y suelta cada 0,1 s): `zona` cuenta el retardo con el freno
   suelto y el árbitro, ya frenando, otro menor. `Objetivo.a_ms2` lo arreglaría.
2. **Carteles con poco que bajar y el jugador traccionando** (479 y 971 s): V3 llega al fondo (0,27) y suelta
   de golpe. Mirar si es del mismo tipo la doble frenada del cartel de 10 mph (sesión 12). El usuario dijo
   que los carteles se quedan como están: **preguntar antes de tocarlos.**
3. **Paso 5, medir y ajustar** con las sesiones 11–13 y repasar `deuda.md`.
4. **Debatir lo aplazado de 0012:** ruedas bloqueadas, señal en rojo, ACSES y hombre muerto.
5. **Limpieza:** archivar las secciones cerradas de `PREGUNTAS.md`.

**Ramas (revisadas el 2026-12-07):** el trabajo está en `v3/plan-mod-y-m3a`, sin nada atrasado respecto a
`main` y con ~95 commits por delante. Las tres `copilot/*` de GitHub ya están en `main`.
`claude/project-thread-nc3odx` (PR #4, borrador) tiene un commit del plan que no está en `main`. No se ha
borrado ni subido nada.

---

## 2026-12-06 (12) — 44 min en el juego, en seco: 10 paradas a 0,2–0,8 m

**Sesión `20261206T211346Z`** (V3 mandando; replay igual en 25 765 ciclos, antes del arreglo de abajo).

- **10 paradas de 10, de 0,2 a 0,8 m antes.** En la de 22:26 el jugador y el ACSES frenaron casi todo
  el tren antes de que V3 acabara.
- **Palanca a neutro tras un cartel: probada**, bien en los tres casos (arreglo de la sesión 11).
- **Final de servicio:** V3 lo vio y paró a 0,8 m. `bCheckForStoppingOnTrackMarker` era verdadero
  (`ConditionTest` 3), como en cualquier parada. No explica el falso de la sesión 11.
- **Campos nuevos:** llegan (clima, adherencia, velocidad de la caja, objetivo). Sin nieve ni bloqueos.

**En observación (usuario: no tocar, a ver si vuelve a salir):**

1. **Cartel fantasma.** Desde el arranque el juego daba «35 mph a 441 m» sin que la distancia bajara
   con el tren en marcha, hasta t = 496 s. V3 frenó por él de 22:21:17 a 22:21:43 (de 54 a 38 mph, límite
   60). Si vuelve: ignorar el cartel cuando el tren avanza y la distancia no cambia.
2. **Cartel de 10 mph:** suelta, vuelve a frenar menos de 1 s y suelta. Entra a 8,4 mph.

**ACSES falso, arreglado sin juego** (3 de las 8 detecciones de la sesión): con la palanca más allá del
fondo (emergencia, o a 0 con el tren apagado) la regla `sin_mando` creía que frenaba el ACSES. Ahora
cuenta «a fondo o más allá» (`nucleo/mundo`). Con los logs: 8 → 5 aquí, 5 → 5 en `172702Z`. El replay de
`211346Z` ya no sale igual (399 ciclos, por el arreglo).

**Qué dispara el «ACSES» (las 10 actuaciones de `172702Z` y `211346Z`):** salta **8,0–9,0 s después de
pasar una señal**; en 7 de 10 el HUD la daba despejada. INFERENCE: es el **ATC** (código de cabina que
baja al entrar en el cantón), no la curva del ACSES; sin contar las tres con ruedas bloqueadas, suelta
a 25,7–28,5 mph (cinco), 14,6 y 43,6 (¿códigos de 30, 15 y 45?). No se puede anticipar; hay ~8 s para reaccionar.
El tren tiene `BP_NYH_MNR_M3A_ACSES_ATC_V5` (cabeceras del SDK) con `ATC_MAS_mps`, `ATC_Aspect`,
`bATC_AlarmOverspeed`, `bIsAcknowledgeRequired`, `bIsInSuppresion`, `bIsTemporaryBrakingEnforced`. `campos.json`
los pide ya, solo para el log (sin build nueva); **por probar en el juego**.

**Siguiente — empezar por aquí:**

- **Con juego:** mirar si llegan los campos del ATC y, al sonar el aviso, qué marca la cabina y si se
  pulsa Acknowledge; más sesiones normales (Fase 5, paso 7) y mirar si vuelve el cartel fantasma. De paso:
  tomar la palanca a media frenada, emergencia y aire.
- **Sin juego:** debatir las seguridades; paso 5 (medir y ajustar) con las sesiones 11 y 12.

---

## 2026-12-06 (11) — 46 min en el juego con nieve: 4 paradas de V3, suelta arreglada

**Sesión `20261206T172702Z`:** F8 dos veces, bien. **V3 hizo 4 paradas: 0,7, 0,4, 0,3 y 0,5 m antes.**

1. **Se quedaba frenado tras el cartel — arreglado sin juego.** V3 pedía 0,72 un ciclo y mandaba «suelto»
   antes de que la palanca saliera de 0,64. Ahora espera a leerla en el neutro (2 s como mucho). Si el
   jugador la coge mientras V3 suelta, es suya sin ceder la frenada del siguiente andén.
2. **Nieve.** Con la palanca entre 0,53 y 0,64 frena 0,79–1,01 de la curva (mediana ~0,9), igual al
   principio que al final; no se sabe qué parte es nieve (el log no traía el clima). **Con ACSES
   (demanda −4, cilindro 5,7 bar, ~1,1–1,3 m/s²) las ruedas se bloquean en 3 de 5 actuaciones:** la
   velocidad del HUD baja a 0 con el tren a 18,7, 12,7 y 9,4 m/s (por `DistanciaParada`), y ya
   patinando solo frena 0,43–0,9. V3 lo creyó «parado» (tres eventos falsos). V3 no frenaba en ninguna:
   llevaba la palanca el jugador. Sin saber qué dispara el ACSES (todas por debajo del límite del HUD;
   señal `Approach` en 3 de 5).
3. **Última parada:** `bCheckForStoppingOnTrackMarker` era falso desde que salió el objetivo, y V3 lo
   tomó por «pasar». El juego sí pidió cargar viajeros al parar. Falta un dato que lo distinga de `GoVia`.

**Para la próxima sesión** `campos.json` pide (sin build nueva): velocidad de la caja, recorrido,
adherencia, humedad de zapata, lluvia, nieve, temperatura, y clase, nombre, condición y marcador del
objetivo.

**Respuestas del usuario:**

- ACSES: avisa unos segundos y frena; cree que a 20–30 mph. **No es prioritario, se revisa más tarde.**
- La última parada **era el final del servicio**.
- Ruedas bloqueadas: **no hacerlo ahora.** Pendiente: **debatir las seguridades** antes de tocar nada
  (ruedas bloqueadas y falso «parado», qué dispara el ACSES y su aviso, qué hace V3 cuando actúan).

**Siguiente — empezar por aquí:**

- **Con juego** (puente ya instalado; `V3\iniciar_v3.bat`): un cartel que baje (la palanca debe volver a
  0,72) y un final de servicio (V3 no lo verá: frena el usuario). Después, mirar en el log los campos
  nuevos: si llegan, y qué distingue ese final de un punto de paso.
- **Sin juego:** debatir las seguridades con el usuario.

---

## 2026-12-06 (10) — F8 alterna, `.bat` para la pantalla de 1080p; una llegada del usuario

- **`iniciar_v3.bat`** (y `herramientas/iniciar_v3.ps1`): agente mandando, consola y panel en la
  pantalla de 1920×1080 (`mirar`: solo mira). No arranca un segundo agente.
- **En el juego** (`20261206T171627Z`): el usuario pulsó F8 a 463 m y paró él, 1,4 m antes. **El arreglo
  de la sesión 9 sigue sin probar en el juego.** Contrafactual: V3 desde 13 m, 1,1 m antes, máx 0,39.
- **F8 alterna** (pedido por el usuario): suelta y, con otra pulsación, V3 vuelve a mandar. Solo si
  soltó por F8; tras el fichero `PARAR` o una orden perdida hay que reiniciar. Una pulsación larga
  cuenta una vez (`parar.flanco`). Al volver, `Lectura.retoma`: el núcleo olvida lo que creyó mirando
  (mando, árbitro, jugador) y sigue desde el `id` del «suelto»; va en el técnico y el replay sale igual.
  En «Sesiones», soltar y volver antes de parar es «los dos». 479 tests de Python.

**Siguiente (con juego):** F8 dos veces (que vuelva) y las llegadas de la sesión 9.

---

## 2026-12-06 (9) — Conductor del simulador y llegadas lentas en A.5 (sin juego)

**Usuario:** la pausa de la sesión 7 fue suya; sí a las dudas 2 y 3 de la sesión 8; `TSW6Lab` se queda.

- **Conductor:** tracciona hasta que V3 frena para la parada (antes, hasta 400 m); después ya no.
- **A.5:** 54 llegadas lentas (4, 6 y 8 m/s). Se cumplía (198/198), pero en 26 V3 soltaba a 4–10 m del
  punto, rodaba a ~1 m/s, se pasaba y frenaba al máximo: suelto no volvía a frenar a tiempo.
- **Arreglo (árbitro):** «vuelve a frenar para parar»: `_sostener` vale también sin estar frenando
  (umbral × `FACTOR_VOLVER` 1,2), salvo que lo que ya decelera el tren baste (lo para el jugador).
  **198/198**, error −1,67 / −0,89 / −0,25 m (nunca se pasa), **0 frenazos**, deceleración máx 0,62. La
  herramienta cuenta los frenazos (máximo pedido por debajo de 2 m/s); no entran en A.5.
- Test de llegada lenta: tope pedido de 0,6 a 0,7; soltar por debajo de 0,9 m/s, solo con factor ≤ 1.

**Siguiente (con juego):** las llegadas de la sesión 8; mirar además «vuelve a frenar para parar».

---

## 2026-12-06 (8) — Pausa del juego y sostener el freno hasta parar (sin juego)

**Corrección a la sesión 7:** el 0,64 → 0,37 de la palanca durante la pausa **no fue el jugador**:
fueron órdenes de V3 (0,621 y 0,3687, «al máximo a paso de hombre» al pasarse 5 cm). El mod aplica
órdenes también con el juego en pausa.

**Hecho:**

- **Pausa** (commit 41abba6): en los logs, con la pausa también se para la **hora del juego**
  (`hora`, `Juego.Hora`). `EstadoMundo.pausa`: física idéntica (velocidad y aceleración) y la hora
  sin avanzar 1,5 s, o 3 ciclos idénticos con el tren en marcha. Sin `hora` no hay pausa: los datos
  sintéticos repiten la física (con la regla solo de física, el primer intento, fallaba un test del
  agente). En pausa la parada `estimada` no avanza, la deceleración filtrada se queda y `paso` da
  **`Modo.PAUSA`** con la orden de antes, sin tocar árbitro, mando ni jugador. Línea `modo` «PAUSA»
  en el log de conducción (consola y panel); el panel lo pinta en ámbar y no corta la frenada.
  Barrido de **todos los logs de la M3A: cuatro pausas** (33 s a 3,3 m/s; 104 s a 13 m/s; 60 s
  parado; la de 103235Z) y **ningún falso positivo**. En 103235Z la estimada se queda en −0,23 m
  (antes llegaba a −15 m). Fixture `trenes/m3a_mnr/tests/fixtures/pausa_20261206T103235Z.json`.
- **Sostener el freno hasta parar** (commit b29aae6):
  - **Causa:** en el ciclo 19596 (1,04 m/s, 2,25 m) el árbitro contaba con los 0,41 m/s² de ahora
    durante el retardo: lo necesario bajaba a 0,223 < 0,2235 (umbral de soltar) → `vigilar`. Suelto,
    el retardo sube a 1,45 s y lo necesario cae a 0,08: no vuelve a frenar hasta pasarse.
  - **Medido:** al soltar, el freno de la M3A se va con ~0,1 s de tiempo muerto y **τ ≈ 1,5 s**
    (0,385 → 0,15 m/s² en 1,54 s; cilindro de 2,4 a 1,0 bar en ~2,7 s). En `fisica.json` →
    `soltar` (con su esquema y una fila en `tren-nuevo.md`). El simulador lo usa y **ya reproduce el
    fallo** (llegada a 4 m/s: suelta a 2,3 m yendo a 1 m/s, llega al punto a 0,38 m/s y frena al
    máximo; el error queda en +0,5 m gracias al frenazo).
  - **Arreglo en el árbitro** (`_sostener`): frenando para parar (`v_obj` = 0), por debajo de
    `V_SOSTENER_MS` (3 m/s, INFERENCE) no se suelta si, **descontando la pendiente**, hace falta al
    menos `a_soltar` para parar antes del punto; ni dentro del último metro del margen. Pide
    `v²/(2·(d − margen))` sin retardo. Sin descontar la pendiente, en subida el freno mínimo y la
    gravedad paraban 2 m antes (139/144); con un factor más bajo (0,5) se quedaba corto hasta −2,25.
  - **A.5 en el simulador: 144/144**, mediana **−0,83 m** (antes +0,55: más allá del plan, que apunta
    a 1 m antes), máx +1,74, deceleración máxima 0,75 (antes 0,78). Llegadas lentas (4–10 m/s,
    llano y bajada): todas en ±2 m y sin frenazo. Replay de 103235Z: desde el 19596 «sostiene hasta
    parar» (palanca 0,61 → 0,64) y en el 19631 «pausa».
- `arquitectura.md` § 3.2 (pausa) y § 3.4 (modo `pausa`, sostener). 468 tests de Python; Lua sin
  cambios.

**Pendiente / dudas para el usuario:**

1. **¿Pausaste tú al llegar** (sesión 7) o salió algo del juego? Los datos dicen pausa (la hora del
   juego parada). Las otras tres pausas son de las sesiones de mirar de las 00:33–00:39.
2. **Llegadas lentas en la batería A.5:** la batería empieza en 10 m/s; el fallo de la sesión 7 era
   a 4 m/s. ¿Se añaden llegadas de 4–8 m/s a A.5? Cambia la definición de A.5: decide el usuario.
   Por ahora solo hay un test (`test_llegada_lenta_sostiene_el_freno_hasta_parar`).
3. **Limitación del simulador:** el conductor deja de traccionar a 400 m de la parada; en subida
   (+1,5 %) y por debajo de ~8 m/s el tren se para solo, lejos (−100 a −330 m), con y sin V3. No
   afecta a la batería (10 m/s o más). ¿Conductor que siga traccionando hasta que V3 frene?
4. **`margen_parada_m` (1 m):** ahora V3 cumple el plan y para ~0,8 m antes del punto. Bajarlo es del
   paso 5, con llegadas del juego.
5. `soltar` sale de **una** suelta (de 0,64 a 1 m/s): confirmar con más (desde más freno, a más
   velocidad).

**Siguiente — empezar por aquí:**

**Sin juego:** el paso 5 (medir y ajustar) espera sesiones nuevas; mientras, lo que decida el usuario
de 2 y 3. El panel «Sesiones» con sesiones de V3 mandando sigue sin mirar.

**Con juego** (`-Modo puente`; build `20261206m2e`, sin cambios en el mod):

1. **Llegadas** a andenes conocidos, primero a 9 mph como la sesión 7, luego a velocidad normal:
   mirar que en los últimos metros **sostiene** («sostiene hasta parar» en el técnico) y para sin
   frenazo. Si pausas a propósito a media frenada, la consola debe decir «PAUSA» y al volver seguir.
2. Lo que quedaba de la sesión 7: mover la palanca a mano tras F8, tomar la palanca a media frenada
   (paso 4), emergencia y aire, ACSES, y el lab cuando toque.

---

## 2026-12-06 (7) — En el juego: humo ×2, F8 y primera frenada; arreglo de los ids

**Probado en el juego** (build `20261206m2e`):

- **Humo dos veces seguidas:** HUMO OK las dos, 9,1 y 9,4 Hz, 3 ms por ciclo; la segunda también
  «config aplicada» con su generación: el arreglo de la sesión (6) funciona en el juego.
  `HUD.Objetivo.Carga.Property.bIsConditionMet` sigue «ausente» (ya lo estaba).
- **`agente --mandar` y F8** (sesión `20261206T100502Z`, tren parado a 530 m del andén): generación
  nueva aplicada, «manda» al empezar, nada que pedir (vigila) y F8 suelta a los 18 s. En el técnico
  se ven los `config_aplicada` de los humos y de la generación 1: el agente los ignora, bien.

**Encontrado y arreglado (sin build nueva):** el mod no aplica una orden con el mismo `id` que la
última que vio, y no lo olvida hasta otro tren. El «suelto» de la F8 llevaba el `id` 1, igual que
la orden del humo: el mod lo ignoró (aquí sin efecto: no había nada que soltar). Al frenar, la
primera orden de un agente nuevo se habría ignorado y reenviado a los 8 ciclos: **~1 s tarde** y un
reenvío gastado. Ahora `contrato.id_al_mod`/`id_del_mod`: el agente y el humo suman la generación a
los `id` al escribir y la restan al leer (un `id` de otro arranque da -1). El núcleo, los logs y el
replay siguen con los suyos (desde 1). 2 tests nuevos (el mod ya vio el `id` 1: sin reenvío; el
replay sigue igual). 451 tests de Python, 125 de Lua; A.5 igual.
- **Comprobado en el juego tras el arreglo** (Claude, tren parado a 530 m; sesiones `102950Z` y
  `103010Z`): el mod tenía aún `orden.id` 1 (el «suelto» de la F8 ignorado). Con el fichero `PARAR`
  el «suelto» entra con el `id` nuevo (`generación + 1`, «aplicada»); al relanzar, «config
  aplicada» otra vez y el «suelto» del final también entra.

- **Primera frenada de V3 en el juego** (sesión `20261206T103235Z`, el usuario conduce hacia el andén
  a ~4 m/s, 9 mph): V3 frena desde 22 m, pide 0,40–0,45 m/s² y el tren da 0,38–0,40; todas las
  órdenes confirmadas, **sin reenvíos** (ids nuevos). Dos cosas a mirar:
  1. **Suelta el freno a 1,85 m del punto, aún a 0,9 m/s** (`anden` pasa a `vigilar`): el freno se
     va (cilindro de 2,7 a 1 bar en ~2 s) y el tren llega al punto a 0,58 m/s. Habría pasado de
     largo: al final hay que **sostener el freno hasta parar**, no soltarlo (paso 5).
  2. **Desde el ciclo 19629 (cabeza 5 cm pasada, 0,58 m/s) todos los datos de física se congelan**
     25 s, idénticos al último decimal (velocidad, aceleración, cilindro, fuerzas); la palanca sí se
     lee (0,64 → 0,37). Parece el **juego en pausa** (o un mensaje de la estación), no el tren
     andando. El agente no lo ve: la parada `estimada` sigue contando hasta 15 m «pasado» y no hay
     evento `parada`. **Pregunta al usuario:** ¿pausaste o salió algo en pantalla al llegar?

**Siguiente** (hecho 1 y 2 en la sesión 8):

**Sin juego:**

1. **Detectar el juego en pausa:** varios ciclos con la física idéntica (velocidad, aceleración,
   cilindro) mientras el reloj del mod avanza → `pausa` en el mundo: no estimar la parada ni
   integrar recorrido, y avisar en la consola y el panel. Test con el ciclo 19629 de `103235Z`.
2. **La parada sostiene el freno hasta parar** (`politicas/anden`): no pasar a `vigilar` en los
   últimos metros con el tren en marcha; simulador con el retardo de la M3A (el cilindro tarda ~2 s
   en vaciarse) y repetir la llegada de `103235Z` con el informe (contrafactual).
3. **Paso 5, medir y ajustar** con las sesiones que salgan (curva, corrección y ritmo del mando,
   ciclos para confirmar, `CERCA_PARADA_M`, `V_ESTIMAR_PARADA_MS`, la tolerancia del jugador).
4. Panel: el usuario aún no ha mirado «Sesiones» con sesiones de V3 mandando.

**Con juego** (`-Modo puente` instala la build `20261206m2e`; al terminar, `-Modo v2`). El agente
(`.venv\Scripts\python -m autopiloto.agente --mandar`, F8 suelta) abre el panel en
`http://localhost:8765/`.

1. ~~Humo ×2~~, ~~F8 y `PARAR` con el tren parado~~, ~~relanzar el agente~~ y ~~primera frenada~~
   hechos (sesión 7). Falta: **mover la palanca a mano tras F8** (que no vuelva).
2. **Más llegadas** cuando estén 1 y 2 de «sin juego»: andenes conocidos, a velocidad normal (no
   solo a 9 mph), mano en la palanca. Mirar que para y retiene hasta el embarque; si se pausa el
   juego, decirlo.
3. **Tomar la palanca a media frenada** (paso 4): «toma» y «devuelve» en la consola y en el panel;
   tomas falsas en el técnico. En «Sesiones», esa parada debe salir hueca («los dos»).
4. Emergencia y aire (¿mueve la palanca? ¿se toma por el jugador?); ACSES con la información del
   usuario (tren-nuevo T4).
5. Cuando toque: lab con `LoopInGameThreadWithDelay`, lluvia, 6 y 8 coches, `DistanciaParada` y
   `Cabeza` (0006), nombre de la ruta (R-15).
