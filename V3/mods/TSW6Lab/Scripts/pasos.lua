-- Pasos del servicio (objetivos del HUD) y geometría de la parada. No sabe nada de UE: recibe el
-- adaptador `ue` (real en el juego, falso en los tests).
--
-- El HUD apunta al objetivo del SERVICIO; sus subacciones son los pasos (MoveTo = ir/parar,
-- Cargo = cargar viajeros…). En la captura del 2026-11-14 «CARGAR VIAJEROS» apareció en el servicio
-- sin que la cadena bajara a un paso (R-14): por eso aquí se busca el paso de carga en la lista,
-- desde el paso actual hacia delante, y un nivel más abajo.
local valor = require("valor")

local M = {}

local function es_carga(ue, o)
    local c = ue.clase(o) or ""
    return c:find("Cargo", 1, true) ~= nil
end

-- Devuelve (paso de carga, índice UE desde 0 en el servicio) o nil.
function M.carga(ue, raiz, hoja)
    if hoja and es_carga(ue, hoja) then return hoja, nil end
    if not raiz then return nil end
    local subs = ue.subacciones(raiz)
    local idx = ue.leer_prop(raiz, "CurrentSubActionIndex")
    if type(idx) ~= "number" or idx < 0 then idx = 0 end
    for i = idx + 1, #subs do
        local s = subs[i]
        if es_carga(ue, s) then return s, i - 1 end
        for _, s2 in ipairs(ue.subacciones(s)) do
            if es_carga(ue, s2) then return s2, i - 1 end
        end
    end
    return nil
end

-- Propiedades que se resumen de cada paso (las que existan en su clase).
M.PROPS_RESUMEN = { "State", "bActionSuccessful", "HasReachedLocation", "bIsConditionMet", "DoorSide",
                    "CurrentSubActionIndex", "bCheckForStoppingOnTrackMarker", "CurrentTime" }

-- Lista compacta del árbol de pasos: { {i = 0, clase, nombre, State, …, subs = {…}}, … }.
-- prof = niveles por debajo de la raíz; max = tope de pasos por nivel.
function M.resumen(ue, raiz, prof, max)
    prof = prof or 1
    max = max or 40
    local out = {}
    for i, s in ipairs(ue.subacciones(raiz)) do
        if i > max then break end
        local fila = { i = i - 1, clase = ue.clase(s) }
        local n = valor.aplanar(ue.leer_crudo(s, "ObjectiveName"), 1)
        if type(n) == "string" and n ~= "" then fila.nombre = n end
        local d = valor.aplanar(ue.leer_crudo(s, "ObjectiveDescription"), 1)
        if type(d) == "string" and d ~= "" then fila.descripcion = d end
        for _, p in ipairs(M.PROPS_RESUMEN) do
            local v = ue.leer_prop(s, p)
            if v ~= nil then fila[p] = v end
        end
        if prof > 1 then
            local sub = M.resumen(ue, s, prof - 1, max)
            if #sub > 0 then fila.subs = sub end
        end
        out[#out + 1] = fila
    end
    return out
end

-- Firma de un resumen (para escribirlo solo cuando cambia): claves ordenadas, recursiva.
function M.firma(r)
    if type(r) ~= "table" then return tostring(r) end
    local claves = {}
    for k in pairs(r) do claves[#claves + 1] = tostring(k) end
    table.sort(claves)
    local partes = {}
    for _, k in ipairs(claves) do
        local v = r[k]
        if v == nil then v = r[tonumber(k)] end
        partes[#partes + 1] = k .. "=" .. M.firma(v)
    end
    return "{" .. table.concat(partes, ",") .. "}"
end

-- Longitud del coche en metros. INFERENCE: GetLength devuelve cm (un coche de la M3A ≈ 26 m);
-- si el valor ya parece estar en metros (< 200) se deja.
function M.metros(l)
    if type(l) ~= "number" then return nil end
    if l > 200 then return l / 100 end
    return l
end

-- Distancia desde la CABEZA del tren hasta el punto de parada, en el sentido de la marcha (m):
-- positiva = el punto está por delante; negativa = ya se ha pasado.
--   longitudinal: proyección (centro del coche → objetivo) sobre el eje del coche, con signo.
--   velocidad: GetForwardsVelocity (m/s, con signo respecto al mismo eje).
--   longitud: GetLength del coche de cabina.
--   memo: tabla que guarda el último sentido de la marcha (cuando el tren está parado).
-- Supuestos (INFERENCE, por comprobar en el juego): el origen del actor es el centro del coche y la
-- cabina que se conduce va en cabeza.
M.VEL_SENTIDO = 0.3 -- m/s: por debajo, el sentido de la marcha no se cambia

function M.cabeza(longitudinal, velocidad, longitud, memo)
    if type(longitudinal) ~= "number" then return nil end
    memo = memo or {}
    if type(velocidad) == "number" and math.abs(velocidad) >= M.VEL_SENTIDO then
        memo.sentido = velocidad > 0 and 1 or -1
    end
    local s = memo.sentido
    if s == nil then
        -- Sin marcha todavía: se supone que el punto está por delante.
        s = longitudinal >= 0 and 1 or -1
    end
    local mitad = (M.metros(longitud) or 0) / 2
    return longitudinal * s - mitad
end

return M
