# Bitácora de sesiones (planificación V3)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba. Los meses anteriores
están en [sesiones/](sesiones/) (se archivan al pasar de 300 líneas, mantenimiento.md § 6):
[2026-11](sesiones/2026-11.md), [2026-12](sesiones/2026-12.md).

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

**Siguiente — empezar por aquí** (usuario, al cerrar: «hoy hemos hecho bien las cosas, como es
debido; nos lleva más tiempo, pero vamos muy bien, todo medido y previsto»):

**Con juego** (`-Modo puente`, la M3A cargada; al terminar, `-Modo v2`):

1. **Una sesión corta solo mirando** (`python -m autopiloto.agente`, dos o tres estaciones):
   `herramientas.informe` tiene que decir «Replay: igual»; comparar las paradas del usuario con el
   contrafactual del agente.
2. **Paso 3, primeras frenadas** (cuando esté escrito): andén conocido, el usuario con la mano en
   la palanca.
3. Cuando toque: qué campo dice que la emergencia está activa y cuánto tarda en cargar el aire; lab
   con `LoopInGameThreadWithDelay`, lluvia, 6 y 8 coches, dónde se separan `DistanciaParada` y
   `Cabeza` (0006), nombre de la ruta (R-15).
4. ACSES: con la información del usuario, provocarlo y medirlo (tren-nuevo T4).

**Sin juego:**

1. **Paso 3, mandar el freno:** `agente --mandar` (orden real; si falta un dato o la orden se
   pierde, «suelto» y aviso; una tecla o un fichero para pararlo). **Retener en el andén** aunque el
   juego quite la distancia al parar (memoria de «parado en el andén» hasta el embarque). Tests
   contra el puente Lua y en el simulador.
2. **Paso 4, el jugador y la seguridad** (lo que se pueda sin juego): si el jugador mueve la
   palanca, el agente cede; la zona no debe quitarle la tracción al jugador sin motivo.
3. La curva frena algo menos que el tren real (0,53 → 0,46–0,52 m/s²; NOTAS): mirar con más
   sesiones antes de tocar `fisica.json` (paso 5).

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

**Mantenimiento, esquemas y configuración (misma sesión):** el usuario aprobó M1–M5 con la
recomendación y pidió «algún límite de líneas, algo que pueda crecer».

- [docs/mantenimiento.md](../docs/mantenimiento.md) **aprobado**. Deuda en [deuda.md](deuda.md).
  `uv.lock` fija versiones y la CI instala con `uv sync --locked` (pasa también a ruff `trenes/`).
- **Límites de lo que crece** en `pyproject.toml` (`[tool.autopiloto.limites]`) y
  `herramientas/limites.py` en la CI: módulos 400/600 líneas, tests y Lua 400/800, SESIONES 300/600
  (se archiva por meses), otros `.md` 400/800 y 20 MB de fixtures por tren (solo aviso). Avisos hoy:
  `linea_base.py`, `ue.lua` y `PREGUNTAS.md` (en la deuda). Noviembre archivado en
  [sesiones/2026-11.md](sesiones/2026-11.md).
- **`esquemas/`**: JSON Schema 2020-12 de `tren`, `fisica`, `campos`, `formaciones`, `ruta` y
  `usuario`, más `claves.json` (qué capa puede definir cada clave). Primera dependencia de
  ejecución: `jsonschema`. Los mensajes del contrato van con el mod M1 (deuda).
- **Datos nuevos:** `trenes/m3a_mnr/tren.json` y `formaciones.json` (6 y 8 coches, sin factor de
  freno hasta medirlo), `rutas/gct_mnr/` y `config/usuario.toml`. `fisica.json` y `campos.json`
  llevan `"esquema"`; la nota `masa` pasa a `_masa`.
- **`src/autopiloto/config/`**: `cargar(tren, ruta, sesion)` lee, valida, comprueba que los
  ficheros del tren cuadran entre sí, elige la formación y resuelve las capas con el origen de cada
  valor (estructura.md § 5). `tren_de_clase` pasa aquí desde `linea_base`. 138 tests en verde.

**Push, CI y mod M1 (misma sesión):** el usuario pidió push y seguir con M1.

- **CI en GitHub en verde a la primera** (run 47554962390: Lua, Windows 3.13, Linux 3.12 y 3.13);
  los avisos de límites salen como anotaciones. Acciones subidas a versiones con Node 24
  (`checkout@v7`, `setup-uv@v10.4.2`, `gh-actions-lua@v13`, `gh-actions-luarocks@v6`): en verde
  (run 47555753705). `setup-uv` no publica la etiqueta `v10`: va con la versión completa.
