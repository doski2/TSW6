# Plan de mantenimiento de V3

**Estado:** propuesta (2026-12-05), a aprobar. Amplía la sección «Mantenimiento a largo plazo» de
[PLAN_DE_TRABAJO](../plan/PLAN_DE_TRABAJO.md), que queda como resumen y enlaza aquí.

**Para qué sirve:** V3 es de uso personal (A.4), pero va a durar años y a crecer con muchos trenes y
rutas (0007). Además, el juego y UE4SS cambian sin avisar. Este plan dice qué se revisa, cuándo y
con qué herramienta, para que el proyecto no se degrade entre sesiones ni tras una actualización.

---

## 1. Principios

1. **Lo que no se comprueba solo, se rompe.** Toda regla de abajo que se pueda automatizar va a la CI
   o a una herramienta de `autopiloto.herramientas`. Las que no se pueden, van a una lista con fecha.
2. **El núcleo es lo caro de cambiar.** `nucleo/` no depende de ningún tren ni ruta. Si un tren
   nuevo lo necesita, primero se discute la abstracción y se escribe un ADR.
3. **Los datos tienen dueño y fecha.** Cada fichero medido (física, curvas, techo, línea base) dice
   de qué log o lab sale y cuándo se midió.
4. **Las decisiones quedan escritas.** Las de comportamiento van a un ADR; las dudas, a PREGUNTAS; lo
   hecho en cada sesión, a SESIONES.

## 2. En cada cambio (automático: CI)

`.github/workflows/v3.yml`; en local, los comandos del README.

| Comprobación                        | Herramienta                      | Falla si…                              |
| ----------------------------------- | -------------------------------- | -------------------------------------- |
| Estilo y formato                    | `ruff check`, `ruff format`      | cualquier aviso                        |
| Tipos                               | `pyright -p pyproject.toml`      | cualquier error (modo estricto)        |
| Capas                               | `lint-imports` (5 contratos)     | una capa importa lo que no debe        |
| Tests unitarios                     | `pytest` (`tests/`)              | cualquier fallo                        |
| Tests por tren                      | `pytest` (`trenes/*/tests/`)     | un episodio o fixture no cumple        |
| Mod Lua                             | `busted`                         | cualquier fallo                        |

Reglas que acompañan a la CI:

- **Toda regla de conducción tiene test.** Si cambia el comportamiento, también hay un ADR (o una
  línea en uno existente) que diga por qué.
- **Ningún test se borra ni se relaja para que pase.** Si un episodio de V2 deja de ser un buen
  ejemplo (por ejemplo, V2 se equivocaba), se mueve a una lista de excepciones con su motivo, no se
  borra.
- **Desde la Fase 3, los episodios son test de V3:** V3 debe igualar o mejorar a V2 en cada episodio
  (0008).

## 3. En cada sesión (manual, corto)

1. Leer la entrada más reciente de [SESIONES](../plan/SESIONES.md), el principio de PLAN_DE_TRABAJO y
   las preguntas abiertas.
2. Trabajar en una rama (`v3/...`) y hacer commits pequeños, cada uno con la CI en verde en local.
3. Al cerrar, escribir en SESIONES: qué se hizo, qué se decidió y por dónde se sigue.

## 4. Cuando el juego o UE4SS se actualizan

Es el riesgo principal: un parche puede cambiar nombres de propiedades, el HUD o la física sin
avisar. Lista, por este orden:

1. **Anotar versiones** (juego, UE4SS) en `trenes/<tren>/NOTAS.md` y en SESIONES.
2. **Saludo y catálogo:** arrancar el mod y comparar el `catalogo.json` nuevo con el último guardado.
   Un campo que falta o cambia de tipo se arregla en `campos.json`, no en el núcleo.
3. **Lab corto** con cada tren activo (hoy, la M3A): una frenada a cada escalón y una parada en
   andén. Comparar con `fisica.json`. Si la deceleración cambia más de un 10 %, se vuelve a medir y
   se revisa el techo (0006).
4. **Una sesión real vigilada** antes de volver a confiar en V3.
5. Si el contrato del mod cambia, se sube su versión (contrato-mod.md). Python rechaza con un mensaje
   claro una versión que no conoce.

## 5. Al añadir un tren o una ruta

Lista mínima para un tren nuevo:

