# Preguntas para el debate

Cada pregunta tiene un identificador (A.1, B.2…) para poder citarla en comentarios del PR.
Formato: **pregunta** · opciones · *recomendación inicial (Claude)* · por qué importa.
Responder vale de cualquier forma: "A.1 → 3", un párrafo, o "no lo sé" (se abre una investigación).

---

## A. Visión y alcance del producto

### A.1 ¿Desde cero con oráculo?
- Opciones: (1) refactor de V2 · (2) desde cero sin mirar atrás · (3) desde cero usando V2 como
  especificación de comportamiento.
- *Recomendación:* 3. Ver [decisiones/0001](decisiones/0001-desde-cero-con-oraculo.md).
- ✅ **Respondida (2026-12-05):** opción 3 → [0001](decisiones/0001-desde-cero-con-oraculo.md) `Aceptada`.

### A.2 ¿Qué es el producto en una frase?
- Ejemplos: "un copiloto que frena por mí", "un autopiloto completo que conduce el servicio entero",
  "una plataforma para experimentar con física y control de trenes en TSW".
- *Recomendación:* empezar como **autopiloto de servicio completo por fases** (frenado → tracción →
  horario), con el núcleo diseñado para todo eso desde el día 1 aunque se implemente por partes.
- Por qué importa: decide si la tracción y el horario son módulos de primera clase o añadidos.
- ✅ **Respondida (2026-12-05):** «ok» a la recomendación: autopiloto de servicio completo por fases, con la base pensada en grande ([0007](decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md)). La v1 solo frena (A.3).

### A.3 ¿Qué funciones entran y en qué orden?
Marca cada una como *imprescindible v1*, *más adelante* o *nunca*:
- Frenado por cartel de velocidad (límite)
- Parada en andén con precisión de metros
- Frenado por semáforo / aspecto restrictivo
- Control de tracción (acelerar hasta el límite, mantener velocidad)
- Cumplir horario (llegar a la hora, ajustar velocidad)
- Puertas, avisos, sistemas de seguridad (AWS/TPWS, PZB, ATC…)
- Modo "asistente" (solo recomienda en pantalla, no toca mandos)
- Aprendizaje automático del comportamiento de cada tren
- *Recomendación:* v1 = cartel + andén + semáforo + tracción básica + modo asistente.
- Comentario del usuario (2026-11-13): el sistema debe frenar en **paradas, semáforos y señales**.
- ✅ **Respondida (2026-11-13):** la v1 **solo frena** el tren: carteles de velocidad, paradas en
  andén, semáforos y señales. Tracción, horario, puertas/seguridad, modo asistente y aprendizaje
  pasan a *más adelante* (Fase 7+).

### A.4 ¿Para quién es?
- Solo para ti · para ti y algunos amigos · publicable para la comunidad (instalador, documentación
  de usuario, soporte de muchas rutas).
- Por qué importa: si se publica, hacen falta instalador, configuración sin tocar código,
  compatibilidad con actualizaciones del juego y licencia.
- ✅ **Respondida (2026-12-05):** «personal totalmente». Sin instalador ni soporte; publicar queda fuera del plan.

### A.5 ¿Qué significa "sólido" para ti?
- Ejemplos medibles: "parar a ±2 m el 95 % de las veces, nunca pasar un cartel por encima del límite,
  nunca provocar el ACSES, y 2 h sin cuelgues".
- *Recomendación:* fijar 4–6 métricas de este tipo; serán los criterios de salida de cada fase.
- ✅ **Respondida (2026-12-05):** las cuatro del ejemplo: parada a ±2 m el 95 % de las veces, nunca pasar un cartel por encima del límite, nunca provocar el ACSES y 2 h sin cuelgues. Son la salida de la Fase 5.

---

## B. Trenes y modelo de vehículo

### B.1 ¿Qué trenes a medio plazo?
- Hoy solo hay Class 323 (UK, EMU) y M3A (MNR, palanca MC analógica).
- ¿Cuáles quieres después? Lista concreta de DLC si la tienes (ver `docs/v2/TRENES_DLC.md`).
- Por qué importa: es **la** decisión que más condiciona el modelo de vehículo.
- ✅ **Respondida (2026-12-05):** a largo plazo, **muchos trenes y rutas** ([0007](decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md)). Orden: **M3A primero, después la 323**; los siguientes se eligen cuando toque.

