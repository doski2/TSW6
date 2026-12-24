# Cómo se mete un tren nuevo

Procedimiento por fases para añadir un tren a V3 sin improvisar. Sale de lo que se hizo con la M3A
(Fases L, 2 y 3; ADR [0005](../plan/decisiones/0005-organizacion-tras-fase-l.md),
[0006](../plan/decisiones/0006-freno-m3a-tras-lab-20261120a.md),
[0009](../plan/decisiones/0009-el-mod-cruza-las-muescas.md),
[0010](../plan/decisiones/0010-arbitro-y-mando-tras-el-simulador.md),
[0012](../plan/decisiones/0012-seguridades-atc.md)). La carpeta del tren está en
[estructura.md § 3](estructura.md#3-carpeta-de-un-tren-trenesid).

**Regla de oro:** un tren nuevo son **datos** (`trenes/<id>/`) y, como mucho, una **familia de
mando** nueva (`mando/<familia>/` + una línea en `montaje.FAMILIAS`). Si hace falta tocar `nucleo/`,
se para y se revisa la abstracción (PLAN_DE_TRABAJO, Fase 4).

Cada fase tiene: qué hay que traer, cómo se mide, con qué herramienta, dónde se guarda y cuándo está
hecha. Las fases con 🎮 necesitan el juego; las demás, no.

---

## T0. Preparar (sin juego)

- **Traer:** nombre del tren y DLC, ruta y 2–3 servicios para las pruebas (con paradas, carteles que
  bajan, alguna pendiente), formaciones que existen (coches, masa), si hay logs de V2 con él.
- **Hacer:** clase UE en `trenes/indice.txt` (`prefijo|id`), carpeta `trenes/<id>/` con `NOTAS.md`
  vacío por secciones (Mando, Freno, Paradas, Seguridad, Formaciones), y una entrada en
  `plan/PREGUNTAS.md` con lo que no se sabe todavía.
- **Hecha cuando:** está claro qué se va a medir y en qué servicio.

## T1. Reconocimiento con el lab 🎮

- **Traer:** el tren cargado en un servicio, parado. Lab instalado
  (`herramientas\lab_instalar.ps1 -Modo lab`).
- **Medir:**
  - **Catálogo** (`catalogo.json` del lab): componentes, mandos, **muescas** (`Notches`, `bBlocker`)
    y `ValueMap` de cada palanca.
  - **Qué campos responden** desde Lua (y por HTTP si hay volcado: `herramientas.lab_candidatos`).
  - **Mandos a mano:** mover cada palanca por todo su recorrido y apuntar qué es cada posición
    (tracción, neutro, freno, emergencia), y si tracción y freno van en la **misma palanca**
    (como la M3A: entonces V3 no la toca en `libre`, 0010).
- **Herramientas:** `herramientas.muescas <catalogo.json> --tren <id> --escribir`,
  `herramientas.lab_panel`.
- **Guardar:** `muescas.json`, `campos.json` (borrador: nombre genérico → canónico; los genéricos salen de la
  lista común, `esquemas/campos.v1.json`, y uno que no esté da error al cargar),
  `NOTAS.md § Mando`, capturas en `investigacion/<fecha>/` (fuera de git).
- **Hecha cuando:** cada nombre genérico que usa el núcleo (`mundo.USA_EL_NUCLEO`: velocidad,
  aceleración, límite, mando del freno) y los de las políticas (`necesita`) tienen un canónico que
  responde, o está apuntado que falta.

## T2. Medir el freno 🎮

Lo que el árbitro, el mando y el simulador necesitan. Cada medida con **al menos dos repeticiones**.

| Qué | Cómo | Para |
| --- | --- | --- |
| Curva posición → deceleración | Escalones de palanca desde neutro a > 8 m/s, en llano: 4–6 posiciones del mínimo al máximo de servicio | `fisica.curva_freno.puntos` |
| Máximo de servicio y freno mínimo | Las dos puntas de la zona de freno | `fondo` en `tren.json`; primer y último punto |
| Tiempo muerto y `tau` | Desde neutro y con el freno ya aplicado; cilindro y deceleración a 10 Hz | `tiempo_muerto_s`, `tau_s` |
| Lo que tarda en soltar | Del freno mínimo a neutro a baja velocidad; deceleración hasta 0 | `soltar.tiempo_muerto_s`, `soltar.tau_s` |
| Lo que tarda el motor en cortarse | De toda la tracción a neutro o freno; `fuerza_motor_eje_n` hasta 0. Solo si pasa de ~0,5 s (0017) | `traccion.corte_s`, `traccion.tope` |
| Refuerzo a baja velocidad | La misma posición por encima y por debajo de ~4 m/s | `refuerzo_baja_v` |
| Deriva | Rodar sin tracción ni freno a varias velocidades, en llano y en pendiente | `deriva` |
| Demanda del freno (si el tren la da) | Relación posición → demanda (p. ej. `BrakePos`) | `demanda_freno`; detectar seguridad |
| Formaciones | Las mismas frenadas con la formación más corta y la más larga | `formaciones.json` (`factor_freno`) |
| Lluvia (si se puede) | Una frenada igual con lluvia | nota en `NOTAS.md`; quizá `factor_freno` |

- **Sin conducir a mano:** si el tren lleva la tracción y el freno en la misma palanca, `Medir_Tren.bat` hace casi toda la tabla solo
  ([0015](../plan/decisiones/0015-medir-un-tren-conduciendo-solo.md)) y propone los números. Necesita `tren.json`, `campos.json`, `muescas.json`
  y el puente instalado. Escenario sin paradas, con 7–10 km de vía. Quedan a mano la demanda del freno y la otra formación o la
  lluvia, que se miden cargando otro escenario.
- **Herramientas:** capturas del lab → `herramientas.analisis_freno --tren <id>`
  (`capturas_freno`, `ajuste`).
- **Guardar:** `fisica.json` (con `_doc` de cada valor: fuente y fecha), `formaciones.json`,
  `NOTAS.md § Freno`.
- **Hecha cuando:** `fisica.json` pasa la carga (`config.carga.cargar("<id>")`) y cada número
  tiene su captura.

## T3. Paradas y servicio 🎮

- **Medir:** 3–5 llegadas a andén con el lab: las dos distancias al punto (centro del primer coche y
  cabeza, 0006) y dónde se separan, cuándo el juego da la parada por buena, puertas (lado), embarque
  (`embarque_ok`) y cuánto tarda.
- **Herramientas:** `herramientas.analisis_parada`, `herramientas.horario` (si el servicio está en
  la base de V2).
- **Guardar:** `campos.json` (los de parada), `tren.json` → `parada.centro_a_cabeza_m` (lo que se llevan
  las dos distancias cerca del punto; M3A, 12,75 m: sin él, V3 frena de más al cambiar de una a otra), `NOTAS.md § Paradas`; lo que sea de la ruta (vías,
  andenes raros), en `rutas/<id>/`.
- **Hecha cuando:** la política `anden` tiene todos sus `necesita` y se sabe qué distancia usar cerca
  del punto.

## T4. Sistemas de seguridad del tren 🎮

Para cada sistema (ACSES, AWS, TPWS, PZB, LZB, DSD, …), arquitectura.md § 6:

- **Qué tipo es:** frena solo (→ `ceder`), impone un límite (→ política) o pide reconocer (→ acción).
- **Cómo se detecta:** qué campo y qué valor, y cómo se distingue de que frene V3. Mejor un
  dato del propio sistema que deducirlo (la M3A: `cabina_frena`; con `BrakePos` había falsos, 0012).
- **Cuándo salta:** provocarlo a propósito (por velocidad, por no reconocer) y medir el umbral, para
  poder simularlo.
- **Guardar:** `tren.json § seguridad` (y `atc`, si tiene señal de cabina), `NOTAS.md § Seguridad`; si pide reconocer, la acción y su
  mando.
- **Hecha cuando:** cada sistema tiene regla de detección y una captura de cuando salta.

## T5. Paquete y familia (sin juego)

- `tren.json`: identidad, `familias` (`mando`, `servicio`), `mandos` (control, modo `entrada` o
  `peldaño`, neutro, fondo, `ritmo_por_s`), `seguridad`, `atc`,
  `parada`.
- **Familia de mando:** si el tren encaja en `curva`, nada que programar. Con muescas sueltas (la 323),
  `continua: false` en `curva_freno` ([0018](../plan/decisiones/0018-muescas-sueltas-esperar-y-soltar.md)). Si no (escalones sin zona
  continua, freno de tren + independiente, dinámico separado), una familia nueva en
  `mando/<familia>/` con su `de_config`, su entrada en `montaje.FAMILIAS` y en el `enum` de
  `esquemas/tren.v1.json`; sus tests, sin tocar `nucleo/`.
- **Contrato:** que el modo de escritura del mod exista (`entrada` sí; `peldaño` es Fase 4).
- **Hecha cuando:** carga, `montar()` da las piezas y pasan los tests del paquete
  (`trenes/<id>/tests/`).

## T6. Línea base y episodios de V2 (sin juego; si hay logs)

- `herramientas.linea_base --tren <id> <logs>` → `linea_base_v2.json`.
- `herramientas.episodios --tren <id> <logs>` → `tests/episodios_v2/` (carteles, emergencias,
  frenadas del tren).
- Sin logs de V2: la línea base es la de A.5 a secas.

## T7. Simulador (sin juego)

- `herramientas.simulador --tren <id>`: batería de andenes y episodios con `fisica.json`.
- Se ajustan **datos** (`fisica.json`, márgenes de la capa de usuario), no el núcleo. Si un fallo
  es del núcleo, va a un ADR como el 0010 y se repite la batería de **todos** los trenes.
- **Hecha cuando:** cumple A.5 en el simulador (95 % de paradas a ±2 m, ningún cartel pasado,
  ningún exceso de más de 1 mph, ninguna emergencia) e iguala o mejora la línea base.

## T8. Humo en el juego 🎮

- Puente instalado (`-Modo puente`). `herramientas.humo_puente`: sin mover nada; con una orden de
  freno; cruzando cada muesca con bloqueo; y la orden «suelto» (contrato 3.1).
- **Hecha cuando:** ~10 Hz, órdenes confirmadas, muescas cruzadas, teclado libre, la palanca vuelve
  al jugador al soltar.

## T9. Conducción supervisada 🎮

- Sesiones reales con V3 frenando y el jugador con la tracción; trazas en `trenes/<id>/logs/`.
- Comparar con el simulador; las diferencias se corrigen en `fisica.json` (o en el modelo de
  conductor del simulador).
- **Hecha cuando:** las métricas de A.5 se cumplen en el juego (salida de la Fase 5 para ese tren).

---

## Lista de lo que hay que saber de cada tren

| Pregunta | Fase | Dónde queda |
| --- | --- | --- |
| Clase UE y formaciones | T0 | `indice.txt`, `formaciones.json` |
| Qué palancas hay, sus muescas y qué es cada posición | T1 | `muescas.json`, `NOTAS.md § Mando` |
| ¿Tracción y freno en la misma palanca? | T1 | `NOTAS.md § Mando` |
| Qué campos responden y su nombre canónico | T1 | `campos.json` |
| Curva, máximo de servicio, freno mínimo | T2 | `fisica.json` |
| Tiempo muerto, `tau`, refuerzo a baja velocidad, deriva | T2 | `fisica.json` |
| Cuánto cambia con la formación y la lluvia | T2 | `formaciones.json`, `NOTAS.md` |
| Distancias a la parada y dónde se separan | T3 | `campos.json`, `NOTAS.md § Paradas` |
| Embarque y puertas | T3 | `campos.json` |
| Sistemas de seguridad: tipo, detección, umbral | T4 | `tren.json § seguridad`, `NOTAS.md` |
| Familia de mando y modo de escritura | T5 | `tren.json` |
| Línea base de V2 | T6 | `linea_base_v2.json`, `tests/episodios_v2/` |
