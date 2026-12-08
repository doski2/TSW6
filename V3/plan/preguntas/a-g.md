# Preguntas A–G (cerradas)

Sacadas de [PREGUNTAS.md](../PREGUNTAS.md) el 2026-12-08 sin cambiar el texto. Solo queda
abierta G.1 (tiempo disponible), que no bloquea.

---

## A. Visión y alcance del producto

### A.1 ¿Desde cero con oráculo?
- Opciones: (1) refactor de V2 · (2) desde cero sin mirar atrás · (3) desde cero usando V2 como
  especificación de comportamiento.
- *Recomendación:* 3. Ver [decisiones/0001](../decisiones/0001-desde-cero-con-oraculo.md).
- ✅ **Respondida (2026-12-05):** opción 3 → [0001](../decisiones/0001-desde-cero-con-oraculo.md) `Aceptada`.

### A.2 ¿Qué es el producto en una frase?
- Ejemplos: "un copiloto que frena por mí", "un autopiloto completo que conduce el servicio entero",
  "una plataforma para experimentar con física y control de trenes en TSW".
- *Recomendación:* empezar como **autopiloto de servicio completo por fases** (frenado → tracción →
  horario), con el núcleo diseñado para todo eso desde el día 1 aunque se implemente por partes.
- Por qué importa: decide si la tracción y el horario son módulos de primera clase o añadidos.
- ✅ **Respondida (2026-12-05):** «ok» a la recomendación: autopiloto de servicio completo por fases, con la base pensada en grande ([0007](../decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md)). La v1 solo frena (A.3).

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
- ✅ **Respondida (2026-12-05):** a largo plazo, **muchos trenes y rutas** ([0007](../decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md)). Orden: **M3A primero, después la 323**; los siguientes se eligen cuando toque.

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
  Detalle en la sección [H](h-k.md#h-mod-lua).
- ✅ **Respondida en la práctica (marcada el 2026-12-05):** el mod lee, Python decide ([0004](../decisiones/0004-el-mod-lee-todo-python-elige.md)).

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
  Propuesta en [decisiones/0003](../decisiones/0003-estructura-por-tren-y-familia.md).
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
- ✅ **Respondida (2026-11-13):** «ok» a D.6a–d tal como están recomendadas (dos ejes, herramientas comunes, logs fuera de git, familias solo cuando haya tren). → [0003](../decisiones/0003-estructura-por-tren-y-familia.md) `Aceptada`.

### D.4 Interfaz de usuario
- tkinter (como hoy) · panel web local (navegador) · solo consola + informes HTML.
- *Recomendación:* panel web local servido por el propio proceso: funciona en segunda pantalla, se
  puede ver desde el móvil y separa la UI del núcleo.
- ✅ **Respondida (2026-12-05):** panel web local, con datos claros y precisos y algún gráfico puntual; muestra la configuración y deja cambiar lo habitual ([0007](../decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md)). **Enmendada (2026-12-06):** solo de lectura; la configuración se cambia en los ficheros.

### D.5 Configuración
- ¿Ficheros TOML/JSON por usuario, por ruta y por tren? ¿Perfiles?
- *Recomendación:* TOML para configuración de usuario, JSON con esquema para paquetes de tren.
- ✅ **Respondida (2026-12-05):** ficheros por capas (servicio → formación → tren → ruta → usuario), TOML para el usuario y JSON con esquema para lo demás; el panel lee y escribe en ellos ([0007](../decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md)).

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
- ✅ **Respondida en la práctica (marcada el 2026-12-05):** sí, `trenes/<id>/fisica.json` (0005, [0006](../decisiones/0006-freno-m3a-tras-lab-20261120a.md)).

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
- ✏️ **Corregida (2026-12-05, [estructura.md § 9](../../docs/estructura.md#9-dudas-contestadas) E1):**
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
