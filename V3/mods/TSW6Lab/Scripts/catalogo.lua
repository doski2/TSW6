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

function M.mandos(ue, actor, props, listas)
    local out = {}
    local comps, err = ue.componentes_mando(actor)
    local claves = {}
    for k in pairs(listas or {}) do claves[#claves + 1] = k end
    table.sort(claves)
    for _, c in ipairs(comps) do
        local fila = { nombre = c.nombre, clase = c.clase, valores = {} }
        for _, p in ipairs(props) do
            local v = ue.leer_prop(c.obj, p)
            if v ~= nil then fila.valores[nombres.mando(c.nombre or "?", p)] = v end
        end
        for _, k in ipairs(claves) do
            local l = ue.lista_structs and ue.lista_structs(c.obj, listas[k].prop, listas[k].campos)
            if l and #l > 0 then fila[k] = l end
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
function M.contexto(ue, pc, props_objetivo, actor, cfg)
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
    -- 20261120a: pasos del servicio, geometría de la parada, formación y clima.
    if obj and info then
        local pasos = require("pasos")
        local arbol = pasos.resumen(ue, info.raiz or obj, 3, 60)
        if #arbol > 0 then ctx.pasos = arbol end
        local pc_carga, i_carga = pasos.carga(ue, info.raiz, obj)
        if pc_carga then
            local props = {}
            for _, p in ipairs(props_objetivo or {}) do
                local v = valor.aplanar(ue.leer_crudo(pc_carga, p), 3, 20)
                if v ~= nil then props[p] = v end
            end
            for _, p in ipairs({ "DoorSide", "bWaitToComplete", "WaitTime", "bLockDoorsToComplete",
                                 "bCheckForUnloading", "bCargoCancelled" }) do
                local v = valor.aplanar(ue.leer_crudo(pc_carga, p), 3, 20)
                if v ~= nil then props[p] = v end
            end
            ctx.paso_carga = { clase = ue.clase(pc_carga), indice = i_carga, props = props }
        end
        if actor then
            local g, eg = ue.geometria_parada(actor, obj)
            if g then ctx.parada = g else errores[#errores + 1] = "parada: " .. tostring(eg) end
        end
    end
    if actor then
        local tl, et = ue.tren_lento(actor, { sin_anden = cfg and cfg.LEER_ANDEN == false })
        if tl then ctx.tren = tl else errores[#errores + 1] = "tren: " .. tostring(et) end
        local tr = ue.tren_rapido(actor)
        if tr then ctx.tren_marcha = tr end
        local f, ef = ue.formacion(actor)
        if f then ctx.formacion = f else errores[#errores + 1] = "formación: " .. tostring(ef) end
    end
    local cl, ec = ue.clima()
    if cl then ctx.clima = cl else errores[#errores + 1] = "clima: " .. tostring(ec) end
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
    cat.mandos, err = M.mandos(ue, actor, cfg.PROPS_MANDO, cfg.LISTAS_MANDO)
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
    cat.contexto, errs = M.contexto(ue, pc, cfg.PROPS_OBJETIVO, actor, cfg)
    for _, e in ipairs(errs) do cat.errores[#cat.errores + 1] = e end
    cat.resumen.mandos = #cat.mandos
    cat.resumen.nodos = #cat.nodos
    return cat
end

return M
