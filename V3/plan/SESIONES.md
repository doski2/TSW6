# Bitácora de sesiones (planificación V3)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba. Los meses anteriores
están en [sesiones/](sesiones/) (se archivan al pasar de 300 líneas, mantenimiento.md § 6):
[2026-11](sesiones/2026-11.md), [2026-12](sesiones/2026-12.md),
[2026-12 (2.ª parte)](sesiones/2026-12-b.md).

---

## Mañana — empezar por aquí (usuario, 2026-12-09, al cerrar)

**Estado del juego:** está instalado el **lab `20261209c`** (modo lab), **no el puente**: con `iniciar_v3.bat`, V3 no
conduce. Antes de una sesión con V3: `lab_instalar.ps1 -Modo puente` y reiniciar el juego.

1. **Con juego, la 3.ª prueba de R-16** (ya instalada): tramo con dos carteles seguidos, panel de ruta del HUD a la
   vista, Shift+F9, foto del HUD con la hora y Shift+F9 para parar. Pasar la ruta de la captura.
2. **Sin juego:** `python -m autopiloto.herramientas.r16_listas <captura>` y decidir con la tabla de
   [R-16](investigaciones/R-16-segundo-cartel.md). Si tampoco sale, la vía 2 (`RegisterHook` en `UpdateSpeedLimitInfo`).
3. Después, volver al puente y ver el panel 2 en una sesión normal (sesión 20).

---

## 2026-12-09 (21) — R-16: prueba del segundo cartel preparada (sin juego)

**Hecho:** [R-16](investigaciones/R-16-segundo-cartel.md). El SDK enseña que el panel de ruta del HUD
(`UHUDRouteInfoPanelWidget_C`) guarda en **propiedades** las listas de próximos carteles y semáforos
(`Next Speed Limits`, con espacios; `NextFoundSignals`; `Stations`). Lab **`20261209a`**: prefijo
nuevo `HUD.Ruta.*` (`Carteles`, `Semaforos`, `Estaciones`, `Clase`, `Property.<p>`), en la captura de la M3A
junto a las listas de `GetDriverAidData` (otra vez, ahora con UE4SS v4). Análisis:
`python -m autopiloto.herramientas.r16_listas`. Tests: busted 131, pytest 529.

**En el juego (captura `20261209T222153Z`):** el widget del panel de ruta se encuentra y sus sueltos se leen, pero
**todas las listas llegan vacías** (las del panel y las de `GetDriverAidData`, también con UE4SS v4).

**Hecho sin juego:** lab **`20261209b`**: lee los **widgets hijos de la barra de ruta** (uno por marca: `CartelesHUD`,
`SemaforosHUD`), `GetArrayNum` de las listas e instancias vivas. `r16_listas` deduce las unidades. busted 132, pytest 530.

**2.ª prueba (captura `20261209T223945Z`):** las listas del panel miden 0 de verdad y los hijos no se leen, pero hay
**2 paneles vivos** (se usaba el primero) y los widgets de marca sí viven (3–4 carteles, 5–8 semáforos).
**Hecho:** lab **`20261209c`**: todos los widgets de marca vivos (`HUD.Ruta.Marcas*`) y el diagnóstico de cada panel.
busted 133, pytest 531.

**Siguiente — con juego:** la misma prueba con la `20261209c`. Si tampoco, la vía 2 (`RegisterHook`). Lo demás con juego
sigue en la sesión 20.

---

## 2026-12-09 (20) — Panel 2: todo en una pantalla (sin juego)

**Hecho** (usuario: «me gusta, pásalo al panel real»): borrador en [borradores/panel.html](borradores/panel.html);
panel en `src/autopiloto/panel/` (versión `estado.VERSION` = 2; la 1, en la etiqueta git `panel-v1`).

- Una pantalla de 1280×1000 que se **escala entera a la ventana** (la de `iniciar_v3.ps1`: Chrome en modo app,
  perfil propio, a la derecha de la consola). El título de la ventana sigue siendo «V3 · panel» (el script la busca).
