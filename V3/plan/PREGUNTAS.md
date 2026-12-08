# Preguntas para el debate

Aquí solo están las **abiertas**. Cada una tiene un identificador para citarla; al cerrarla, la
decisión va a un ADR y la pregunta se archiva en [preguntas/](preguntas/):

| Secciones | Tema | Dónde |
| --- | --- | --- |
| A–G | Producto, trenes, datos, arquitectura, física, calidad, forma de trabajar | [a-g.md](preguntas/a-g.md) |
| H–K | Mod Lua, organización tras la Fase L, cierre de la Fase 0, oráculo | [h-k.md](preguntas/h-k.md) |

De las archivadas solo sigue sin respuesta G.1 (tiempo disponible); no bloquea nada.

---

## L. Seguridades

### L.1 ¿Debe V3 mantenerse bajo la velocidad del ATC, o solo frenar cuando avisa?

Sale de la nota del usuario en `docs/NOTAS.txt` («frenada en bajada o continua»). La zona mantiene el
límite del **cartel**. Con el ATC por debajo del cartel, V3 solo frena al sonar el aviso (0012): lo
corrige, el tren vuelve a coger velocidad, y vuelve a sonar.

- FACT (`224017Z`): el ATC pedía menos que el cartel el 10 % del tiempo en marcha; 3 avisos.
- FACT (simulador, conductor que acelera hacia el cartel, 5 min): 41–54 avisos, sin que llegue a frenar
  el sistema. Es lo peor: un jugador que respeta la cabina no acelera así.
- Opciones: (1) dejarlo como está · (2) que V3 mantenga también la velocidad del ATC, con una política
  aparte del cartel y del ACSES.
- *Recomendación:* probar antes el ATC en el juego; si en bajada el aviso se repite, la 2.
- ✅ **Respondida (2026-12-09):** la 2 ([0012](decisiones/0012-seguridades-atc.md), enmienda). Por probar en el juego.

### L.2 Lo aplazado de [0012](decisiones/0012-seguridades-atc.md)

Ruedas bloqueadas, señal en rojo, ACSES y hombre muerto.
