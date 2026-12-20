-- Lectura de una lista de nombres canónicos (la «suscripción» del lab, fichero captura.txt).
-- plan(): se calcula una vez. leer(): se llama en cada muestra y devuelve { nombre = valor }.
-- Las llamadas caras (DriverAid, TrackData, HUD, objetivo) se hacen como mucho una vez por muestra.
local nombres = require("comun_nombres")
local valor = require("valor")
local pasos = require("pasos")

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
local LENTAS = { td = true, obj = true, dist = true, hora = true, tren_l = true, clima = true,
                 pcarga = true, pasos = true, ruta_inst = true,
                 ruta_mc = true, ruta_ms = true, ruta_pan = true }

-- HUD.Objetivo.<dato> que salen de ue.geometria_parada → campo de su resultado.
local GEO = { Longitudinal = "longitudinal", Lateral = "lateral", Cabeza = true, Precision = "precision",
              Puntuacion = "puntuacion", EnMarcador = "en_marcador", LongitudFormacion = "longitud_formacion",
              RangoPrecision = "rango_precision" }

-- HUD.Ruta.<lista>: propiedades del panel de ruta (los nombres, de la cabecera del SDK; el primero
-- lleva espacios) y los campos de cada elemento. Velocidades en m/s, distancias en cm (INFERENCE:
-- como DriverAid; la prueba lo confirma frente a DistanceToNextSpeedLimit).
local RUTA = {
    Carteles = { props = { "Next Speed Limits", "NextSpeedLimits", "Next_Speed_Limits" },
                 campos = { v_ms = "Value.Value", dist_cm = "DistanceToNextSpeedLimit", tipo = "RestrictionType" } },
    Semaforos = { props = { "NextFoundSignals" },
                  campos = { aspecto = "Value", dist_cm = "DistanceToNextSignal" } },
    Estaciones = { props = { "Stations" },
                   campos = { nombre = "StationName", dist_cm = "DistanceToStationCM", anden_cm = "PlatformLength",
                              marcador = "MarkerType", nombre_marcador = "MarkerName" } },
}

-- HUD.Ruta.<…>HUD (20261209b): los widgets hijos de cada capa de la barra de ruta, uno por marca.
local HIJOS = {
    CartelesHUD = { capa = "NextSpeeds",
                    campos = { v_ms = "Speed Quant.Value", dist = "DistanceToNextSpeedLimit", tipo = "RestrictionType",
                               rango = "Range" } },
    SemaforosHUD = { capa = "NextSignals",
                     campos = { aspecto = "AspectClass", dist = "DistanceToNextSpeedLimit", rango = "Range" } },
}

