# 0010 — Árbitro, zona y mando corregidos con el simulador

- **Estado:** Aceptada (2026-12-06)
- **Fecha:** 2026-12-06
- **Pregunta de origen:** Fase 3, paso 6 ([PLAN_DE_TRABAJO](../PLAN_DE_TRABAJO.md#fase-3--núcleo--m3a)):
  el simulador con `fisica.json` y los episodios de V2 ([0008](0008-oraculo-por-resultados-y-episodios.md))
- **Investigaciones relacionadas:** `autopiloto.herramientas.simulador` (batería de 144 llegadas al
  andén y 46 episodios de V2)
- **Revisa:** [arquitectura.md](../../docs/arquitectura.md) § 3.3 (zona), § 3.4 (árbitro) y § 3.5
  (mando)

## Contexto

FACT (simulador, M3A, conductor que acelera hasta el límite vigente):

- **La palanca es del jugador.** La `MasterController` de la M3A es tracción y freno (por encima de
  0,72, tracción; en los episodios de V2 está en 0,85–0,9). El mando mandaba 0,72 en `libre`: le
  quitaba la tracción al jugador en cada ciclo.
- **Paradas: 106/144 a ±2 m (74 %)**, todas cortas, sobre todo cuesta arriba. El freno mínimo de la
  M3A (0,64 → 0,33 m/s²) más la pendiente frena más de lo necesario; la deceleración necesaria baja
  hasta soltar y, al soltar a 1,3 m/s, el freno tarda en liberarse. La fórmula con el freno ya
  aplicado suponía que durante el retardo la velocidad no baja.
- **Vaivén frenar / soltar en cada ciclo** cerca de los carteles: el cálculo cambiaba al soltar
  (contaba la deceleración medida solo si V3 frenaba).
- **`emergencia` sueltas** al apurar el margen de 10 m del cartel con 0,01–0,6 m/s de más, aunque
  se llegaba bajo el límite real; y a paso de hombre en el último metro del andén. La palanca iba al
  fondo un ciclo.
- **Zona**: cuesta abajo dejaba ir 1,5 m/s por encima de 10 mph (deuda del paso 3).

## Opciones consideradas

1. Afinar umbrales (histéresis, márgenes) sin cambiar el cálculo.
2. **Corregir el cálculo y la semántica (elegida):** lo que el tren hace durante el retardo, plan
   frente a límite real, palanca del jugador y una zona por deceleración.

## Decisión

**Aceptada (2026-12-06): opción 2.**

1. **Mando**: sin nada que frenar (`libre`, `vigilar`) no se toca la palanca. Si V3 venía frenando,
   suelta hasta el neutro con ritmo y deja de mandar (A.3).
2. **Árbitro, retardo**: durante el retardo el tren sigue con la deceleración medida (filtrada, solo
   si frena), frene V3 o no. Solo el retardo cambia (`tiempo_muerto + tau` suelto, `tau` frenando).
3. **Árbitro, plan y límite real**: cada objetivo da dos deceleraciones. La del **plan** (`v_obj`
   antes del margen) decide cuándo y cuánto frenar; la del **límite real** (`v_obj + holgura` en el
   punto, sin margen; `Objetivo.holgura_ms`, el cartel pone su margen de 0,447 m/s) decide la
   `emergencia`. Si solo se rompe el plan, `frenar` con lo que pida el límite real, como mínimo la
   de confort.
4. **Árbitro, suelo**: la distancia útil no baja de 1 m mientras no se ha llegado (`D_MIN_M`); `inf`
   solo pasado el objetivo. Por debajo de 2 m/s (`V_ARRASTRE_MS`), no llegar es `frenar` al máximo,
   no `emergencia`.
5. **Zona**: por encima de `límite + margen`, volver **al límite** con la deceleración de confort
   (la distancia lleva sumado el retardo). Fuera `frenado.horizonte_zona_s`.
   **Enmienda (2026-12-08):** pide la deceleración (`Objetivo.a_ms2`), no un punto: la distancia con el
   retardo hacía alternar la palanca en cada ciclo (sesión `224017Z`). Ya frenando, sigue hasta el
   límite (`Objetivo.mantener`).
6. **Cartel (enmienda, 2026-12-08, aprobada por el usuario):** con el tren ya al límite del cartel o por
   debajo, el objetivo es `mantener`: no empieza una frenada. Al soltar, el freno aún quita ~1 mph y V3
   volvía a apretar sin necesidad (8 carteles en 4 sesiones).

INFERENCE: los valores (`D_MIN_M`, `V_ARRASTRE_MS`, el modelo de conductor y su tracción) salen del
simulador; se confirman en el juego (Fase 5).

## Consecuencias

- Simulador (M3A): **144/144 paradas a ±2 m** (error de −1,5 a +1,6 m), **0 carteles pasados** en
  46 episodios, lo más por encima del límite **+0,33 m/s** (V2: +0,41), deceleración máxima
  **0,78 m/s²** (V2: 1,62, con 56 s sobre el máximo de servicio), **0 emergencias** (V2: 5).
- Más fácil: los episodios y la batería son tests (`trenes/m3a_mnr/tests/`, `tests/test_simulador.py`);
  cualquier cambio en el núcleo se mide en 15 s.
- Más difícil: el simulador es tan bueno como `fisica.json` y el modelo de conductor. El ACSES no
  está simulado (solo su aproximación: no pasar del límite + 1 mph).
- Al soltar, el mod seguía reaplicando la última orden si el jugador movía la palanca (hasta 5
  veces, § 7.2). Resuelto con la orden «suelto» del contrato 3.1 (2026-12-06, build `20261206m2d`).
