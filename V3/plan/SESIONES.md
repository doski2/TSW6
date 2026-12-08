# Bitácora de sesiones (planificación V3)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba. Los meses anteriores
están en [sesiones/](sesiones/) (se archivan al pasar de 300 líneas, mantenimiento.md § 6):
[2026-11](sesiones/2026-11.md), [2026-12](sesiones/2026-12.md),
[2026-12 (2.ª parte)](sesiones/2026-12-b.md).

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

**Siguiente:** lo de la sesión 14; además, mirar que la frenada no da un tirón a 150 m del andén.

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

**Siguiente — empezar por aquí:**

- **Con juego:** lo de la sesión 13 y, además, **bajar una cuesta en el límite sin tocar la palanca**: V3
  debe frenar unos segundos, soltar y repetir, sin tirones. Mirar si suena el ATC.
- **Sin juego:** de la sesión 13, los puntos 2 (preguntar antes) y 4; y responder L.1.
- **Falta un dato del usuario:** la versión del juego, para `trenes/m3a_mnr/NOTAS.md`.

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