### B.2 ¿Qué tipos de mando hay que soportar?
- Palanca combinada con escalones (323) · combinada analógica (M3A) · tracción y freno separados ·
  freno de tren + freno independiente (locos) · freno dinámico separado · selector de inversor
  / modos.
- *Recomendación:* modelar **ejes de control** genéricos (tracción, freno de servicio, freno
  independiente, dinámico) con capacidades declaradas en el paquete del tren, en lugar de "muescas
  B1–B3".
- ✅ **Respondida (2026-12-05):** «ok» a la recomendación (concretada por la «curva de mando», 0005 I.1).

### B.3 ¿Mercancías y material europeo?
- Mercancías (SD40-2, trenes largos, freno neumático lento) · Europa (PZB/LZB, ETCS) · pasajeros.
- *Recomendación:* que la arquitectura lo permita, pero que no entre en v1.
- ✅ **Respondida (2026-12-05):** el usuario quita el «solo»: mercancías, Europa y pasajeros. La arquitectura lo permite; en la v1 no entra.

### B.4 ¿Cómo se describe un tren?
- Opciones: JSON a mano (como hoy) · JSON generado por el laboratorio (ApiExplorerMod) y revisado ·
  autodetección completa en el juego.
- *Recomendación:* generado por el laboratorio y revisado, con esquema versionado y validado.
- ✅ **Respondida (2026-12-05):** «ok» a la recomendación (ya es así: catálogo del lab → `campos.json` y `fisica.json` revisados).

---

## C. Fuentes de datos y control del juego

### C.1 ¿Canal principal de telemetría y mandos?
- Hoy: UE4SS + `TelemetryProbeMod` (Lua) por IPC para lo rápido, HTTPAPI (`-HTTPAPI`) para planning
  y horario, OCR del HUD como apoyo.
- *Recomendación:* IPC con el mod como canal principal; HTTPAPI como segunda fuente; **ambos detrás
  de una misma interfaz** para poder simular y grabar.
- ✅ **Respondida en la práctica (marcada el 2026-12-05):** el mod Lua; HTTP fuera de la v1 (0005 I.4).

### C.2 ¿Seguimos con el OCR del HUD?
- Opciones: mantener · dejarlo como herramienta aparte · eliminar.
- *Recomendación:* fuera del núcleo; solo como herramienta de diagnóstico si sigue aportando datos
  que no da la API.
- ✅ **Respondida en la práctica (marcada el 2026-12-05):** sin OCR.