- Fuera (usuario: sí a la propuesta): datos del juego con su campo, configuración y la gráfica de sesiones (`/sesiones`
  se queda en el servidor). Ciclo y build, en un chip arriba. «Esta sesión»: resumen de paradas y eventos.
- **Velocidad en colores** frente al límite que manda (el menor de cartel y ATC): ámbar a menos de 3 mph, rojo por
  encima de +0,5 y además parpadea por encima de +1 (donde avisa el ATC). Constantes arriba del script.
- **Avisos que parpadean**, solo si hay que actuar: `estado.AVISOS` (campo genérico verdadero → texto; sale en
  cualquier tren cuyo `campos.json` tenga el campo), un sistema que frena solo y la orden perdida.
- Seguridades según el tren: ATC si `tren.json` tiene `atc`; los sistemas de `tren.json` → `seguridad`.
- «Frena desde aquí» (`estado.falta_para_frenar`): la regla del árbitro con la deceleración de inicio.
- Semáforo: `aspecto_senal` y `dist_senal_m` ya van en la foto; el simulador no los da.
- 5 lecturas por segundo, velocidad y aceleración suaves y solo se redibuja lo que cambia.

**Probado sin juego:** demo `python -m autopiloto.panel` (capturas a 1280×1000), 528 tests, pyright y ruff.

**Hombre muerto:** la M3A no tiene en el catálogo ningún campo que diga que suena (solo los interruptores
`Alerter_Cut-out` y `DeadmansFootSwitch_Cut-out`). El aviso está preparado (`hombre_muerto_aviso`), pero falta el campo.

**Siguiente — con juego:** ver el panel 2 en una sesión normal (semáforo, ATC, Acknowledge parpadeando, colores de la
velocidad) y, cuando suene el hombre muerto, una captura con Shift+F9 para encontrar su campo. **Sin juego:** puntos 2 y
3 de la sesión 19 (R-16 y el segundo cartel).

---

## 2026-12-09 (19) — Panel universal y segundo cartel: acordado, sin código

**Siguiente — empezar por aquí** (usuario, 2026-12-09), en este orden:

1. **Panel, sin juego** (`src/autopiloto/panel/`): **sin pestañas, todo en una pantalla** (usuario), solo de lectura.
   **Primero un borrador** para decidir con el usuario dónde va cada cosa; después, el código.
   - **Base.** Para todos los trenes: velocidad y límite, próximos carteles (uno hoy,
     con hueco para el segundo), semáforo, próxima parada, una frase grande con lo que hace V3 y una barra con
     lo que viene (cartel, andén, dónde empieza a frenar). Avisos solo si el usuario tiene que actuar.
   - **Seguridades según el tren,** con espacio reservado para las que vengan: el ATC sale solo si `tren.json` tiene la sección `atc`
     (`config.tiene("tren.atc")`); las que vengan, igual. El ATC no se mezcla con los carteles.
   - El semáforo solo informa: **V3 no frena ante un rojo**, y el panel debe decirlo.
   - Lo que hay hoy (ciclo, campos del juego, configuración, sesiones): decidir en el borrador qué se queda.
     **La aceleración (m/s²) se queda** (usuario): con ella ve cuánta velocidad coge cada tren en una bajada.
   - Fluidez: ~5 lecturas por segundo (hoy 2), números suaves y redibujar solo lo que cambia.
   - Se prueba con `python -m autopiloto.panel [--jugador]` y después en el juego.
2. **Leer el segundo cartel y semáforo:** [R-16](investigaciones/README.md). Preparar sin juego la prueba, de
   solo lectura; el usuario la hace en una zona con dos carteles seguidos.
