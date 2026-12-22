# TSW6Bridge (V3)

Puente entre el juego y Python V3, por ficheros en `%TEMP%\TSW6BridgeV3\`
([contrato 3.5](../../docs/contrato-mod.md)). **Lee y aplica; no decide nada** (salvo frenar si el programa de medir se cuelga, § 8.1). Paso **M2** de la
hoja de ruta del mod (`plan/documentacion/mod-lua.md`).

| Fichero | Qué hace | Tests |
| --- | --- | --- |
| `Scripts/puente.lua` | Núcleo: saludo, catálogo, config, orden, ciclo. Sin UE4SS ni disco (todo inyectado) | `mods/tests/puente_spec.lua` (UE falso) |
| `Scripts/ficheros.lua` | Los ficheros del contrato en una carpeta | prueba de extremo a extremo |
| `Scripts/main.lua` | Pegamento con UE4SS: hooks, `LoopAsync`, hilo del juego | `mods/tests/puente_main_spec.lua` (UE4SS de mentira) |
| `Scripts/puente_config.lua` | Build y límites de esta versión | — |

Además usa `mods/shared/` (`contrato`, `comun_json`…) y del lab `ue`, `lectura`, `valor`, `pasos`, `ganchos`,
`catalogo` y su `config`. El instalador lo junta todo en una carpeta:

```powershell
powershell -ExecutionPolicy Bypass -File V3\herramientas\lab_instalar.ps1 -Modo puente
```

**Prueba de humo** (con el juego y la M3A cargada; desde `V3\`):

```powershell
.venv\Scripts\python -m autopiloto.herramientas.humo_puente --segundos 30              # no mueve nada
.venv\Scripts\python -m autopiloto.herramientas.humo_puente --segundos 30 --freno 0.45 # y la devuelve
```

Sin juego, `tests/test_humo_puente.py` hace lo mismo contra este puente con el UE falso
(`mods/tests/simular_puente.lua`).

**Probado en el juego (build `20261205m2`, 2026-12-05, M3A):** humo OK sin mover nada y con
`--freno 0.45`; 9 Hz, 3–4 ms por ciclo, `os.clock` 1:1 con el reloj de pared, el teclado no se
bloquea. La palanca de la M3A no cruza la muesca 0,64 con una sola escritura: desde `20261205m2b` el mod reaplica la orden (contrato § 7.2) y llega en 2 ciclos, probado en el juego. Desde `20261205m2c` el catálogo trae las muescas (`Notches`, con `bBlocker`) y el mapa de cada palanca, también probado. `20261206m2d` (contrato 3.1): orden «suelto», probada en el juego el 2026-12-06 (`humo_puente --suelto`: el jugador movió la palanca 30 s y el mod no la devolvió). `20261206m2e` (contrato 3.2): `antes` en `ciclo.orden` para saber que el jugador ha movido la palanca (0011), probada. `20261208m2f` (mismo contrato): al cambiar de cabina vuelve a empezar con el coche nuevo, **por probar en el juego**. `20261220m2g` (contrato 3.3): próximos carteles con un gancho en el HUD (0013), **por probar**; si da problemas, `M.GANCHOS = false` en `puente_config.lua` y reinstalar. `20261220m2h` (contrato 3.4): vigilante para el programa de medir (0015), **por probar**; con V3 normal no cambia nada. Detalle en SESIONES.
