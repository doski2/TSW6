-- Lectura de una lista de nombres canónicos (la «suscripción» del lab, fichero captura.txt).
-- plan(): se calcula una vez. leer(): se llama en cada muestra y devuelve { nombre = valor }.
-- Las llamadas caras (DriverAid, TrackData, HUD, objetivo) se hacen como mucho una vez por muestra.
local nombres = require("comun_nombres")
local valor = require("valor")

local M = {}

function M.plan(lista)
    local plan, malos = {}, {}
    for _, nombre in ipairs(lista) do
        local p = nombres.partir(nombre)
        if p then
            p.nombre = nombre
            plan[#plan + 1] = p
        else
            malos[#malos + 1] = nombre
        end
    end
    return plan, malos
end

-- Memoriza fn() durante una muestra: false = ya se intentó y falló.
local function una_vez(cache, clave, fn)
    local v = cache[clave]
    if v == nil then
        v = fn() or false
        cache[clave] = v
    end
    return v or nil
end

-- Lo lento (TrackData, objetivo del HUD) se lee 1 de cada `ctx.lento_cada` muestras y, entre medias,
-- se repite el último valor. Clave de la caché → ¿es lenta?
local LENTAS = { td = true, obj = true, dist = true, hora = true }

-- ctx = { actor, pc, rt = runtime o nil, comps = caché de componentes, lento_cada = n }
function M.leer(ue, ctx, plan, pin)
    local valores, fallos = {}, 0
    ctx.n = (ctx.n or 0) + 1
    ctx.ultimo = ctx.ultimo or {}
    local toca_lento = ((ctx.n - 1) % (ctx.lento_cada or 1)) == 0
    -- Caché de esta muestra; las claves lentas reutilizan el último valor si no les toca.
    local cache = setmetatable({}, { __index = function(_, k)
        if LENTAS[k] and not toca_lento then return ctx.ultimo[k] end
        return nil
    end, __newindex = function(t, k, v)
        if LENTAS[k] then ctx.ultimo[k] = v end
        rawset(t, k, v)
    end })
    ctx.comps = ctx.comps or {}
    for _, p in ipairs(plan) do
        local v
        if p.tipo == "sim" then
            if ctx.rt then v = ue.leer_sim(ctx.rt, p.nodo, p.param, pin) end
        elseif p.tipo == "hud" then
            local t = una_vez(cache, "hud:" .. p.funcion, function() return ue.hud(ctx.actor, p.funcion) end)
            if t and p.campo then v = t[p.campo] end
        elseif p.tipo == "mando" then
            local c = ctx.comps[p.componente]
            if c == nil then
                c = ue.componente(ctx.actor, p.componente) or false
                ctx.comps[p.componente] = c
            end
            if c then v = ue.leer_prop(c, p.propiedad) end
        elseif p.tipo == "actor" then
            v = ue.leer_prop(ctx.actor, p.propiedad)
        elseif p.tipo == "driveraid" then
            local t
            if p.grupo == "Data" then
                t = una_vez(cache, "da", function() return ue.driver_aid(ctx.pc) end)
            elseif p.grupo == "TrackData" then
                t = una_vez(cache, "td", function() return ue.track_data(ctx.pc) end)
            end
            if t then v = valor.aplanar(valor.campo(t, p.campo)) end
        elseif p.tipo == "objetivo" then
            if p.dato == "Distancia" then
                v = una_vez(cache, "dist", function() return ue.distancia_objetivo() end)
            else
                local o = una_vez(cache, "obj", function()
                    local obj, clase, info = ue.objetivo()
                    if obj then return { obj = obj, clase = clase, info = info or {} } end
                    return nil
                end)
                if o then
                    if p.dato == "Clase" then
                        v = o.clase
                    elseif p.dato == "Cadena" then
                        v = o.info.cadena
                    elseif p.dato == "Nombre" then
                        v = valor.aplanar(ue.leer_crudo(o.obj, "ObjectiveName"))
                    elseif p.dato == "Descripcion" then
                        v = valor.aplanar(ue.leer_crudo(o.obj, "ObjectiveDescription"))
                    elseif p.dato == "Servicio" then
                        v = valor.aplanar(ue.leer_crudo(o.info.raiz or o.obj, "ServiceName"))
                    elseif p.dato == "DistanciaParada" then
                        -- El objetivo se busca a 1 Hz, pero la distancia se calcula en cada muestra.
                        v = cache.dpar
                        if v == nil then
                            v = ue.distancia_parada(ctx.actor, o.obj)
                            rawset(cache, "dpar", v or false)
                        end
                        v = v or nil
                    elseif p.propiedad then
                        v = ue.leer_prop(o.obj, p.propiedad)
                    end
                end
            end
        end
        if p.tipo == "juego" and p.dato == "Hora" then
            v = una_vez(cache, "hora", function() return ue.hora() end)
        end
        if p.tipo == "carga" then
            ctx.carga = ctx.carga or {}
            local c = una_vez(cache, "carga", function() return ue.carga(ctx.actor, ctx.carga) end)
            if c then v = c[p.dato] end
        end
        if v == nil then fallos = fallos + 1 else valores[p.nombre] = v end
    end
    return valores, fallos
end

return M
