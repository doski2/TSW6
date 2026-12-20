# TSW6Lab — laboratorio Lua de V3

Solo **lee** el tren: no mueve mandos ni decide nada. Diseño y motivos en
[R-13](../../plan/investigaciones/R-13-revision-lab-v2.md); qué se busca en la M3A en
[R-12](../../plan/investigaciones/R-12-m3a-http-vs-lua.md).

## Instalar / volver a V2

```powershell
powershell -ExecutionPolicy Bypass -File V3\herramientas\lab_instalar.ps1           # modo lab
powershell -ExecutionPolicy Bypass -File V3\herramientas\lab_instalar.ps1 -Modo v2  # vuelve a V2
```

El modo lab copia el mod a `Win64\Mods\TSW6Lab\Scripts\` (con `mods/shared/`), escribe
`Documents\TSW6\v3_root.txt` y pone en `mods.txt`: `TSW6Lab : 1`, `TelemetryProbeMod : 0`,
`ApiExplorerMod : 0` (copia en `mods.txt.bak`). Reinicia el juego tras cambiar de modo.

## Uso en cabina

| Tecla | Qué hace | Fichero |
| ----- | -------- | ------- |
| **F9** | Catálogo: todos los mandos, los nodos de Simulation y cada candidato de `lab/candidatos.txt` leído desde Lua | `catalogo.json` |
| **Shift+F9** | Empieza / para la captura continua (cada 100 ms) de `lab/captura.txt` | `captura_<hora>.jsonl` |

Salida: `V3\trenes\<id>\investigacion\<sesión>\` (fuera de git). El tren se reconoce por
`V3\trenes\indice.txt`; si no está, va a `trenes\_sin_paquete\<clase>\`. Mensajes en
`UE4SS.log` con el prefijo `[TSW6Lab]`.

## Piezas

| Fichero | Qué | ¿Test sin juego? |
| ------- | --- | ---------------- |
| `ue.lua` | Única puerta al juego (UE4SS) | No: se sustituye por `tests/ue_falso.lua` |
| `catalogo.lua` | Mandos, nodos y candidatos | Sí |
| `lectura.lua` | Lee la lista de captura | Sí |
| `captura.lua` | Líneas JSONL `inicio` / `muestra` / `fin` | Sí |
| `salida.lua` | Rutas, puntero, escritura | Sí (rutas) |
| `ganchos.lua` | R-16: copia lo que reciben las funciones que pintan la barra de ruta (solo durante la captura; `config.GANCHOS`) | Sí |
| `main.lua` | Teclas y bucle | Sí (`lab_main_spec`) |
| `../shared/comun_*.lua` | JSON, nombres canónicos (H.10), texto | Sí |

Tests: desde `V3\`, `busted`.
