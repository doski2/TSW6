# Bitácora de sesiones (planificación V3)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba. Los meses anteriores
están en [sesiones/](sesiones/) (se archivan al pasar de 300 líneas, mantenimiento.md § 6):
[2026-11](sesiones/2026-11.md), [2026-12](sesiones/2026-12.md).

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

---

## 2026-12-06 (6) — Generación de la config en cada arranque (deuda, sin juego)

**Hecho** (deuda «la generación es siempre 1»):

- **`contrato.generacion_nueva`**: los milisegundos Unix del arranque (o la anterior + 1). El agente
  pone una con cada tren (`saludo`) y `humo_puente` con cada prueba. Su primera orden trae una
  generación que el mod no tiene: relee `config.json` y la aplica (el mod ya lo hacía, **no cambia
  la build**). Antes, reiniciar el agente con el tren cargado dejaba la config vieja (con los
  ficheros del tren cambiados, el mod no se enteraba). Milisegundos para que dos arranques en el
  mismo segundo no la repitan; un spec de Lua comprueba que `comun_json` la lee entera (1,8·10¹²).
- **Arreglado de paso:** el agente y el humo leen `mod.jsonl` desde el principio y hacían caso a un
  `config_aplicada` o `config_rechazada` de un arranque anterior (un rechazo viejo daba error al
  nuevo). Ahora solo cuentan los de su generación.
- El `ModFalso` de los tests relee la config como el mod (con la primera orden de otra generación):
  el agente empieza a mandar una vuelta más tarde (un test ajustado). Tests nuevos: dos agentes
  seguidos contra el puente Lua simulado, dos trenes en un arranque, eventos de otro arranque. Con
  la generación fija, los tres primeros fallan. 449 tests de Python, 125 de Lua; A.5 igual.
- `docs/contrato-mod.md` § 5 lo explica; la fila sale de `deuda.md`.

---

## 2026-12-06 (5) — Fase 5, paso 6: comparación entre sesiones en el panel (sin juego)

**Hecho** (0007 pedía «la comparación entre sesiones»; el usuario vio el panel y le gustó):

- **`panel/sesiones.py`**: un resumen de cada log de conducción de `trenes/<tren>/logs/` (solo el de
  conducción: `sesion.leer_conduccion`, sin descomprimir el técnico). Por sesión: inicio, mira o
  manda, duración, km, paradas con su error y **quién paró** (`jugador` si miraba, había soltado o
  el jugador tenía la palanca; `agente`; `los_dos` si el jugador la tomó y la devolvió en la
  llegada), emergencias, tomas, sueltas y órdenes perdidas. Y, sumando las 30 más recientes, el
  error por quién paró (medio, peor, dentro de ±2 m de A.5 y de ±10 m del juego). Cada resumen se
  guarda mientras el fichero no cambie; la sesión en curso es la de un log escrito hace < 10 s.
- **`GET /sesiones`** en el servidor; la carpeta la da el agente con el tren (`empezar(..., logs)`)
  y se queda al terminar. La demo enseña los **logs reales** de la M3A (`--logs` para otros).
- **`panel.html`**: sección «Sesiones» (la pide cada 5 s): una tarjeta por quién paró, una gráfica
  de puntos (cada sesión una columna, cada parada un punto en su error, banda de ±2 m y líneas de
  ±10 m; azul el agente, naranja el jugador, hueco «los dos»; paleta validada en claro y oscuro,
  con la herramienta de la guía) y la tabla. Mirada en una captura de Chrome con tus 3 sesiones.
- 9 tests nuevos (quién paró en cada caso, recorrido con huecos, máximo y orden, caché, log
  ilegible, el servidor). 444 tests de Python, 124 de Lua; A.5 igual.

---

## 2026-12-06 (4) — Fase 5, paso 6: el panel en vivo (sin juego)

**Hecho** (0007 § Enmienda: solo lectura, en otro hilo, la página pide el estado cada 0,5 s):

- **`panel/estado.py`** (`EstadoPanel`): la foto que enseña el panel, hecha en el hilo del agente y
  leída por el del servidor con un candado. Lleva: los datos del juego con unidades y **el campo
  del que salen** (`campos.json`, con `en_si`: `dist_limite_cm` → `dist_limite_m`); lo que decide el
  agente y por qué (modo, motivo, objetivo, deceleración necesaria, notas de las políticas, lo que
  falla o falta, la orden); la **frenada** en curso o la última (un punto por ciclo frente a lo
  recorrido: velocidad, objetivo, deceleración medida y pedida, palanca); las **paradas** con su
  error; los **eventos**; y la **configuración** que más se mira con su **capa y fichero**.
- **`panel/servidor.py`**: `http.server` en un hilo *daemon*; solo `GET /` y `GET /estado` (un
  `POST` da 501). Escucha en `127.0.0.1`; `--panel-red` para verlo desde el móvil. **Arreglado:**
  `http.server` deja reutilizar la dirección y en Windows un segundo agente se colaba en el mismo
  puerto sin error; ahora da `OSError` y el agente sigue sin panel.
- **`panel/panel.html`**: sin dependencias, con el estilo del panel del lab (claro/oscuro): tiles
  (velocidad, límite y cartel siguiente, parada, palanca leída/pedida, deceleración, ciclo), la
  decisión, dos gráficas de la frenada, paradas, eventos, datos del juego y configuración. Dice
  «en vivo», «sin ciclos hace N s» o «sin conexión».
- **El agente** lo arranca solo (`http://localhost:8765/`; `--panel PUERTO`, `--sin-panel`,
  `--panel-red`). Cada llamada al panel va protegida (`_al_panel`): si el panel falla, se apaga,
  avisa una vez y **el agente sigue frenando** (test con un panel roto).
