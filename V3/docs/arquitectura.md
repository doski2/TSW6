# Arquitectura de V3

- **Estado:** **aprobado** por el usuario (2026-12-05), con A1–A6 como se recomendaban (§ 9). Fase 1,
  tercer y último documento.
- **Fecha:** 2026-12-05
- **Sale de:** D.1, D.2, E.1, F.1 ([PREGUNTAS](../plan/PREGUNTAS.md)), [0001](../plan/decisiones/0001-desde-cero-con-oraculo.md)
  (V2 como oráculo), [0005](../plan/decisiones/0005-organizacion-tras-fase-l.md) (curva de mando,
  seguridad como datos), [0006](../plan/decisiones/0006-freno-m3a-tras-lab-20261120a.md),
  [0007](../plan/decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md),
  [estructura.md](estructura.md) y [contrato-mod.md](contrato-mod.md).
- **Datos:** reglas P1 de V2 (`docs/v2/REGLAS_FRENOS_P1.md`), física medida de la M3A
  (`trenes/m3a_mnr/fisica.json`, R-14).

Cómo está hecho el núcleo de Python por dentro: las capas, qué pasa en una vuelta del bucle, los
tipos principales y cómo entra un tren nuevo. Las carpetas están en [estructura.md](estructura.md) y
lo que se habla con el mod en [contrato-mod.md](contrato-mod.md).

---

## 1. Idea general

```text
            ┌──────────────── núcleo puro (sin I/O) ─────────────────┐
 ciclo.json │                                                        │ orden.json
 ─────────► │ normalizar → mundo → políticas → árbitro → mando → orden│ ─────────►
 (o log V2) │                         ▲                               │
            │                 configuración resuelta                  │──► traza (log, panel)
            └────────────────────────────────────────────────────────┘
```

- **El núcleo es una función pura** (D.2): `paso(memoria, lectura, piezas) → (memoria', orden,
  traza)`. No lee ficheros, no mira el reloj y no guarda nada global. Con la misma entrada da
  siempre la misma salida, y por eso se puede probar con logs (replay) y con un simulador.