-- ctx = { actor, pc, rt = runtime o nil, comps = caché de componentes, lento_cada = n }
-- Devuelve { nombre = valor }, cuántos fallaron y la lista de los que fallaron (para ciclo.fallos).
function M.leer(ue, ctx, plan, pin)
    local valores, fallos, fallidos = {}, 0, {}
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
        local v, omitir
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
                    if p.carga then
                        local pc = una_vez(cache, "pcarga", function()
                            local s, i = pasos.carga(ue, o.info.raiz, o.obj)
                            if s then return { obj = s, indice = i, clase = ue.clase(s) } end
                            return nil
                        end)
                        if pc then
                            if p.dato == "Clase" then v = pc.clase
                            elseif p.dato == "Indice" then v = pc.indice
                            elseif p.propiedad then v = valor.aplanar(ue.leer_crudo(pc.obj, p.propiedad), 2) end
                        end
                    elseif p.dato == "Clase" then
                        v = o.clase
                    elseif p.dato == "Cadena" then
                        v = o.info.cadena
                    elseif p.dato == "Nombre" then
                        v = valor.aplanar(ue.leer_crudo(o.obj, "ObjectiveName"))
                    elseif p.dato == "Descripcion" then
                        v = valor.aplanar(ue.leer_crudo(o.obj, "ObjectiveDescription"))
                    elseif p.dato == "Servicio" then
                        v = valor.aplanar(ue.leer_crudo(o.info.raiz or o.obj, "ServiceName"))
                    elseif GEO[p.dato] then
                        -- Geometría de la parada: cada muestra (como DistanciaParada).
                        local g = cache.geo
                        if g == nil then
                            g = ue.geometria_parada(ctx.actor, o.obj) or false
                            rawset(cache, "geo", g)
                        end
                        if g then
                            if p.dato == "Cabeza" then
                                local tl = una_vez(cache, "tren_l", function() return ue.tren_lento(ctx.actor, ctx.tren) end)
                                local tr = una_vez(cache, "tren_r", function() return ue.tren_rapido(ctx.actor) end)
                                ctx.sentido = ctx.sentido or {}
                                v = pasos.cabeza(g.longitudinal, tr and tr.VelocidadAdelante, tl and tl.Longitud, ctx.sentido)
                            else
                                v = g[GEO[p.dato]]
                            end
                        end
                    elseif p.dato == "Pasos" then
                        -- Lista larga: solo se escribe cuando cambia (si no, no cuenta como fallo).
                        local r = una_vez(cache, "pasos", function()
                            local r = pasos.resumen(ue, o.info.raiz or o.obj, 2, 40)
                            if #r == 0 then return nil end
                            return r
                        end)
                        if r then
                            local firma = pasos.firma(r)
                            if firma ~= ctx.firma_pasos then
                                ctx.firma_pasos = firma
                                v = r
                            else
                                omitir = true
                            end
                        end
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
        if p.tipo == "ruta" and p.gancho then
            -- Los ganchos los pone el lab (ganchos.lua); el puente no los tiene. El diagnóstico, a 1 Hz.
            if p.dato == "Ganchos" and not toca_lento then
                omitir = true
            elseif ctx.ganchos then
                v = ctx.ganchos:leer(p.dato)
            end
        elseif p.tipo == "ruta" then
            local r = una_vez(cache, "ruta", function()
                local w, clase = ue.ruta_hud()
                if w then return { w = w, clase = clase } end
                return nil
            end)
            if r then
                local lista = RUTA[p.dato]
                local hijos = HIJOS[p.dato]
                if p.dato == "Clase" then
                    v = r.clase
                elseif hijos then
                    v = ue.hijos_ruta(r.w, hijos.capa, hijos.campos)
                elseif p.dato == "Tamanos" then
                    v = ue.tamanos_ruta(r.w, { carteles = "Next Speed Limits", semaforos = "NextFoundSignals",
                                               estaciones = "Stations" })
                elseif p.dato == "MarcasCarteles" then
                    v = una_vez(cache, "ruta_mc", function()
                        return ue.marcas_ruta("HUDRouteInfoSpeedLimitWidget_C", HIJOS.CartelesHUD.campos)
                    end)
                elseif p.dato == "MarcasSemaforos" then
                    v = una_vez(cache, "ruta_ms", function()
                        return ue.marcas_ruta("HUDRouteInfoSignaleWidget_C", HIJOS.SemaforosHUD.campos)
                    end)
                elseif p.dato == "Paneles" then
                    v = una_vez(cache, "ruta_pan", function() return ue.paneles_ruta() end)
                elseif p.dato == "Instancias" then
                    v = una_vez(cache, "ruta_inst", function()
                        return ue.instancias({ panel = "HUDRouteInfoPanelWidget_C",
                                               cartel = "HUDRouteInfoSpeedLimitWidget_C",
                                               semaforo = "HUDRouteInfoSignaleWidget_C" })
                    end)
                elseif lista then
                    v = ue.lista_ruta(r.w, lista.props, lista.campos)
                elseif p.propiedad then
                    v = valor.aplanar(ue.leer_crudo(r.w, p.propiedad), 3)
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
        if p.tipo == "tren" then
            ctx.tren = ctx.tren or {}
            local t
            if p.lento then
                t = una_vez(cache, "tren_l", function() return ue.tren_lento(ctx.actor, ctx.tren) end)
            else
                t = una_vez(cache, "tren_r", function() return ue.tren_rapido(ctx.actor) end)
            end
            if t then v = t[p.dato] end
        end
        if p.tipo == "clima" then
            local c = una_vez(cache, "clima", function() return ue.clima() end)
            if c then v = c[p.dato] end
        end
        if v ~= nil then
            valores[p.nombre] = v
        elseif not omitir then
            fallos = fallos + 1
            fallidos[#fallidos + 1] = p.nombre
        end
    end
    return valores, fallos, fallidos
end

return M
