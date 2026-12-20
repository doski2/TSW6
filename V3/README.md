# TSW6 V3 — base nueva desde cero

Aquí vive la versión nueva del proyecto, empezada desde cero. Estado: **Fase 5** (juego real con la
M3A): V3 ya frena en el juego. Se arranca con `iniciar_v3.bat`.

- [plan/](plan/README.md): planificación. Se empieza por [plan/SESIONES.md](plan/SESIONES.md).
- V2 (`V2/tsw6v2/`) es el **oráculo**: la V3 tiene que reproducir sus decisiones sobre los mismos
  logs antes de mejorarlas ([decisión 0001](plan/decisiones/0001-desde-cero-con-oraculo.md)).

No importar nada de `V2/` ni de `tsw6/` desde el código de V3.

Documentos de la arquitectura: [docs/estructura.md](docs/estructura.md),
[docs/contrato-mod.md](docs/contrato-mod.md), [docs/arquitectura.md](docs/arquitectura.md).

Comparación con el proyecto hermano, Nexus V5 (Train Simulator Classic): cómo frena cada uno, resultados e ideas
para compartir. Está en su repo: `C:\Users\doski\Dastsc\V5\docs\comparacion-tsw6.md`.

## Desarrollo

Entorno propio en `V3\.venv` (fuera de git). Desde `V3\`:

```powershell
uv sync --extra dev                           # crea .venv con las versiones de uv.lock (M2)
.venv\Scripts\ruff check src tests trenes; .venv\Scripts\ruff format --check src tests trenes
.venv\Scripts\pyright -p pyproject.toml      # -p: si no, coge el pyrightconfig.json de la raíz
.venv\Scripts\lint-imports                    # capas de arquitectura.md § 2
.venv\Scripts\python -m pytest
.venv\Scripts\python -m autopiloto.herramientas.limites   # lo que crece (mantenimiento.md § 6)
busted                                          # mods Lua
```

Herramientas (`python -m autopiloto.herramientas.<nombre>`, cada una dice su uso con `-h`):

| Nombre | Para qué |
| --- | --- |
| `analisis_freno` | Deriva, curva palanca → deceleración, respuesta, freno combinado (capturas del lab) |
| `analisis_parada` | Paradas de una captura: distancias, nota del juego, puertas, embarque |
| `lab_panel` | Abre el panel del lab con una captura dentro |
| `lab_candidatos` | `trenes/<id>/lab/candidatos.txt` desde un volcado HTTP |
| `horario` | Paradas de un servicio según `tsw_hud.db` de V2 |
| `linea_base`, `episodios` | Métricas de V2 y episodios como tests (0008) |
| `humo_puente`, `fixtures_contrato` | Prueba de humo del mod y fixtures del contrato |
| `limites` | Lo que crece |

Los mods se instalan con `herramientas\lab_instalar.ps1` (PowerShell, fuera del paquete).

Actualizar dependencias (en la revisión de cada fase, mantenimiento.md § 9): `uv lock --upgrade`,
`uv sync --extra dev` y todo lo de arriba en verde.

La CI ([.github/workflows/v3.yml](../.github/workflows/v3.yml)) pasa lo mismo en Linux y Windows.

Origen: PR #4 (`claude/project-thread-nc3odx`), que proponía estos documentos en `plan/` en la raíz.
