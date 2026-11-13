-- TSW6Lab (V3) — configuración. Nada de tablas por tren aquí (0004): lo que depende del tren
-- se lee de V3\trenes\<id>\lab\.
local M = {}

M.BUILD = "20261113b" -- b: K2_GetComponentsByClass devuelve tabla Lua, no TArray con :ForEach
M.ESQUEMA = "tsw6-lab/1"

-- Teclas (libres: el probe de V2 usa F7/F8, el ApiExplorer de V2 F5–F7, F10 = consola).
--   F9         catálogo (una vez, fuera de la captura)
--   Shift+F9   empezar / parar la captura continua
M.ANTIRREBOTE_S = 0.4

-- Captura continua: cada cuántos ms se pide una muestra. Es laboratorio, no producción:
-- se prioriza ver la serie, no el coste. Se mide el coste de cada muestra (campo «ms»).
M.PERIODO_MS = 100

-- Pin por defecto al leer parámetros de Simulation (las referencias del actor usan -1).
M.PIN_SIM = -1

-- Propiedades que se leen de cada componente de mando (VirtualHIDComponent y palancas).
M.PROPS_MANDO = {
    "CurrentInputValue", "CurrentOutputValue", "TargetInputValue", "CurrentNotchID",
    "bInputEnabled", "bIsChanging",
}

-- Ruta raíz de V3: variable TSW6_V3_DIR o fichero puntero que escribe el instalador.
M.PUNTERO = "\\Documents\\TSW6\\v3_root.txt"

return M
