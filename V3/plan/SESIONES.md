# Bitácora de sesiones (planificación V3)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba. Los meses anteriores
están en [sesiones/](sesiones/) (se archivan al pasar de 300 líneas, mantenimiento.md § 6):
[2026-11](sesiones/2026-11.md), [2026-12](sesiones/2026-12.md),
[2026-12 (2.ª parte)](sesiones/2026-12-b.md), [2026-12 (3.ª parte)](sesiones/2026-12-c.md).

---

## Empezar por aquí (al cerrar la sesión 35, 2026-12-23)

**Rama:** `v3/prueba-tsw7` (sale de `v3/plan-mod-y-m3a`; se junta con ella cuando TSW 7 esté probado).

**Estado de los juegos:** TSW 6, puente `20261220m2h`; TSW 7, `20261223m2i`. Los dos valen para V3, `Medir_Tren.bat` y `Probar_Tren.bat`.
**Un juego cada vez** (comparten carpeta de puente). Lo comprobado y lo pendiente, sin juego: `Probar_Tren.bat --ver m7a_mnr` (o `m3a_mnr`);
lo de TSW 7, con `--juego tsw7`. `iniciar_v3.bat` con doble clic manda el freno; para solo mirar, `iniciar_v3.bat mirar`.

0. **Con juego, TSW 7, por este orden** (el usuario quiere saber si puede quedar como definitivo):
   - `Medir_Tren.bat`, M7A, 10 km (~12 min): el freno fuerte (0,1 y 0,2) no está comparado. Si cambia menos de un 10 %, vale la misma ficha.
   - Un viaje largo con `iniciar_v3.bat` (~40 min): carteles seguidos, ATC y varios andenes.
   - Un viaje corto con la M3A: en TSW 7 solo se ha probado la M7A.
   - Si salen bien: juntar las ramas y poner el puente `20261223m2i` en TSW 6 y probarlo allí. El mismo V3 para los dos juegos.
   - Cuando apetezca: el revisor automático de TSW 7 (una opción del juego) con V3 parando en un andén.
1. **Con juego, M7A:** el corte del motor ([0017](decisiones/0017-contar-el-corte-del-motor.md)) sigue sin probar: en seco, mantener la
   tracción a tope hasta que V3 frene ante un cartel que baje poco (de 65 a 60). Y `Probar_Tren.bat` recién cargado el escenario, sin
   tocar la palanca: pasa él por neutro y tiene que arrancar.
2. **Decide el usuario:** si V3 corta antes de llegar al límite vigente yendo a tope (52,4 con un 50 en la sesión 35; Claude lo recomienda;
   punto 5 del [0017](decisiones/0017-contar-el-corte-del-motor.md)); el techo de la M7A (1,26; 0,1 repetida: 1,81 en marcha y 1,28 casi parado) y la suelta (desde 0,1 tarda ~2 s).
3. Lo de la sesión 30 sigue: la regla del final de línea y los números de nieve (decide el usuario); la seguridad de la tracción
   (F8, mover la palanca, el vigilante); lo de la sesión 26 con `iniciar_v3.bat`; el semáforo en rojo (M7A: encendido, sesión 36).

---

## 2026-12-23 (36) — La M7A para ante un rojo, a 35 m (sin juego, con el log del usuario)

**El log** (`logs/tsw7/20261223T191557Z`, ~21 min, manda V3): 7 andenes a 0,4–0,7 m. Ante un rojo frenó el jugador (V3 lo tenía apagado) y el
ACSES saltó a 32 m y 7 mph: exige estar parado a ~30 m del rojo. Con los 20 m de V3 habría saltado siempre.

**Hecho** (usuario: sí; [0014](decisiones/0014-semaforo-en-rojo.md) puntos 7 y 8):

- `tren.senal.margen_m` (35, también con un andén justo detrás) y `tren.senal.para_en_rojo` (sí) en el `tren.json` de la M7A. La M3A, igual.
- **Fallo encontrado al probarlo:** si el margen ya no cabía, V3 aflojaba y frenaba para parar en el semáforo mismo; con 35 m pasaba 4 rojos de 9
  puestos de golpe a 200 m a 45 mph. Ahora guarda 5 m en el peor caso (`Objetivo.reserva_m`).

