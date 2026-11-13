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

    -- Controlador, DriverAid, TrackData y objetivo del HUD (R-14).
    local fname = setmetatable({}, { __index = { ToString = function() return "Croton-Harmon" end } })
    ue.llamadas_da = 0
    function ue.driver_aid(_)
        ue.llamadas_da = ue.llamadas_da + 1
        if opts.sin_controlador then return nil, "objeto no válido" end
        return { distanceToSignal = 46354.5, signalAspectClass = 2, gradient = -0.15,
                 speedLimit = { Value = 13.4112 }, formationMaxSpeed = 3.402823466e38,
                 nextSignals = { { distanceToNextSignal = 46354.5 }, { distanceToNextSignal = 98000 } } }
    end
    function ue.track_data(_)
        if opts.sin_controlador then return nil, "objeto no válido" end
        return { Stations = { { StationName = fname, DistanceToStationCM = 120000, PlatformLength = 18000, MarkerType = 0 } } }
    end
    local texto = function(s) return setmetatable({}, { __index = { ToString = function() return s end } }) end
    local objetivo = { bIsConditionMet = false, CurrentTime = 12.5, MinimumTime = { Ticks = 300000000 },
                       ObjectiveName = texto("Intercambio de pasajeros"), ObjectiveDescription = texto("Croton-Harmon") }
    local servicio = { ServiceName = texto("2000"), CurrentSubActionIndex = 3 }
    ue.llamadas_obj = 0
    function ue.objetivo()
        ue.llamadas_obj = ue.llamadas_obj + 1
        if opts.sin_objetivo then return nil, "sin objetivo actual" end
        return objetivo, "ObjectiveActionCargoComponent",
            { raiz = servicio, cadena = { "ObjectiveAction_ServiceBP_C", "ObjectiveActionCargoComponent" } }
    end
    function ue.distancia_objetivo()
        if opts.sin_objetivo then return nil, "sin TS2HUDObjectiveWidget" end
        return 1234.5
    end
    function ue.leer_crudo(obj, prop) return obj and obj[prop] end
    ue.llamadas_dpar = 0
    function ue.distancia_parada(_, obj)
        ue.llamadas_dpar = ue.llamadas_dpar + 1
        if not obj then return nil, "sin objetivo" end
        return 250 - ue.llamadas_dpar -- el tren se acerca 1 m por muestra
    end
    function ue.hora() return "06:36:12" end
    function ue.carga(_, _)
        if opts.sin_carga then return nil, "sin PassengerCargoModelComponent" end
        return { Pasajeros = 42, Llenado = 0.35, EnRango = true, Masa = 3150 }
    end
    return ue
end

return M
