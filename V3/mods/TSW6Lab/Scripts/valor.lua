-- Convierte lo que devuelve UE4SS en datos simples (número, booleano, texto, tabla) para JSON.
-- UE4SS entrega mezclas: números, FName/FText (userdata con :ToString), structs envueltos (:get()),
-- FSpeedQuantity y similares (un número dentro), listas Lua 1-based o TArray con :ForEach.
-- Sin UE: se prueba con objetos falsos.
local M = {}

local CENTINELA = 3.4e38

-- Nombres con los que UE4SS envuelve una cantidad (los que V2 probaba en unwrap_number).
M.ENVOLTORIOS = { Value = true, value = true, FloatValue = true, OutputValue = true, InputValue = true }

local function numero(v)
    if v ~= v or math.abs(v) >= CENTINELA then return nil end -- NaN / FLT_MAX = «sin dato»
    return v
end

local function intenta(fn)
    local ok, v = pcall(fn)
    if ok then return v end
    return nil
end

-- profundidad máxima y tope de elementos por lista (TrackHeights puede ser larga).
function M.aplanar(v, prof, max_lista)
    prof = prof or 4
    max_lista = max_lista or 50
    local t = type(v)
    if t == "number" then return numero(v) end
    if t == "boolean" or t == "string" then return v end
    if v == nil or prof < 0 then return nil end

    if t == "userdata" or (t == "table" and getmetatable(v) ~= nil) then
        local s = intenta(function() return v:ToString() end)
        if type(s) == "string" then return s end
        local g = intenta(function() return v:get() end)
        if g ~= nil and g ~= v then return M.aplanar(g, prof - 1, max_lista) end
        local lista = {}
        local ok = pcall(function()
            v:ForEach(function(_, e)
                if #lista < max_lista then lista[#lista + 1] = M.aplanar(e, prof - 1, max_lista) end
            end)
        end)
        if ok then return lista end
        return nil
    end

    if t == "table" then
        if #v > 0 then
            local lista = {}
            for i = 1, math.min(#v, max_lista) do lista[i] = M.aplanar(v[i], prof - 1, max_lista) end
            return lista
        end
        local out, n = {}, 0
        for k, x in pairs(v) do
            if type(k) == "string" then
                local a = M.aplanar(x, prof - 1, max_lista)
                if a ~= nil then out[k] = a; n = n + 1 end
            end
        end
        if n == 0 then return nil end
        -- Cantidades de UE (FSpeedQuantity…) llegan como tabla con un solo número llamado «Value»
        -- (o parecido): se desenvuelven. Un struct de un campo con otro nombre se deja como está.
        if n == 1 then
            local k, unico = next(out)
            if type(unico) == "number" and M.ENVOLTORIOS[k] then return unico end
        end
        return out
    end
    return nil
end

-- Busca un campo probando «Campo» y «campo» (UE4SS no siempre respeta mayúsculas).
function M.campo(t, nombre)
    if type(t) ~= "table" then return nil end
    local v = t[nombre]
    if v == nil then v = t[nombre:sub(1, 1):lower() .. nombre:sub(2)] end
    if v == nil then v = t[nombre:sub(1, 1):upper() .. nombre:sub(2)] end
    return v
end

return M
