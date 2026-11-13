-- Nombre canónico de cada campo (PREGUNTAS H.10): la misma forma que la ruta de la HTTPAPI,
-- relativa al tren (sin el prefijo «CurrentDrivableActor»). Así Lua y HTTP se comparan campo a campo.
--
--   Simulation/<nodo>.<parámetro>     p. ej. Simulation/BrakeCylinder_1.Pressure
--   <componente>.Property.<propiedad> p. ej. MasterController.Property.CurrentInputValue
--   Function.<función>.<campo>        p. ej. Function.HUD_GetSpeed.Speed (ms)
--   Property.<propiedad>              propiedad del propio actor
local M = {}

M.PREFIJO_HTTP = "CurrentDrivableActor"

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

-- Tipo de un nombre canónico: "sim", "hud", "actor" o "mando".
function M.tipo(nombre)
    if nombre:sub(1, 11) == "Simulation/" then return "sim" end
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