- [ ] Carpeta `trenes/<id>/` con `campos.json`, `fisica.json` y `NOTAS.md`.
- [ ] Entrada en `trenes/indice.txt`.
- [ ] Lab de freno (curva, techo y retardo) antes de que V3 lo conduzca.
- [ ] Si hay logs de V2 con ese tren: línea base (`herramientas.linea_base`) y episodios
      (`herramientas.episodios`).
- [ ] Ningún cambio en `nucleo/`; si hace falta, se para y se escribe un ADR.

Para una ruta nueva, lo mismo en `rutas/<id>/` (0007, estructura.md), con su `ruta.json` y lo que
R-15 decida para reconocerla.

## 6. Datos, fixtures y tamaño del repositorio

| Qué                                | Dónde                                 | Regla                                             |
| ---------------------------------- | ------------------------------------- | ------------------------------------------------- |
| Logs completos de V2 (474 MB hoy)  | `logs/v2/` (fuera de git)             | no se suben; copia de seguridad aparte            |
| Episodios (5,1 MB, M3A)            | `trenes/<tren>/tests/episodios_v2/`   | en git; techo orientativo de **20 MB por tren**   |
| Línea base                         | `trenes/<tren>/linea_base_v2.json`    | se regenera solo con logs nuevos de V2            |
| Capturas de lab                    | `trenes/<tren>/lab/`                  | en git solo las que respaldan un dato usado       |

- Los episodios y la línea base **se regeneran con las herramientas, nunca a mano**. Si hay que
  regenerarlos, se hace en un commit aparte que diga por qué.
- Cuando V2 deje de usarse, la línea base y los episodios se congelan: pasan a ser la referencia
  histórica y no se regeneran más.

## 7. Dependencias y entorno

- **Python:** 3.12 y 3.13 en la CI. Una versión nueva de Python se añade a la matriz antes de usarla
  en local.
- **Herramientas de desarrollo:** hoy solo tienen versión mínima (`>=`). Se propone fijarlas
  (pregunta M2) para que una actualización de ruff o pyright no rompa la CI sin cambios en el código.
- **Entorno local:** `V3\.venv` con el Python de `uv`. **El Python 3.13 del sistema está roto**
  (`Lib\json\__init__.py` recortado), así que no se usa para V3 hasta que se repare.
- **UE4SS y Lua:** la versión de UE4SS con la que se probó cada lab queda anotada (§ 4.1).

## 8. Deuda técnica e ideas

- La **deuda** (atajos que se dejan a sabiendas) se apunta en `plan/deuda.md` (pregunta M3), con
  fecha, motivo y qué la desbloquea. Si es pequeña, basta un `# DEUDA:` en el código, que la revisión
  trimestral busca con grep.
- Las **ideas** siguen en `plan/ideas/`. No son compromisos.

## 9. Revisión periódica

Una vez por trimestre, o al cerrar cada fase si llega antes (pregunta M4). Unos 30 minutos:

1. Repasar la deuda y los `# DEUDA:`: ¿algo ya se puede pagar?
2. Repasar las ideas: ¿alguna pasa al plan?
3. Actualizar las dependencias en una rama, con la CI en verde.
4. Comprobar que la versión del juego y de UE4SS coincide con lo anotado (§ 4).
5. Comprobar el tamaño de los fixtures (§ 6).
6. Revisar los ADR en `Propuesta` que lleven más de un trimestre: aceptar, rechazar o cerrar.
7. Escribir una línea en SESIONES con el resultado.

## 10. Preguntas para aprobar

- **M1.** ¿Se acepta este documento como el plan de mantenimiento, con PLAN_DE_TRABAJO solo como
  resumen? *Recomendado: sí.*
- **M2.** ¿Fijar las versiones de las herramientas de desarrollo con un `uv.lock`, que se actualiza
  en la revisión trimestral? *Recomendado: sí; `uv` ya está instalado y es lo que creó el `.venv`.*
- **M3.** ¿Llevar la deuda en `plan/deuda.md` además de los `# DEUDA:` del código? *Recomendado:
  sí.*
- **M4.** ¿Revisar cada trimestre o al cerrar cada fase, lo que llegue antes? *Recomendado: al
  cerrar cada fase mientras dure el desarrollo, y cada trimestre después.*
- **M5.** ¿Pongo un techo de 20 MB de fixtures por tren, que la CI compruebe y que avise al pasarlo?
  *Recomendado: sí, como aviso y no como fallo.*
