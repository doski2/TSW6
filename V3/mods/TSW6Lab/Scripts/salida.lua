-- Dónde se lee y se escribe (H.12). El juego no puede escribir en Program Files, así que la raíz
-- de V3 llega por la variable TSW6_V3_DIR o por el fichero puntero que deja el instalador.
--   entrada:  <V3>\trenes\indice.txt              «prefijo_de_clase|id»
--             <V3>\trenes\<id>\lab\candidatos.txt  nombres Simulation/... a comprobar en el catálogo
--             <V3>\trenes\<id>\lab\captura.txt     nombres que se leen en cada muestra
--   salida:   <V3>\trenes\<id>\investigacion\<sesión>\catalogo.json + captura_<hora>.jsonl
--             (tren sin paquete: <V3>\trenes\_sin_paquete\<clase>\investigacion\<sesión>\)
local texto = require("comun_texto")

local M = {}

local SEP = "\\"

function M.unir(...)
    return table.concat({ ... }, SEP)
end

function M.raiz(cfg, getenv, leer)
    getenv = getenv or os.getenv
    leer = leer or texto.leer_fichero
    local env = getenv("TSW6_V3_DIR")
    if env and env ~= "" then return texto.recortar(env) end
    local perfil = getenv("USERPROFILE")
    if not perfil or perfil == "" then return nil end
    local contenido = leer(perfil .. cfg.PUNTERO)
    if not contenido then return nil end
    local l = texto.lineas_utiles(contenido)[1]
    return l
end

function M.tren_id(raiz, clase, leer)
    leer = leer or texto.leer_fichero
    return texto.tren_por_clase(leer(M.unir(raiz, "trenes", "indice.txt")) or "", clase)
end

function M.carpeta_lab(raiz, tren)
    if not tren then return nil end
    return M.unir(raiz, "trenes", tren, "lab")
end

function M.carpeta_sesion(raiz, tren, clase, sesion)
    if tren then return M.unir(raiz, "trenes", tren, "investigacion", sesion) end
    local limpia = (clase or "desconocida"):gsub("[^%w_%-]", "_")
    return M.unir(raiz, "trenes", "_sin_paquete", limpia, "investigacion", sesion)
end

function M.id_sesion(fecha)
    fecha = fecha or os.date
    return fecha("!%Y%m%dT%H%M%SZ")
end

function M.asegurar_carpeta(ruta)
    local prueba = ruta .. SEP .. ".escritura"
    local f = io.open(prueba, "w")
    if not f then
        os.execute('mkdir "' .. ruta .. '" 2>nul')
        f = io.open(prueba, "w")
    end
    if not f then return false end
    f:close()
    os.remove(prueba)
    return true
end

function M.escribir(ruta, contenido)
    local f, err = io.open(ruta, "w")
    if not f then return false, err end
    f:write(contenido, "\n")
    f:close()
    return true
end

-- Escritor de JSONL: deja el fichero abierto durante la captura y vuelca cada `cada` líneas.
function M.abrir_jsonl(ruta, cada)
    local f, err = io.open(ruta, "a")
    if not f then return nil, err end
    local n = 0
    return {
        linea = function(s)
            f:write(s, "\n")
            n = n + 1
            if n % (cada or 10) == 0 then f:flush() end
        end,
        cerrar = function()
            f:flush()
            f:close()
        end,
    }
end

return M
