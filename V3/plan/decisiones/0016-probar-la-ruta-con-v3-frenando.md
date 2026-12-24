# 0016 — Probar la ruta: el programa acelera y V3 frena

- **Estado:** Propuesta (usuario: sí a que acelere el programa, 2026-12-20). **Probada en el juego (2026-12-20 a 23); falta el rojo y F8.**
- **Fecha:** 2026-12-20
- **Pregunta de origen:** [0015](0015-medir-un-tren-conduciendo-solo.md), § Consecuencias: «un modo probar, que recorra la ruta frenando V3 y
  apunte qué está comprobado y qué no»
- **Amplía:** [0015](0015-medir-un-tren-conduciendo-solo.md) (la tracción sigue fuera de `iniciar_v3.bat`)

## Contexto

- **FACT:** lo pendiente con juego se prueba a mano y a ratos: cada caso (un andén, dos carteles que bajan, el ATC, una bajada, nieve) sale
  cuando sale, y hay que acordarse de mirarlo en los logs. A 2026-12-20, `SESIONES.md` lleva una lista larga de «sin probar».
- **FACT:** `Medir_Tren.bat` ya acelera solo con cuidados que funcionan en el juego (dos sesiones, 14 frenadas, nunca pasó del límite). El
  vigilante del mod aún no se ha visto actuar.
- **FACT:** el simulador ya conduce así: un conductor acelera hasta el límite y V3 frena (`simulador.bucle`).
- **FACT:** V3 no para ante un rojo hasta probarlo (`frenado.para_en_rojo = false`, 0014).

## Decisión

**`Probar_Tren.bat`** (`herramientas.probar_tren`), aparte de `iniciar_v3.bat` y de `Medir_Tren.bat`. Usa las mismas protecciones que medir
(el `Medidor`: vigilante, F8, palanca movida, despedida con el freno puesto) con otro conductor:

1. **Si V3 frena, manda V3.** El núcleo entero (ficha de su formación incluida) decide en cada ciclo; su orden va al mod tal cual.
2. **Si V3 no frena, acelera el programa** hasta el límite vigente (o el del ATC si es más bajo) menos 1,5 mph, sin pasar de `--vmax`, y ahí
   deja rodar. No mira el cartel siguiente para levantar el pie antes: lo peor para V3, como en el simulador.
3. **Solo acelera si hay sitio** para lo que no frena V3 (un rojo, el final de los km): a la deceleración de confort, llega.
4. **Red de seguridad**: si ni con el freno máximo de servicio (al 70 % de lo medido) llega a lo de delante, para con él y acaba: V3 ha
   frenado tarde, y eso es un fallo que hay que mirar.
5. **Rojo**: mientras `para_en_rojo` siga apagado, para el programa con el freno máximo, 60 m antes. Como cuenta con el 70 % del freno,
   suele parar antes: entonces se acerca despacio (5 o 2 mph) y vuelve a parar. Espera hasta 5 min a que se abra.
6. **Andén**: frena V3. Parado, el programa sujeta el tren con el freno máximo. Las puertas son del jugador; sale cuando V3 suelta (embarque
   hecho), las puertas están cerradas y han pasado 3 s.
7. **Km**: el jugador dice cuántos hay libres; 200 m antes del final para y acaba.
8. Todo lo demás, como en medir: si el tren frena solo, va hacia atrás, no arranca o el freno máximo no frena, para y acaba.

**Lo comprobado y lo pendiente:** al acabar, y con `--ver`, una lista de casos con su resultado, sacada de **todos** los logs del tren (los
de V3 mandando y los de probar). Un caso está comprobado si ha pasado con V3 al mando y salió bien; con fallo, si salió mal; si no, pendiente:

| Caso | Bien si |
| --- | --- |
| Parada en andén | a ±2 m del punto (A.5) |
| Cartel que baja | no pasa de 1 mph sobre el nuevo límite |
| Dos carteles seguidos que bajan | los dos bien, con menos de 90 s entre uno y otro |
| Frenada desde más de 50 mph | la parada o el cartel, bien |
| ATC: mantener lo que pide la cabina | no pasa de 1 mph por encima |
| ATC: la cabina baja de golpe | en el plazo del tren (M3A: 8 s), a menos de 1 mph por encima |
| Bajada de más del 1 % | frenando, sin pasar de 1 mph sobre el límite |
| Lluvia o nieve | una parada en andén, bien |
| V3 para ante un rojo | entre 0 y 40 m del semáforo (la M7A para a 35) |
| Probar: el programa para ante un rojo y sigue | lo dice el registro de probar |
| F8, palanca movida, vigilante | lo dice el registro de medir o probar |

Los logs de probar van a `trenes/<tren>/logs/probar/`, con el mismo formato que los de V3: el informe y el replay sirven igual.

## Opciones consideradas

1. **Acelera el jugador y el programa solo lleva la lista.** Sin riesgo nuevo, pero los casos siguen saliendo cuando salen.
2. **Acelera el programa (elegida por el usuario).** Recorre la ruta solo y lleva el tren a los casos a la velocidad del límite.
3. **Solo la lista con los logs viejos.** Se hace igual (es el `--ver`), pero no prueba nada nuevo.

## Consecuencias

- **Simulador** (`Probar_Tren.bat --simular m3a_mnr`, 10 km en ~1 min de PC): sale, frena dos carteles seguidos (60 → 45 → 30), mantiene lo
  que pide el ATC, se acerca a un rojo hasta ~70 m y sigue al abrirse, para en el andén, sale con las puertas cerradas y para antes del final
  de los km. Con V3 sin frenar, la red de seguridad para el tren y acaba. El replay de su log sale igual.
- La lista con los logs de la M3A a 2026-12-20: 5 de 13 bien; el «corregir» del ATC sale mal dos veces el 2026-12-08 (la cabina bajó
  de 45 a 30 mph y ni con el máximo daba en 8 s).

**En el juego** (FACT, 17 sesiones de `logs/probar/` del 2026-12-20 al 23: 6 con la M3A, 10 con la M7A y 1 con la 323 en TSW 7):

- 14 paradas en andén, todas entre 0,2 y 0,7 m antes del punto. Espera a las puertas y sale solo. Cinco sesiones acabaron por llegar al
  final de los km, como estaba previsto.
- **La red saltó una vez** (M7A, `20261221T222729Z`): V3 frenó tarde ante un cartel de 60 porque el motor seguía empujando. De ahí salió el
  [0017](0017-contar-el-corte-del-motor.md).
- **Palanca movida con tracción:** el tren pasa al jugador (M3A y M7A).
- **Con la 323**, paró al ver que el tren frenaba solo: era el AWS sin reconocer.
- **La M7A no arrancaba** recién cargado el escenario: ahora pasa antes por neutro (por probar en el juego).
- **Sin ver:** el programa parando ante un rojo, F8 con tracción y el vigilante del mod.

- `iniciar_v3.bat` no cambia: sigue sin dar tracción. Un tercer programa con tracción, con los mismos cuidados que el segundo.
- El conductor de medir y el de probar comparten el `Medidor`: lo que se arregle en uno vale para los dos.
- Hay que probar en el juego antes el vigilante (0015, pruebas de seguridad).
- La lista de casos sirve también para las sesiones normales de V3: dice qué falta sin repasar `SESIONES.md` a mano.