**Con juego:** llegar despacio a un rojo (15 mph) y mirar que V3 para a ~35 m sin que salte el ACSES; después, a velocidad normal. Mano en el freno.

---

## 2026-12-23 (35) — TSW 7: el puente funciona, y qué trae (con juego, rama `v3/prueba-tsw7`)

**Instalado** (usuario: sí) UE4SS 4.0.0 y el puente en TSW 7 (Steam, build 27382530; Unreal 4.26, como TSW 6). Arranca, conecta y la M7A
(8 coches, 461 t) tiene la misma clase y los mismos mandos. Catálogo en `trenes/m7a_mnr/investigacion/20261222T225520Z_puente_tsw7/`.
25 s con V3 solo mirando: responden todos los campos menos `Tren.LadoDesbloqueado`.

- **Las puertas:** TSW 7 añadió un parámetro a `GetDoorSidesForDoorLockState` (cabeceras de los dos juegos comparadas): es la única función
  de las que usa el mod que cambia. `ue.lua` prueba con uno y luego con dos. Probado: 0 → 1 → 0 al abrir y cerrar, y 1 en el andén.
- **Probar** daba las puertas por cerradas si el juego no daba el campo: ahora no sale.
- **Contrato 3.5:** `saludo.juego`; los logs de TSW 7 van a `trenes/<id>/logs/tsw7/` (`--ver m7a_mnr --juego tsw7`).
- **Primera conducción** (`logs/tsw7/20261222T230654Z`, manda V3, ~4,5 min): andén a 0,4 m, cartel de 50 a 35 (entra a 32,9). Igual que TSW 6:
  a 0,38 y 0,40 frena 0,46 y 0,39 m/s² (0,46 y 0,38), acelera hasta 1,57 (1,57) y el motor se corta en 2,03 s (ficha: 2,15).
- **Exceso de 2,4 mph** a las 00:08:49: a tope con límite de 50, V3 actuó a 50,5 y el motor siguió 2 s. Es el punto 5 del 0017 (el límite
  vigente es del jugador). **Decide el usuario** si V3 se adelanta también ahí.
- **Nuevo en TSW 7** (cabeceras, sin probar): revisor automático que abre y cierra puertas (`AIConductorManager`), mandos simples
  (`SimpleControlsComponent`), modo de mercancías (`FreightHaulerManager`), los sistemas de seguridad del tren en una lista
  (`CachedSafetySystems`) y el límite de antes de una limitación temporal (`PreTSRPrimarySpeedLimit`).

---

## 2026-12-22 (34) — El primer viaje de la M7A con `iniciar_v3.bat` (con los logs del usuario)

**En el juego** (sesión `20261222T214909Z`, 8 coches, ~40 min, manda V3; nieve en la última parte): 3 andenes a 0,9, 1,1 y 1,2 m antes del
punto, todos los carteles que bajan respetados y ningún límite de vía pasado por más de 0,5 mph. El ATC: de 35 a 30 mph, y con nieve
de 45 a 30 y de 30 a 15 en ~6 s cada una (plazo, 8).

- En las 39 frenadas la palanca ya estaba en neutro y el motor a cero: tampoco prueba el 0017.
- **Falso «MAL» de la lista, arreglado** (`casos.py`, `AL_SOLTAR_S`): la de 30 a 15 salía «sin llegar» porque hay un estado por segundo
  y la llegada solo se veía en el primero tras soltar V3. 3 tests.
- El log técnico quedó sin comprimir (224 MB): pasa al cerrar la ventana en vez de acabar con Ctrl+C.

---

## 2026-12-22 (33) — La M7A con 8 coches y el paso por neutro (con los logs del usuario)

**Medida** (`medir/20261222T210756Z`, 8 coches, 460 t, seco, 11 de 12 pruebas): frena igual que con 10 (±1 %). El motor se corta en ~1,5 s
desde 0,87 y ~0,95 s desde 0,73: en proporción, como suponía el 0017. La suelta depende del freno que había: 0,9 s desde 0,3, ~2 s desde
0,1 (la ficha: 0,33 y tau 0,25; Medir solo cuenta la primera).

