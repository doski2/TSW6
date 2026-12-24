# Estructura de V3

- **Estado:** **aprobado** por el usuario (2026-12-05). Fase 1, primer documento. Dudas E1–E5
  contestadas el mismo día.
- **Fecha:** 2026-12-05
- **Sale de:** [0003](../plan/decisiones/0003-estructura-por-tren-y-familia.md) (carpeta por tren y
  familias), [0005](../plan/decisiones/0005-organizacion-tras-fase-l.md) (curva de mando,
  `campos.json`), [0006](../plan/decisiones/0006-freno-m3a-tras-lab-20261120a.md) y
  [0007](../plan/decisiones/0007-pensar-en-grande-trenes-rutas-configuracion.md) (rutas y
  configuración por capas).

Qué carpetas tiene V3, qué puede ir en cada una y cómo se describe un tren, una ruta y la
configuración. Las dudas que salieron al escribirlo y sus respuestas están al final, en
[§ 9](#9-dudas-contestadas) (E1–E5).

---

## 1. Reglas

1. **Los trenes y las rutas son datos.** En `trenes/<id>/` y `rutas/<id>/` no hay lógica de
   conducción: solo datos, pruebas, logs y notas (0003, regla 1).
2. **El código vive una sola vez, en su familia.** Si un tren necesita un comportamiento nuevo, se
   añade a su familia (`mando/` o `servicio/`) y vale para todos los trenes de esa familia (0003,
   regla 2).
3. **Un tren o una ruta nuevos no cambian `nucleo/`.** Si hace falta, se discute la abstracción con
   ADR (plan, regla 3).
4. **Arreglar un tren no puede romper otro.** Los tests de todos los trenes corren en cada PR
   (0003, regla 3).
5. **Herramientas comunes**, con el tren y la ruta como parámetro. Una herramienta exclusiva de un
   tren es la excepción y lleva el motivo escrito (0003, regla 4).
6. **Los ficheros son la fuente de la configuración.** El panel solo lee (0007 §
   Enmienda).
7. **Todo fichero de datos tiene esquema y versión** y se valida al cargar. Un error de datos para
   con un mensaje claro; nunca se sustituye por un valor por defecto en silencio (0007).
8. **Identificadores en español** (E1): carpetas, claves JSON, módulos, funciones y tipos. Solo
   quedan en inglés los nombres que vienen del juego o de las librerías.
9. **Lo grande va fuera de git** (sesiones, logs, catálogos completos). A git van los resúmenes y
   los recortes que usan los tests (D.6c, F.3, H.12).

## 2. El árbol

Leyenda: **hoy** = ya existe · **falta** = previsto, sin crear.

```text
V3/
  README.md                 qué es y por dónde empezar                         hoy
  AGENTS.md                 instrucciones únicas para asistentes de IA (F.4)   falta
  pyproject.toml            paquete Python 3.12+, ruff, pyright, pytest        hoy
  docs/                     documentación definitiva                           hoy
    estructura.md           este documento
    contrato-mod.md         contrato 3.5 con el mod
    arquitectura.md         capas, flujo de un ciclo, tipos
    tren-nuevo.md           cómo se mete un tren
    mantenimiento.md        qué se revisa y cuándo
  plan/                     planificación: preguntas, ADR, investigaciones      hoy
  esquemas/                 JSON Schema de cada fichero de datos                hoy
  config/
    usuario.toml            preferencias del usuario (capa «usuario»), en git  hoy
  src/autopiloto/           el paquete Python (E6)                              hoy
    nucleo/                 bucle de etapas, árbitro, tipos; no sabe de trenes
    config/                 carga, valida y resuelve las capas de configuración
    politicas/              cartel, zona, andén, ATC, semáforo en rojo
    mando/curva/            «quiero −0,8 m/s²» → posición del mando (0005 I.1)
    servicio/cercanias/     perfil de servicio (aún vacío)
    adaptadores/            mod/ (IPC con TSW6Bridge), ficheros/ (logs, replay)
    agente/                 el agente en vivo: puente + config + núcleo + logs (`python -m autopiloto.agente`)
    panel/                  panel web local, solo lee (D.4)
    simulador/              tren simulado y batería de A.5
    medir/                  medir un tren y probar V3 en la ruta: lo único que da tracción (0015, 0016)
    montaje.py              une núcleo, políticas y familia de mando
    herramientas/           análisis y utilidades, con el tren como parámetro  hoy
  tests/                    tests del núcleo y del código común (pytest)       hoy
  mods/                     mods Lua de UE4SS                                   hoy
    shared/                 código común de los mods (JSON, nombres, texto)    hoy
    TSW6Lab/                laboratorio: catálogo y captura                    hoy
    TSW6Bridge/             el mod de producción: lee y aplica el freno         hoy
    tests/                  tests busted                                        hoy
  herramientas/             lab_instalar.ps1 (mods; E3), iniciar_v3.ps1        hoy
  iniciar_v3.bat            arranca V3: agente y panel                          hoy
  Medir_Tren.bat            mide un tren acelerando y frenando solo (0015)      hoy
  Probar_Tren.bat           prueba V3 en la ruta: acelera él, frena V3 (0016)   hoy
  trenes/
    indice.txt              prefijo de clase UE → id del tren                  hoy
    <id>/                   un tren (§ 3)                                       hoy (m3a_mnr)
  rutas/
    indice.txt              cómo se reconoce cada ruta → id (E2, R-15)          falta
    <id>/                   una ruta (§ 4)                                      hoy (gct_mnr)
```

Fuera de V3 y sin tocar: `V2/` (el oráculo, 0001), `tsw6/` (legacy) y `tsw_hud.db` (horarios, solo
lectura). El código de V3 no importa nada de `V2/` ni de `tsw6/`.

**Familias.** Solo se crea una familia cuando hay un tren que la usa (D.6d). Al empezar: `mando/curva/`
(M3A y 323) y `servicio/cercanias/`. Lo previsto para más adelante (`mando/independiente/`,
`servicio/mercancias/`…) no se crea vacío.

## 3. Carpeta de un tren: `trenes/<id>/`

Cómo se llena, fase a fase: [tren-nuevo.md](tren-nuevo.md).

El id es `snake_case` ASCII: `m3a_mnr`, `class_323`. `trenes/indice.txt` une el prefijo de la clase
UE con el id (ya existe y lo usa el lab).

| Fichero o carpeta | Qué es | Quién lo escribe | Git | Hoy |
| --- | --- | --- | --- | --- |
| `tren.json` | Identidad, familias, mandos, seguridad | A mano, desde el catálogo | sí | ✅ |
| `fisica.json` | Curva de freno, tiempos, deriva, máximos | A mano, con las herramientas | sí | ✅ |
| `campos.json` | Nombre genérico (de la lista común, `esquemas/campos.v1.json`) → nombre canónico | A mano, desde el catálogo | sí | ✅ |
| `muescas.json` | Muescas de cada palanca: zonas, puntos y bloqueos (0009). La carga comprueba con ellas la curva de `fisica.json` | `herramientas.muescas`, desde el catálogo | sí | ✅ |
| `formaciones.json` | Lo que cambia por formación (6 u 8 coches…) | A mano, con lo medido | sí | ✅ |
| `NOTAS.md` | Qué se sabe del tren y problemas conocidos | Claude y el usuario | sí | ✅ |
| `lab/` | Qué captura el lab en este tren (`captura.txt`, `candidatos.txt`) | A mano | sí | ✅ |
| `catalogo/` | Resumen del catálogo por versión del juego (0004) | Herramienta | sí | falta |
| `linea_base_v2.json` | Cómo lo hacía V2 (0008) | `herramientas.linea_base` | sí | ✅ |
| `tests/` | Episodios de sus logs y casos propios | Claude | sí | ✅ |
| `tests/fixtures/` | Recortes de logs para los tests | Herramienta | sí | ✅ |
| `investigacion/` | Sesiones del lab (catálogo completo y capturas) | El lab | *no* | ✅ |
| `logs/` | Sesiones reales del agente; en `medir/`, las de `Medir_Tren.bat` con sus números | El agente | *no* | ✅ |
| `herramientas/` | Solo si algo es exclusivo de este tren, con motivo | Claude | sí | no hace falta |

**`tren.json`** (esquema `tsw6-tren/1`), lo principal (el completo,
en `trenes/m3a_mnr/tren.json`):

```json
{
  "esquema": "tsw6-tren/1",
  "id": "m3a_mnr",
  "nombre": "M3A (Metro-North)",
  "clase_ue": "RVM_NYH_MNR_M3a",
  "familias": { "mando": "curva", "servicio": "cercanias" },
  "mandos": {
    "freno": { "control": "MasterController", "modo": "entrada", "neutro": 0.72, "fondo": 0.27 }
  },
  "seguridad": [
    { "sistema": "ATC/ACSES", "detectar": { "campo": "cabina_frena", "igual": true } }
  ],
  "atc": { "plazo_s": 8.0, "bajar_ms": 0.894 },
  "parada": { "centro_a_cabeza_m": 12.75 },
  "puertas": { "lado": { "1": "izquierda", "2": "derecha" } }
}
```

- `mandos` dice qué eje se escribe y sus límites. La v1 solo escribe el freno (A.3); el contrato
  admite cualquier eje (H.8).
- `atc`: lo que usa la política del ATC (0012). `parada`: 0006 § Enmienda.
- `seguridad` es la 0005 I.5, revisada en 0012. Si un sistema es de la línea y no del tren, pasa a la ruta cuando haya
  una segunda ruta que lo necesite (0007).
- Todos tienen su esquema en `esquemas/`.

**`formaciones.json`** (esquema `tsw6-formaciones/1`): solo lo que cambia respecto a `fisica.json`.
La formación se reconoce por lo que lee el lab al empezar (`Tren.Coches`, `Tren.MasaFormacion`).

```json
{
  "esquema": "tsw6-formaciones/1",
  "formaciones": {
    "6_coches": { "coches": 6, "masa_t": [320, 340] },
    "8_coches": { "coches": 8, "masa_t": [455, 475], "fisica": { "factor_freno": 0.93 } }
  }
}
```

`factor_freno` 0,93 es un ejemplo sacado de la nota de masa de `fisica.json` (−6 a −9 %), **por
confirmar** con más frenadas (0006).

## 4. Carpeta de una ruta: `rutas/<id>/`

Nueva con la 0007. Mismas reglas que un tren: datos, notas e investigación; nada de lógica.

| Fichero o carpeta | Qué es | Git |
| --- | --- | --- |
| `ruta.json` | Identidad, seguridad de la línea, ajustes por estación y vía | sí |
| `NOTAS.md` | Qué se sabe de la ruta | sí |
| `mapa/` | Mapa de la ruta por odómetro (idea «Mapa de ruta», más adelante) | resumen sí |
| `investigacion/` | Pasadas grabadas para hacer el mapa | *no* |

**`ruta.json`** (esquema `tsw6-ruta/1`):

```json
{
  "esquema": "tsw6-ruta/1",
  "id": "gct_mnr",
  "nombre": "Grand Central Corridor (MNR)",
  "reconocer": { "tsw_hud_db": "Grand Central Corridor (MNR)" },
  "estaciones": {
    "North White Plains": {
      "vias": { "3": { "ajuste_parada_m": -1.5, "_por_que": "el punto del juego queda corto" } }
    }
  }
}
```

- Los nombres de estación y vía son los del objetivo del HUD («North White Plains, vía 3»).
- `ajuste_parada_m` es un ejemplo de ajuste por vía. No hay
  ninguno medido todavía.
- Cómo se sabe en qué ruta estamos es **UNKNOWN**: se investiga en el lab
  ([R-15](../plan/investigaciones/README.md#tabla)). Mientras, `tsw_hud.db` con el servicio y la
  primera estación del objetivo (E2).

## 5. Configuración por capas

De la más concreta a la más general (0007):

```text
sesión → formación → tren → ruta → usuario → valores por defecto del núcleo
```

| Capa | De dónde sale | Ejemplos |
| --- | --- | --- |
| sesión | Lo que se lee al empezar: servicio (p. ej. 508), formación real, clima | `servicio`, `lluvia` |
| formación | `trenes/<id>/formaciones.json` | `factor_freno` |
| tren | `trenes/<id>/tren.json`, `fisica.json`, `campos.json` | curva de freno, ACSES |
| ruta | `rutas/<id>/ruta.json` | ajuste de una vía |
| usuario | `config/usuario.toml` | márgenes, estilo, puerto del panel |
| por defecto | El código (`src/autopiloto/config/`) | lo que nadie más define |

En la 0007 la capa más concreta se llama «servicio (sesión)». Aquí se llama **sesión**, para no
confundirla con la familia de servicio (`servicio/cercanias/`).

**Cómo se resuelve un valor:**

1. Cada clave está declarada en `esquemas/` con su tipo, unidades, rango y **las capas que pueden
   definirla**. Por ejemplo, la curva de freno solo puede venir del tren o de la formación, nunca del
   usuario. Así una preferencia no puede pisar la física de un tren sin querer.
2. Se busca de la capa más concreta a la más general y gana la primera que tenga la clave. Los
   objetos se mezclan clave a clave; los números, textos y listas se sustituyen enteros.
3. El resultado es la **configuración resuelta**, inmutable durante la sesión. Cada valor lleva su
   origen (capa y fichero), para el panel y para los logs.
4. Al empezar la sesión se valida todo. Un fallo para la sesión con un mensaje que dice fichero,
   clave y motivo.

**Cómo está hecho (Fase 2, 2026-12-05):** el tipo, el rango y las unidades (por el sufijo del nombre)
de cada clave están en el JSON Schema de su fichero (`esquemas/tren.v1.json`…, uno por
`"esquema": "tsw6-x/N"`). Las capas que pueden definir cada clave, y si el panel la cambia, están en
`esquemas/claves.json`; manda el prefijo declarado más largo. Además de los esquemas, la carga
comprueba que los ficheros de un tren cuadran entre sí: neutro y fondo de `tren.json` frente a la
curva de `fisica.json`, una curva que frena cada vez más y campos de `seguridad` que existen en
`campos.json`. Código: `src/autopiloto/config/` (`cargar(tren, ruta, sesion)`). La formación se
elige por `sesion.coches` y, si hay dos con los mismos coches, por la masa.

**`config/usuario.toml`** (ejemplo):

```toml
[frenado]
estilo = "normal"          # conservador | normal | agresivo
margen_parada_m = 1.0

[panel]
puerto = 8765
```

**Desde el panel no se cambia nada** (0007 § Enmienda): la configuración se cambia en los ficheros. El
`"panel"` de `claves.json` queda por si algún día se puede.

## 6. Código: `src/autopiloto/`

Un único paquete instalable (D.3), Python 3.12+ con tipado estricto (D.1). Las dependencias van en
una sola dirección:

```text
agente, panel, herramientas ─► nucleo ◄─ politicas, mando, servicio
                                 ▲
adaptadores, simulador ──────────┘        config ─► (lo usan todos; no depende de nadie)
```

- `nucleo/` define los tipos (`EstadoMundo`, `Objetivo`, `Orden`…) y el bucle de etapas (D.2). No
  importa nada de `politicas/`, `mando/`, `servicio/` ni `adaptadores/`: los recibe ya construidos.
- `politicas/`, `mando/` y `servicio/` reciben la configuración resuelta; no leen ficheros.
- `adaptadores/` es lo único que habla con el exterior (mod, disco).
- El detalle, en [arquitectura.md](arquitectura.md); lo comprueba `lint-imports` en la CI.

## 7. Tests

| Dónde | Qué | Con qué |
| --- | --- | --- |
| `tests/` | Núcleo, políticas, familias y resolución de capas | pytest |
| `trenes/<id>/tests/` | Episodios de los logs del tren y casos propios (línea base de V2, 0008) | pytest |
| `mods/tests/` | Mods Lua con objetos UE simulados | busted (125 tests) |

`pytest` recoge `tests/` y `trenes/*/tests/` en una sola pasada, así un cambio que rompe otro tren
se ve en el mismo PR (regla 4).

## 8. Fuera de git

| Qué | Dónde | Cómo se excluye |
| --- | --- | --- |
| Sesiones del lab | `trenes/*/investigacion/`, `rutas/*/investigacion/` | `.gitignore` (ya está para trenes) |
| Logs del agente | `trenes/*/logs/` | `.gitignore` |
| Catálogos completos | dentro de `investigacion/` | — |

A git van: resúmenes (`catalogo/`, tablas de `plan/investigaciones/datos/`), recortes para tests
(`tests/fixtures/`) y todos los ficheros de configuración.

## 9. Dudas contestadas

Contestadas por el usuario el 2026-12-05, todas con la recomendación.

- **E1. Idioma de los identificadores → todo en español**, como lo que ya existe. Corrige F.5 (que
  decía identificadores en inglés). Los tipos del núcleo son `EstadoMundo`, `Objetivo`, `Orden`…
  Lo que viene del juego (`MasterController`, `BrakePos`) o de librerías no se traduce.
- **E2. Reconocer la ruta → investigarlo en el lab** ([R-15](../plan/investigaciones/README.md#tabla)):
  leer la ruta o el mapa desde el juego. Mientras, `tsw_hud.db` con el servicio y la primera
  estación del objetivo (un mismo número de servicio puede existir en varias rutas).
- **E3. `V3/herramientas/` → pasa a `src/autopiloto/herramientas/`** con sus tests (hecho el
  2026-12-05, en la Fase 2). `lab_instalar.ps1` se queda en `herramientas/` (es de Windows, no del
  paquete). `servicio.py` pasó a llamarse `horario` para no confundirse con `autopiloto.servicio`.
- **E4. `config/usuario.toml` → en git** (proyecto personal, A.4; se ve el historial de los
  ajustes). Si algún día hay más usuarios, pasa a `usuario.ejemplo.toml`.
- **E5. Ids de ruta → `snake_case` ASCII**, como los trenes (`gct_mnr`), con `rutas/indice.txt`.
- **E6. Nombre del paquete → `autopiloto`** (2026-12-05, al crearlo). `src/tsw6/` chocaba con el
  paquete legacy `tsw6/` de la raíz del repo, que el `pytest.ini` de la raíz pone en el path. El
  núcleo se llama `nucleo/` (E1). Las ADR antiguas (0003, 0007) dicen `core/` y `src/tsw6/`: se
  dejan como estaban.
