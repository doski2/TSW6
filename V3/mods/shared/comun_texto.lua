-- Lectura de ficheros de texto sencillos que vienen del paquete del tren.
-- Formato: una entrada por línea; se ignoran líneas vacías y comentarios con «#».
local M = {}

function M.recortar(s)
    return (s:gsub("^%s+", ""):gsub("%s+$", ""))
end

-- Devuelve la lista de líneas útiles de un texto (no de un fichero: así se prueba sin disco).
function M.lineas_utiles(texto)
    local out = {}
    if type(texto) ~= "string" then return out end
    texto = texto:gsub("^\239\187\191", "") -- BOM UTF-8
    for linea in (texto .. "\n"):gmatch("(.-)\r?\n") do
        local l = M.recortar(linea)
        if l ~= "" and l:sub(1, 1) ~= "#" then out[#out + 1] = l end
    end
    return out
end

-- Índice de trenes: líneas «prefijo_de_clase|id». Devuelve el id cuyo prefijo encaja con la clase
-- (el más largo gana), o nil.
function M.tren_por_clase(texto_indice, clase)
    if type(clase) ~= "string" then return nil end
    local mejor, largo = nil, -1
    for _, l in ipairs(M.lineas_utiles(texto_indice)) do
        local prefijo, id = l:match("^([^|]+)|(.+)$")
        if prefijo then
            prefijo, id = M.recortar(prefijo), M.recortar(id)
            if clase:sub(1, #prefijo) == prefijo and #prefijo > largo then
                mejor, largo = id, #prefijo
            end
        end
    end
    return mejor
end

function M.leer_fichero(ruta)
    local f = io.open(ruta, "r")
    if not f then return nil end
    local s = f:read("a")
    f:close()
    return s
end

return M
