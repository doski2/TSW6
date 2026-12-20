-- TSW6Lab (V3) — configuración. Nada de tablas por tren aquí (0004): lo que depende del tren
-- se lee de V3\trenes\<id>\lab\.
local M = {}

M.BUILD = "20261220b" -- los ganchos, solo con los cambios de velocidad y con lo que cuestan (ms_total)
-- 20261220a: lo de la c y además ganchos en las funciones de la barra (ganchos.lua): funcionan (20261220T163049Z)
-- 20261209c: todos los widgets de marca vivos (HUD.Ruta.Marcas*) y los paneles; no se llegó a probar
-- 20261209b: hijos del primer panel: vacíos (hay dos paneles; captura 20261209T223945Z)
-- 20261209a: HUD.Ruta (listas del panel de ruta): llegan vacías en el juego (captura 20261209T222153Z)
-- antes: 20261120a (formación, distancia desde la cabeza con signo, pasos del servicio, clima)
M.ESQUEMA = "tsw6-lab/1"

-- Teclas (libres: el probe de V2 usa F7/F8, el ApiExplorer de V2 F5–F7, F10 = consola).
--   F9         catálogo (una vez, fuera de la captura)
--   Shift+F9   empezar / parar la captura continua
M.ANTIRREBOTE_S = 0.4

-- Captura continua: cada cuántos ms se pide una muestra. Es laboratorio, no producción:
-- se prioriza ver la serie, no el coste. Se mide el coste de cada muestra (campo «ms»).
M.PERIODO_MS = 100

-- TrackData y el objetivo del HUD son caros: se leen 1 de cada LENTO_CADA muestras (1 s).
M.LENTO_CADA = 10

-- Andén ocupado (GetOccupiedPlatformMarkerData: lado de las puertas). Es la única llamada con
-- parámetros de salida de tipo objeto; si el juego se cuelga o se cierra al capturar, poner false.
M.LEER_ANDEN = true

-- Ganchos en las funciones del HUD durante la captura (R-16). Si el juego se cierra o va a tirones al
-- empezar la captura, poner false: el resto de la captura no cambia.
M.GANCHOS = true

-- Pin por defecto al leer parámetros de Simulation (las referencias del actor usan -1).
M.PIN_SIM = -1

-- Propiedades que se leen de cada componente de mando (VirtualHIDComponent y palancas).
M.PROPS_MANDO = {
    "CurrentInputValue", "CurrentOutputValue", "TargetInputValue", "CurrentNotchID",
    "bInputEnabled", "bIsChanging",
    -- Muescas (SDK, ULeverBaseComponent; trenes/m3a_mnr/NOTAS.md § Mando)
    "NotchSnapSensitivity", "DefaultInputValue", "BlockedMinInputValue", "BlockedMaxInputValue",
}

-- Listas de cada mando que van al catálogo (UIrregularLeverComponent). Un mando sin ellas no las lleva.
--   muescas: zonas (mínimo < máximo) o puntos donde puede quedar la palanca; bBlocker = la para al cruzar
--   mapa:    entrada → salida (CurrentOutputValue)
M.LISTAS_MANDO = {
    muescas = { prop = "Notches", campos = { "MinimumInputValue", "MaximumInputValue", "bBlocker" } },
    mapa = { prop = "ValueMap", campos = { "InputValue", "OutputValue", "LinearOutputValueInterval" } },
}

-- Propiedades del objetivo actual del HUD que se guardan en el catálogo (R-14).
-- MoveTo: ¿parar o pasar? · Cargo: intercambio de pasajeros y cuándo se puede salir.
M.PROPS_OBJETIVO = {
    -- Comunes a todo objetivo (texto del HUD, servicio, estado)
    "ObjectiveName", "ObjectiveDescription", "ObjectiveTypeName", "ServiceName", "State", "FlowIndex",
    "CurrentSubActionIndex", "bIsSubAction", "bActionSuccessful",
    "HasReachedLocation", "CurrentSpeed", "bIsWithinToleranceRange", "bHasPassedThroughLocation",
    "bFailOnDestinationPassedThrough", "ConditionTest", "ConditionTolerance", "bUseStopMarkerPosition",
    "bUseNetworkTrackMarker", "bCheckForStoppingOnTrackMarker", "bCheckForStoppingOnRibbonLocation",
    "PerfectAccuracyTolerance",
    "bIsConditionMet", "bCheckForLeavingEarly", "bCheckMinTime", "MinimumTime", "CurrentTime",
    "bCheckFillLevel", "RequiredLoadFillLevel", "bCheckForLoading",
}

-- Ruta raíz de V3: variable TSW6_V3_DIR o fichero puntero que escribe el instalador.
M.PUNTERO = "\\Documents\\TSW6\\v3_root.txt"

return M