- **Todo lo que es I/O** (el mod, los logs, el disco, el panel) vive en `adaptadores/` y `panel/`.
- **Todo lo que cambia entre trenes y rutas son datos**: llega en la configuración resuelta
  ([estructura.md § 5](estructura.md#5-configuración-por-capas)).

## 2. Capas y dependencias

```text
 panel ──► trazas (solo lee)
 adaptadores (mod, ficheros, replay V2) ──► nucleo.paso()
 nucleo ──► politicas, mando   (los recibe ya construidos: los monta montaje.py)
 config (carga, valida, resuelve capas) ──► lo usan todos; no depende de nadie
```

| Paquete | Qué hace | No puede |
| --- | --- | --- |
| `nucleo/` | Tipos, bucle de etapas, árbitro | Importar trenes, políticas concretas o adaptadores |
| `politicas/` | Cada una propone objetivos (cartel, zona, andén, ATC) | Leer ficheros; mandar mandos |
| `mando/curva/` | Deceleración pedida → posición del mando, con corrección | Saber de carteles o andenes |
| `servicio/cercanias/` | Aún vacío: los márgenes están en la configuración (`frenado.*`) y la regla de salida en `anden` | Saber de mandos |
| `config/` | Leer, validar y resolver las capas | Importar nada del núcleo |
| `adaptadores/` | Mod (ficheros del contrato), logs, replay de V2 | Decidir nada |
| `agente/` | El bucle en vivo: puente, núcleo, logs, parar (F8) y replay | Ser usado por los demás |
| `simulador/` | El tren simulado y la batería de A.5 (§ 7) | Usar el juego |
| `panel/` | Servir el panel web local (D.4) | Escribir órdenes |
| `herramientas/` | Análisis (freno, paradas, métricas de A.5) | Ser usadas por el núcleo |

Las importaciones se comprueban en CI (p. ej. `import-linter`): si `nucleo/` importa de `politicas/`,
el PR falla.

## 3. Una vuelta del bucle

Cada ciclo nuevo del mod (10 Hz, contrato C1):

| # | Etapa | Entra | Sale | Dónde |
| --- | --- | --- | --- | --- |
| 1 | **Leer** | `ciclo.json` | `Lectura` (valores crudos por nombre canónico) | `adaptadores/mod/` |
| 2 | **Normalizar** | `Lectura` + `campos.json` | `Medidas` (nombres genéricos, unidades SI) | `nucleo/normalizar` |
| 3 | **Mundo** | `Medidas` + memoria | `EstadoMundo` (tren, vía, parada, seguridad, calidad) | `nucleo/mundo` |
| 4 | **Políticas** | `EstadoMundo` | una `Propuesta` por política (objetivos y acciones) | `politicas/*` |
| 5 | **Árbitro** | objetivos + `EstadoMundo` | `Decision` (deceleración pedida, modo, motivo) | `nucleo/arbitro` |
| 6 | **Jugador y mando** | `Decision` + `EstadoMundo` + memoria | `Orden` (ejes y valores) | `nucleo/jugador`, `mando/curva/` |
| 7 | **Actuar** | `Orden` | `orden.json` | `adaptadores/mod/` |
| 8 | **Trazar** | todo lo anterior | `Traza` → log JSONL y panel | `adaptadores/ficheros/` |

Las etapas 2–6 son el núcleo puro. Las 1, 7 y 8 son adaptadores.

### 3.1 Normalizar

- Traduce el nombre canónico al genérico con `campos.json` y pasa a **unidades SI**: m, m/s, m/s², s,
  kg, Pa. `dist_senal_cm` → `dist_senal_m`; `limite_ms` queda igual.
- Es **la única etapa que sabe de unidades del juego**. A partir de aquí todo va en SI.
- Hay dos normalizadores: el del mod (nombres canónicos) y el de los **logs de V2** (claves de V2:
  `speed_ms`, `lever_notch`…), para el replay (0001). Las dos dan las mismas `Medidas`, así que
  después no hay ninguna diferencia.

### 3.2 Mundo

Junta las medidas en un `EstadoMundo` y añade lo que necesita memoria:

- **Deceleración filtrada** (la del HUD tiene ruido) y velocidad con signo.
- **Distancia a la parada** según 0006: `dist_parada_m` desde lejos y `dist_parada_cabeza_m`
  cerca (150 m). A la primera se le quita `tren.json` → `parada.centro_a_cabeza_m`: se mide desde el
  centro del primer coche.
- **Seguridad**: si un sistema del tren está frenando (regla de `tren.json` → `seguridad`), está
  en `seguridad.activos`. En la M3A, el dato directo de la cabina (`cabina_frena`), con `BrakePos` de
  respaldo ([0012](../plan/decisiones/0012-seguridades-atc.md)).
- **ATC** (0012): la velocidad que permite la cabina, si se excede y cuánto tiempo lleva así.
- **Calidad**: campos ausentes o con error y antigüedad del ciclo. Si falta lo que necesita una
  política, esa política no propone nada y la traza lo dice.
- **Pausa** (Fase 5): la física idéntica hasta el último decimal y la hora del juego (`hora`) sin
  avanzar 1,5 s, o 3 ciclos idénticos con el tren en marcha → `pausa`. Sin `hora` no hay pausa
  (simulador, V2). En pausa no se integra el recorrido (la parada `estimada`) ni se filtra la
  deceleración, y el paso da el modo `pausa` sin pasar por políticas, árbitro ni mando.

### 3.3 Políticas

Cada política mira el mundo y propone **cero o más objetivos**. No saben que existen las demás.

```python
class Politica(Protocol):
    nombre: str
    necesita: frozenset[str]  # nombres genéricos; si el tren no los tiene, no se activa

    def proponer(self, mundo: EstadoMundo) -> Propuesta: ...
```

| Política | Objetivo que propone | Datos |
| --- | --- | --- |
| `cartel` | Llegar a cada cartel que baja a su límite (menos margen): el siguiente y los de detrás (0013); ya por debajo de él, no empieza a frenar | `limite_siguiente_ms`, `dist_limite_m`; `carteles` si llega |
| `zona` | No pasar del límite vigente (también en bajada): frena a +0,5 mph y vuelve al límite (0010) | `limite_ms`, `velocidad_ms` |
| `atc` | No pasar de lo que pide la cabina y, si la baja, llegar dentro del plazo (ADR 0012) | `atc_limite_ms`, `atc_exceso` |
| `anden` | Parar en el punto (v = 0 en `dist_parada`) y no salir hasta la regla de salida | `dist_parada_m`, `parar_aqui`, `embarque_ok` |
| `senal` | Parar a 20 m del primer semáforo en rojo y retener hasta que cambie (0014). Solo con `frenado.para_en_rojo`, o por tren con `tren.senal` (la M7A: encendida, a 35 m) | `senal_roja`, `dist_senal_m`; `semaforos` si llega |

La emergencia no es una política: es un modo del árbitro (§ 3.4).

Las tablas de V2 para elegir entre cartel y andén (`pick_p1_brake_target`, una decena de casos)
**no se copian**. En V3 las dos políticas proponen y el árbitro elige con una sola regla (§ 3.4).
Los casos de V2 pasan a ser **episodios**: tramos de sus logs con criterios de resultado (empezar a
frenar a tiempo, no pasar del límite), no de «decidir lo mismo que V2» ([0008](../plan/decisiones/0008-oraculo-por-resultados-y-episodios.md)).

### 3.4 Árbitro

Para cada objetivo calcula la **deceleración que hace falta**:

```text
a_nec = (v'² − v_obj²) / (2 · (d − margen − recorrido))      (0 si ya va por debajo)
```

- `v'` y `recorrido` con el **retardo** del freno descontado: `tiempo_muerto_s + tau_s` (0,55 + 0,9 s
  en la M3A) si está suelto, `tau_s` si ya frena. Durante el retardo el tren sigue con la
  deceleración medida ([0010](../plan/decisiones/0010-arbitro-y-mando-tras-el-simulador.md)).
- **Plan y límite real** (0010): la fórmula de arriba es el **plan**. Con `margen = 0` y
  `v_obj + holgura` (el cartel pone su margen bajo el límite) da el **límite real**, que es el que
  decide la `emergencia`. La distancia útil no baja de 1 m mientras no se ha llegado.
- Un objetivo puede pedir una **deceleración** (`a_ms2`) en vez de un punto: el ATC y la zona. Uno
  `mantener` solo cuenta si V3 ya está frenando: alarga la frenada, no la empieza (zona).
- **Gana el objetivo más exigente** (el de mayor `a_nec`). Como se recalcula en cada ciclo, cuando
  otro objetivo pasa a ser el más exigente, toma el relevo.
- Con el objetivo ganador decide el **modo**:

| Modo | Cuándo | Deceleración pedida |
| --- | --- | --- |
| `libre` | Ningún objetivo pide nada | 0: la palanca es del jugador (0010) |
| `vigilar` | `a_nec` < umbral de inicio | 0, pero se traza |
| `frenar` | `a_nec` ≥ umbral de inicio (≈ confort, 0,447 m/s²); o solo se rompe el plan; o a menos de 2 m/s | `a_nec`, con techo |
| `parado` | En el andén, hasta que la regla de salida lo permita | freno de parada |
| `ceder` | Frena un sistema del tren (0012) o el jugador ha tomado la palanca ([0011](../plan/decisiones/0011-el-jugador-toma-la-palanca.md)) | ninguna: no se manda nada |
| `emergencia` | el **límite real** pide más que el máximo de servicio | máximo de servicio (0,91 en la M3A, 0006) |
| `sin_datos` | Falta la velocidad | ninguna: no se manda nada |
| `pausa` | El juego está en pausa (§ 3.2) | la misma orden de antes |

- **Techo**: el máximo de servicio del tren, para no provocar el ACSES (0006). Por encima, el modo es
  `emergencia` y la traza lo marca como fallo de planificación.
- **Motor** (0017): si el tren va con tracción y su ficha dice cuánto tarda el motor en cortarse
  (`fisica.traccion`), `v` y la distancia son las que habrá cuando llegue a cero: hasta entonces no
  entra el freno.
- **Histéresis**: para entrar en `frenar` y para soltar hay umbrales distintos, para no abrir y
  cerrar el freno en cada ciclo. V2 dedica a cuándo soltar toda la § 8 de `REGLAS_FRENOS_P1`
  (RELEASE): los casos de allí pasan a episodios ([0008](../plan/decisiones/0008-oraculo-por-resultados-y-episodios.md)).
- **Sostener hasta parar** (Fase 5): frenando para un objetivo de parar (`v_obj` = 0) por debajo de
  3 m/s, no se suelta si, descontando lo que frena la pendiente, hace falta al menos el umbral de
  soltar para parar antes del punto (sin el retardo), ni a menos de 1 m del margen. En la primera
  frenada en el juego, contar con la deceleración de ahora durante el retardo hacía soltar a 2 m del
  punto yendo a 1 m/s; el freno de la M3A tarda ~1,5 s en irse (`fisica.soltar`) y el tren llegaba
  al punto en marcha. Si ya se soltó, **vuelve a frenar** con la misma regla (umbral × 1,2), salvo
  que lo que el tren ya decelera baste (p. ej. lo está parando el jugador).

### 3.5 Mando

Convierte «quiero `a` m/s²» en posición del mando, con la familia del tren (`familias.mando`):

1. **Directo**: la curva de `fisica.json` al revés (deceleración → posición), con el refuerzo a baja
   velocidad (0006) y el factor de la formación.
2. **Corrección**: compara la deceleración medida con la pedida (como el *feedback* de V2,
   `REGLAS_FRENOS_P1` § 7) y ajusta poco a poco. Solo cuando ya ha pasado el tiempo muerto.
3. **Palanca del jugador** (0010): en `libre` y `vigilar` no se manda nada; si V3 frenaba, suelta
   hasta el neutro con ritmo y deja de mandar. En la M3A la palanca es también la tracción.
   Si la toma el jugador, V3 cede esa frenada (0011). Tras frenar un sistema del tren, V3 quita su
   freno si la palanca sigue donde la dejó (0012).
4. **Ritmo**: no mueve la palanca más deprisa de lo que diga el tren (V2:
   `MC_IPC_FRACTION_STEP`). El mod lo aplica tal cual (contrato § 7.2).
5. **Confirmación**: sigue el `ciclo.orden` del mod y reenvía si no se confirma (contrato C4). Va en
   `nucleo.paso()`, no en la familia: el mando no ve lo que contesta el mod.

La 323 (muescas) usa el **mismo** código: su curva tiene puntos sueltos y la posición se redondea a la
muesca más cercana que cumpla. Hecho en `mando/curva/mando.py` (Fase 3, paso 4): entre muescas, la
válida con más freno; el ritmo (`tren.json` → `mandos.freno.ritmo_por_s`, 1,0/s por defecto) salta
los huecos camino del objetivo.

## 4. Tipos principales

Todos inmutables (`@dataclass(frozen=True, slots=True)`), con tipos estrictos (pyright en modo
`strict`). Nombres en español (E1).

| Tipo | Qué lleva |
| --- | --- |
| `Lectura` | `seq`, `t`, valores crudos por nombre canónico, fallos (`ausente`/`error`), estado de la orden |
| `Medidas` | Lo mismo con nombres genéricos y en SI; `None` si no hay dato |
| `EstadoMundo` | `t_s`; `tren` (velocidad, deceleración filtrada, mando, masa, longitud); `via` (límite, cartel siguiente, `carteles` por delante, pendiente, señal); `parada` (distancias, parar aquí, embarque); `seguridad`; `atc`; `pausa`; `calidad` |
| `ConfigResuelta` | Todos los valores de la configuración, cada uno con su capa de origen |
| `Piezas` | Lo montado con ella: campos, políticas, familia de mando y los perfiles (`PerfilMundo`, `PerfilArbitro`; el mando, `PerfilCurva`) |
| `Objetivo` | `politica`, `v_obj_ms`, `distancia_m`, `margen_m`, `motivo`, `retener`, `holgura_ms`, `a_ms2`, `mantener`; el árbitro le pone `a_nec` (`Evaluado`) |
| `Decision` | `modo`, objetivo ganador, `a_pedida_ms2`, motivo; los demás objetivos y su `a_nec` |
| `Orden` | `id`, ejes y valores (`{"freno": 0.45}`), acciones (§ 6) |
| `MemoriaNucleo` | Lo que pasa de un ciclo al siguiente: mundo, árbitro, mando, envío y jugador |
| `Traza` | Una línea por ciclo: lectura resumida, mundo, objetivos, decisión, orden, tiempos |

Esquema del paquete del tren: [estructura.md § 3](estructura.md#3-carpeta-de-un-tren-trenesid)
(`tren.json`, `fisica.json`, `campos.json`, `formaciones.json`). Los perfiles se construyen a partir de
ellos en `montaje.montar()`.

## 5. Un solo proceso

```text
proceso autopiloto
  ├─ hilo principal: bucle (espera ciclo nuevo → paso() → orden → traza)
  └─ hilo del panel: servidor web local; lee la última traza y la configuración (nunca escribe órdenes)
```

- El bucle espera a que `ciclo.json` traiga un `seq` nuevo. No tiene reloj propio: va al ritmo del
  mod.
- El bucle está en `autopiloto/agente/` (`python -m autopiloto.agente`). La traza se escribe en
  `trenes/<id>/logs/<sesión>_tecnico.jsonl` (fuera de git). Es la misma información
  que ve el panel y la que usan el replay y las herramientas (métricas de A.5).
- El panel **solo lee** (enmienda de 0007, 2026-12-06): la configuración se cambia en los ficheros de
  cada capa ([estructura.md § 5](estructura.md#5-configuración-por-capas)). Hay dos logs enlazados por
  `seq`: el de **conducción** (lo que ve el agente, 1/s y eventos) y el **técnico** (la traza).

## 6. Más allá del freno sin tocar el núcleo

Salida de la Fase 1: explicar en papel cómo entrarían un tren con freno independiente y una regla
PZB sin cambiar `nucleo/`.

**Un tren con freno independiente** (p. ej. una locomotora de mercancías):

1. `tren.json` → `familias.mando: "independiente"` y dos ejes en `mandos`: `freno` (automático,
   lento) y `freno_independiente`.
2. Nueva familia `mando/independiente/`: recibe la misma `Decision` (`a_pedida`) y reparte entre los
   dos ejes según `fisica.json` (el automático tarda más; el independiente para afinar a baja
   velocidad).
3. Contrato: los dos ejes van en `config.mandos` en modo `entrada`; no cambia nada.
4. `nucleo/` no cambia: el árbitro sigue pidiendo deceleración, no posiciones.

**Una regla PZB** (sistema de seguridad alemán):

1. Nueva política `politicas/pzb/` que lee sus campos (`necesita`): propone objetivos (p. ej. bajar
   a la velocidad de vigilancia antes de una distancia) como cualquier otra política.
2. Si hace falta **pulsar** (reconocer un aviso), la política devuelve una **acción** (`pulsar:
   reconocer_pzb`) además del objetivo. `Orden.acciones` existe en el núcleo desde el principio
   (A3); el eje está en `config.mandos` del tren.
3. Si el sistema frena solo, es `seguridad` en `ruta.json` o `tren.json`, igual que el ACSES, y el
   árbitro pasa a `ceder`.
4. `nucleo/` no cambia: el árbitro elige entre objetivos y deja pasar las acciones.

**Un freno dinámico propio** (usuario, 2026-12-05; p. ej. una locomotora con palanca de freno
dinámico aparte del aire, a diferencia de la M3A, que los combina sola):

1. `tren.json` → dos ejes en `mandos` (`freno` y `freno_dinamico`) y una familia de mando que sepa
   repartir (p. ej. `mando/combinado/`): primero el dinámico, que no gasta zapatas, y el aire para
   lo que falte o por debajo de la velocidad en la que el dinámico deja de frenar (`fisica.json`).
2. El árbitro no cambia: pide deceleración (A2). Lo que no puede hacer un freno lo dice la física
   (techo, velocidad mínima del dinámico) y lo resuelve la familia.

**Otros sistemas de seguridad** (usuario, 2026-12-05: AWS/TPWS, LZB, ATC…). Todo sistema cae en uno o
varios de estos tres casos, y para cada uno ya hay sitio:

| El sistema… | En V3 | Ejemplo |
| --- | --- | --- |
| frena solo | `seguridad` en `tren.json` o `ruta.json` → `Seguridad.activos` → el árbitro **cede** | ACSES (M3A) |
| impone un límite o una curva | **política** que propone objetivos | LZB, ETCS, el PZB vigilando |
| pide que el maquinista reconozca algo | la política devuelve una **acción** en su `Propuesta` | AWS, PZB, el hombre muerto |

`Seguridad` lleva **varios** sistemas a la vez (un tren puede tener ACSES y ATC). El modo `ceder`
dice cuáles están frenando.

INFERENCE: los cuatro casos encajan sin tocar `nucleo/`. Lo que no se sabe (UNKNOWN) es qué campos da el
juego para el PZB (R-09).

## 7. Pruebas (F.1)

| Nivel | Qué prueba | Cómo |
| --- | --- | --- |
| Unidad | Cada etapa con entradas a mano: normalizar, árbitro, curva, cada política | pytest, sin ficheros |
| Configuración | Resolución de capas, validación, origen de cada valor | pytest con carpetas de prueba |
| **Episodios de V2** | Tramos de sus logs con criterios de resultado; métricas de A.5 frente a la línea base de V2 ([0008](../plan/decisiones/0008-oraculo-por-resultados-y-episodios.md)) | `trenes/<id>/tests/`, logs recortados |
| **Simulador** | Bucle cerrado: `paso()` + un tren simulado con `fisica.json` y una ruta sintética | pytest; mide las métricas de A.5 sin juego |
| Contrato | Los mismos JSON los escribe Lua (busted) y los lee Python | fixtures compartidos |
| Juego | Humo del mod (M2) y sesiones reales (Fase 5) | manual |

El simulador usa la misma física que el mando (curva, tiempo muerto, deriva) más ruido. INFERENCE:
como el modelo sale de lo medido, si el agente para a ±2 m en el simulador, lo esperable es que en
el juego la diferencia sea de datos (curva, masa, lluvia), no de lógica.

## 8. El learner (E.1)

Fuera del bucle en la v1. Una herramienta lee las trazas, ajusta `fisica.json` (curva, tiempos,
factor de formación) y **propone** el cambio como diff para revisar. Nunca cambia un valor en
marcha ni decide nada (E.1). La corrección del § 3.5 sí va en el bucle, pero solo corrige la orden de
ese momento y no aprende.

## 9. Dudas contestadas

Contestadas por el usuario el 2026-12-05, todas con la recomendación.

- **A1. Árbitro por deceleración necesaria.** Gana el objetivo que más deceleración pide, en lugar de
  las reglas de prioridad de V2 (cartel o andén, ~10 casos). *Recomendación:* sí. Es una regla en vez
  de diez y vale para cualquier política nueva. V3 decidirá distinto que V2: se juzga por resultados
  y episodios ([0008](../plan/decisiones/0008-oraculo-por-resultados-y-episodios.md)), y lo que salga peor se corrige con datos (márgenes) o con ADR.
- **A2. El árbitro pide deceleración, no posiciones del mando.** *Recomendación:* sí. Es lo que hace
  que la 323, la M3A y un tren con freno independiente compartan núcleo (§ 6).
- **A3. `Orden.acciones` desde el principio.** La v1 no pulsa nada, pero el tipo existe vacío para que
  el PZB, AWS o las puertas no cambien el núcleo. *Recomendación:* sí, solo el tipo, sin código que
  lo use.
- **A4. Replay de V2 por su propio normalizador.** Los logs de V2 tienen otras claves; se traducen a
  `Medidas` y el resto del núcleo no sabe de dónde vienen. *Recomendación:* sí. R-02 (2026-12-05):
  hay 4,4 h de la M3A; sirven como entradas de episodios y para la línea base.
- **A5. Un solo proceso**, con el panel en un hilo que solo lee. *Recomendación:* sí. Si el panel
  algún día carga el bucle, pasa a un proceso aparte que lee las trazas del disco.
- **A6. Simulador en la Fase 3** (no más adelante), junto al núcleo. *Recomendación:* sí. Sin él, las
  métricas de A.5 solo se pueden medir jugando.