- **Demo sin juego:** `python -m autopiloto.panel [--rapido N] [--jugador]`: el simulador conduce
  una llegada (cartel de 35 mph y parada) y el panel la enseña; abre el navegador. El simulador
  tiene `al_ciclo` para eso.
- Comprobado: el JavaScript de la página ejecutado en node con fotos reales del simulador (sin
  sesión, frenando, cediendo al jugador, al final); la demo y el agente servidos de verdad (página
  y `/estado`); el puerto ocupado. 435 tests de Python, 124 de Lua; A.5 igual.

---

## 2026-12-06 (3) — Fase 5, paso 4: el jugador toma la palanca (sin juego)

**Decisiones del usuario →** [0011](decisiones/0011-el-jugador-toma-la-palanca.md): contrato 3.2
(el mod dice `antes`) y V3 vuelve **al acabar la frenada** que el jugador tomó.

**Hecho:**

- **Por qué hace falta el mod:** en cada ciclo el mod aplica o reaplica y después lee; mientras V3
  frena manda una orden casi en cada ciclo, así que un movimiento con el teclado se sobrescribe
  antes de leerlo y Python no lo ve.
- **Contrato 3.2, build `20261206m2e`:** al empezar el ciclo, antes de escribir, el mod lee los
  mandos de la config y lo pone en `ciclo.orden.ejes.<eje>.antes` (`puente.lua`: `leer_antes`,
  `anotar_antes`). Esquema, `EjeOrden.antes`, `RespuestaOrden.antes`, `lectura_de` y el replay.
  Spec nueva: el jugador mueve la palanca entre dos ciclos y `antes` lo muestra aunque la orden
  nueva la mueva. Fixtures y versiones a 3.2.
- **`nucleo/jugador.py`** (en `paso()`, tras el árbitro): si `antes` se aleja más de 0,01 de lo
  leído el ciclo anterior y no es la palanca acabando la orden de V3, el jugador la ha tomado →
  `ceder` (el mando suelta con «suelto») mientras siga ese objetivo (política y velocidad) y pida
  algo o retenga. Al acabar, V3 vuelve; el siguiente cartel o andén ya es suyo. `Traza.jugador` y
  evento `jugador` (`toma`/`devuelve`) en el log de conducción; el modo dice «cede: la palanca es
  del jugador». `ceder` hace olvidar al mando su última posición (al volver parte de lo leído).
- **Simulador:** `Escenario.jugador = (x, posición)`: un jugador que pone la palanca ahí e insiste;
  el mod simulado da `antes`. Con la parada a 2000 m y el jugador en 1650 m con 0,45: V3 cede en 2
  ciclos, no la toca más y devuelve tras el embarque.
- **La zona y la tracción:** tests nuevos en bucle cerrado: en llano el conductor tracciona y V3 no
  toca la palanca nunca; en bajada la zona solo empieza a frenar con el tren por encima de límite +
  margen. A.5 en el simulador igual (144/144, 0 carteles, 0 emergencias).
- El agente: con el mod falso, el jugador pone 0,45 y el agente manda «suelto», lo anota y **sigue
  mandando** (no es F8). 424 tests de Python, 124 de Lua.
- No se ha hecho (necesita juego): qué campo dice que la emergencia está activa y la recarga del
  aire; el ACSES.

---

## 2026-12-06 (2) — Fase 5, paso 3: el agente manda el freno (sin juego)

**Decisiones del usuario:** la tecla para soltar es **F8**; si el jugador mueve la palanca, en el
paso 3 **no se hace nada** (lo afina el paso 4: ceder y volver).

**Hecho:**

- **Retener en el andén sin distancia** (`nucleo/mundo.py`, `seguir_parada`): el mundo recuerda la
  última parada vista con `parar_aqui`; si el juego quita la distancia y `parar_aqui` por debajo de
  `V_ESTIMAR_PARADA_MS` (1 m/s, INFERENCE), sigue con la última menos lo que avanza el tren (fuente
  `estimada`). Se olvida al arrancar (≥ 1 m/s), con `embarque_ok` (si no, frenaría al salir) o si
  `parar_aqui` pasa a falso. El simulador hace ya como el juego (sin distancia ni `parar_aqui` por
  debajo de 0,1 m/s): el test nuevo falla sin el arreglo (V3 soltaba al parar) y pasa con él
  (`parado` hasta el embarque, sin moverse). A.5 en el simulador igual que antes (144/144).
- **`agente --mandar`** (`agente/vivo.py`): desde el primer ciclo que el mod lee con nuestra config
  (no con `config_aplicada`: con la misma generación el mod no lo repite si el agente se arranca
  otra vez), escribe la orden del núcleo y le pasa la respuesta real del mod. Suelta (orden
  «suelto» con `id` nuevo: la palanca se queda y es del jugador) y **sigue solo mirando** cuando:
  la orden se pierde, **F8** (`agente/parar.py`, `GetAsyncKeyState`: vale con el juego en primer
  plano; `--tecla` F1–F12 o Pausa), un fichero `PARAR` en la carpeta del puente, Ctrl+C, fin de
  `--segundos` u otro tren. Si falta la velocidad, el núcleo ya suelta solo (`sin_datos`). Eventos
  `manda` y `suelta` en el log de conducción; cabecera `modo_agente: mandar`.
- Tests: `test_agente_mandar.py` (un mod falso en memoria: frena de verdad, suelta al terminar, F8,
  orden que no se confirma, sin `--mandar` nunca un `id`, la tecla y el fichero) y 6 de la parada en
  `test_mundo.py`. 406 tests, busted 123. SESIONES.md archivada hasta 300 líneas.
- Deuda: la generación de la config es siempre 1; si cambian los ficheros del tren sin recargarlo,
  el mod no vuelve a leer la config.
