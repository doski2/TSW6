# 0015 — Un programa aparte acelera y frena solo para medir un tren

- **Estado:** Aceptada (usuario: sí, 2026-12-20). **Probada en el juego (2026-12-20 a 23); faltan F8 y el vigilante.**
- **Fecha:** 2026-12-20
- **Pregunta de origen:** idea del usuario: tener en TSW6 el `Medir_Tren.bat` de TSC (Nexus V5, su ADR 0011)
- **Investigaciones relacionadas:** [R-14](../investigaciones/R-14-datos-para-frenar.md), [0006](0006-freno-m3a-tras-lab-20261120a.md)

## Contexto

- **FACT:** medir un tren a mano cuesta varios viajes: hacen falta frenadas enteras con la palanca quieta y ratos en neutro. A la M3A aún
  le faltan más sueltas, la cuesta y repeticiones; a la M7A, todo.
- **FACT:** V3 no da tracción (A.3), y el mod lo garantiza: rechaza lo que se salga del rango de `config.mandos`.
- **FACT:** si Python se cae, la palanca se queda como está (H.7). Frenando no importa; con tracción, el tren seguiría acelerando.
- **UNKNOWN:** el juego no dice dónde acaba la vía.

## Decisión

**Un programa aparte**, `herramientas.medir_tren` (`Medir_Tren.bat`), que solo mide. Es el único de V3 que da tracción: `iniciar_v3.bat`
sigue sin poder darla, y la A.3 no cambia.

Cada prueba: acelerar, 12 s en neutro, frenar hasta 0 con una posición fija y esperar parado. Cada posición de freno se prueba a 20 mph, a
40 mph y a lo que deje el límite; en dos, se suelta a mitad para medir lo que tarda el freno en irse. Salta lo ya medido con la misma
formación. Al acabar **propone** los números; en `trenes/` no escribe: decide el usuario.

**Cuidados:**

1. **Vigilante en el mod (contrato 3.4):** con 2 s sin noticias del programa, el mod pone el freno máximo. La config que permite tracción
   lo lleva siempre, y con un mod anterior el programa se niega a empezar.
2. Solo acelera si, con el 70 % de lo que sabe que frena y la cuesta contada como bajada, cumple los carteles, para 60 m antes de un
   rojo y 200 m antes del final de los km que da el usuario.
3. Empieza despacio y con el freno máximo de servicio, que es el que usará si algo va mal. La emergencia, nunca.
4. F8 o Ctrl+C: frena hasta parar y acaba. Si el jugador mueve la palanca, el tren es suyo.
5. No sale si, parado y con el freno puesto, el cilindro sigue sin aire. Si en marcha el freno máximo no frena: «¡FRENA TÚ!» y pitido.
6. Si el tren frena solo, para y acaba. El Acknowledge, el hombre muerto y las puertas son del jugador; cuando el tren lo pide, pita.
7. Ni este programa ni `iniciar_v3` arrancan si ya hay otro mandando.

**Solo vale** para trenes con la tracción y el freno en la misma palanca y freno de la familia `curva` (M3A; la M7A cuando tenga ficha). Con
los demás, lo dice y no empieza.

## Consecuencias

- Hay que reinstalar el puente una vez (build `20261220m2h`). Con `iniciar_v3.bat`, el mod se comporta como antes.
- Simulador: hace las 15 pruebas en unos 20 min de juego y saca la curva que lleva dentro el simulador con un error de menos del 2 %. Con trenes que frenan un 25 %
  menos, cuestas de −1,2 % a +1 %, límites que bajan y rojos, nunca pasa del límite, de un rojo ni de los km.
- En 8 km caben unas 11; al abrirlo otra vez, sigue con las que faltan.
- Si el juego tarda en ver que el jugador ha movido la palanca, el mod puede reescribirla una vez: si queda en tracción, el programa avisa.
- Después: el modo **probar**, que recorre la ruta frenando V3 y apunta qué está comprobado y qué no ([0016](0016-probar-la-ruta-con-v3-frenando.md)).

**En el juego** (FACT, 12 sesiones de `logs/medir/` del 2026-12-20 al 23: 3 con la M3A, 8 con la M7A y 1 con la 323 en TSW 7):

- De ahí salen las fichas de la M7A y de la 323. A la M3A no le quedan pruebas; a la 323 le falta la −0,6 con 6 coches.
- **Palanca movida con tracción:** el tren pasa al jugador (M7A, dos veces).
- **Sin ver:** F8 con tracción y el vigilante del mod.
