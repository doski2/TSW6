# Bitácora de sesiones (planificación V3)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba. Los meses anteriores
están en [sesiones/](sesiones/) (se archivan al pasar de 300 líneas, mantenimiento.md § 6):
[2026-11](sesiones/2026-11.md), [2026-12](sesiones/2026-12.md).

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

**Siguiente — empezar por aquí:**

**Sin juego, ya:** `python -m autopiloto.panel` y mirar la sección «Sesiones» con tus 3 sesiones
(todas «mira»: las paradas son tuyas). Decir qué sobra o qué falta.

**Con juego** (`-Modo puente` instala la build `20261206m2e`; al terminar, `-Modo v2`). El agente ya
abre el panel en `http://localhost:8765/`: tenlo en la segunda pantalla.

1. **Humo de la build nueva** (`humo_puente --segundos 30`): contrato 3.2 y `antes` en el ciclo.
2. **Primeras frenadas** (`agente --mandar`): primero **F8** con el tren parado; luego un andén
   conocido con la mano en la palanca. Mirar que retiene hasta el embarque.
3. **Tomar la palanca a media frenada** (paso 4): «toma» y «devuelve» en la consola y en el panel;
   tomas falsas en el técnico. En «Sesiones», esa parada debe salir hueca («los dos»).
4. Emergencia y aire (¿mueve la palanca? ¿se toma por el jugador?); ACSES con la información del
   usuario (tren-nuevo T4).
5. Cuando toque: lab con `LoopInGameThreadWithDelay`, lluvia, 6 y 8 coches, `DistanciaParada` y
   `Cabeza` (0006), nombre de la ruta (R-15).

**Sin juego, después:**

1. **Paso 5, medir y ajustar** con las sesiones que salgan (curva, corrección y ritmo del mando,
   ciclos para confirmar, `CERCA_PARADA_M`, `V_ESTIMAR_PARADA_MS`, la tolerancia del jugador).
2. Generación de la config distinta en cada arranque del agente (deuda).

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

---

## 2026-12-05 (3) — Prueba de humo de M2 en el juego (M3A)

**Hecho:** puente `20261205m2` instalado con `-Modo puente`; `humo_puente` contra la M3A parada.

| | Sin mover | `--freno 0.45` |
| --- | --- | --- |
| Frecuencia | 9,1 Hz | 9,0 Hz |
| `os.clock` frente a la pared | ×1,00 | ×1,01 |
| Coste por ciclo | mediana 4 ms, máx. 6 | mediana 3 ms, máx. 4 |
| Edad del latido | — | máx. 0,10 s |
| Orden | confirmada | confirmada al 4.º intento; devuelta |

- **Pasa.** El teclado del juego no se bloquea. `os.clock` sirve (deuda pagada). Solo falla
  `HUD.Objetivo.Carga.Property.bIsConditionMet` (`ausente`): ya se sabía que solo existe en la estación.
- **La palanca de la M3A tiene muesca en 0,64** (medido después con el puente, capturas en
  `trenes/m3a_mnr/investigacion/20261205T220257Z_palanca/`, detalle en `NOTAS.md` § Mando): cada
  orden mueve la palanca de un salto (~0,1 s), pero **no cruza 0,64** en ningún sentido: hace falta
  una segunda orden. Entre 0,64 y 0,72 no hay posiciones (0,68 → 0,72; 0,66 → 0,64). Lo que el usuario
  vio «bajar poco a poco» y los 4 intentos de la orden eran esto más los reintentos (C4). Lo lento es
  el cilindro (63 % en ~1,4 s desde neutro).
- **Float32:** en reposo la palanca se lee `0.7200000286` y el mod rechazaba ese mismo valor por
  pasarse de 0,72 («rechaza, no recorta»). No se toca el mod: Python redondea antes de pedir (deuda).
- Arreglado en `humo_puente`: el redondeo; la lista de fallos (`Counter.update` con un dict de
  textos los concatenaba); el informe dice ahora reloj del mod, `ms` y edad del latido (contada desde
  el primer latido de esta prueba: el mod guarda el de la anterior, misma generación de config).

- **Decisión del usuario → [0009](decisiones/0009-el-mod-cruza-las-muescas.md): la muesca la
  cruza el mod** (frente a «que Python mande dos órdenes»): en modo `entrada`, si lo leído se aleja
  de lo pedido, reescribe lo mismo una vez por ciclo, como mucho 5 por orden (`reaplicada` en el ciclo; contrato § 7.2/7.3, build
  `20261205m2b`). No sabe dónde están las muescas: sirve para otros trenes. **Probado en el
  juego:** 0,72 ↔ 0,45 y 0,72 ↔ 0,27 llegan con una orden en 2 ciclos; 0,68/0,66 parpadean 5
  ciclos y quedan en 0,72/0,64 sin mover `BrakePos`. Humo OK (1 reaplicación).

