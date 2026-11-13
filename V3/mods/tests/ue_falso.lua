-- Adaptador UE falso con la misma interfaz que TSW6Lab/Scripts/ue.lua.
-- Imita una M3A mínima: dos mandos y un grafo con dos nodos.
local M = {}

function M.nuevo(opts)
    opts = opts or {}
    local mando_mc = { CurrentInputValue = 0.27, CurrentNotchID = 2, bInputEnabled = true }
    local mando_rev = { CurrentInputValue = 0.666 }
    local sim = {
        ["BrakeCylinder_1"] = { Pressure = 101305.8, PistonForce = 0 },
        ["BP (AirPipe)"] = { Pressure = 973439.5 },
    }
    local actor = {
        clase = "RVM_NYH_MNR_M3a-B_C",
        MasterController = mando_mc,
        Reverser = mando_rev,
        hud = { HUD_GetSpeed = { ["Speed (ms)"] = 12.5 } },
    }
    local ue = { llamadas_sim = 0, actor = actor }

    function ue.valido(obj) return obj ~= nil end
    function ue.clase(a) return a and a.clase end
    function ue.componentes_mando(_)
        if opts.sin_mandos then return {}, "no encuentro la clase VirtualHIDComponent" end
        return {
            { nombre = "Reverser", clase = "IrregularLeverComponent", obj = mando_rev },
            { nombre = "MasterController", clase = "IrregularLeverComponent", obj = mando_mc },
        }
    end
    function ue.componente(a, nombre) return a[nombre] end
    function ue.leer_prop(obj, prop)
        local v = obj and obj[prop]
        if type(v) == "number" or type(v) == "boolean" then return v end
        return nil
    end
    function ue.runtime(_)
        if opts.sin_runtime then return nil, "GetSimulation no devolvió un runtime válido" end
        return sim
    end
    function ue.nodos_sim(rt)
        if opts.sin_lista_nodos then return {} end
        local out = {}
        for k in pairs(rt) do out[#out + 1] = k end
        table.sort(out)
        return out
    end
    function ue.leer_sim(rt, nodo, param, _)
        ue.llamadas_sim = ue.llamadas_sim + 1
        local n = rt[nodo]
        if not n then return nil, "nodo inexistente" end
        if n[param] == nil then return nil, "parámetro inexistente" end
        return n[param]
    end
    function ue.hud(a, fn)
        local t = a.hud[fn]
        if not t then return nil, "sin función" end
        return t
    end
    return ue
end

return M
