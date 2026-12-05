# TSW6 V3 — base nueva desde cero

Aquí vive la versión nueva del proyecto, empezada desde cero. Estado: **Fase 2** (cimientos). Hay
paquete Python (`src/autopiloto/`, aún vacío por capas), el lab Lua (`mods/TSW6Lab`) y la
planificación (`plan/`).

- [plan/](plan/README.md): planificación. Se empieza por [plan/PREGUNTAS.md](plan/PREGUNTAS.md).
- V2 (`V2/tsw6v2/`) es el **oráculo**: la V3 tiene que reproducir sus decisiones sobre los mismos
  logs antes de mejorarlas ([decisión 0001](plan/decisiones/0001-desde-cero-con-oraculo.md)).

No importar nada de `V2/` ni de `tsw6/` desde el código de V3.

Documentos de la arquitectura: [docs/estructura.md](docs/estructura.md),
[docs/contrato-mod.md](docs/contrato-mod.md), [docs/arquitectura.md](docs/arquitectura.md).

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

Actualizar dependencias (en la revisión de cada fase, mantenimiento.md § 9): `uv lock --upgrade`,
`uv sync --extra dev` y todo lo de arriba en verde.

La CI ([.github/workflows/v3.yml](../.github/workflows/v3.yml)) pasa lo mismo en Linux y Windows.

Origen: PR #4 (`claude/project-thread-nc3odx`), que proponía estos documentos en `plan/` en la raíz.
