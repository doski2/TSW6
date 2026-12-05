-- Ficheros del contrato en una carpeta (contrato-mod.md § 3): el `fs` que usa puente.lua.
-- Modo binario: "\n" tal cual, sin CRLF. ciclo.json se escribe con UNA sola escritura (regla 2):
-- Python descarta un JSON a medias o con el mismo seq.
local M = {}

local SEP = package.config:sub(1, 1)

function M.carpeta_por_defecto(getenv)
    getenv = getenv or os.getenv
    local base = getenv("TEMP") or getenv("TMP") or getenv("TMPDIR") or "."
    return base .. SEP .. "TSW6BridgeV3"
end

-- Crea la carpeta si no existe. Devuelve true o false.
function M.asegurar(carpeta)
    local prueba = carpeta .. SEP .. ".escritura"
    local f = io.open(prueba, "wb")
    if not f then
        if SEP == "\\" then
            os.execute('mkdir "' .. carpeta .. '" 2>nul')
        else
            os.execute('mkdir -p "' .. carpeta .. '"')
        end
        f = io.open(prueba, "wb")
    end
    if not f then return false end
    f:close()
    os.remove(prueba)
    return true
end

function M.nuevo(carpeta)
    local function ruta(nombre) return carpeta .. SEP .. nombre end
    local fs = { carpeta = carpeta }
    function fs.leer(nombre)
        local f = io.open(ruta(nombre), "rb")
        if not f then return nil end
        local s = f:read("a")
        f:close()
        return s
    end
    function fs.escribir(nombre, texto)
        local f, err = io.open(ruta(nombre), "wb")
        if not f then return false, err end
        f:write(texto .. "\n")
        f:close()
        return true
    end
    function fs.anadir(nombre, linea)
        local f, err = io.open(ruta(nombre), "ab")
        if not f then return false, err end
        f:write(linea .. "\n")
        f:close()
        return true
    end
    function fs.vaciar(nombre)
        local f = io.open(ruta(nombre), "wb")
        if f then f:close() end
    end
    return fs
end

return M
