-- Nombre canónico de cada campo (PREGUNTAS H.10): la misma forma que la ruta de la HTTPAPI,
-- relativa al tren (sin el prefijo «CurrentDrivableActor»). Así Lua y HTTP se comparan campo a campo.
--
--   Simulation/<nodo>.<parámetro>     p. ej. Simulation/BrakeCylinder_1.Pressure
--   <componente>.Property.<propiedad> p. ej. MasterController.Property.CurrentInputValue
--   Function.<función>.<campo>        p. ej. Function.HUD_GetSpeed.Speed (ms)
--   Property.<propiedad>              propiedad del propio actor
--   DriverAid.Data.<campo>            GetDriverAidData del controlador (igual que en la HTTPAPI)
--   DriverAid.TrackData.<campo>       GetTrackData del controlador (estaciones, marcadores, alturas)
--   HUD.Objetivo.Clase | .Distancia   objetivo actual del HUD (tipo y distancia que muestra)
--   HUD.Objetivo.Property.<prop>      propiedad del objetivo (p. ej. bIsConditionMet)
local M = {}

M.PREFIJO_HTTP = "CurrentDrivableActor"

-- HUD.Objetivo.<dato>: Clase y Distancia (del paso actual), Cadena (clases desde el servicio hasta
-- el paso), Nombre y Descripcion (texto del HUD del paso), Servicio (ServiceName del servicio).
M.DATOS_OBJETIVO = { Clase = true, Distancia = true, Cadena = true, Nombre = true, Descripcion = true, Servicio = true,
                     DistanciaParada = true }

-- Carga.<dato>: pasajeros del coche de cabina (Pasajeros, Llenado, EnRango, Masa).
M.DATOS_CARGA = { Pasajeros = true, Llenado = true, EnRango = true, Masa = true }

-- Juego.Hora: hora local del juego («06:36:12»).
M.DATOS_JUEGO = { Hora = true }

function M.sim(nodo, param)
    return "Simulation/" .. nodo .. "." .. param
end

function M.mando(componente, propiedad)
    return componente .. ".Property." .. propiedad
end

function M.hud(funcion, campo)
    if campo == nil then return "Function." .. funcion end
    return "Function." .. funcion .. "." .. campo
end

-- Quita el prefijo del actor de una ruta HTTP. Devuelve nil si la ruta no es del actor.
function M.desde_http(ruta)
    if type(ruta) ~= "string" then return nil end
    local p = M.PREFIJO_HTTP
    if ruta:sub(1, #p) ~= p then return nil end
    local resto = ruta:sub(#p + 1)
    local primero = resto:sub(1, 1)
    if primero == "/" or primero == "." then resto = resto:sub(2) end
    if resto == "" then return nil end
    return resto
end

-- Tipo de un nombre canónico: "sim", "driveraid", "objetivo", "hud", "actor" o "mando".
-- El orden importa: «HUD.Objetivo.Property.X» también contiene «.Property.».
function M.tipo(nombre)
    if nombre:sub(1, 11) == "Simulation/" then return "sim" end
    if nombre:sub(1, 10) == "DriverAid." then return "driveraid" end
    if nombre:sub(1, 13) == "HUD.Objetivo." then return "objetivo" end
    if nombre:sub(1, 6) == "Carga." then return "carga" end
    if nombre:sub(1, 6) == "Juego." then return "juego" end
    if nombre:sub(1, 9) == "Function." then return "hud" end
    if nombre:sub(1, 9) == "Property." then return "actor" end
    if nombre:find(".Property.", 1, true) then return "mando" end
    return nil
end

-- Parte un nombre canónico en sus piezas. Los nodos pueden llevar espacios y paréntesis
-- («BP (AirPipe)»), así que el parámetro es lo que va tras el ÚLTIMO punto.
function M.partir(nombre)
    local t = M.tipo(nombre)
    if t == "sim" then
        local cuerpo = nombre:sub(12)
        local nodo, param = cuerpo:match("^(.+)%.([^%.]+)$")
        if not nodo then return nil end
        return { tipo = t, nodo = nodo, param = param }
    elseif t == "driveraid" then
        local grupo, campo = nombre:sub(11):match("^([^%.]+)%.(.+)$")
        if not grupo then return nil end
        return { tipo = t, grupo = grupo, campo = campo }
    elseif t == "objetivo" then
        local resto = nombre:sub(14)
        local prop = resto:match("^Property%.(.+)$")
        if prop then return { tipo = t, propiedad = prop } end
        if M.DATOS_OBJETIVO[resto] then return { tipo = t, dato = resto } end
        return nil
    elseif t == "carga" or t == "juego" then
        local dato = nombre:sub(7)
        local validos = t == "carga" and M.DATOS_CARGA or M.DATOS_JUEGO
        if validos[dato] then return { tipo = t, dato = dato } end
        return nil
    elseif t == "hud" then
        local cuerpo = nombre:sub(10)
        local fn, campo = cuerpo:match("^([^%.]+)%.(.+)$")
        if not fn then return { tipo = t, funcion = cuerpo } end
        return { tipo = t, funcion = fn, campo = campo }
    elseif t == "actor" then
        return { tipo = t, propiedad = nombre:sub(10) }
    elseif t == "mando" then
        local comp, prop = nombre:match("^(.-)%.Property%.(.+)$")
        return { tipo = t, componente = comp, propiedad = prop }
    end
    return nil
end

return M