**El «no arranca»:** en 8 de 8 intentos sin pasar por neutro desde que se cargó el escenario, el motor se quedó a cero; después de
estar en neutro una vez, tira siempre. **Hecho** (usuario: sí): Medir y Probar dejan la palanca 1 s en neutro, parados, antes de la
primera tracción (`PorNeutro`); el juego simulado lo imita (`pide_neutro`). 4 tests. El segundo que espera es supuesto: por probar.

**Formación** de 8 coches en `formaciones.json`, sin física propia.

**Probar** (`probar/20261222T212353Z`, 10 km): andén a 0,4 m, carteles de 50 a 35 y de 65 a 60 (entra a 59,1), y lo más que pasó de un
límite fueron 0,5 mph. En los dos carteles el motor ya estaba a cero: no prueban el 0017.

---

## 2026-12-22 (32) — El corte del motor de la M7A (sin juego)

**Medido** en los logs del 2026-12-21: el motor de la M7A tarda ~2,15 s en dejar de empujar (32 cortes) y el freno espera a que acabe. A
tope, V3 pasaba 59 carteles de 414 en el simulador, el peor por 2,9 mph; los andenes, bien. La M3A no lo necesita.

**Hecho** (usuario: sí; [0017](decisiones/0017-contar-el-corte-del-motor.md)):

- `fisica.traccion` en la ficha de la M7A, `nucleo/motor.py`, y el árbitro y el mando lo cuentan. Mismos casos: 0 carteles pasados.
- **Simulador:** el motor tarda en cortarse, y el conductor ya no lleva la palanca al neutro de golpe mientras V3 la baja (V3 se la cedía).
  La M7A pasa de 156 a 198 paradas de 198; la M3A, igual que antes.
- 21 tests (`tests/test_motor.py`), uno con una frenada real.
- Archivadas las sesiones 19–21 en [2026-12-c](sesiones/2026-12-c.md).

---

## 2026-12-21 (31) — La M7A: ficha, medida y primeras pruebas con V3 (con juego)

**Hecho** (usuario: sí a cada paso):

- **Catálogo** de la M7A con el puente (sin lab): `MasterController` 0 emergencia (único bloqueo), 0,1–0,4 freno continuo (máximo a
  mínimo), 0,5 neutro, 0,6–1 tracción continua. Sin bloqueos entre freno y neutro (la M3A, en 0,64 y 0,85). `SnowBrake` es palanca.
  `muescas.json`; el catálogo de la M3A guardado antes en `investigacion/20261220T231900Z_puente/`.
- **Ficha provisional** (`f123403`): `tren.json`, `fisica.json`, `campos.json` (ATC `BP_NYH_MNR_M7A_ACSES_ATC_V5`, responde), 10 coches,
  y la línea en `indice.txt`.
- **Medida** (`medir/20261221T212914Z`, 10 coches, 581 t, 12 pruebas): frena el doble que la M3A (0,1 → 1,80 m/s², 0,4 → 0,36), menos
  casi parado (×0,82), el freno entra casi al instante (0,04 s, tau 0,44). Pasado a `fisica.json` con **techo 1,26** (usuario) y el
  confort del juego, 0,447 (`9c67002`).
- **Probar** (8 coches, 461 t, 23:03–23:44): el primer intento no arrancó (palanca en 1,0 sin freno y el motor a 0; ningún campo lo
  explica: ahora se registran inversor, llave, hombre muerto y cortes de tracción). Después, 2 andenes a 0,6 y 0,7 m, carteles que
  bajan, el ATC a 30 mph y un patinazo con nieve en el que V3 aflojó sin soltar (el arreglo de la sesión 30, probado). A las 23:28
  saltó la red: Probar aceleraba a tope hasta 61,7 mph con un 60 a 96 m y llegó a 62,8 mph mientras V3 ya frenaba.
- **Tracción repartida** (`8ac130e`, `medir/palanca.py`): una zona continua de tracción da 0,73, 0,87 y 1,0 (antes solo el tope, y el
  «suave» de Probar también era a tope). La M3A no cambia. 1 test.

---

