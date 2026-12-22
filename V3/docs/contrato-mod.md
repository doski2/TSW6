# Contrato con el mod (versión 3.4)

- **Estado:** **aprobado** por el usuario (2026-12-05), con C1–C5 como se recomendaban (§ 11). Fase 1,
  segundo documento; cierra el paso **M0** de la hoja de ruta del mod.
- **Fecha:** 2026-12-05
- **Sale de:** [PREGUNTAS § H](../plan/preguntas/h-k.md#h-mod-lua) (H.1–H.12), [0002](../plan/decisiones/0002-empezar-por-el-mod-lua.md),
  [0004](../plan/decisiones/0004-el-mod-lee-todo-python-elige.md), [0005](../plan/decisiones/0005-organizacion-tras-fase-l.md)
  I.2–I.6, [estructura.md](estructura.md) (E1: identificadores en español) y el borrador
  [plan/documentacion/mod-lua.md](../plan/documentacion/mod-lua.md), que este documento sustituye en
  la parte del contrato.
- **Datos:** el lab V3 (`TSW6Lab`, build `20261120a`, probado con UE4SS v3 y v4), el canal de V2
  ([R-10](../plan/investigaciones/R-10-revision-mod-lua.md), `docs/CANAL_CONTROL.md`) y
  [R-14](../plan/investigaciones/R-14-datos-para-frenar.md).

Qué se dicen el mod Lua (`TSW6Bridge`) y Python, en qué orden, por dónde y qué pasa cuando algo
falla. Cómo está hecho el mod por dentro: [TSW6Bridge](../mods/TSW6Bridge/README.md).

---

## 1. Reparto del trabajo

```text
 Juego (UE4) ──► TSW6Bridge (Lua) ──► ficheros en %TEMP%\TSW6BridgeV3\ ──► Python V3
              lee y aplica              (este contrato)                   decide
```

- **El mod lee y aplica. No decide nada** (C.3, 0004). No tiene reglas de frenado, márgenes ni
  umbrales de conducción.
- **El mod no sabe de trenes** (H.2). Lo que cambia de un tren a otro (qué campos leer, qué mando es
  el freno y cómo se escribe) le llega de Python en la **configuración** (§ 5). En el código Lua no
  hay ningún nombre de tren.
- **Valores crudos** (H.3). El mod manda lo que da el juego, con el nombre canónico y en las
  unidades del juego. Python traduce con `campos.json` (nombre genérico ↔ canónico) y `fisica.json`.
- **Leer todo, usar lo elegido** (H.9, 0004). El mod hace el catálogo al cargar el tren; en cada
  ciclo solo lee lo suscrito; el canal ancho es opcional.

## 2. Versiones

- La versión del contrato es `MAYOR.MENOR`. Esta es la **3.4** (la 1 y la 2 son las de V2).
  **3.1** (2026-12-06, build `20261206m2d`): orden «suelto» (§ 7.1), probada en el juego.
  **3.2** (2026-12-06, build `20261206m2e`): `ciclo.orden.ejes.<eje>.antes` (§ 7.3,
  [0011](../plan/decisiones/0011-el-jugador-toma-la-palanca.md)), probada en el juego (sesiones 11 y
  12: detecta al jugador al coger la palanca).
  **3.3** (2026-12-20, build `20261220m2g`): familia `HUD.Ruta` con los próximos carteles
  (§ 6.1, [0013](../plan/decisiones/0013-carteles-por-delante.md)), **por probar en el juego**. A un mod anterior,
  Python no se la pide y conduce solo con el cartel siguiente.
  **3.4** (2026-12-20, build `20261220m2h`): `config.vigilante` (§ 8.1,
  [0015](../plan/decisiones/0015-medir-un-tren-conduciendo-solo.md)), **por probar en el juego**. Un mod anterior lo ignora sin
  avisar: quien lo necesite mira antes la versión del saludo (`contrato.tiene_vigilante`).
  **3.5** (2026-12-23, build `20261223m2i`): `saludo.juego` (`tsw6`, `tsw7`…; de la carpeta donde está el mod, o nada).
  Python guarda aparte los logs de otro juego (`trenes/<id>/logs/tsw7/`). Sin él, TSW 6. Probado en TSW 7.
- **MENOR** sube al añadir algo opcional (un campo en un mensaje, un modo de escritura nuevo). Quien
  lee ignora las claves que no conoce.
- **MAYOR** sube al cambiar o quitar algo. Python **se niega a conducir** si la versión MAYOR del mod
  no es la suya y lo dice con un mensaje claro (plan, regla 4). El mod hace lo mismo con la
  configuración: si su versión MAYOR no coincide, la rechaza (§ 8) y no acepta órdenes.
- Además de la versión del contrato, el mod dice su `build` (como el lab: `20261205a`), y Python la
  guarda en los logs.

## 3. Transporte: ficheros

Carpeta `%TEMP%\TSW6BridgeV3\`, distinta de la de V2 (`%TEMP%\TSW6Bridge\`), para que los dos no se
pisen (H.11). Todo es **UTF-8** y **JSON** (H.4): un objeto por fichero o uno por línea.

| Fichero | Lo escribe | Cómo | Qué lleva |
| --- | --- | --- | --- |
| `mod.jsonl` | mod | añade líneas; lo vacía al empezar partida | `saludo` y `evento` (pocos, § 4 y § 9) |
| `catalogo.json` | mod | lo reescribe entero | el catálogo del tren (§ 4.2) |
| `ciclo.json` | mod | lo reescribe en cada ciclo | el último `ciclo` (§ 6) |
| `config.json` | Python | fichero temporal + `os.replace` (atómico) | la `config` (§ 5) |
| `orden.json` | Python | fichero temporal + `os.replace` (atómico) | la última `orden` (§ 7) |

Reglas:

1. **Python escribe de forma atómica** (temporal y renombrar), así el mod nunca lee una orden a
   medias.
2. **El mod reescribe `ciclo.json` con una sola escritura.** Python puede leerlo justo cuando está
   vacío o a medias: si el JSON no es válido o `seq` no ha avanzado, lo descarta y espera al
   siguiente. Así funcionaba `GetData.txt` en V2 (FACT, R-10). INFERENCE: en Lua no hay
   renombrado atómico en Windows (`os.rename` falla si el destino existe), por eso no se usa.
3. **`ciclo.json` se sobrescribe; no se acumula.** El histórico lo graba Python en sus logs (F.3).
   FACT (captura `092942`): una muestra de la M3A con los 109 campos del lab ocupa ~4,6 KB;
   acumulada a 10 Hz serían ~165 MB por hora.
4. **El transporte va detrás de una interfaz** en los dos lados (H.4). Se cambia a pipe, socket o
   memoria compartida solo si R-03 demuestra que el disco es el cuello de botella; los mensajes no
   cambian.

## 4. Al cargar el tren

### 4.1 `saludo` (mod → `mod.jsonl`)

Cuando el jugador ya tiene tren (después de `InitGameState` y con el actor válido), el mod vacía
`mod.jsonl` y escribe:

```json
{
  "tipo": "saludo",
  "contrato": "3.5",
  "build": "20261220m2g",
  "ue4ss": "4.0.0",
  "juego": "tsw6",
  "sesion": "20261205T091138Z",
  "clase": "RVM_NYH_MNR_M3a-A_C",
  "hora_utc": "2026-12-05T09:13:57Z",
  "capacidades": {
    "familias": ["Simulation", "Property", "Function", "DriverAid", "HUD.Objetivo", "HUD.Ruta", "Carga", "Tren", "Clima", "Juego"],
    "modos_escritura": ["entrada"],
    "max_campos": 200
  }
}
```

- `clase` es la clase UE del actor. **Python** saca el id del tren con `trenes/indice.txt` (el mod no
  sabe dónde está el repo, H.2).
- `capacidades` dice lo que sabe hacer **esta build** del mod: qué familias de nombres canónicos
  entiende (0005 I.3), en qué modos sabe escribir un mando (§ 7.2) y cuántos campos acepta en la
  suscripción. Lo que tiene **este tren** lo dice el catálogo.

### 4.2 `catalogo` (mod → `catalogo.json`)

Justo después del saludo, fuera del ciclo, el mod hace el catálogo (H.9a: siempre, en cada sesión) y
lo escribe en `catalogo.json`. El formato es el del lab (`tsw6-lab/1`, ya probado: 19 ms con UE4SS
v4), que pasa a llamarse `tsw6-catalogo/1`: mandos con sus propiedades, nodos de Simulation con su
estado (`ok`, `sin_nodo`, `error`), contexto (DriverAid, objetivo, formación, clima) y errores.

Desde la build `20261205m2c`, cada palanca (`UIrregularLeverComponent`) lleva además, si el juego
las da, `muescas` (`Notches`: `MinimumInputValue`, `MaximumInputValue`, `bBlocker`) y `mapa`
(`ValueMap`: `InputValue`, `OutputValue`, `LinearOutputValueInterval`), más `NotchSnapSensitivity`,
`DefaultInputValue` y `BlockedMin/MaxInputValue` en sus valores. Una muesca con mínimo < máximo es
una zona continua; con mínimo = máximo, un punto; entre muescas la palanca no se queda
(`trenes/m3a_mnr/NOTAS.md` § Mando). De ahí sale qué posiciones puede pedir el núcleo:
`herramientas.muescas` las guarda en `trenes/<id>/muescas.json` (`config.muescas.Muescas`).

Al terminar, el mod añade a `mod.jsonl`:

```json
{"tipo": "evento", "evento": "catalogo", "ms": 19, "resumen": {"mandos": 58, "nodos": 105, "sim": {"ok": 864, "sin_nodo": 520, "error": 0}}}
```

Python guarda una copia en `trenes/<id>/investigacion/<sesión>/` y compara el resumen con el de la
última versión del juego (0004: detectar cambios del juego).

### 4.3 Sin configuración

Hasta recibir una configuración válida, el mod **publica `ciclo` solo con los campos básicos** y
**no acepta órdenes**. Los campos básicos son los que tiene cualquier tren del juego (no dependen del
tren): `Function.HUD_GetSpeed.Speed (ms)`, `DriverAid.Data.SpeedLimit` y `Juego.Hora`.

## 5. `config` (Python → `config.json`)

Python la escribe al recibir el `saludo`, con los datos del tren y de la configuración resuelta
([estructura.md § 5](estructura.md#5-configuración-por-capas)):

```json
{
  "tipo": "config",
  "contrato": "3.5",
  "generacion": 1,
  "periodo_ms": 100,
  "lento_cada": 10,
  "suscripcion": [
    { "nombre": "Function.HUD_GetSpeed.Speed (ms)" },
    { "nombre": "MasterController.Property.CurrentInputValue" },
    { "nombre": "Simulation/A-23 Braking Computer.BrakePos" },
    { "nombre": "HUD.Objetivo.DistanciaParada", "lento": true }
  ],
  "mandos": {
    "freno": { "componente": "MasterController", "modo": "entrada", "rango": [0.27, 0.72] }
  },
  "ancho": { "activo": false }
}
```

- `generacion` cambia cada vez que Python manda otra configuración. El mod la relee cuando una
  `orden` trae una generación distinta de la suya (§ 7), y no en cada ciclo; una que ya ha visto no
  la vuelve a aplicar. El agente y `humo_puente` usan los **milisegundos Unix** de cada arranque con
  un tren (`contrato.generacion_nueva`): un agente nuevo hace que el mod relea `config.json` aunque
  tenga la de un arranque anterior. Python solo hace caso a `config_aplicada`/`config_rechazada` de
  su generación (`mod.jsonl` se lee desde el principio y trae los de antes).
- `suscripcion`: los **nombres canónicos** que se leen en cada ciclo, sacados de los valores de
  `campos.json`. El mod no conoce los nombres genéricos: la traducción se queda en Python. `lento`
  = solo una de cada `lento_cada` vueltas (como `LENTO_CADA` del lab: TrackData y objetivo).
- `mandos`: qué ejes se pueden escribir, con qué componente, en qué modo (§ 7.2) y en qué rango. Las
  claves de eje son genéricas (`freno`, más adelante `traccion`, `freno_independiente`…). La v1
  solo escribe `freno` (A.3). En la M3A esa palanca lleva también la tracción, y el rango la deja fuera;
  solo los programas de medir y probar (0015, 0016) lo amplían, y siempre con `vigilante`.
- `vigilante` (3.4, opcional): `{ "plazo_s": 2, "ejes": { "freno": 0.27 } }`. Qué escribir si Python deja de responder (§ 8.1). Con
  un valor fuera de rango, un eje sin mando o un plazo que no esté entre 0,5 y 10 s, se rechaza la config entera.
- `ancho`: el canal ancho de 0004 (H.9b). Si está activo, el mod manda a ~1 Hz, repartido entre
  ciclos, el resto de campos baratos del catálogo, en el `ciclo`, bajo `ancho`.
- El mod **valida** todo: un nombre que no entiende, un componente que no existe o un modo que no
  sabe hacer **rechazan la configuración entera** (evento `config_rechazada` con la lista de
  motivos). No se aplica a medias.
- Si se acepta, evento `config_aplicada` con la generación, y desde ese ciclo `ciclo.config` la
  lleva.

## 6. `ciclo` (mod → `ciclo.json`)

Cada `periodo_ms` (100 ms por defecto: 10 Hz; en el lab, 109 campos cuestan 4 ms de mediana y 10 ms en el p95,
captura `092942`):

```json
{
  "tipo": "ciclo",
  "seq": 1234,
  "t": 123.4,
  "ms": 4.1,
  "config": 1,
  "v": {
    "Function.HUD_GetSpeed.Speed (ms)": 10.03,
    "MasterController.Property.CurrentInputValue": 0.45,
    "Simulation/A-23 Braking Computer.BrakePos": -1.8
  },
  "fallos": { "HUD.Objetivo.DistanciaParada": "ausente" },
  "orden": { "id": 42, "estado": "aplicada", "ejes": { "freno": { "pedido": 0.45, "leido": 0.45, "antes": 0.45 } } },
  "latido": { "ultimo": 1201, "edad_s": 0.1 }
}
```

- `seq` sube de uno en uno desde el saludo. `t` = segundos desde el saludo (`os.clock`). `ms` = lo
  que ha costado leer este ciclo (como en el lab).
- `v`: un valor por nombre suscrito, **crudo** (H.3). Los campos `lento` aparecen solo en los ciclos
  en que se leen; Python guarda el último.
- `fallos`: solo los campos que no han dado valor, con el motivo (principio 4 del mod):
  - `ausente`: el juego no lo tiene ahora (p. ej. `HUD.Objetivo.Carga.*` fuera del paso de carga, o
    los del `MoveTo` durante la carga: R-14). Es normal.
  - `error`: estaba y no se ha podido leer (excepción en `pcall`). Python lo cuenta y avisa si se
    repite.
- `orden`: cómo va la última orden recibida (§ 7.3).
- `latido`: el último `latido` de Python que ha visto el mod y hace cuánto (H.7).

### 6.1 Próximos carteles (3.3)

`HUD.Ruta.GanchoCarteles` es la única lista de `v`: `[{"v_ms": 20.1168, "dist": 48032.4, "tipo": 0}, …]`, de cerca a lejos,
`dist` en **cm**. El mod la copia con un gancho (`RegisterHook`) en la función del HUD que pinta la barra de ruta, una vez
cada 100 ms, y quita los carteles repetidos de la misma velocidad (R-16). Solo pone los ganchos que pide la config y los
quita al cambiar de partida o de cabina. Sin datos en 1 s (HUD oculto, gancho apagado), va a `fallos` como `ausente`.
`HUD.Ruta.Ganchos` (1 Hz) es su diagnóstico: si está puesto, llamadas, errores y `ms_total`, lo que ha costado.

## 7. `orden` (Python → `orden.json`)

Python la reescribe en cada vuelta de su bucle, aunque no cambie nada (así sirve de latido):

```json
{ "tipo": "orden", "latido": 1201, "config": 1, "id": 42, "ejes": { "freno": 0.45 } }
```

### 7.1 Reglas

- `latido` sube en cada escritura. `id` sube **solo cuando cambia lo que se pide**. El mod aplica una
  orden cuando ve un `id` nuevo; con el mismo `id`, solo anota el latido. El último `id` solo se
  olvida con otro tren: por eso el agente y `humo_puente` suman a sus `id` una base por arranque (la
  generación, `contrato.id_al_mod`), y un arranque nuevo no repite los del anterior (medido en el
  juego el 2026-12-06: el «suelto» de la F8 llevaba el mismo `id` 1 que la orden del humo).
- `config`: la generación con la que Python ha calculado la orden. Si no es la que tiene el mod, el
  mod primero relee `config.json` (§ 5) y después aplica.
- Un eje que no está en `config.mandos`, o un valor fuera de `rango`, **rechaza la orden** (estado
  `rechazada`, con el motivo). No se recorta en silencio.
- El mod lee `orden.json` **una vez por ciclo**, dentro del hilo del juego, con `pcall`.
- **Orden «suelto»** (3.1): `ejes` vacío (`{}`) con un `id` nuevo distinto de 0. El mod no escribe
  nada y **deja de reaplicar** la orden anterior (§ 7.2): la palanca vuelve a ser del jugador
  ([0010](../plan/decisiones/0010-arbitro-y-mando-tras-el-simulador.md)). `ciclo.orden` la contesta
  con `estado: "aplicada"` y sin `ejes`. Python la manda una vez cuando deja de tener ejes que
  mandar (al soltar, en `ceder`, sin datos) y la confirma como cualquier otra (`nucleo/envio.py`).
  Con `id` 0 sigue siendo «todavía nada que pedir».

### 7.2 Modos de escritura

| Modo | Qué hace el mod | Tren | Estado |
| --- | --- | --- | --- |
| `entrada` | `SetCurrentInputValue(valor)` en el componente; si lo leído no llega, lo reescribe (abajo) | M3A (`MasterController`) | v1 |
| `peldaño` | Un peldaño por ciclo hacia la muesca pedida, confirmando con lo que lee (regla de V2) | 323 | Fase 4 |

- **Reaplicar** (modo `entrada`, build `20261205m2b`): una muesca puede parar la palanca al cruzarla
  (M3A: 0,64, en los dos sentidos; `trenes/m3a_mnr/NOTAS.md` § Mando). Si lo leído en el ciclo
  anterior se aleja de lo pedido más de 0,005, el mod **vuelve a escribir lo mismo**, una vez por
  ciclo y como mucho 5 veces por orden (`puente_config.lua`); `ejes.<eje>.reaplicada` dice cuántas.
  Una orden nueva empieza la cuenta. No decide nada: no sabe dónde están las muescas ni cambia el
  valor. Si tras las 5 no llega (una posición que el juego no admite, como 0,68 en la M3A), lo
  resuelve Python (§ 7.3).
- El **ritmo** al mover la palanca (p. ej. no saltar de 0,72 a 0,27 de golpe) lo decide Python, no el
  mod. V2 lo hacía en Python (`MC_IPC_FRACTION_STEP`), FACT `CANAL_CONTROL.md`.
- Nunca `BeginChangingVHID` en el ciclo (bloquea el teclado: regla heredada de V2).

### 7.3 Confirmación

En `ciclo.orden`:

| `estado` | Significa |
| --- | --- |
| `aplicada` | El mod la ha escrito; `ejes.<eje>.leido` es lo que lee el componente después; `reaplicada`, las veces que la ha vuelto a escribir (§ 7.2); `antes` (3.2), lo que tenía el componente al empezar el ciclo, antes de escribir nada |
| `en_curso` | Modo `peldaño`: va camino de la muesca pedida |
| `rechazada` | No se ha aplicado; `motivo` dice por qué |
| `fallo` | El juego ha dado error al escribir; `motivo` lleva el error del `pcall` |

`antes` (3.2) sirve para saber que **otro ha movido el mando** entre dos ciclos (el jugador): el mod
lo sobrescribe al aplicar o reaplicar, así que `leido` no lo muestra. El mod no decide nada; Python
lo compara con el `leido` del ciclo anterior ([0011](../plan/decisiones/0011-el-jugador-toma-la-palanca.md)).
Falta en el primer ciclo con config (aún no la tenía al empezar).

Python considera una orden **confirmada** cuando `leido` coincide con `pedido` (con una
tolerancia de 0,005). Si no se confirma en 8 ciclos, la reenvía con un `id` nuevo, 3 veces como mucho
(`nucleo/envio.py`; C4 los preveía como datos del tren). Medido en las sesiones 11–13: todas se
confirman en 1–2 ciclos.

## 8. Fallos y casos raros

| Caso | Qué hace el mod | Qué hace Python |
| --- | --- | --- |
| Python deja de escribir `orden.json` | **Nada**: el último mando se queda; `latido.edad_s` crece (H.7, opción a). Con `config.vigilante`, frena (§ 8.1) | Al volver, sigue; si `edad_s` > 2 s, lo anota |
| Versión MAYOR distinta | Rechaza la `config` (evento `config_rechazada`) | No conduce; avisa con las dos versiones |
| Cambio de partida, de tren o de **cabina** (mira el coche del jugador cada 10 ciclos; con dos vistazos seguidos a otro, cambia) | Evento `fin_partida`; nuevo `saludo` y catálogo con el coche nuevo; config vacía: la que había en el disco no vale | Vuelve a empezar desde § 4; si había soltado, sigue suelto |
| El actor deja de ser válido | Deja de leer y de escribir; evento `actor_invalido`; vuelve a esperar al tren | Deja de mandar órdenes |
| `ciclo.json` ilegible o `seq` sin avanzar | — | Descarta y espera; si pasan más de 1 s, avisa |
| Un campo da `error` en cada ciclo | Sigue leyendo los demás | Si un campo de una política activa falla, esa política se apaga y lo dice |

**Seguridad (H.7):** el mod nunca suelta ni aplica el freno por su cuenta. Un *watchdog* que pase a
neutro o frene si Python se cae es una decisión de seguridad que se probará en el juego antes de
activarla (ADR aparte).

### 8.1 Vigilante (3.4)

Solo si la config lo trae. Si la última orden aplicada tenía ejes y el `latido` no cambia en `plazo_s` segundos, el mod escribe
**una vez** los valores de `vigilante.ejes` (reaplicándolos si una muesca para la palanca, § 7.2) y manda el evento
`vigilante` (`generacion`, `edad_s`, `ejes`, `estado`). Cuando la palanca llega, es del jugador. Desde ahí **rechaza** las órdenes con ejes
hasta que llegue otra config; «suelto» sí la admite. Si el juego no deja escribir, lo intenta en cada ciclo.

No hace nada si la palanca ya es del jugador (orden «suelto», o ninguna orden). Es la única excepción a «el mod no decide nada»: el
cuándo y el qué los pone Python; el mod solo cuenta los segundos.

## 9. Eventos (`mod.jsonl`)

Una línea por evento, con `tipo: "evento"`, `evento`, `t` y lo propio de cada uno:

| `evento` | Cuándo |
| --- | --- |
| `catalogo` | Catálogo escrito (§ 4.2) |
| `config_aplicada` / `config_rechazada` | Al leer una `config` (con `generacion` y `motivos`) |
| `actor_invalido` | El tren ya no es válido |
| `fin_partida` | `InitGameState` de una partida nueva, o cambio de cabina |
| `error` | Excepción fuera de un campo concreto (con el texto del `pcall`) |

Pocos por sesión: no van en el ciclo, para que `ciclo.json` siga siendo pequeño.

## 10. Dónde está hecho (paso M1, 2026-12-05)

| Qué | Lua (mod) | Python |
| --- | --- | --- |
| Formato y reglas | `mods/shared/contrato.lua` (puro: sin UE ni ficheros) | `src/autopiloto/adaptadores/mod/contrato.py` |
| JSON | `mods/shared/comun_json.lua` (`encode` y `decode`) | `json` |
| Esquemas | — | `esquemas/contrato/<tipo>.v3.json` (no cierran claves: § 2, MENOR) |
| Fixtures compartidos | `mods/shared/fixtures/contrato/` | los mismos |
| Tests | `mods/tests/contrato_spec.lua` | `tests/test_contrato.py` |

Cada lado **genera lo que escribe y lee lo que escribe el otro**, con los mismos ficheros:

- `saludo`, `ciclo*` y `evento*` están escritos a mano; el test de Lua comprueba que el mod produce
  eso, y el de Python que lo entiende.
- `config_m3a.json` y `orden.json` los genera Python (`python -m autopiloto.herramientas.fixtures_contrato`,
  con la configuración real de la M3A); el test de Python falla si no están al día, y el de Lua
  comprueba que el mod **acepta** la config (entiende todos los campos de la M3A) y qué hace con la
  orden.

Detalles que el texto de arriba no fijaba y que fija el código:

- `ciclo.fallos` vacío no se manda. `ciclo.config` = 0 mientras no hay config (§ 4.3).
- `orden.id` = 0 se puede usar para «todavía nada que pedir».
- Una config rechazada lleva **todos** los motivos, ordenados. Una orden de otra generación hace
  releer `config.json` una vez; si sigue sin cuadrar, se rechaza.
- `tren.json` dice el modo de escritura de cada mando (`mandos.freno.modo`), y de ahí sale el
  `modo` de la config.
- Los campos `lento` los marca Python por prefijo (`HUD.Objetivo.`, `DriverAid.TrackData.`,
  `Clima.`, `Juego.` y los `Tren.*` que no cambian con la marcha). El test de Lua comprueba que
  coincide con lo que sabe el mod.

## 11. Dudas contestadas

Contestadas por el usuario el 2026-12-05, todas con la recomendación.

- **C1. Frecuencia: 10 Hz.** V2 iba a ~20 Hz enganchado a `ReceiveTick`. El lab va a 10 Hz con
  `LoopAsync` (medido: 4 ms de mediana por lectura de 109 campos, 10 ms en el p95). *Recomendación:* 10 Hz por defecto (`periodo_ms` es un dato
  de la config) y medir la latencia leer → decidir → mando aplicado en el paso M4 (R-03). Si para
  parar a ±2 m (A.5) hiciera falta más, se sube sin cambiar el contrato.
- **C2. Campos básicos sin config (§ 4.3).** *Recomendación:* velocidad, límite y hora. Así Python
  ve que el mod está vivo antes de mandar la config.
- **C3. Los nombres genéricos se quedan en Python (§ 5).** El mod recibe y devuelve nombres
  canónicos. *Recomendación:* sí. El mod no necesita saber qué es «velocidad», y `campos.json` sigue
  siendo la única fuente.
- **C4. Orden que no se confirma.** *Recomendación:* N y la tolerancia como datos del tren (§ 7.3),
  empezando con lo de V2 (~120 ms, 3 reintentos). Si tras los reintentos sigue sin confirmar, Python
  deja de conducir y avisa.
- **C5. Hoja de ruta del mod con la M3A primero.** El borrador ponía la 323 en M2. *Recomendación:*
  M2 = `TSW6Bridge` mínimo con la M3A (modo `entrada`); M3 = la 323 sin tocar el núcleo de Python
  (modo `peldaño`, Fase 4).
