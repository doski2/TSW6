-- JSON mínimo sin dependencias (Lua 5.4). Compartido por los mods de V3.
-- encode: una línea (para JSONL). encode_bonito: con sangría (para ficheros que se leen a mano).
-- Claves ordenadas para que la salida sea estable entre ejecuciones y se pueda comparar.
local M = {}

local ESCAPES = {
    ['"'] = '\\"', ["\\"] = "\\\\", ["\b"] = "\\b", ["\f"] = "\\f",
    ["\n"] = "\\n", ["\r"] = "\\r", ["\t"] = "\\t",
}

local function escapar(s)
    return (s:gsub('[%c"\\]', function(c)
        return ESCAPES[c] or string.format("\\u%04x", c:byte())
    end))
end

local function numero(v)
    if v ~= v or v == math.huge or v == -math.huge then return "null" end
    if math.type(v) == "integer" then return tostring(v) end
    return string.format("%.10g", v)
end

-- Una tabla es lista si sus claves son exactamente 1..n.
local function es_lista(t)
    local n = 0
    for k in pairs(t) do
        if math.type(k) ~= "integer" or k < 1 then return false end
        if k > n then n = k end
    end
    return n == #t, n
end

local function claves_ordenadas(t)
    local ks = {}
    for k in pairs(t) do ks[#ks + 1] = tostring(k) end
    table.sort(ks)
    return ks
end

local function valor(v, sangria, nivel, vistos)
    local tv = type(v)
    if tv == "nil" then return "null" end
    if tv == "boolean" then return v and "true" or "false" end
    if tv == "number" then return numero(v) end
    if tv == "string" then return '"' .. escapar(v) .. '"' end
    if tv ~= "table" then return '"<' .. tv .. '>"' end
    if vistos[v] then return '"<ciclo>"' end
    vistos[v] = true

    local sep, abre, cierra = ",", "", ""
    if sangria then
        local pad = string.rep(sangria, nivel + 1)
        sep, abre, cierra = ",\n" .. pad, "\n" .. pad, "\n" .. string.rep(sangria, nivel)
    end

    local partes = {}
    local lista, n = es_lista(v)
    local out
    if lista and n > 0 then
        for i = 1, n do partes[i] = valor(v[i], sangria, nivel + 1, vistos) end
        out = "[" .. abre .. table.concat(partes, sep) .. cierra .. "]"
    elseif next(v) == nil then
        out = "{}"
    else
        local dos_puntos = sangria and ": " or ":"
        for _, k in ipairs(claves_ordenadas(v)) do
            local val = v[k]
            if val == nil then val = v[tonumber(k)] end
            partes[#partes + 1] = '"' .. escapar(k) .. '"' .. dos_puntos .. valor(val, sangria, nivel + 1, vistos)
        end
        out = "{" .. abre .. table.concat(partes, sep) .. cierra .. "}"
    end
    vistos[v] = nil
    return out
end

function M.encode(v)
    return valor(v, nil, 0, {})
end

function M.encode_bonito(v)
    return valor(v, "  ", 0, {})
end

return M
