# 0007 — Pensar en grande: muchos trenes, rutas y configuración por capas

- **Estado:** Aceptada (2026-12-05)
- **Fecha:** 2026-12-05
- **Pregunta de origen:** [PREGUNTAS § J.1](../PREGUNTAS.md#j1-pensar-en-grande), A.4, B.1, D.4, D.5
- **Investigaciones relacionadas:** R-05, R-14
- **Revisa:** [0003](0003-estructura-por-tren-y-familia.md) (añade las rutas y la configuración por
  capas; no la sustituye)

## Contexto

Comentario del usuario al cerrar la Fase 0 (2026-12-05):

> Pensar a largo plazo: muchos trenes, rutas y distintas configuraciones de cada uno. Algo que
> podamos modificar y adaptar a lo que necesites, algo que podamos ver claro y preciso: datos, algún
> gráfico puntual. Pensar en grande.

Y en las respuestas de la misma sesión:

- A.3 se mantiene: **la v1 solo frena**. Lo grande es la base, no la v1.
- A.4: **uso personal**. No hace falta instalador ni soporte para otros.
- Configuración: **en ficheros por capas, y el panel la muestra y deja cambiar lo habitual**.
- D.4: panel web local.

Datos:

- FACT: la 0003 ya separa el tren (datos) del código (familias). No tiene sitio para lo que depende
  de la **ruta**: estaciones y andenes, sistemas de seguridad de la línea (el ACSES es de la línea,
  no del tren), límites o márgenes propios.
- FACT: una misma M3A cambia de formación (6 u 8 coches, 330–470 t) y eso cambia la frenada
  (R-14). La configuración del tren no basta: hace falta una capa de formación.
- FACT: el lab ya tiene un panel web local (`herramientas/lab_panel.py` + `panel_lab.html`) que el
  usuario usa para ver las capturas.

## Opciones consideradas

1. **Configuración solo por tren** (0003 tal cual). Es sencillo, pero lo de cada ruta acaba copiado
   en cada tren, o con `if` por ruta en el código.
2. **Capas (elegida).** Cada valor se busca de lo más concreto a lo más general y gana el primero
   que lo tenga. Los ficheros son la fuente; el panel lee y escribe en ellos.
3. **Todo desde el panel, con una base de datos.** Es cómodo, pero no se puede revisar en git ni
   probar sin el panel.

## Decisión

**Aceptada (2026-12-05): opción 2.**

1. **Capas de configuración**, de la más concreta a la más general:

   ```text
   servicio (sesión) → formación → tren → ruta → usuario → valores por defecto del núcleo
   ```

   - **usuario**: `config/usuario.toml` (D.5: TOML). Márgenes y preferencias propias.
   - **ruta**: `rutas/<id>/ruta.json` (nuevo): sistemas de seguridad de la línea, ajustes por
     estación o andén, notas.
   - **tren**: `trenes/<id>/` como en la 0003 (`tren.json`, `fisica.json`, `campos.json`).
   - **formación**: dentro del tren, `trenes/<id>/formaciones.json` (p. ej. 6 y 8 coches), solo lo
     que cambia (masa, longitud, factores de freno).
   - **servicio**: lo que se sabe al empezar la sesión (servicio, formación real que da el juego).
     No se guarda a mano.
   - Todo el JSON tiene **esquema versionado** y se valida al cargar (B.4, D.5). Un valor desconocido
     o fuera de rango es un error con mensaje claro, no un valor por defecto silencioso.
   - El núcleo recibe la **configuración ya resuelta** y sabe de qué capa salió cada valor (para
     mostrarlo en el panel y en los logs).
2. **Rutas como carpeta, igual que los trenes:** `rutas/<id>/` con `ruta.json`, `NOTAS.md` e
   `investigacion/`. Sin lógica de conducción (regla 1 de la 0003). Lo que hoy está en `tren.json`
   y es de la línea (p. ej. la detección del ACSES de la 0005 I.5) se queda en el tren mientras haya
   una sola ruta; pasa a la ruta cuando haya una segunda que lo comparta o no lo tenga.
3. **Panel web local (D.4)** servido por el propio proceso, a partir del panel del lab:
   - Datos **claros y precisos**: valores con unidades, de dónde sale cada uno (capa o campo del
     juego) y qué decide el agente y por qué.
   - **Gráficos puntuales**, no un tablero lleno: la frenada (velocidad, objetivo y deceleración
     frente a distancia), la parada (dónde quedó frente al punto) y la comparación entre sesiones.
   - **Configuración**: muestra la resuelta, con su capa, y deja cambiar los valores habituales
     (márgenes, preferencias, ajustes de un andén). Lo avanzado se edita en el fichero. El panel
     escribe en el fichero de la capa que toca; nunca guarda aparte.
4. **Escala sin compromiso de publicar (A.4):** no hay instalador ni soporte multiusuario. Lo que sí
   se exige desde el principio es lo que hace falta para crecer: un tren o una ruta nuevos son
   carpetas de datos, con sus tests, sin tocar `core/` (regla 3 del plan).

## Consecuencias

- Más fácil: un tren nuevo o una ruta nueva son datos; ver por qué el agente hizo algo (valor + capa
  + motivo) sin abrir el código; ajustar un andén concreto sin tocar el tren.
- Más difícil: resolver capas añade una pieza más (cargar, validar, fusionar) que tiene que tener
  tests propios; el esquema de cada fichero hay que mantenerlo.
- A revisar en la Fase 1: el árbol exacto en `docs/estructura.md` (dónde va `config/`, si `rutas/`
  va junto a `trenes/`), el esquema de `ruta.json` y `formaciones.json`, y qué valores se pueden
  cambiar desde el panel.
