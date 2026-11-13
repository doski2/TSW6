-- Catálogo: qué expone el tren (0004). Se hace una vez, al pulsar F9, fuera de la captura.
--   mandos:  todos los VirtualHIDComponent del actor, con sus propiedades numéricas
--   nodos:   nombres de los nodos del grafo de Simulation
--   sim:     cada candidato «Simulation/<nodo>.<param>» leído desde Lua (para comparar con HTTP)
-- No sabe nada de UE: recibe el adaptador `ue` (real en el juego, falso en los tests).
local nombres = require("comun_nombres")

local M = {}

local function conjunto(lista)
    local s = {}
    for _, v in ipairs(lista) do s[v] = true end
    return s
end

function M.mandos(ue, actor, props)
    local out = {}
    local comps, err = ue.componentes_mando(actor)
    for _, c in ipairs(comps) do
        local fila = { nombre = c.nombre, clase = c.clase, valores = {} }
        for _, p in ipairs(props) do
            local v = ue.leer_prop(c.obj, p)
            if v ~= nil then fila.valores[nombres.mando(c.nombre or "?", p)] = v end
        end
        out[#out + 1] = fila
    end
    table.sort(out, function(a, b) return (a.nombre or "") < (b.nombre or "") end)
    return out, err
end

-- Lee cada candidato de Simulation. Estados: ok | sin_nodo | error | no_es_sim.
function M.sim(ue, rt, nodos, candidatos, pin)
    local hay_lista = #nodos > 0
    local existe = conjunto(nodos)
    local out, resumen = {}, { ok = 0, sin_nodo = 0, error = 0, no_es_sim = 0 }
    for _, nombre in ipairs(candidatos) do
        local p = nombres.partir(nombre)
        local fila
        if not p or p.tipo ~= "sim" then
            fila = { estado = "no_es_sim" }
        elseif hay_lista and not existe[p.nodo] then
            fila = { estado = "sin_nodo" }
        else
            local v, e = ue.leer_sim(rt, p.nodo, p.param, pin)
            if v ~= nil then fila = { estado = "ok", valor = v } else fila = { estado = "error", error = e } end
        end
        out[nombre] = fila
        resumen[fila.estado] = resumen[fila.estado] + 1
    end
    return out, resumen
end

-- Foto de lo que da el controlador y el HUD (R-14), aplanada, para descubrir los nombres reales.
function M.contexto(ue, pc, props_objetivo)
    local valor = require("valor")
    local ctx, errores = {}, {}
    local da, e1 = ue.driver_aid(pc)
    if da then ctx.driver_aid = valor.aplanar(da, 4, 20) else errores[#errores + 1] = "DriverAid: " .. tostring(e1) end
    local td, e2 = ue.track_data(pc)
    if td then ctx.track_data = valor.aplanar(td, 4, 20) else errores[#errores + 1] = "TrackData: " .. tostring(e2) end
    local obj, clase_o_err, info = ue.objetivo()
    if obj then
        local function props_de(o)
            local props = {}
            for _, p in ipairs(props_objetivo or {}) do
                local v = valor.aplanar(ue.leer_crudo(o, p), 3, 20)
                if v ~= nil then props[p] = v end
            end
            return props
        end
        ctx.objetivo = { clase = clase_o_err, props = props_de(obj), cadena = info and info.cadena }
        if info and info.raiz and info.raiz ~= obj then ctx.objetivo.servicio = props_de(info.raiz) end
    else
        errores[#errores + 1] = "objetivo: " .. tostring(clase_o_err)
    end
    local d, e3 = ue.distancia_objetivo()
    if d then ctx.distancia_objetivo = d else errores[#errores + 1] = "distancia objetivo: " .. tostring(e3) end
    return ctx, errores
end

function M.construir(ue, actor, candidatos, cfg, pc)
    local cat = {
        tipo = "catalogo",
        clase = ue.clase(actor),
        mandos = {},
        nodos = {},
        sim = {},
        resumen = {},
        errores = {},
    }
    local err
    cat.mandos, err = M.mandos(ue, actor, cfg.PROPS_MANDO)
    if err then cat.errores[#cat.errores + 1] = "mandos: " .. err end

    local rt, err_rt = ue.runtime(actor)
    if not rt then
        cat.errores[#cat.errores + 1] = "simulation: " .. tostring(err_rt)
    else
        local nodos, err_n = ue.nodos_sim(rt)
        cat.nodos = nodos
        if err_n then cat.errores[#cat.errores + 1] = "nodos: " .. err_n end
        cat.sim, cat.resumen.sim = M.sim(ue, rt, nodos, candidatos, cfg.PIN_SIM)
    end
    local errs
    cat.contexto, errs = M.contexto(ue, pc, cfg.PROPS_OBJETIVO)
    for _, e in ipairs(errs) do cat.errores[#cat.errores + 1] = e end
    cat.resumen.mandos = #cat.mandos
    cat.resumen.nodos = #cat.nodos
    return cat
end

return M