3. **Frenar con el segundo cartel:** hoy V3 solo ve el próximo, y con 60→45→20 no sabe del 20 hasta pasar el
   45 (al usuario le suele pasar en la 323). INFERENCE: basta otro objetivo, porque el árbitro elige el que más
   freno pide. Primero un 60→45→20 en el simulador. **Preguntar al usuario antes de tocar los carteles.**

Lo pendiente con juego sigue en las sesiones 17 y 18. Otro día: los documentos viejos (empezar por `docs/v1`)
y la M7A (que el usuario avise antes de cargar otro tren, para guardar `catalogo.json`).

---

## 2026-12-09 (18) — V3 mantiene la velocidad del ATC (sin juego)

**Hecho** (usuario; [0012](decisiones/0012-seguridades-atc.md), enmienda; cierra L.1): sin esperar al aviso, V3
frena a +0,5 mph de lo que pide la cabina, hasta el límite. Aparte del cartel y del ACSES.

**Simulador, 5 min:** en neutro y bajada (96 casos), de 1273 avisos a 2; con el conductor acelerando siempre
(120), de 5403 a 22, pero frenando cada ~3 s: es lo peor, un jugador no insiste así. En bajada, de ~13 a ~22
frenadas en 5 min, ninguna de menos de 1 s. En los logs, sin exceso, el tren nunca pasó de +1,3 mph: no
habría frenadas falsas.

**Siguiente — con juego:** bajada con el ATC por debajo del cartel, en neutro: no debe sonar. La consola dice
«ATC: mantener …». Lo demás, en la sesión 17.

---

## 2026-12-08 (17) — Cambio de cabina y freno de nieve en el log; sesiones `212448Z` y `215110Z`

**En el juego, con nieve:**

- **Cartel sin doble frenada: confirmado** en los dos en que frenó V3 (35 y 60: entra a 34,2 y 58,9 mph).
- **ATC:** bien los avisos de 45 y 15. En el de **30** (22:39:05) V3 pidió el máximo (0,91), las ruedas se
  bloquearon, la velocidad del HUD cayó a 0 y V3 soltó con el tren a 40 mph; el sistema frenó 11 s después
  del aviso y se volvieron a bloquear. Con `velocidad_caja_ms` se veía bien.
- **Cabina:** al cambiar, el mod seguía leyendo el coche del principio (0 mph, palanca 0, ATC apagado).
- Andén a 4 mph: 1,1 m antes. Sin probar: zona en bajada y andén a velocidad normal.

**Usuario:** no usar la velocidad de la caja por ahora (hay que pensar en los demás trenes); antes, probar
si el interruptor de nieve de la M3A evita el bloqueo.

**Hecho sin juego:** build `20261208m2f` (contrato 3.2, igual): mira cada ~1 s en qué coche está el jugador
y vuelve a empezar con el nuevo; la orden vieja no se aplica en la cabina nueva y lo soltado sigue suelto.
`campos.json` registra `freno_nieve` y `freno_nieve_sim`, solo para el log.

**Siguiente — con juego** (reinstalar el puente y reiniciar el juego): cambio de cabina (la consola debe
anunciar el coche nuevo) y nieve con el interruptor puesto: ¿se bloquean las ruedas con el freno a fondo?

**Nieve y lluvia:** FACT: con nieve el juego da también `lluvia` = 1, y la adherencia del eje baja de 1,0 a 0,01;
con −9 °C sin nieve sigue en 1,0. Falta una sesión solo con lluvia para saber si es igual.

**Usuario (2026-12-08):** paradas muy bien, ±2 m basta; segundo tren, la **M7A** (T0 hecha:
`trenes/m7a_mnr/NOTAS.md`); revisar uno a uno los documentos viejos antes de archivar (Fase 6); Fase 7,
aplazada. `main` está al día con V3 (`3c086bb`).

---

## 2026-12-08 (16) — Cartel: no vuelve a apretar al final; sesión corta con nieve