- **Muescas del juego** (SDK `cxxheaders-20261113-m3a`: `UIrregularLeverComponent.Notches` con
  `{Min, Max, bBlocker}` y `ValueMap`): el catálogo las lee desde la build `20261205m2c`
  (`ue.lista_structs`; contrato § 4.2). **Probado** (catálogo 13 ms): `MasterController` con 8
  muescas; **`bBlocker` en 0,64 y en 0,85** (tracción 1); tracción 0,85 · 0,90 · 0,95 · 1,0 (NOTAS
  decía 0,80 · 0,88: corregido). V2 se dejaba la última porque recorría el `TArray` desde 0. Al
  cargar el tren la palanca está en 0 (emergencia).

- **Python usa las muescas** (pedido del usuario): `config/muescas.py` (`Muescas`: `valida`,
  `ajustar`, `bloqueos_entre`, `iguales`; en `config` porque la carga las usa y `config` no importa
  del resto); `herramientas.muescas <catálogo> --tren X [--escribir]` → `trenes/<id>/muescas.json`
  (esquema `tsw6-muescas/1`, una muesca por línea); la carga comprueba neutro y puntos de la curva
  → `fisica.json` de la M3A: `[0.66, 0.30]` → **`[0.64, 0.33]`** (lo medido en NOTAS; el 0,66 salía
  de la recta de `BrakePos`); `linea_base_v2.json` regenerado (solo cambia la curva).
  `humo_puente`: palanca fuera del rango (emergencia, 0) → pide el fondo; `--freno` entre muescas
  → la más cercana con aviso; compara las muescas del juego con las guardadas. Tolerancia 0,001
  (con 0,005 desaparecía el hueco 0,63–0,64). Fixture `trenes/m3a_mnr/tests/fixtures/
  catalogo_muescas.json` (`investigacion/` no va a git). 222 tests de Python.

- **Probado en el juego** con la palanca en emergencia: aviso, pide el fondo 0,27, confirmada al
  1.er intento; humo OK. El usuario: **la emergencia no se usa**, una vez aplicada el tren frena del
  todo aunque se suelte (el cilindro siguió en 6,2 bar con la palanca en 0,27). NOTAS § Mando.

- **Probado** `humo_puente --freno 0.68`: aviso y pide 0,72, confirmada al 1.er intento sin
  reaplicar; la palanca no se movió. Humo OK. El usuario: tras una emergencia hay que volver a
  llenar el depósito de aire (¿`BrakeCharging`?).

**Fase 3 empezada** (usuario: «más adelante tendremos frenos dinámicos y otro tipo de seguridades,
hay que contar con eso»): pasos en PLAN_DE_TRABAJO § Fase 3; arquitectura.md § 6 dice cómo entran un
freno dinámico propio y los tres tipos de sistema de seguridad (frena solo → `ceder`; límite →
política; reconocer → acción). **Paso 1 hecho:** `nucleo/tipos.py` y `nucleo/arbitro.py` (a_nec con
el retardo descontado, histéresis 0,447 → 0,22, techo 0,91 con 2 % de tolerancia, `ceder`,
`retener`, acciones que pasan siempre); 11 tests. **Paso 2 hecho:** `Medidas` con campos nuevos y `otros` (cualquier campo genérico de un
tren nuevo, ya en SI, `valor(nombre)`); `nucleo/normalizar.py` (canónico → genérico con
`campos.json`, `_cm` → m); `nucleo/mundo.py` (`EstadoMundo`: deceleración filtrada τ 0,5 s, distancia
a la parada 0006 con cambio a la cabeza por debajo de 150 m (supuesto, deuda), seguridad por reglas
de `tren.json` con varios sistemas, calidad); 17 tests. **Paso 3 hecho:** `nucleo/politica.py`
(Protocol `Politica`: `nombre`, `necesita`, `proponer`; `faltan`) y `politicas/` cartel, zona y andén
(retener parado ≤ 10 m o pasado hasta `embarque_ok`); claves `frenado.*` nuevas (capa usuario);
14 tests, 3 con el árbitro. La zona empieza a frenar hacia 1,4 m/s sobre el límite (deuda).
**Paso 4 hecho:** `mando/curva/mando.py`: curva al revés con el neutro a 0, refuerzo y
`factor_freno`; entre muescas la válida con más freno (0,68 → 0,64); `emergencia` al fondo; `ceder`
sin ejes; corrección por deceleración medida pasado el retardo (deuda); ritmo `ritmo_por_s` en
`tren.json` (1,0/s), saltando huecos. La confirmación con `ciclo.orden` va en el paso 5. 22 tests.
**Paso 5 hecho:** `nucleo/paso.py` (`paso(memoria, lectura, piezas)`; `FamiliaMando` como
Protocol; `sin_datos` si falta la velocidad), `nucleo/envio.py` (confirmación con `ciclo.orden`: id nuevo
si cambia lo pedido, reenvío a los 8 ciclos o si se rechaza, 3 reintentos y luego `perdida`: no
conduce), `nucleo/traza.py` (`linea()` a JSON), `autopiloto/montaje.py` (único que conoce núcleo,
políticas y familias) y `adaptadores/mod/lectura.py` (`Ciclo` → `Lectura`); 11 tests.
**Paso 6 hecho:** `simulador/` (tren con retardo, deriva, `factor_real` y un conductor que acelera
hasta el límite vigente; ruta sintética; bucle cerrado con `paso()`; baterías) y
`herramientas.simulador` (sale con 1 si no cumple A.5). El simulador destapó cinco fallos,
corregidos en **0010**: el mando le quitaba la tracción al jugador en `libre`; el árbitro no contaba
lo que el tren frena durante el retardo (paradas cortas: 74 % a ±2 m); vaivén frenar/soltar;
`emergencia` sueltas al apurar márgenes; la zona dejaba 1,5 m/s de más cuesta abajo (ahora vuelve
al límite con la de confort; fuera `horizonte_zona_s`). Resultado: 144/144 paradas a ±2 m, 0
carteles pasados en 46 episodios, +0,33 m/s como mucho, 0,78 m/s² de máximo, 0 emergencias, mejor
que la línea base de V2 en todo; 364 tests, cobertura del núcleo 99 %.
**Fase 3 cerrada** (usuario, 2026-12-06): salida cumplida en el simulador; la política `senal`
espera a los datos del juego. CI en verde (run 47583633005).

