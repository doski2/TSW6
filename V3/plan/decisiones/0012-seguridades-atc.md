# 0012 — Seguridades: dato directo del sistema, frenar por el ATC y ceder

- **Estado:** Aceptada (2026-12-07, usuario: «de acuerdo en todo»)
- **Fecha:** 2026-12-07
- **Pregunta de origen:** [SESIONES 2026-12-06 (11)](../SESIONES.md): debatir las seguridades antes de
  tocar código
- **Revisa:** [0005](0005-organizacion-tras-fase-l.md) I.5 (cómo se detecta el ACSES)

## Contexto

- FACT (sesión `224017Z`): el componente `BP_NYH_MNR_M3A_ACSES_ATC_V5` se lee entero desde el mod.
- FACT: el ATC cambia la velocidad que permite (`ATC_MAS_mps`) al pasar una señal, también con el HUD en
  vía libre. Da exceso a +1 mph y lo quita a −1 mph. Con exceso, frena a los 8–9 s y suelta al corregirlo
  y reconocer.
- FACT: cortar tracción o reconocer, sin frenar, no evitó la frenada.
- FACT: deducir la frenada de `BrakePos` = −4 fallaba: el dato llega un ciclo más tarde que la palanca. Dos
  veces V3 venía del fondo, creyó que frenaba el ACSES, cedió y **dejó su palanca en 0,37**: el tren bajó
  de 44 a 28 mph y de 60 a 45.

## Decisión

1. **Detectar** con `bIsTemporaryBrakingEnforced` (`cabina_frena`), el mismo para ATC y ACSES. La regla de
   `BrakePos` queda de `respaldo`, solo si el dato no llega.
2. **Frenar por el ATC** (`politicas/atc.py`), aparte del cartel y la zona: con exceso, baja a 2 mph menos
   de lo que pide dentro del plazo y suelta al corregirse. Si el andén o el cartel piden más, ganan ellos.
   El reconocimiento lo pulsa el jugador.
   **Enmienda (2026-12-09, usuario; L.1):** sin exceso, V3 **mantiene** la velocidad de la cabina como la zona
   el cartel: a +0,5 mph frena con la de confort hasta el límite, antes del aviso (+1 mph).
3. **Cuando frena el sistema, V3 no manda nada.** Al soltar, si la palanca sigue donde la dejó V3 y el tren
   anda, V3 quita su freno; si la movió el jugador, es suya.

Aplazado: señal en rojo (después, en [0014](0014-semaforo-en-rojo.md)), ruedas bloqueadas, ACSES y hombre muerto.

## Consecuencias

- `Objetivo.a_ms2`: una política puede pedir una deceleración sin punto donde llegar.
- En llano, en el simulador, V3 corrige a tiempo una bajada de hasta 12–13 mph; más, salta igual.
- INFERENCE: basta con corregir el exceso dentro del plazo y reconocer. Solo hay un caso (00:07, de 31 a 30).
- UNKNOWN: si el dato directo cubre también una penalización «permanente» (no se ha visto ninguna).