### C.3 ¿Cuánto vive en Lua y cuánto en Python?
- Principio actual: "el probe observa, Python decide, IPC ejecuta".
- *Recomendación:* mantenerlo. El mod Lua debe ser fino, versionado y con contrato explícito.
  Detalle en la sección [H](#h-mod-lua).
- ✅ **Respondida en la práctica (marcada el 2026-12-05):** el mod lee, Python decide ([0004](decisiones/0004-el-mod-lee-todo-python-elige.md)).

### C.4 ¿Frecuencia objetivo del bucle?
- ¿Cuántos ticks por segundo necesitamos y qué latencia máxima aceptamos entre leer y actuar?
- Abre investigación R-03.
- ✅ **Respondida en la práctica (marcada el 2026-12-05):** 10 Hz medidos en el lab, 4 ms por lectura (R-12, R-14).

---

## D. Arquitectura del software

### D.1 Lenguaje del núcleo
- Python (como hoy) · Rust · C# · mixto.
- *Recomendación:* **Python 3.12+ con tipado estricto** (pyright/mypy). El cuello de botella es el
  juego, no Python; y el oráculo y las herramientas ya están en Python.
- ✅ **Respondida (2026-12-05):** «ok» a la recomendación.

### D.2 Estilo del núcleo
- Propuesta: **bucle de etapas puras** `leer → normalizar → modelo del mundo → planificar →
  decidir → actuar → trazar`, donde cada etapa recibe un estado inmutable y devuelve uno nuevo.
- Las reglas de frenado como **políticas independientes** (cartel, andén, semáforo, emergencia)
  que proponen objetivos, y un **árbitro** único que elige.
- Sin estado global (nada de `set_active_physics`): el contexto (tren, física, configuración) se pasa
  explícitamente.
- ✅ **Respondida (2026-12-05):** «ok» a la recomendación.

### D.3 Estructura del repositorio
- Propuesta: un único paquete instalable (`pyproject.toml`, layout `src/`), sin hacks de
  `PYTHONPATH`, con subpaquetes `core/`, `vehicles/`, `adapters/` (ipc, http, archivos), `apps/`
  (cli, gui), `tools/`. Mods Lua en `mods/` con su propia versión.
- ¿Repo nuevo o carpeta nueva en este repo? *Recomendación:* **este mismo repo**, carpeta nueva;
  el V2 y el legacy pasan a `archive/` cuando la base nueva alcance paridad. Así no se pierde el
  historial.
- **Respondida (2026-11-13):** carpeta **`V3/`** en este repo. El paquete Python, los mods, la
  documentación y el plan viven dentro de `V3/` (`V3/src/`, `V3/mods/`, `V3/docs/`, `V3/plan/`).
  Queda abierto si al final (Fase 6) `V3/` sube a la raíz o se queda como está.

### D.6 ¿Carpeta por tren y código común por familias?
- Comentario del usuario (2026-11-13): estructurar primero y después construir. Cada tren con su
  carpeta (perfil, física, tests, logs, herramientas) y el código común separado por tipos de tren.
  Propuesta en [decisiones/0003](decisiones/0003-estructura-por-tren-y-familia.md).
- Preguntas abiertas:
  - **D.6a** ¿Te vale separar las familias en **dos ejes**: *cómo se manda* (muescas, analógica,
    separada, freno independiente) y *qué servicio hace* (cercanías, larga distancia, mercancías,
    maniobras)? Un tren sería una combinación, p. ej. la 323 = muescas + cercanías.
  - **D.6b** ¿Las herramientas son comunes, con el tren como parámetro, y la carpeta del tren solo
    tiene herramientas exclusivas como excepción? *Recomendación:* sí. Si no, `log_info` acabaría
    copiado en cada tren.
  - **D.6c** ¿Los logs de cada tren van dentro de su carpeta, pero fuera de git (salvo recortes
    para tests)? Enlaza con F.3.
  - **D.6d** ¿Creamos las familias solo cuando haya un tren que las use? *Recomendación:* sí. Al
    principio solo habrá muescas (323), analógica (M3A) y cercanías.
- ✅ **Respondida (2026-11-13):** «ok» a D.6a–d tal como están recomendadas (dos ejes, herramientas comunes, logs fuera de git, familias solo cuando haya tren). → [0003](decisiones/0003-estructura-por-tren-y-familia.md) `Aceptada`.

### D.4 Interfaz de usuario
- tkinter (como hoy) · panel web local (navegador) · solo consola + informes HTML.
- *Recomendación:* panel web local servido por el propio proceso: funciona en segunda pantalla, se
  puede ver desde el móvil y separa la UI del núcleo.
- ✅ **Respondida (2026-12-05):** panel web local, con datos claros y precisos y algún gráfico puntual; muestra la configuración y deja cambiar lo habitual ([0007](decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md)). **Enmendada (2026-12-06):** solo de lectura; la configuración se cambia en los ficheros.

### D.5 Configuración
- ¿Ficheros TOML/JSON por usuario, por ruta y por tren? ¿Perfiles?
- *Recomendación:* TOML para configuración de usuario, JSON con esquema para paquetes de tren.
- ✅ **Respondida (2026-12-05):** ficheros por capas (servicio → formación → tren → ruta → usuario), TOML para el usuario y JSON con esquema para lo demás; el panel lee y escribe en ellos ([0007](decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md)).

---

## E. Física y aprendizaje

### E.1 ¿El learner es central o un extra?
- Hoy aprende perfiles de deceleración por tren (`logs/profiles/<vehicle>.json`).
- *Recomendación:* central pero **opcional en ejecución**: el motor funciona con valores del paquete y
  el learner los refina; nunca decide por su cuenta.
- ✅ **Respondida (2026-12-05):** «ok» a la recomendación.

### E.2 ¿Modelo físico propio?
- Hoy: deceleración por escalón + margen. ¿Queremos pendiente, masa, adherencia, retardo del aire?
- Abre investigación R-04.
- ✅ **Respondida en la práctica (marcada el 2026-12-05):** sí, `trenes/<id>/fisica.json` (0005, [0006](decisiones/0006-freno-m3a-tras-lab-20261120a.md)).

---

## F. Calidad, pruebas y mantenimiento

### F.1 ¿Qué pruebas son obligatorias?
- Propuesta: unitarias del núcleo, **replay de sesiones reales** (paridad con V2), simulador de bucle
  cerrado por tren, y pruebas de contrato del mod Lua.
- ✅ **Respondida (2026-12-05):** «ok» a la propuesta.

### F.2 ¿CI en GitHub Actions?
- *Recomendación:* sí, en cada PR: lint (ruff), tipos (pyright), tests en Linux y Windows.
- ✅ **Respondida (2026-12-05):** «ok» a la recomendación.

### F.3 ¿Dónde guardamos los logs de sesiones reales?
- Son grandes. Opciones: Git LFS · release assets · carpeta local + subconjunto recortado en el repo.
- *Recomendación:* fixtures recortados en el repo; logs completos fuera (LFS o almacenamiento aparte).
- ✅ **Respondida (2026-12-05):** «ok» a la recomendación (igual que D.6c).

### F.4 Instrucciones para agentes de IA
- Hoy hay tres juegos (`.cursor/`, `.codex/`, `.github/agents`).
- *Recomendación:* una sola fuente (`AGENTS.md` + `docs/`) y, si hace falta, ficheros mínimos que
  apunten a ella.
- ✅ **Respondida (2026-12-05):** «ok» a la recomendación.

### F.5 Idioma
- Código, commits y documentación: ¿español, inglés o mixto (código en inglés, docs en español)?
- *Recomendación:* identificadores en inglés, documentación y commits en español.
- ✅ **Respondida (2026-12-05):** «ok» a la recomendación.
- ✏️ **Corregida (2026-12-05, [estructura.md § 9](../docs/estructura.md#9-dudas-contestadas) E1):**
  **identificadores también en español**, como todo lo que ya existe en V3. Solo quedan en inglés los
  nombres del juego y de las librerías.

---

## G. Forma de trabajar

### G.1 ¿Cuánto tiempo puedes dedicar y cuándo puedes probar en el juego?
- Por qué importa: las fases que necesitan sesión de juego deben estar agrupadas.

### G.2 ¿Cómo prefieres revisar?
- PRs pequeños y frecuentes · PRs grandes por fase.
- *Recomendación:* PRs pequeños, cada uno con su criterio de salida.
- ✅ **Respondida (2026-12-05):** «ok» a la recomendación.

---

## H. Mod Lua

Sale de la revisión [R-10](investigaciones/R-10-revision-mod-lua.md). La propuesta completa está en
[documentacion/mod-lua.md](documentacion/mod-lua.md).

### H.1 ¿Empezamos V3 por el mod y su contrato?
- Propuesta del usuario (2026-11-13). Ver [decisiones/0002](decisiones/0002-empezar-por-el-mod-lua.md).
- *Recomendación:* sí, por etapas. Primero el contrato escrito, después el formato y los tests sin
  juego, y al final el mod mínimo con la 323.
- ✅ **Respondida (2026-11-13):** «ok» a la recomendación.

### H.2 ¿El tren sale del mod?
- Hoy el mod lleva dentro tablas de la 323, marcadores MC de la M3A, el enum de rojo UK y los nombres
  de puertas.
- Opciones: (1) se queda como está · (2) Python manda la configuración del tren al empezar sesión
  (`vehicle_config`) · (3) el mod lee el paquete del tren directamente desde disco.
- *Recomendación:* 2. Una sola fuente (el paquete) y el mod no necesita saber dónde está el repo.
- ✅ **Respondida (2026-11-13):** «ok» a la recomendación.

### H.3 ¿Valores crudos o traducidos en el ciclo?
- Hoy viajan cosas ya interpretadas (`lever_notch`, `power_neg`).
- *Recomendación:* crudos (`input`/`output`/`step` de cada eje). Python traduce con el paquete. Así
  un tren nuevo no cambia el mod.
- ✅ **Respondida (2026-11-13):** «ok» a la recomendación.

### H.4 ¿Formato y transporte?
- Formato: `clave=valor` en una línea (como hoy) · JSON por línea · binario.
- Transporte: ficheros (como hoy) · pipe con nombre · socket · SHM.
- *Recomendación:* JSON por línea sobre **ficheros**, detrás de una interfaz. Solo se cambia de
  transporte si R-03 demuestra que el disco frena. Hay que medir que JSON no pase de ~1 ms por
  ciclo.
- ✅ **Respondida (2026-11-13):** «ok» a la recomendación.

### H.5 ¿Tests de Lua sin juego?
- ¿Qué versión de Lua lleva el UE4SS que usas (5.4)? ¿Te vale instalar Lua y un framework de tests
  (p. ej. `busted`) en Windows y en CI?
- ✅ Dato (2026-11-13, `UE4SS.log`): **UE4SS v3.0.1 Beta** (SHA `fb22cb3`), que trae **Lua 5.4**.
  En el PC no había Lua instalado (ni `lua` ni `luarocks`).
- *Recomendación:* sí. Tests de formato y parseo con objetos UE simulados, más fixtures compartidos
  que genera Lua y lee Python.
- ✅ **Respondida (2026-11-13):** «ok». Instalado: Lua 5.4.6 (winget `DEVCOM.Lua`, con luarocks 3.9.2), compilador WinLibs/MinGW (UCRT, para módulos C) y **busted 2.3.0**. Variables `LUA_PATH`/`LUA_CPATH` y `PATH` de usuario configuradas; `busted` funciona desde cualquier terminal.

### H.6 ¿Uno o dos mods?
- Opciones: (1) producción y laboratorio separados, como en V2 · (2) un solo mod con modo lab
  activable.
- *Recomendación:* 1, con una librería `shared/` que se copia al instalar. La separación fue un
  acierto en V2: el probe pasó de ~2 040 a ~950 líneas.
- ✅ **Respondida (2026-11-13):** separados (H.9c). Además, el **laboratorio se escribe nuevo en V3**
  (`TSW6Lab`); no se reutiliza el ApiExplorerMod de V2 (el usuario tiene dudas con él). V2 queda
  como referencia y sus exportaciones como datos.

### H.7 ¿Qué hace el mod si Python se cae?
- Hoy no hace nada: el último mando se queda aplicado.
- Opciones: (a) nada, solo avisarlo en `tick` · (b) *watchdog*: si no hay latido de Python en N
  segundos, soltar mandos a neutro · (c) aplicar freno.
- *Recomendación:* empezar con (a) y medir. (b) y (c) son decisiones de seguridad que conviene
  probar en el juego antes de activarlas.
- ✅ **Respondida (2026-11-13):** «ok» a la recomendación.

### H.8 ¿Qué ejes y sistemas tiene que soportar el contrato desde la versión 3.0?
- Palanca combinada (323), MC analógica (M3A), freno independiente, dinámico separado, puertas,
  avisos AWS/TPWS…
- *Recomendación:* el **formato** admite cualquier eje desde 3.0. La **implementación** empieza con
  los dos que ya conocemos (323 y M3A) y crece con R-05.
- Nota (A.3, 2026-11-13): como la v1 solo frena, los únicos ejes que se **escriben** en la v1 son
  los de freno. En la 323, la palanca combinada sirve para frenar. Leer, se lee todo (H.9).
- ✅ **Respondida (2026-11-13):** «ok» a la recomendación.

### H.10 ¿Cómo se llama cada campo (nombre canónico)?
- Ampliada por I.3 (2026-11-20): además de las rutas con forma HTTP, prefijos propios para lo
  calculado o de fuera del tren (`HUD.Objetivo.*`, `Carga.*`, `Tren.*`, `Clima.*`, `Juego.*`).
- Hace falta un nombre estable para cada campo del catálogo, igual en Lua, en HTTP y entre sesiones.
- *Recomendación:* usar la **misma forma que la ruta HTTP**, relativa al tren:
  `Simulation/BrakeCylinder_1.Pressure_BAR`, `MasterController.Property.CurrentInputValue`,
  `Function.HUD_GetSpeed`. Así se compara Lua con HTTP campo a campo
  ([R-12](investigaciones/R-12-m3a-http-vs-lua.md)) y el paquete del tren usa nombres que ya
  conocemos.
- ✅ **Respondida (2026-11-13):** «ok» a la recomendación.

### H.11 ¿Conviven el laboratorio V3 y los mods de V2?
- Dos mods enganchados al mismo tick dan tirones (`mod-lua.md`).
- *Recomendación:* durante una sesión de laboratorio V3, los mods de V2 **desactivados** en
  `mods.txt`. Un `.bat` para cambiar de uno a otro.
- ✅ Dato (2026-11-13): UE4SS está en
  `C:\Program Files (x86)\Steam\steamapps\common\Train Sim World 6\WindowsNoEditor\TS2Prototype\Binaries\Win64\`
  (diseño antiguo: `UE4SS.dll` junto al `.exe`, mods en `Win64\Mods\`, sin subcarpeta `ue4ss\`).
  `mods.txt` hoy: `TelemetryProbeMod : 1`, `ApiExplorerMod : 0`. El lab V3 iría en `Mods\TSW6Lab\`
  y, en sus sesiones, `TelemetryProbeMod : 0`.
- ✅ **Respondida (2026-11-13):** «ok» a la recomendación.

### H.12 ¿Qué guarda una sesión de laboratorio y dónde?
- *Recomendación:* `trenes/<id>/investigacion/<fecha>/` (fuera de git, como los logs, D.6c):
  `catalogo.json` (lo que expone el tren), `captura.jsonl` (lecturas con hora, Lua y HTTP a la vez)
  y `notas.md` (postura del tren en cada captura). A git solo van los resúmenes (como
  `freno_v1.csv`).
- ✅ **Respondida (2026-11-13):** «ok» a la recomendación.

### H.9 ¿El mod lee todo lo posible?
- Comentario del usuario (2026-11-13): que el mod lea todo lo posible y luego se decida qué se usa
  y para qué tren, porque cada tren lo describe de forma distinta. Ver
  [decisiones/0004](decisiones/0004-el-mod-lee-todo-python-elige.md).
- Propuesta: **catálogo** al cargar el tren + **suscripción** en el ciclo + **canal ancho** lento
  opcional.
- ✅ **Respondida (2026-11-13):** «ok» a la propuesta y a las tres recomendaciones (H.9a: catálogo
  siempre; H.9b: canal ancho activado mientras se investiga; H.9c: laboratorio aparte, más
  pequeño). Además: los datos que se recojan se clasifican y se analizan a fondo antes de usarlos.
- Dudas (respondidas):
  - **H.9a** ¿El catálogo se hace **siempre** al cargar el tren o solo cuando no existe uno
    guardado para ese tren? *Recomendación:* siempre. Es una vez por sesión y así se detectan los
    cambios de versión del juego.
  - **H.9b** ¿El canal ancho va **activado por defecto** en la v1? *Recomendación:* sí, mientras
    investigamos, y se apaga cuando el tren esté validado.
  - **H.9c** Con esto, ¿sigue haciendo falta un mod de laboratorio aparte (H.6)? *Recomendación:*
    sí, pero más pequeño. El catálogo ligero va en el mod normal; la introspección profunda (lo
    que puede colgar el juego) sigue aparte y se activa a mano.

---

## I. Organización tras la Fase L

Propuesta completa en [decisiones/0005](decisiones/0005-organizacion-tras-fase-l.md) (escrita el
2026-11-20 sin el usuario, con lo medido en R-12 y R-14). Vale «ok a todas» o un cambio por número.

✅ **Respondida (2026-11-20): «ok a todas»** → [0005](decisiones/0005-organizacion-tras-fase-l.md) `Aceptada`.

### I.1 ¿Una sola familia de freno («curva de mando») para la 323 y la M3A?
- Hoy (0003): `mando/muescas/` y `mando/analogico/` por separado.
- Propuesta: un único modelo, **puntos posición → deceleración** + `continua`. La 323 = muescas
  sueltas; la M3A = recta (−1 en 0,66 … −4 en 0,27, ≈ 0,30 m/s² por unidad de `BrakePos`).
- *Recomendación:* sí. Lo medido en la M3A (pide deceleración, casi sin depender de la velocidad)
  encaja en el mismo modelo que la 323 de V2.
- ✅ **Respondida (2026-11-20):** «ok» a la recomendación.

### I.2 ¿`campos.json` une nombre genérico → nombre canónico, con las unidades en el nombre?
- Ejemplo en 0005 (`velocidad`, `dist_senal_cm`, `dist_parada_m`, `embarque_ok`…).
- *Recomendación:* sí. La lista de nombres genéricos es común y vive en el núcleo; cada tren pone
  solo los que tiene.
- ✅ **Respondida (2026-11-20):** «ok» a la recomendación.

### I.3 ¿Nombres canónicos en dos familias (rutas HTTP del tren + prefijos propios)?
- H.10 decía «la forma de la ruta HTTP», pero ya usamos `HUD.Objetivo.*`, `Carga.*`, `Juego.*`,
  `Tren.*` y `Clima.*`, que no existen en HTTP.
- *Recomendación:* sí, y documentar los prefijos propios en `mod-lua.md`.
- ✅ **Respondida (2026-11-20):** «ok» a la recomendación.

### I.4 ¿HTTP fuera de la v1?
- Desde Lua llega todo lo que se usa; lo único que solo daba HTTP (listas de `TrackData`) se
  sustituye por `tsw_hud.db` + el objetivo del HUD.
- *Recomendación:* sí. HTTP solo como herramienta de laboratorio.
- ✅ **Respondida (2026-11-20):** «ok» a la recomendación.

### I.5 ¿ACSES y la regla de salida como datos del tren y del servicio?
- ACSES: `tren.json` dice cómo detectarlo (`demanda_freno` = −4 sin que el mando lo pida). El núcleo
  solo sabe que «el tren está frenando solo» y no le pelea. Techo de deceleración: la máxima de
  servicio (≈ 1,2 m/s²).
- Salida: perfil de servicio → soltar el freno cuando el objetivo pase a la siguiente parada, las
  puertas estén cerradas y la señal no esté en Stop.
- *Recomendación:* sí a las dos.
- Duda abierta: **¿el agente debe frenar antes que ACSES (curva más suave) o le basta con no pasar
  del límite?** *Recomendación:* frenar antes, con la deceleración de confort
  (`Tren.DecelConfort`, ≈ 0,45 m/s² en V2), y dejar la máxima de servicio solo para emergencias.
- ✅ **Respondida (2026-11-20):** «ok» a la recomendación.

### I.6 ¿El mod de la Fase 2 (`TSW6Bridge`) parte del código del lab?
- *Recomendación:* sí. Reutiliza `shared/` y `ue/lectura/valor/pasos.lua` (catálogo + suscripción
  ya probados en el juego) y solo añade IPC y comandos. El lab sigue aparte (H.9c).
- ✅ **Respondida (2026-11-20):** «ok» a la recomendación.

### I.7 ¿Las herramientas leen los nombres de `campos.json` del tren?
- Hoy `analisis_freno.py` lleva dentro los nombres de la M3A.
- *Recomendación:* sí, cuando exista `campos.json` (I.2). Mientras, se marca como «M3A».
- ✅ **Respondida (2026-11-20):** «ok» a la recomendación.

---

## J. Cierre de la Fase 0

Sesión del 2026-12-05, tras probar el lab `20261120a` en el juego. Con esto la Fase 0 queda cerrada:
todas las preguntas de A–I tienen respuesta salvo **G.1** (tiempo disponible), que no bloquea.

| Pregunta | Respuesta | Dónde queda |
| --- | --- | --- |
| A.1 | Desde cero, con V2 como oráculo | [0001](decisiones/0001-desde-cero-con-oraculo.md) `Aceptada` |
| A.2, A.3 | Autopiloto completo por fases; la v1 solo frena | A.3, [0007](decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md) |
| A.4 | Personal | Publicar, fuera del plan |
| A.5 | ±2 m el 95 %, nunca pasar un cartel, nunca provocar ACSES, 2 h sin cuelgues | Salida de la Fase 5 |
| B.1 | Muchos trenes y rutas; **M3A primero**, luego la 323 | [PLAN](PLAN_DE_TRABAJO.md) Fases 3 y 4 |
| B.2–B.4 | Recomendaciones | 0005 I.1, `campos.json`, `fisica.json` |
| C.1–C.4, E.2 | Ya decididas en la práctica | 0004, 0005, R-12, R-14 |
| D.1, D.2, E.1, F.1–F.5, G.2 | Recomendaciones, en bloque (F.5 corregida: identificadores en español) | Fase 1 |
| D.4, D.5 | Panel web local; configuración por capas | [0007](decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md) |

### J.1 Pensar en grande

- Comentario del usuario (2026-12-05): «pensar a largo plazo: muchos trenes, rutas y distintas
  configuraciones de cada uno; algo que podamos modificar y adaptar; algo que podamos ver claro y
  preciso, datos, algún gráfico puntual. Pensar en grande».
- Aclarado en la misma sesión: la v1 **sigue solo frenando**; lo grande es la base. La configuración
  vive en **ficheros por capas** y el panel la muestra y deja cambiar lo habitual.
- ✅ **Respondida (2026-12-05)** → [0007](decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md)
  `Aceptada`: capas servicio → formación → tren → ruta → usuario, carpeta `rutas/<id>/` y panel
  web local.

### J.2 Correcciones a la 0005 con lo medido el 2026-12-05

- Techo para no provocar ACSES 1,2 → **0,91 m/s²** en marcha; `dist_parada_m` =
  `DistanciaParada` desde lejos y `dist_parada_cabeza_m` = `Cabeza` cerca; curva con refuerzo a baja
  velocidad (+15 % por debajo de 4 m/s) y nota de masa.
- ✅ **Respondida (2026-12-05):** «ok» → [0006](decisiones/0006-freno-m3a-tras-lab-20261120a.md)
  `Aceptada`. `campos.json` y `analisis_parada.py` ya usan los nombres nuevos.

---

## K. El oráculo tras R-02

Sale de [R-02](investigaciones/R-02-calidad-del-oraculo.md) (2026-12-05): el replay de V2 no es lo
que V2 hizo en el juego (fallo de clave `fsm`/`stn_fsm` y falta el contexto del bucle), y el árbitro
de V3 decide distinto a propósito (A1).

### K.1 ¿Cómo se compara V3 con V2?
- Opciones: paridad tick a tick con el replay · resultados (métricas de A.5) + episodios.
- *Recomendación:* resultados + episodios.
- ✅ **Respondida (2026-12-05):** «ok» a la recomendación → [0008](decisiones/0008-oraculo-por-resultados-y-episodios.md) `Aceptada`.

### K.2 ¿Se arregla el fallo de `parity_jsonl.py` en V2?
- Es una línea en una herramienta (no en la conducción), con V2 congelada.
- ✅ **Respondida (2026-12-05):** sí. Lee `stn_fsm` (y `fsm` si existiera).

### K.3 ¿Se actualizan las referencias aceptadas de V2?
- Las de la 323 estaban desfasadas desde el 2026-10-24.
- ✅ **Respondida (2026-12-05):** sí; `regression_check.py --update` para los dos trenes.