## 2026-12-21 (30) — Patinaje con nieve, y la sesión larga con V3 (con los logs del usuario)

**En el juego** (`20261220T222054Z`, 23:20–00:07, 8 coches, con V3): 10 paradas a 0,2–0,7 m (una con nieve y adherencia 0,01, a 0,7 m),
carteles que bajan (de 60 a 10, dos seguidos de 40 a 35), una bajada del 1 % a 45 mph sin pasarse. Lista: 7 de 13 bien.

- **Patinazos** (4): desde las 23:49 nieva y llueve; a las 23:54 la adherencia del juego es 0,01, también en el túnel, con el
  freno de nieve puesto (`freno_nieve` 1). El ATC baja a 30 y a 15 mph, V3 frena a fondo (0,27) y las ruedas se bloquean: la velocidad del
  juego (la de la rueda) cae a 0 con la caja a 37 mph. V3 creía que estaba parado y soltaba; frenó el ATC del juego (23:58:46).
- **La última parada (00:05)** no la vio V3: el juego la daba como «ir hasta aquí» (`MoveToBP` sin `bCheckForStoppingOnTrackMarker`) y al
  llegar pasó a «DESCARGAR VIAJEROS» (final de línea). Frenó el usuario. Sin arreglar: falta decidir la regla.
- **El 45 a 203 m** al empezar: es el cartel quieto ya conocido (sesión 26); el de 1468 m de `probar/20261220T220357Z` sí era de verdad.

**Hecho** (usuario: sí a los cuatro arreglos):

- **Patinaje** (`nucleo/mundo.py`, `mando/curva`): si la rueda va más de 1 m/s por debajo de la caja (`velocidad_caja_ms`), V3 usa la de la
  caja y `EstadoTren.patina`; el mando afloja al freno mínimo (0,64) sin soltar, y la corrección no cambia. Probado un tope tras patinar:
  paraba peor, quitado. Simulador con adherencia (`Escenario.adherencia_ms2`): con 0,5 m/s² para a 0,9 m (antes no paraba); con 0,4 no le
  da (hace falta una ficha de nieve). En el replay de la sesión, V3 sigue en «frenar» a 0,64 durante los patinazos.
- **El log dice el tiempo y los patinazos** (`observar`): eventos `tiempo` (al empezar y al cambiar, con histéresis) y `patina`, para el
  agente y probar. La lista ya puede contar las paradas con nieve.
- **La lista** solo cuenta una parada como de V3 si V3 estaba frenando (la de las 00:05 contaba).
- **El límite absurdo** (~1e25 unos segundos) se descarta: sigue el último de fiar.
- **Simulador hacia atrás**: el freno empujaba más hacia atrás a un tren que retrocedía (salía a la luz al dar el simulador la velocidad
  de la caja: medir veía la marcha atrás, frenaba y el tren se iba a −24 000 m/s). Ahora el freno y el rozamiento van contra la marcha.
- 10 tests (`tests/test_patinaje.py`).

---

## 2026-12-20 (29) — Probar la ruta: el programa acelera y V3 frena, en el simulador

**Hecho** (usuario: sí a que acelere el programa; [0016](decisiones/0016-probar-la-ruta-con-v3-frenando.md), propuesta):

- **`Probar_Tren.bat`** (`herramientas.probar_tren`, `medir/probar.py`): con las protecciones de medir (el `Medidor` ya acepta otro conductor).
  Si V3 frena, manda V3; si no, acelera hasta el límite. Un rojo (mientras `para_en_rojo` siga apagado) y el final de los km los para él.
  En los andenes espera a que cierres las puertas. Logs en `logs/probar/`, con el formato del agente: el replay sale igual.
- **La lista** (`herramientas.casos`, 0,3 s con los 27 logs): 13 casos, de todos los logs. Hoy, 5 bien; el «corregir» del ATC, 2 mal
  (2026-12-08: de 45 a 30 mph en 8 s no daba ni con el máximo); faltan bajada > 1 %, lluvia o nieve, el rojo y las tres de seguridad.