- **Mod M1 hecho** (contrato-mod.md § 10): `comun_json.decode` (el mod tiene que leer `config.json`
  y `orden.json`), `mods/shared/contrato.lua` (mensajes del mod, validación de la config entera
  con todos los motivos, qué hacer con cada orden), `adaptadores/mod/contrato.py` (leer `saludo`,
  `ciclo` y `evento`; construir `config` y `orden`), esquemas en `esquemas/contrato/` y fixtures
  compartidos en `mods/shared/fixtures/contrato/`. **La build acepta la config real de la M3A**
  (entiende sus 26 campos). `tren.json` lleva el modo de escritura (`entrada`). 156 tests de Python
  y 95 de Lua.

**Mod M2 adelantado sin juego (misma sesión):** el usuario pidió adelantar M2 sin juego.

- **`mods/TSW6Bridge/`**: `puente.lua` (núcleo inyectable: saludo, catálogo, config entera o
  rechazada, componente que existe, orden aplicada/rechazada/fallo con confirmación, latido,
  `actor_invalido`, `fin_partida`, periodo de la config), `ficheros.lua`, `main.lua` (UE4SS) y
  `puente_config.lua` (build `20261205m2`). `lectura.leer` devuelve también qué campos fallan.
- **Python**: `adaptadores/mod/ficheros.py` (escritura atómica con reintentos, `ciclo.json` a
  medias o repetido se descarta, `mod.jsonl` por partes y vaciado) y
  `herramientas/humo_puente.py` (la prueba de humo de M2; sin `--freno` no mueve nada, con
  `--freno` devuelve la palanca).
- **De extremo a extremo sin juego** (`tests/test_humo_puente.py`): el puente Lua con el UE falso
  en otro proceso y Python, por ficheros reales: saludo, config aplicada, orden de freno confirmada
  y palanca devuelta. En la CI de Linux se instala `lua5.4` para correrlo.
- **`puente_main_spec.lua`** (UE4SS de mentira) encontró un fallo en `main.lua`: tras el primer
  cambio de partida no volvía a esperar el tren. Arreglado.
- Instalador: `lab_instalar.ps1 -Modo puente` (probado contra una carpeta de prueba). 164 tests de
  Python (el de extremo a extremo incluido) y 116 de Lua.

**Herramientas al paquete (E3, misma sesión):** el usuario pidió seguir con esto.

- Los scripts del lab pasan a `src/autopiloto/herramientas/` con tipos estrictos y tests
  (`python -m autopiloto.herramientas.<nombre>`): `analisis_freno` (más `capturas_freno` y
  `ajuste`, para no pasar de 400 líneas), `analisis_parada`, `lab_panel` (con `panel_lab.html`
  al lado), `lab_candidatos` y `horario` (antes `servicio.py`; el nombre chocaba con
  `autopiloto.servicio`). En `V3/herramientas/` solo queda `lab_instalar.ps1`.
- **Misma salida que los scripts viejos**, comparada byte a byte: `analisis_parada` con las
  7 capturas, `analisis_freno --tren m3a_mnr`, `horario 508` (texto y `--json`), el panel y
  `linea_base` con los 27 logs de V2. Arreglado de paso: `analisis_freno --largo` fallaba
  (`{largo:4d}` con un float), «cero en» dividía por cero con una sola posición o la misma
  deceleración, y la ayuda (`-h`) de las herramientas fallaba en la consola de Windows por
  una tubería (cp1252); `consola.salida_utf8()` va lo primero en cada `main`.
- **`linea_base.py` partido** (444 → 368 líneas): `CurvaFreno`, `Techo`, `curva_del_tren` y
  `techo_del_tren` pasan a `herramientas/tren.py`, junto con lo que todas leen de un tren
  (`campos.json`, capturas del lab). 193 tests de Python y 116 de Lua.

**Siguiente sesión — empezar por aquí (Fase 2, cimientos):**

1. **Con juego — prueba de humo de M2** (README de `mods/TSW6Bridge/`): instalar con
   `-Modo puente`, cargar la M3A, `humo_puente --segundos 30` (sin mover nada) y luego con
   `--freno 0.45` parado. Mirar: que `os.clock` avanza como el reloj de pared (frecuencia del
   informe ≈ 10 Hz y edad del latido pequeña), qué campos fallan, coste por ciclo (`ms`), y que
   el teclado no se bloquea. Al terminar, `-Modo v2` o `-Modo lab`.
2. Con juego, cuando toque: lab con `LoopInGameThreadWithDelay`, lluvia, frenadas con 6 y 8 coches
   (factor de freno de `formaciones.json`), dónde se separan `DistanciaParada` y `Cabeza` (0006),
   nombre de la ruta (R-15).
