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

-- ------------------------------------------------------------------ decode
-- Para leer config.json y orden.json (contrato-mod.md § 5 y § 7). `null` pasa a nil (en un objeto,
-- la clave no aparece). Los enteros siguen siendo enteros (math.type == "integer").
-- Devuelve el valor, o nil y un mensaje con la posición del error.

local DESESCAPES = { ['"'] = '"', ["\\"] = "\\", ["/"] = "/", b = "\b", f = "\f", n = "\n", r = "\r", t = "\t" }

local function utf8_de(cp)
    return utf8.char(cp)
end

local leer -- declarada antes para la recursión

local function espacio(s, i)
    return s:find("[^ \t\r\n]", i) or #s + 1
end

local function fallo(s, i, que)
    error({ json = true, msg = string.format("JSON: %s en la posición %d", que, i) }, 0)
end

local function cadena(s, i)
    local partes, j = {}, i + 1
    while true do
        local k = s:find('["\\%c]', j)
        if not k then fallo(s, i, "cadena sin cerrar") end
        partes[#partes + 1] = s:sub(j, k - 1)
        local c = s:sub(k, k)
        if c == '"' then return table.concat(partes), k + 1 end
        if c ~= "\\" then fallo(s, k, "carácter de control en una cadena") end
        local e = s:sub(k + 1, k + 1)
        if e == "u" then
            local hex = s:match("^%x%x%x%x", k + 2)
            if not hex then fallo(s, k, "\\u mal formado") end
            local cp = tonumber(hex, 16)
            local sig = k + 6
            if cp >= 0xD800 and cp <= 0xDBFF then -- par sustituto (emojis…)
                local bajo = s:match("^\\u(%x%x%x%x)", sig)
                local lo = bajo and tonumber(bajo, 16)
                if not lo or lo < 0xDC00 or lo > 0xDFFF then fallo(s, k, "par sustituto incompleto") end
                cp = 0x10000 + (cp - 0xD800) * 0x400 + (lo - 0xDC00)
                sig = sig + 6
            end
            partes[#partes + 1] = utf8_de(cp)
            j = sig
        else
            local d = DESESCAPES[e]
            if not d then fallo(s, k, "escape desconocido") end
            partes[#partes + 1] = d
            j = k + 2
        end
    end
end

local function numero_json(s, i)
    local texto = s:match("^-?%d+%.?%d*[eE]?[-+]?%d*", i)
    local n = texto and tonumber(texto)
    if n == nil then fallo(s, i, "número mal formado") end
    if texto:find("[%.eE]") then return n + 0.0, i + #texto end
    return math.tointeger(n) or n, i + #texto
end

local LITERALES = { ["true"] = true, ["false"] = false }

leer = function(s, i)
    i = espacio(s, i)
    local c = s:sub(i, i)
    if c == "{" then
        local t = {}
        i = espacio(s, i + 1)
        if s:sub(i, i) == "}" then return t, i + 1 end
        while true do
            if s:sub(i, i) ~= '"' then fallo(s, i, "se esperaba una clave") end
            local k
            k, i = cadena(s, i)
            i = espacio(s, i)
            if s:sub(i, i) ~= ":" then fallo(s, i, "se esperaba «:»") end
            local v
            v, i = leer(s, i + 1)
            t[k] = v
            i = espacio(s, i)
            local sep = s:sub(i, i)
            if sep == "}" then return t, i + 1 end
            if sep ~= "," then fallo(s, i, "se esperaba «,» o «}»") end
            i = espacio(s, i + 1)
        end
    elseif c == "[" then
        local t, n = {}, 0
        i = espacio(s, i + 1)
        if s:sub(i, i) == "]" then return t, i + 1 end
        while true do
            local v
            v, i = leer(s, i)
            n = n + 1
            t[n] = v
            i = espacio(s, i)
            local sep = s:sub(i, i)
            if sep == "]" then return t, i + 1 end
            if sep ~= "," then fallo(s, i, "se esperaba «,» o «]»") end
            i = i + 1
        end
    elseif c == '"' then
        return cadena(s, i)
    elseif c == "-" or c:match("%d") then
        return numero_json(s, i)
    end
    for lit, v in pairs(LITERALES) do
        if s:sub(i, i + #lit - 1) == lit then return v, i + #lit end
    end
    if s:sub(i, i + 3) == "null" then return nil, i + 4 end
    fallo(s, i, c == "" and "fin inesperado" or "valor inesperado")
end

function M.decode(texto)
    if type(texto) ~= "string" then return nil, "JSON: no es texto" end
    local ok, v, i = pcall(leer, texto, 1)
    if not ok then
        if type(v) == "table" and v.json then return nil, v.msg end
        error(v, 0)
    end
    i = espacio(texto, i)
    if i <= #texto then return nil, string.format("JSON: sobra texto en la posición %d", i) end
    return v
end

return M