- **En el juego** (`medir/20261220T211209Z`, 8 coches, 476 t): la de 0,64 rápida, bien (desde 57 mph): **las 15 de medir, hechas**. 0,64 frena
  0,27 m/s² (la ficha de 8 coches da 0,31: V3 lo corrige frenando). Siguen sin hacer F8, mover la palanca y el vigilante.
- **Estreno de probar en el juego** (`probar/20261220T212925Z`, 22:29–22:41, 8 coches, seco): 5 andenes seguidos, a 0,2–0,6 m del punto
  (dos desde 57 mph); nunca pasó del límite (máx. 57,7 mph); esperó a las puertas; pidió el Acknowledge y pitó. Parado por el usuario
  (Ctrl+C). No hubo carteles que bajan, ATC, rojos ni cuestas de más del 0,7 %. En la de 22:28 movió la palanca parado: no cuenta como
  prueba «con tracción» (arreglado: ahora el mensaje dice si iba con tracción, y la lista solo cuenta esas).
- Simulador: 10 km con dos carteles seguidos, ATC, un rojo y un andén, sin pasarse nunca; con V3 sin frenar, salta la red. 9 tests.
- **Editor:** los avisos rojos de `basedpyright` en `medir/` y `casos.py` son del editor (mira V3 con el Python 3.11 de la carpeta de arriba);
  la revisión de verdad (`pyright -p pyproject.toml`, la de GitHub) da 0.

## 2026-12-20 (28) — Medir un tren conduciéndolo solo, en el simulador

**Hecho** (usuario: sí, aceptando que este programa dé tracción; [0015](decisiones/0015-medir-un-tren-conduciendo-solo.md)):

- **`Medir_Tren.bat`** (`herramientas.medir_tren`, paquete `medir/`): acelera, rueda y frena con cada posición, y propone los números.
  `iniciar_v3.bat` sigue sin dar tracción. Desde ahora ninguno de los dos arranca si ya hay otro mandando.
- **Vigilante en el mod** (contrato 3.4, build `20261220m2h`): 2 s sin noticias y pone el freno máximo. Instalado, sin probar.
- Simulador (`--simular m3a_mnr`): 15 pruebas en ~20 min de juego, y saca la curva con menos de un 2 % de error. Nunca pasa del límite,
  de un rojo ni de los km.

**En el juego** (sesión `20261220T183606Z`, 8 coches, 470 t): 10 de 15 frenadas buenas, sin sustos. 0,27: 0,91 m/s²; 0,32: 0,87; 0,45: 0,63;
0,59: 0,37; 0,64: 0,28 (la ficha dice 0,33). Faltan las 5 rápidas; la ficha no se toca hasta tenerlas. Corregido con esos datos: el
cilindro da presión absoluta (no habría avisado sin aire), las sesiones cerradas de golpe cuentan, y las de 40 mph no valen por rápidas.
**Segunda sesión** (`20261220T185350Z`, 8 coches, 473 t): 4 de las 5 rápidas (51–57 mph); la de 0,64 no cupo en los 7 km. Con las dos:
0,27: 0,90; 0,32: 0,84; 0,45: 0,62; 0,59: 0,37; 0,64: 0,28 (1 sola). Apretar 0,45 s y tau 1,15 (15 veces); cuestas 9,8 (la ficha, 7,7).
**Frena menos cuanto más rápido va**: 0,27 da 1,08 m/s² casi parado, 0,93 a 23 mph y 0,84 a 50 mph; en 0,59 y 0,64 casi no cambia.

