# Bitácora de sesiones (planificación V3)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba. Los meses anteriores
están en [sesiones/](sesiones/) (se archivan al pasar de 300 líneas, mantenimiento.md § 6):
[2026-11](sesiones/2026-11.md), [2026-12](sesiones/2026-12.md),
[2026-12 (2.ª parte)](sesiones/2026-12-b.md).

---

## Empezar por aquí (al cerrar la sesión 31, 2026-12-21)

**Estado del juego:** puente `20261220m2h` instalado: vale para V3, `Medir_Tren.bat` y `Probar_Tren.bat`, con la M3A y la M7A. La lista
de lo comprobado y lo pendiente, sin juego: `Probar_Tren.bat --ver m3a_mnr` (o `m7a_mnr`).

1. **Con juego, M7A:** `Probar_Tren.bat` con más de 10 km (se escriben al empezar, o `--km 40`), mirando los carteles que bajan con el
   tren rápido (de 65 a 60): con la tracción repartida, Probar tiene que levantar el pie antes y V3 no pasarse (sesión 31).
2. **Con juego, M7A:** `Medir_Tren.bat --todo` para repetir la frenada a 0,1 (una sola) y la suelta; si 0,1 vuelve a dar 1,80, subir el
   techo de 1,26 (decide el usuario). Con 8 coches no hay formación en `formaciones.json`: medirla y añadirla.
3. **Debatir (usuario), núcleo:** si el jugador va a tope con `iniciar_v3`, V3 no cuenta lo que tarda en pasar de tracción a freno
   (en la M7A, ~1 s de palanca y el motor empujando: sesión 31). Antes de tocar código.
4. Lo de la sesión 30 sigue: la regla del final de línea y los números de nieve (decide el usuario); la seguridad de la tracción
   (F8, mover la palanca, el vigilante); lo de la sesión 26 con `iniciar_v3.bat`; el semáforo en rojo (sesión 27).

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
