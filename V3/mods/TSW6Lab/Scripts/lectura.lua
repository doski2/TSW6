-- Lectura de una lista de nombres canónicos (la «suscripción» del lab, fichero captura.txt).
-- plan(): se calcula una vez. leer(): se llama en cada muestra y devuelve { nombre = valor }.
local nombres = require("comun_nombres")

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

-- ctx = { actor = ..., rt = runtime o nil, comps = cache de componentes por nombre }
function M.leer(ue, ctx, plan, pin)
    local valores, fallos = {}, 0
    local hud_cache = {}
    ctx.comps = ctx.comps or {}
    for _, p in ipairs(plan) do
        local v
        if p.tipo == "sim" then
            if ctx.rt then v = ue.leer_sim(ctx.rt, p.nodo, p.param, pin) end
        elseif p.tipo == "hud" then
            local t = hud_cache[p.funcion]
            if t == nil then
                t = ue.hud(ctx.actor, p.funcion) or false
                hud_cache[p.funcion] = t
            end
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
        end
        if v == nil then fallos = fallos + 1 else valores[p.nombre] = v end
    end
    return valores, fallos
end

return M