**Puesto en la ficha** (usuario: sí; todo medido con 8 coches, así que solo en `8_coches` de `formaciones.json`): `factor_freno` 0,94,
`decel_max_servicio_ms2` 0,85, `tiempo_muerto_s` 0,45, `tau_s` 1,15; y `k_pendiente_ms2` 9,8 en `fisica.json` (solo lo usa el simulador).
Simulador, 244 casos con un tren que frena como el medido: la ficha de antes, la nueva y la curva entera nueva cumplen A.5 (198 de 198
paradas a ±2 m); frenazos al llegar, 11, 9 y 4. La curva entera pide ampliar el esquema de formaciones: no compensa por ahora.
**Salió al ponerlo:** con la cuesta real (9,8), en el simulador V3 se pasa del límite 1,0–1,1 mph en bajadas del 2,7–3 %; hasta el 2,4 %,
menos de 1. En los logs de la M3A no hay bajadas de más del 2 %. Sin tocar: si una ruta las tiene, la zona debe empezar antes.
**El agente no usaba las formaciones** (cargaba siempre la ficha general): ahora lee los coches en el primer ciclo, lo dice en la consola
(«8 coches: ficha de 8_coches») y, si no hay ficha para esos coches (p. ej. 12), sigue con la general.
**En el juego con V3** (`20261220T193813Z`, 1,5 min, 8 coches, nevando, −7,5 °C): coge la ficha de 8 coches. **Primera vez que actúa el ATC:**
con el cartel en 60 y la cabina en 45, frena a 45,5 mph, llega a 45,86 (el aviso suena a +1) y suelta a 45; dos veces, sin exceso ni órdenes
perdidas. Replay igual en 875 ciclos. Acabó en pausa a 161 m del cartel de 45: ni cartel ni andén probados con la ficha nueva.
**¿Es el peso?** Solo hay 8 coches medidos: para saberlo, `Medir_Tren.bat` con 6 (330 t).

**Sin probar:** F8, mover la palanca y el vigilante.

**Estreno con juego** (M3A, escenario sin paradas, 7–10 km de vía):
1. Puente instalado (hecho el 2026-12-20).
2. Tren parado, puertas cerradas, inversor adelante. `Medir_Tren.bat --vmax 30`, y dejarle hacer un par de pruebas.
3. Con el tren en marcha, F8: tiene que parar. Otra vez, mover la palanca: tiene que soltarla.
4. Parado y sin nada delante, cerrar su ventana mientras acelera: a los 2 s tiene que frenar el mod.
5. Si todo va, sin `--vmax`, hasta que acabe o se acaben los km.

**Después:** el modo **probar** y la M7A (le falta la ficha: `tren.json`, `campos.json`, `muescas.json`).

---

## 2026-12-20 (26) — El cartel falso de 45 y el panel 4 (con los logs del usuario)

**En el juego** (sesión `20261220T165348Z`, 11 min, manda V3): tres paradas, a 0,4, 0,2 y 0,6 m antes del punto. El gancho de los
carteles: 33 561 llamadas, 0 errores, 1,9 s en total (0,3 % del tiempo).

- **Cartel falso, encontrado** (también el de la sesión 12): el DriverAid dio «45 mph a 203,36 m» durante 8 min con el tren en marcha, y
  V3 frenó por él a las 18:01:30 (5 s). La lista del gancho decía la verdad (45 a 4,5 km).
- **Arreglo** (`mundo.py`, `CARTEL_QUIETO_M`): si el tren avanza 10 m y la distancia no cambia nada, ese cartel no vale; se usa el
  primero de la lista o, sin lista, ninguno. La sesión, vuelta a pasar: ya no frena ahí y el modo no cambia en ningún otro ciclo.
- **Panel 4:** velocidad objetivo; solo los semáforos rojos en «Lo que viene» (lista del HUD, `GanchoSemaforos`); sin el cartel falso.
- **Panel 5, a pantalla completa** (usuario): en una ventana ancha, la gráfica y la sesión van en una columna a la derecha y todo
  crece; en una estrecha, como antes. `iniciar_v3.bat` abre el panel maximizado y minimiza la consola (vuelve a salir al acabar
  el agente o si el panel no arranca). **El arranque, por probar.**
- **Sin arreglar:** al cargar, el juego dio unos 5 s un límite vigente absurdo (2·10²⁵ mph), con el tren parado. No afecta al freno, pero
  el informe saca un «cartel que baja» que no existe.

Sesión 15, archivada.

---

## 2026-12-20 (27) — Parar ante un semáforo en rojo, en el simulador

**Hecho** (usuario: sí, como en TSC: 20 m, y 5 con un andén justo detrás; [0014](decisiones/0014-semaforo-en-rojo.md)): política `senal`, **apagada en el
juego** (`frenado.para_en_rojo = false` en `config/usuario.toml`). Panel 6: la tarjeta del semáforo dice si V3 para o no.