**Sesión `20261208T204210Z`** (5,8 min, nieve, una frenada: cartel de 50 a 35): 14 s bien y entra a 33,6 mph,
pero suelta a 24 m y **vuelve a apretar a 18 m** (palanca a 0,37, 0,8 s) ya por debajo de 35. Pasó en 8
carteles de 4 sesiones (también el de 10 mph de la sesión 12).

**Arreglado sin juego** (usuario: sí; enmienda de [0010](decisiones/0010-arbitro-y-mando-tras-el-simulador.md),
punto 6): ya al límite del cartel o por debajo, no empieza a frenar. Simulador, 180 llegadas en neutro: de
87 con doble frenada a 7; con el conductor acelerando, 157 → 146. A.5: 198/198.

**Nieve:** frena casi como en seco y sin patinar a 0,5 m/s²; el freno tarda ~2,2 s (una sola medida, venía
traccionando). Sin probar: andén, zona en bajada y ATC.

**Siguiente:** el usuario vuelve a este escenario, sin paradas: carteles (una sola frenada), bajada en el
límite y ATC. El andén queda para otro. Lo demás, en la sesión 15. El replay de las sesiones con doble
frenada ya no saldrá igual.

---

## 2026-12-08 (15) — Paso 5: medir y ajustar con las sesiones 11–13 (sin juego)

**Arreglado: el salto de los 150 m.** En las 12 frenadas para un andén que cruzan esa distancia, V3 pedía
de golpe un 10 % más (0,43 → 0,48 m/s²): pasaba de la distancia al centro del primer coche a la de la
cabeza, 12,75 m menos. Ahora se descuenta desde lejos (enmienda de
[0006](decisiones/0006-freno-m3a-tras-lab-20261120a.md)); en el simulador, 0,436 → 0,436. A.5: 198/198.

**Medido y sin cambios** (la deuda que se paga, fuera de `deuda.md`):

- **Órdenes:** 957 confirmadas en 1–2 ciclos, ningún reenvío.
- **Corrección y ritmo del mando:** error medio por frenada casi siempre por debajo de 0,02 m/s²; rms
  0,03–0,11 (simulador, 0,04–0,09).
- **Respuesta del freno:** 10 % a 0,6–0,7 s y 63 % a 1,3–1,8 s (simulador, 0,7–0,8 y 1,4).
- **Soltar:** τ ~1,5 s despacio; a más de 10 m/s, ~1 s. Se deja en 1,5.
- **Parada `estimada`:** empieza a 0,10–0,14 m/s y solo avanza de 1 a 4 cm.

**Medido y apuntado en la deuda:** a baja velocidad el tren frena menos que en `fisica.json` (por eso para a
0,5 m y no a 0,9), y la palanca baila en los 2 últimos metros. No se tocan: V3 para a 0,2–0,8 m.

El replay de las sesiones viejas ya no sale igual: el código ha cambiado desde entonces.

**Docs:** `docs/` revisada contra el código y al día.

**Siguiente — empezar por aquí** (junta lo pendiente de las sesiones 13–15):

**Con juego** (`V3\iniciar_v3.bat`; el mod no cambia, no hay que reinstalarlo). Una sesión normal de
30–45 min con la M3A, en seco, con andenes, alguna cuesta y señales. Anotar la hora de lo raro y pasar
después los dos logs. En orden:

1. **Antes de empezar:** apuntar la versión del juego (para `trenes/m3a_mnr/NOTAS.md`).
2. **Andén a velocidad normal** (nuevo): a 150 m la frenada debe ser continua, sin apretar de golpe, y
   parar a menos de 1 m. ¿Se nota algún tirón en los 2 últimos metros?
3. **Cuesta abajo en el límite, sin tocar la palanca** (nuevo): frena unos segundos, suelta y repite; nada de
   frenar y soltar seguido. ¿Suena el ATC?
4. **ATC:** al sonar el aviso, pulsar Acknowledge y dejar la palanca. La consola dice «ATC: bajar a …» y V3
   frena y suelta 1–2 mph por debajo. Mirar si el aviso se repite (PREGUNTAS L.1). Si hay un andén detrás,
   sigue hasta parar en el punto.
