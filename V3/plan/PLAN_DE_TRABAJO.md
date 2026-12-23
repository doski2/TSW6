# Plan de trabajo

Borrador. Las fases se aprueban una a una; cada fase tiene **entregables** y **criterios de salida**
medibles. Ninguna fase empieza sin que la anterior cumpla sus criterios.

Todo vive en **`V3/`** dentro de este repo (PREGUNTAS § D.3). Las rutas de este plan (`src/`,
`docs/`, `mods/`) son relativas a `V3/`.

**Orden propuesto (2026-11-13):** empezar por el **mod Lua y su contrato**
([decisiones/0002](decisiones/0002-empezar-por-el-mod-lua.md)). El contrato es el primer entregable de
la Fase 1 y el mod mínimo entra en la Fase 2. Pasos M0–M7 en
[documentacion/mod-lua.md](documentacion/mod-lua.md#hoja-de-ruta-del-mod).

```text
Fase L  Laboratorio primero (lab Lua + panel de datos)   ✅ 2026-12-05
Fase 0  Debate y decisiones                              ✅ 2026-12-05 (PREGUNTAS § J)
Fase 1  Arquitectura escrita (estructura, contrato, config) ✅ 2026-12-05
Fase 2  Cimientos (repo, CI, arnés de replay, mod mínimo)  ✅ 2026-12-05
Fase 3  Núcleo + M3A (iguala o mejora a V2 en A.5)        ✅ 2026-12-06
Fase 5  Juego real: bucle cerrado y panel                 ← estamos aquí (antes que la 4)
Fase 4  Segundo tren (M7A; después la Class 323) sin tocar el núcleo
Fase 6  Retirada de V2 y legacy
Fase 7+ Ampliaciones (hoja de ruta)
```

## Fase L — Laboratorio primero (2026-11-13, usuario)

Antes de cerrar la arquitectura se completa el **laboratorio Lua** y se obtienen datos reales. Con
lo que salga, se **vuelve a revisar la organización de V3** (0003/0004 pueden cambiar).

1. **Revisar el laboratorio de V2** (`mods/ApiExplorerMod`, ~2 520 líneas, 27 sesiones exportadas):
   qué funcionó, qué falló y por qué, qué patrones son seguros. Investigación **R-13**.
2. **Escribir `TSW6Lab` mínimo** (V3) para la M3A: catálogo + referencias `Simulation_*` + captura
   Lua y HTTP a la vez ([R-12](investigaciones/R-12-m3a-http-vs-lua.md), paso 2). Tests con busted.
3. **Panel para ver los datos** («cuatro ojos ven más que dos»): el usuario mira el panel y Claude
   lee los mismos ficheros con scripts. Comparar HTTP con Lua, ver series por postura del tren y
   clasificar campos.
4. **Revisar la organización de V3** con lo aprendido.

- **Salida:** hay datos de la M3A capturados con el lab V3, vistos en el panel y clasificados; se
  sabe qué física del tren alcanza Lua.
- **Estado (2026-11-14):** puntos 1–3 hechos (R-13, `TSW6Lab` build `20261114d`, panel); datos de la
  M3A medidos en el juego (R-12, R-14). Falta el **punto 4** (revisar la organización) y clasificar
  campos (R-12 paso 3).
- **Estado (2026-11-20):** punto 4 **hecho**: [decisiones/0005](decisiones/0005-organizacion-tras-fase-l.md)
  `Aceptada` («ok a todas» las de PREGUNTAS § I). Lab build `20261120a` escrito sin juego (formación,
  distancia desde la cabeza, pasos del servicio, clima), **por probar**. Modelo del freno de la M3A
  sacado de las capturas existentes (R-14 § Análisis sin juego).
- **Estado (2026-12-05): terminada.** Lab `20261120a` probado en el juego con UE4SS v3 y v4
  (R-14); freno de la M3A corregido en [0006](decisiones/0006-freno-m3a-tras-lab-20261120a.md).
  Clasificar campos (R-12 paso 3) sigue como tarea del lab, sin bloquear.

## Fase 0 — Debate y decisiones

- **Entregables:** respuestas a [PREGUNTAS.md](PREGUNTAS.md); ADR `Aceptada` para A.1–A.5, B.1–B.2,
  C.1, D.1–D.3, D.6 y H.1–H.4; investigaciones R-01, R-02 y R-10 cerradas (R-10 ✅ 2026-11-13).
- **Salida:** sabemos qué producto hacemos, para qué trenes y con qué métricas de "sólido".
- **Estado (2026-12-05): cerrada.** Resumen en [PREGUNTAS § J](preguntas/h-k.md#j-cierre-de-la-fase-0):
  0001 `Aceptada`; v1 solo frena con la base pensada en grande ([0007](decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md));
  uso personal; métricas de A.5; **M3A primero**. Solo queda G.1 sin respuesta (no bloquea).

## Fase 1 — Arquitectura escrita

- **Primero, la estructura (2026-11-13, [decisiones/0003](decisiones/0003-estructura-por-tren-y-familia.md)):**
  `docs/estructura.md` con el árbol de carpetas, la carpeta por tren (`trenes/<id>/`), las
  familias de mando y de servicio y qué puede ir en cada sitio. No se escribe código hasta
  aprobarla. Incluye `rutas/<id>/` y las capas de configuración (servicio → formación → tren →
  ruta → usuario) de [0007](decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md), con
  el esquema de cada fichero.
- **Después:** `docs/contrato-mod.md`, el contrato 3.0 con el mod Lua (paso **M0**):
  `hello`, `vehicle_config`, `tick`, `cmd`, versiones y capacidades. Los tipos del núcleo se
  diseñan a partir de él.
- **Entregables:** `docs/arquitectura.md` con capas, flujo de un tick, tipos principales
  (`EstadoMundo`, `PerfilTren`, `Objetivo`, `Orden`; en español, estructura.md E1) y esquema del paquete de tren v2.
  Diagramas.
- **Salida:** se puede explicar cómo entraría un tren con freno independiente y una regla PZB sin
  modificar el núcleo (ejercicio en papel).
- **Estado (2026-12-05): cerrada.** Los tres documentos, aprobados por el usuario:
  [docs/estructura.md](../docs/estructura.md) (E1–E5: identificadores en español, rutas, capas),
  [docs/contrato-mod.md](../docs/contrato-mod.md) (contrato 3.0, C1–C5; cierra M0) y
  [docs/arquitectura.md](../docs/arquitectura.md) (A1–A6: árbitro por deceleración necesaria,
  núcleo puro, simulador en la Fase 3). El ejercicio en papel está en arquitectura.md § 6.

## Fase 2 — Cimientos

- **Entregables:** paquete instalable (`V3/pyproject.toml`, `V3/src/`), ruff + pyright + pytest en
  CI (Linux y Windows), **arnés de V2** ([0008](decisiones/0008-oraculo-por-resultados-y-episodios.md)): normalizador de sus logs, cálculo de la **línea
  base** (métricas de A.5 de V2 en el juego) y extractor de **episodios** recortados como fixtures.
- **Mod (pasos M1–M2):** `V3/mods/shared/` y tests Lua en CI; mod mínimo `TSW6Bridge` con la M3A en
  puente propio (`%TEMP%\TSW6BridgeV3\`), sin tocar el probe de V2.
- **Salida:** CI verde; línea base de V2 calculada para la M3A y episodios extraídos (R-02: 4,4 h de
  logs); el mod mínimo pasa el humo en el juego (`saludo` + 30 s de `ciclo` + una orden confirmada).
- **Hecho (2026-12-05):** paquete y CI (en verde en GitHub); arnés de V2 (línea base y 46
  episodios de la M3A); `esquemas/` y `config/` (la resolución de capas, adelantada de la Fase 3);
  plan de mantenimiento y límites de lo que crece; mod M1 y M2 sin juego (de extremo a extremo con
  un UE falso); herramientas del lab dentro del paquete (E3).
- **Estado (2026-12-05): cerrada.** Humo de M2 en el juego OK (9 Hz, 3–4 ms por ciclo). De paso:
  el mod cruza las muescas reaplicando la orden ([0009](decisiones/0009-el-mod-cruza-las-muescas.md)),
  el catálogo lee las muescas de cada palanca y Python las usa (`trenes/<id>/muescas.json`).
  CI en verde con estos commits (run 47578144225; avisos de tamaño ya en la deuda).

## Fase 3 — Núcleo + M3A

Orden cambiado el 2026-12-05 (PREGUNTAS § J, B.1): primero la M3A, porque todo lo medido con el lab
es de ella.

- **Entregables:** bucle de etapas, políticas cartel / andén / semáforo / emergencia, árbitro,
  modelo de vehículo genérico, uso de la configuración por capas (0007, ya resuelta en la F2), paquete M3A y
  **simulador** de bucle cerrado con `fisica.json` (arquitectura.md A6: mide A.5 sin juego).
- **Salida:** V3 pasa los episodios de la M3A e **iguala o mejora la línea base de V2** en el
  simulador ([0008](decisiones/0008-oraculo-por-resultados-y-episodios.md)); cobertura del núcleo ≥ 90 %.
- **Pasos** (2026-12-05; cada uno con sus tests y su commit):
  1. Tipos del núcleo (`Objetivo`, `Propuesta`, `Decision`, `Orden` con varios ejes y `acciones`,
     `Seguridad` con varios sistemas) y **árbitro** por deceleración necesaria (A1), con histéresis,
     techo y modos.
  2. **Mundo**: `Medidas` → `EstadoMundo` (deceleración filtrada, distancia a la parada según 0006,
     seguridad por reglas de `tren.json`, calidad). Normalizador del mod (`Lectura` → `Medidas`).
  3. **Políticas** `cartel`, `zona` y `anden` (la `senal`, cuando se sepa qué da el juego).
  4. **Mando** `curva`: deceleración → posición (curva al revés, refuerzo a baja velocidad, factor
     de formación), posiciones válidas por `muescas.json` (0009), corrección y ritmo.
  5. `nucleo.paso()` y la `Traza`.
  6. **Simulador** con `fisica.json` y los episodios de V2 como tests: métricas de A.5 frente a la
     línea base.
- **Estado (2026-12-06): cerrada** (usuario). Pasos 1–6 hechos. Simulador (`herramientas.simulador`): 144/144 paradas a
  ±2 m, 0 carteles pasados en los 46 episodios, +0,33 m/s como mucho sobre el límite (V2: +0,41),
  0,78 m/s² de máximo (V2: 1,62) y 0 emergencias (V2: 5); cobertura del núcleo 99 %. Lo corregido
  por el simulador, en [0010](decisiones/0010-arbitro-y-mando-tras-el-simulador.md). Queda
  fuera la política `senal` (no se sabe qué da el juego): entra cuando haya datos del lab.
- **Más adelante (usuario, 2026-12-05):** trenes con **frenos dinámicos** propios y **otros sistemas
  de seguridad**. Desde el paso 1 los tipos no suponen un solo freno ni un solo sistema
  ([arquitectura.md § 6](../docs/arquitectura.md#6-más-allá-del-freno-sin-tocar-el-núcleo)).

## Fase 4 — Segundo tren sin tocar el núcleo

**Cambio (usuario, 2026-12-08):** el segundo tren es la **M7A**, de la misma ruta (para completar la Harlem
Line); la 323, después. Lo que se sabe sin juego: [trenes/m7a_mnr/NOTAS.md](../trenes/m7a_mnr/NOTAS.md).

Va **después de la Fase 5** (usuario, 2026-12-06: «quiero ver que funciona y cómo, porque con este
tren tendremos más info que si hacemos otro sin probar nada aún»). Lo que se aprenda con la M3A en
el juego entra en [tren-nuevo.md](../docs/tren-nuevo.md) antes de empezar la 323.

- **Entregables:** paquete Class 323 (con su lab: catálogo, `campos.json`, `fisica.json`) + adaptador
  si hace falta. Se sigue [tren-nuevo.md](../docs/tren-nuevo.md) fase a fase (T0–T9; usuario,
  2026-12-06: «recopilar todo para no tener que improvisar»).
- **Salida:** episodios y línea base de la 323 con **cero cambios** en `nucleo/`. Si hay que cambiar el núcleo, se
  vuelve a la Fase 1 para corregir la abstracción.
- **Estado (2026-12-23):** M7A conducida en el juego. **323 empezada sin juego** (usuario): ficha con los datos de V2, línea base, episodios y
  simulador, sin cambios en `nucleo/` ([0018](decisiones/0018-muescas-sueltas-esperar-y-soltar.md)). Freno medido en TSW 7; T3 hecho; faltan ver frenar al hombre muerto (T4) y T8.

## Fase 5 — Juego real

Se adelanta a la Fase 4 (usuario, 2026-12-06): primero ver V3 conduciendo la M3A en el juego.

- **Entregables:** el agente en vivo sobre el puente (`adaptadores/mod`, contrato 3.1; HTTP queda
  fuera de la v1, 0005), los dos logs, el informe de sesión y el panel (según D.4). La v1 solo frena
  (A.3): el modo asistente pasa a la Fase 7+.
- **Logs y panel** (usuario, 2026-12-06; [0007 § Enmienda](decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md#enmienda-2026-12-06-panel-solo-de-lectura-y-dos-logs)):
  dos logs enlazados por `seq` (**conducción**: lo que ve el agente, 1/s y eventos; **técnico**: la
  `Traza` de cada ciclo) y un **panel HTML en vivo, solo de lectura** (información y algún gráfico
  puntual, en la segunda pantalla). La configuración no se edita desde el panel. Primero los logs y
  una consola mínima; después el panel.
- **Pasos (propuesta 2026-12-06, a revisar por el usuario;** cada uno con sus tests y su commit; los
  que dicen «con juego» acaban con una prueba en el juego):
  1. **Agente en vivo, solo mirando:** bucle real (`ciclo.json` → `paso()` → logs) **sin escribir
     órdenes**; los dos logs en JSONL y una línea de consola por segundo. Con juego: conduce el
     usuario y el log dice qué habría hecho el agente (dónde empezaría a frenar, con qué palanca).
     Destapa campos mal leídos, distancias y avisos sin ningún riesgo.
     **Hecho sin juego (2026-12-06):** `python -m autopiloto.agente` (`agente/vivo.py`; el núcleo
     recibe en sombra la confirmación de su propia orden), `adaptadores/ficheros/conduccion.py` y
     `registro.py`. **Probado en el juego (2026-12-06):** tres estaciones de la M3A conduciendo el
     usuario; dos fallos de lectura arreglados (límite siguiente 0; la distancia a la parada
     desaparece al parar). Detalle en `trenes/m3a_mnr/NOTAS.md`.
  2. **Informe y replay de una sesión:** `herramientas.informe <sesión>` (resumen por parada y por
     cartel: error en metros, deceleración máxima, exceso) y volver a pasar el log técnico por
     `paso()` (mismo resultado: test de que el log basta para reproducir un fallo).
     **Hecho (2026-12-06):** `herramientas.informe` (paradas con el **contrafactual**: desde donde
     el agente habría empezado a frenar, el simulador con el agente al mando dice cómo habría
     parado; carteles; campos que fallan; replay), `agente/replay.py` y
     `adaptadores/ficheros/sesion.py`. El técnico guarda ahora lo que entra en `paso()` (`valores`,
     `respuesta`) y las muescas: los logs anteriores no se pueden repetir.
  3. **Mandar el freno:** el agente escribe órdenes. Guardas: si falta un dato o la orden se pierde,
     «suelto» y aviso; una tecla o un fichero para pararlo. Con juego: primeras frenadas en un andén
     conocido, el usuario con la mano en la palanca.
     **Hecho sin juego (2026-12-06):** `agente --mandar` (`agente/vivo.py`, `agente/parar.py`:
     **F8** con el juego en primer plano, fichero `PARAR`, Ctrl+C; suelta también si la orden se
     pierde y al terminar, y luego solo mira; **otra F8 le devuelve el mando**, sesión 10) y retener en el andén sin distancia
     (`nucleo/mundo.seguir_parada`, fuente `estimada`; el simulador quita ya la distancia al parar,
     como el juego). Si el jugador mueve la palanca, nada hasta el paso 4 (usuario). **Falta:** la
     prueba en el juego.
  4. **El jugador y la seguridad:** si el jugador mueve la palanca, el agente cede (y lo anota);
     detectar la emergencia y la recarga del aire (no arrancar sin aire); el ACSES, con lo que se
     sepa. Con juego: provocarlos.
     **Hecho sin juego (2026-12-06):** [0011](decisiones/0011-el-jugador-toma-la-palanca.md):
     contrato 3.2 (`antes`, build `20261206m2e`) y `nucleo/jugador.py` (cede la frenada que el
     jugador tomó y vuelve al acabarla); la zona solo quita la tracción con motivo (tests en bucle
     cerrado). **Falta, con juego:** probarlo, la emergencia y el aire, el ACSES.
  5. **Medir y ajustar:** pagar las deudas que dicen «Fase 5» (corrección y ritmo del mando, ciclos
     para confirmar, `CERCA_PARADA_M`, modelo de conductor) comparando sesiones reales con el
     simulador; el simulador se corrige con lo medido.
  6. **Panel HTML en vivo**, solo de lectura (0007 § Enmienda).
     **Hecho sin juego (2026-12-06):** `panel/` (`estado.py`, `servidor.py`, `panel.html`); el
     agente lo arranca en `http://localhost:8765/` y un fallo del panel no lo para; demo con el
     simulador (`python -m autopiloto.panel`). Comparación entre sesiones (`panel/sesiones.py`,
     `GET /sesiones`): error de cada parada por sesión y por quién paró. Falta: verlo con el juego.
  7. **Sesiones de salida:** 10 sesiones reales con A.5 cumplido. Se cuentan todas las que tengan paradas,
     buenas o malas, desde la 12 (`20261206T211346Z`; el usuario lo dejó a elección, 2026-12-08).
- **Salida:** métricas de A.5 cumplidas en sesiones reales (p. ej. 10 sesiones, parada ±2 m ≥ 95 %).

## Fase 6 — Retirada

- **Entregables:** V2 y legacy movidos a `archive/`, documentación migrada según
  [documentacion/](documentacion/README.md), `.bat` de la raíz sustituidos por un único lanzador.
- **Salida:** el repo contiene solo la base nueva (`V3/`, o en la raíz si se decide subirla).

## Fase 7+ — Hoja de ruta (ampliaciones)

**Aplazada (usuario, 2026-12-08):** «dejarlas de lado por ahora».

Orden tentativo. B.1 (2026-12-05): muchos trenes y rutas a largo plazo; cada uno entra como datos
(0007). Por A.3, la v1 **solo frena**: todo lo de
esta tabla queda fuera de la v1. Cada punto tendrá su ADR antes de empezar.

| Ampliación                         | Depende de     | Notas                                                   |
| ---------------------------------- | -------------- | ------------------------------------------------------- |
| Control de tracción completo       | Fase 5         | Acelerar hasta límite, mantener velocidad               |
| Conducción por horario             | Tracción       | Usa horario HUD/HTTPAPI                                 |
| Modo asistente                     | Fase 5         | Solo recomienda en pantalla, no toca mandos             |
| Learner integrado                  | Fase 5         | Refina física del paquete; nunca decide solo (E.1)      |
| Trenes con freno independiente     | Fase 4         | Primer caso fuera de "palanca combinada"                |
| Mercancías (SD40-2)                | Freno indep.   | Freno neumático lento, trenes largos                    |
| Sistemas de seguridad por región   | R-09           | AWS/TPWS, PZB… como políticas enchufables               |
| Asistente para añadir trenes       | Fase 4         | Lab Lua → paquete → validación                          |
| Más rutas y trenes                 | Fase 4         | Carpetas `rutas/<id>/` y `trenes/<id>/` (0007)           |

## Mantenimiento a largo plazo (reglas permanentes)

Resumen. El plan completo, aprobado el 2026-12-05 (M1–M5): [docs/mantenimiento.md](../docs/mantenimiento.md).
Límites de lo que crece en `pyproject.toml`; deuda en [deuda.md](deuda.md).

1. Todo PR pasa CI (lint, tipos, tests, episodios).
2. Toda regla de conducción tiene test y, si cambia comportamiento, ADR.
3. Un tren nuevo no puede cambiar `nucleo/`; si lo necesita, se discute la abstracción.
4. El contrato con el mod Lua tiene versión; Python rechaza versiones incompatibles con mensaje claro.
5. Revisión trimestral: ideas, deuda técnica, dependencias, compatibilidad con el juego.