- Simulador (`python -m autopiloto.herramientas.semaforo_rojo`): 90 llegadas de 10 a 60 mph, ninguna pasa el rojo. Para a 20 m si el
  juego mide desde la cabeza y a 7–8 m si mide desde el centro del coche. Un rojo cuenta tras 3 ciclos seguidos.
- De golpe, a 45 mph: con 400 m o más para; con 300 m pasa 1 de 9; con 200 m, todas.

**Con juego, en este orden:**
1. Sin encenderlo: pararse a mano cerca de un rojo y apuntar a ojo los metros que quedan. Con el log (`dist_senal_m`) se sabe desde
   dónde mide el juego y se corrige `senal.sin_medir_m` de `tren.json` (desde la cabeza: 0; desde el centro: restar los 12,75 m a la distancia).
2. Encenderlo y llegar a un rojo despacio; después, a velocidad normal.

---

## 2026-12-20 (25) — V3 frena para el segundo cartel (sin juego)

**Hecho** (usuario: sí; [0013](decisiones/0013-carteles-por-delante.md)):

- **Puente `20261220m2g`, contrato 3.3:** el gancho de la lista de carteles, solo con los cambios de velocidad. Con un mod viejo o
  sin gancho, V3 conduce como antes.
- **V3:** un objetivo por cada cartel que baja más; recuerda 10 s uno que el juego pierda. El árbitro no cambia.
- **Panel 3:** el segundo cartel en su hueco y en «Lo que viene».
- **Simulador:** 60 → 45 → 20, de 12 casos que se pasan a 0 de 81; A.5 igual (198/198). La captura `20261220T163049Z`, pasada por el
  código nuevo, da los carteles que se vieron.
- Arreglado: el conductor del simulador dejaba de acelerar al soltar V3 por un cartel con un andén detrás.

Sesiones 13 y 14, archivadas.

---

## 2026-12-20 (24) — R-16: el segundo cartel se lee

**En el juego (captura `20261220T163049Z`, 57 s):** los cuatro ganchos funcionan sin errores. La lista trae todos los
carteles y semáforos por delante, cuadra con la foto del usuario y con el DriverAid (1,4 m de mediana). Repite los
carteles de la misma velocidad (quedarse con los cambios) y puede perder uno unos segundos. Detalle en [R-16](investigaciones/R-16-segundo-cartel.md).

---

## 2026-12-20 (23) — R-16: los ganchos, preparados (sin juego)

**Hecho:** lab **`20261220a`**: además de lo de la `20261209c`, engancha (`RegisterHook`) las funciones con las que el HUD
pinta la barra de ruta y copia lo que reciben. Cuatro ganchos: dos dan la lista entera y dos, una marca por llamada con
valores sueltos, por si las listas vuelven a llegar vacías. Detalle en [R-16](investigaciones/R-16-segundo-cartel.md).

- Solo lee y solo durante la captura; se apaga con `GANCHOS = false`. El puente no cambia.
- `main.lua` del lab ya tiene test. busted 142, pytest 535.

**Siguiente — con juego:** la 3.ª prueba; una sola sesión sirve para las dos vías.

---

## 2026-12-20 (22) — El segundo cartel, en el simulador (sin juego)

**Hecho** (usuario: sí): `python -m autopiloto.herramientas.segundo_cartel` compara el V3 de hoy con uno que ve también los
carteles de detrás. Tabla en [R-16](investigaciones/R-16-segundo-cartel.md). **V3 no cambia.**

- **60→45→20:** hoy se pasa el 20 si los carteles están a 250 m o menos (a 150 m, 8 de 9 casos, hasta +14 mph).
  Con el segundo, ninguno. Desde 300 m, los dos llegan.
- **90→75→25:** hoy falla hasta con 600 m entre carteles; con el segundo, ninguno.
- Merece la pena y no toca el árbitro: falta que el juego dé el dato (3.ª prueba de R-16).

**Apuntado:** [idea](ideas/README.md) de medir un tren solo, como `Medir_Tren.bat` de Nexus V5 (usuario: más adelante).
Sesiones 11 y 12, archivadas.

**Siguiente:** lo de «Empezar por aquí».