5. **Si frena el sistema:** V3 no manda; al soltar, con el tren en marcha, su palanca vuelve a neutro.
6. **Si sobra tiempo:** tomar la palanca a media frenada, emergencia y recarga de aire.

Solo mirar, sin tocar: el cartel fantasma (sesión 12) y el ACSES en un cartel con mucha bajada. F8 suelta.

**Al volver con los logs** (sin juego): `herramientas.informe`; pedido antes y después de los 150 m; frenadas
de la zona de menos de 1 s (no debe haber); excesos del ATC y qué hizo V3. Si todo va bien, cuenta
para las 10 sesiones de salida (paso 7; propuesta: contar desde la 12, **a confirmar por el usuario**).

**Sin juego:**

1. **Debatir** L.1 (mantener o no la velocidad del ATC) y lo aplazado de 0012: ruedas bloqueadas, señal en
   rojo, ACSES y hombre muerto. Con nieve, no probar hasta debatir las ruedas.
2. **Carteles con poco que bajar y el jugador traccionando** (sesión 13): **preguntar antes de tocarlos.**
3. **Deuda:** el baile de la palanca en los 2 últimos metros, solo si el usuario lo nota.

---

## 2026-12-08 (14) — Tirones de la zona y limpieza (sin juego)

**Revisión de mantenimiento:** todo en verde, dependencias al día.

**Zona, arreglada** (enmienda de [0010](decisiones/0010-arbitro-y-mando-tras-el-simulador.md), punto 5):

- **Causa** (`224017Z`, a 10 y a 35 mph): la zona sumaba el retardo del freno suelto y el árbitro, ya
  frenando, descontaba otro: lo pedido caía y la palanca alternaba 0,62 / 0,72 en cada ciclo. Y soltaba
  al bajar de +0,5 mph, sin volver al límite.
- **Arreglo:** pide la deceleración (`Objetivo.a_ms2`) y, entre el límite y el margen, un objetivo
  `mantener`: alarga la frenada, no la empieza. Si la lleva el jugador, no cuenta.
- **Simulador, 5 min en bajada (−0,8 a −3 %):** de 82–198 frenadas a 11–35, ninguna de menos de 1,9 s;
  lo más sobre el límite, de +1,20 a +0,93 mph (el ATC da exceso a +1). Se nota: la velocidad oscila de
  −0,7 a +0,9 mph. A.5 igual (198/198). 513 tests.

**Nota del usuario** («frenada en bajada… chocará con el sistema de seguridad»): con el ATC igual al cartel
ya no choca en el simulador. Con el ATC por debajo, el aviso se repite → [PREGUNTAS L.1](PREGUNTAS.md).

**Limpieza:** SESIONES y PREGUNTAS archivadas, `deuda.md` y README al día.

**Siguiente:** en la sesión 15.

---

## 2026-12-07 (13) — Seguridades: V3 frena por el ATC (sin juego); sesión `224017Z`

**Sesión `20261206T224017Z`** (28 min): una parada, 0,5 m antes; carteles bien. **Los campos del ATC llegan
todos.** Tres frenadas del sistema: una del ACSES (23:59, V3 ya frenaba para el cartel de 40; paró el tren) y
dos del ATC (00:03 y 00:06).

**Decidido y hecho sin juego → [0012](decisiones/0012-seguridades-atc.md):** detección con el dato directo,
política `atc` y ceder sin dejar el freno puesto. El simulador tiene ATC (`Escenario.atc`). A.5 igual
(198/198). El replay de `224017Z` ya no sale igual: con el falso ACSES de 482 s, V3 ahora quita su freno.

**Usuario:** no mezclar los límites de velocidad con el ACSES; los carteles se quedan como están.

**Siguiente:** en la sesión 15.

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
