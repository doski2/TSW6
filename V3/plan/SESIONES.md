# Bitácora de sesiones (planificación V3)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba. Los meses anteriores
están en [sesiones/](sesiones/) (se archivan al pasar de 300 líneas, mantenimiento.md § 6):
[2026-11](sesiones/2026-11.md), [2026-12](sesiones/2026-12.md),
[2026-12 (2.ª parte)](sesiones/2026-12-b.md).

---

## Empezar por aquí (al cerrar la sesión 28, 2026-12-20)

**Estado del juego:** está instalado el puente `20261220m2h` (2026-12-20, sin probar): vale para V3 y para `Medir_Tren.bat`. Para V3,
basta con cerrar y volver a abrir `iniciar_v3.bat`.

1. **Con juego, una sesión normal con V3:**
   - que no vuelva a salir un cartel que no se acerca, ni V3 frene por él;
   - `iniciar_v3.bat`: el panel llena la pantalla y la consola queda minimizada en la barra de tareas;
   - panel 5: la velocidad **objetivo** junto al límite y, en «Lo que viene», solo los semáforos **rojos** (también los de
     detrás del primero: es un gancho nuevo en el puente). ¿Va igual de fluido?;
   - dos carteles seguidos que **bajan** (aún sin probar): «Frena para el cartel de …»;
   - ocultar el panel de ruta del HUD un rato, y cargar otra partida sin cerrar el juego.
   Si el juego se cierra o da tirones: `M.GANCHOS = false` en `puente_config.lua` y reinstalar.
2. **Sin juego:** con el log técnico, `carteles_gancho.ms_total` con los dos ganchos.
3. Lo pendiente con juego de las sesiones 17, 18 y 20 (ATC, cabina, nieve).
4. El semáforo en rojo (sesión 27): primero medir desde dónde cuenta el juego, sin encenderlo.
5. **Estrenar `Medir_Tren.bat` con la M3A** (sesión 28, desde el paso 2).

---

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