**Después del cierre** (usuario: «la 323 más adelante; un plan para meter un tren nuevo por fases»;
«suelto, hazlo»; «ACSES: me informo y te paso cómo funciona»):
- **Contrato 3.1, orden «suelto»** (build `20261206m2d`): ejes vacíos con `id` nuevo; el mod deja de
  reaplicar; Python la manda al quedarse sin ejes. Busted 123, pytest 367. **Probada en el juego** (`humo_puente --suelto`, HUMO OK, 9,3 Hz): con el
  «suelto» confirmado, el usuario movió la palanca 30 s (0,39 → 0,73 → 0,64) y el mod no la devolvió.
  De paso: mientras se mueve con el teclado se leen posiciones de paso entre muescas (NOTAS).
- **[tren-nuevo.md](../docs/tren-nuevo.md):** procedimiento T0–T9 para un tren nuevo (qué traer,
  cómo medir, herramienta, dónde se guarda, cuándo está hecho) y la lista de lo que hay que saber.
- **ACSES:** el usuario busca cómo funciona; con eso se decide si y cómo simularlo (deuda).
- **Orden de fases cambiado** (usuario: «saltaremos la fase 4, quiero ver que funciona y cómo»):
  la **Fase 5** (juego real con la M3A) va antes que la 4 (la 323).
- **Enmienda a 0007** (usuario: dos logs, «uno lo que vemos en el juego… el otro debug»; panel «solo
  para ver en segunda pantalla sin ajustes»): logs de conducción y técnico enlazados por `seq`;
  panel HTML en vivo solo de lectura; la configuración se cambia en los ficheros.
- **Fase 5 sin HTTP** (0005) y con **pasos propuestos** (1 solo mirando → 2 informe y replay → 3
  mandar el freno → 4 el jugador y la seguridad → 5 medir y ajustar → 6 panel → 7 sesiones de
  salida), a revisar por el usuario.
- **Fase 5, paso 1 (sin juego):** `python -m autopiloto.agente` solo mira: orden con `id` 0 y sin
  ejes; al núcleo se le contesta en sombra `aplicada` con su propia orden (no se pierde ni reenvía).
  Logs en `trenes/<tren>/logs/`: `<UTC>_conduccion.jsonl` (cabecera, `estado` 1/s y eventos: modo,
  objetivo, parada con su error, fallos, lo que falta, orden perdida; cada uno con `texto`) y
  `<UTC>_tecnico.jsonl` (cabecera, config resuelta, traza de cada ciclo con `ms` y edad del latido,
  mensajes del mod), comprimido al cerrar; se guardan los 20 últimos. 376 tests.
- **Paso 1 probado en el juego** (tres estaciones, conduce el usuario; NOTAS de la M3A): el juego da
  límite siguiente 0 / 0 m cuando no lo sabe (el agente pedía `emergencia`: arreglado en `cartel`) y
  quita la distancia a la parada al parar (el log usa la última vista). Paradas del usuario: 0,3 m
  antes, 9,3 m pasado, 1,1 m antes. En sombra, las `emergencia` salen cuando el usuario frena más
  tarde que el plan. Para el paso 3: retener en el andén sin distancia. Al empezar en la cochera
  el juego no da datos unos segundos (normal). 378 tests.
- **Fase 5, paso 2:** `python -m autopiloto.herramientas.informe [sesión]` (paradas con lo que
  hizo quien conducía y el **contrafactual** del agente en el simulador, carteles, fallos, replay);
  `agente/replay.py` vuelve a pasar el técnico por `paso()` y compara `decision`, `orden` y
  `envio`. Con la sesión `20261206T003926Z`: 2.ª parada, el usuario 9,3 m pasado y el agente
  (simulado desde 421 m, 0,32 m/s²) 0,3 m pasado; 3.ª, 1,1 m antes y el agente 0,6 m pasado. 386
  tests.

**Fase 2 cerrada** (PLAN_DE_TRABAJO): el arnés de V2 ya estaba (línea base y 46 episodios); faltaba
el humo de M2 en el juego, hecho hoy. El usuario volvió a `-Modo v2`.
