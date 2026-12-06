# 0011 — El jugador toma la palanca: el mod dice `antes` y V3 cede la frenada

- **Estado:** Aceptada (2026-12-06)
- **Fecha:** 2026-12-06
- **Pregunta de origen:** Fase 5, paso 4 («si el jugador mueve la palanca, el agente cede»),
  [SESIONES 2026-12-06 (3)](../SESIONES.md)
- **Revisa:** [contrato-mod.md](../../docs/contrato-mod.md) § 2 y § 7.3 (contrato 3.2);
  [0009](0009-el-mod-cruza-las-muescas.md) § Consecuencias (el mod devolvía la palanca)

## Contexto

FACT (`mods/TSW6Bridge/Scripts/puente.lua`, build `20261206m2d`): en cada ciclo el mod atiende la
orden (escribe si el `id` es nuevo, o reaplica) y **después** lee los mandos. Mientras V3 frena,
manda una orden nueva casi en cada ciclo (ritmo de la palanca): si el jugador mueve la palanca con
el teclado entre dos ciclos, el mod la sobrescribe antes de leerla y Python no ve nunca el
movimiento. Solo se vería con la orden ya quieta y confirmada.

## Opciones consideradas

1. **Contrato 3.2: el mod dice `antes` (elegida).** Al empezar el ciclo, antes de escribir nada,
   el mod lee los mandos de la config y lo pone en `ciclo.orden.ejes.<eje>.antes`. Python compara
   con lo leído al final del ciclo anterior. El mod sigue sin decidir.
2. **Solo Python:** sin tocar el mod; se detecta solo si la palanca acaba lejos de una orden ya
   confirmada. Con teclado, mientras V3 frena, casi nunca.

Cuándo vuelve V3: (a) al acabar la frenada que el jugador tomó; (b) tras unos segundos con la
palanca quieta, aunque sea a media frenada; (c) nunca en la sesión (como F8).

## Decisión

**Aceptada (2026-12-06, usuario): opción 1 y volver «al acabar la frenada» (a).**

- **Detectar** (`nucleo/jugador.py`): mientras V3 lleva la palanca (hay ejes pedidos), si `antes`
  se aleja más de 0,01 de lo leído al final del ciclo anterior, y no es la palanca terminando la
  orden de V3 (hacia lo pedido este ciclo o el anterior, sin pasarse), la ha movido otro.
- **Ceder**: la decisión pasa a `ceder` (el mando suelta con la orden «suelto»; deja de reaplicar)
  mientras siga el objetivo que ganaba al tomarla (misma política y velocidad objetivo) y pida algo
  o retenga. Pasado el cartel, por debajo de su velocidad o tras el embarque, V3 vuelve. El
  siguiente cartel o andén ya es de V3. Si no había objetivo, vuelve cuando no hay que frenar.
- Al volver, el mando parte de lo que se lee, no de su última orden (`ceder` olvida la posición).
- No es F8: el agente sigue mandando; solo el núcleo cede esa frenada. Traza `jugador` y evento
  `jugador` (`toma`/`devuelve`) en el log de conducción.

## Consecuencias

- Build del puente `20261206m2e`, contrato 3.2 (MENOR: Python 3.2 lee un mod 3.1 sin `antes` y
  simplemente no detecta). **Por probar en el juego.**
- Entre que el jugador mueve la palanca y el «suelto» pasan uno o dos ciclos: el mod puede
  sobrescribirla una vez (0,1–0,2 s). En el simulador, con un jugador que insiste, V3 cede en
  2 ciclos y no vuelve a tocarla hasta acabar la parada.
- INFERENCE: la tolerancia 0,01 y la regla «hacia lo pedido» salen del simulador y de lo medido con
  el puente (la palanca salta en ~0,1 s). Si otro sistema mueve la palanca (¿la emergencia?), se
  tomará por el jugador: con juego, mirarlo.
