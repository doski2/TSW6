-- Adaptador UE falso con la misma interfaz que TSW6Lab/Scripts/ue.lua.
-- Imita una M3A mínima: dos mandos y un grafo con dos nodos.
local M = {}

function M.nuevo(opts)
    opts = opts or {}
    local mando_mc = {
        CurrentInputValue = 0.27, CurrentNotchID = 2, bInputEnabled = true,
        Notches = { -- como la M3A (export de V2, 2026-10-07); bBlocker inventado
            { MinimumInputValue = 0, MaximumInputValue = 0, bBlocker = false },
            { MinimumInputValue = 0.27, MaximumInputValue = 0.63, bBlocker = false },
            { MinimumInputValue = 0.64, MaximumInputValue = 0.64, bBlocker = true },
            { MinimumInputValue = 0.72, MaximumInputValue = 0.72, bBlocker = false },
        },
        ValueMap = { { InputValue = 0.72, OutputValue = 0, LinearOutputValueInterval = 0 } },
    }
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
    function ue.mismo(a, b) return a == b end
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
    function ue.lista_structs(obj, prop, campos)
        local arr = obj and obj[prop]
        if type(arr) ~= "table" then return nil, "sin " .. prop end
        local out = {}
        for i, e in ipairs(arr) do
            out[i] = {}
            for _, c in ipairs(campos) do out[i][c] = e[c] end
        end
        return out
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
    objetivo.clase = "ObjectiveActionCargoComponent"
    objetivo.DoorSide = 2
    -- Pasos del servicio (índices UE desde 0): 0 MoveTo, 1 Cargo, 2 MoveTo, 3 MoveTo (actual), 4 Cargo
    -- (= objetivo). El 3 lleva su propio paso de carga un nivel más abajo solo si opts.carga_anidada.
    local moveto = { clase = "ObjectiveAction_MoveToBP_C", State = 4, HasReachedLocation = false,
                     ObjectiveName = texto("DETÉNGASE EN EL LUGAR"), subs = {} }
    local carga_vieja = { clase = "ObjectiveActionCargoComponent", State = 8, bIsConditionMet = true, DoorSide = 1 }
    local carga_anidada = { clase = "ObjectiveActionCargoComponent", State = 0, bIsConditionMet = false, DoorSide = 1 }
    if opts.carga_anidada then moveto.subs = { carga_anidada } end
    local servicio = { clase = "ObjectiveAction_ServiceBP_C", ServiceName = texto("2000"), CurrentSubActionIndex = 3,
                       subs = { { clase = "ObjectiveAction_MoveToBP_C", State = 8 }, carga_vieja,
                                { clase = "ObjectiveAction_MoveToBP_C", State = 8 }, moveto, objetivo } }
    ue.pasos = { moveto = moveto, carga_vieja = carga_vieja, carga_anidada = carga_anidada, servicio = servicio }
    ue.llamadas_obj = 0
    function ue.objetivo()
        ue.llamadas_obj = ue.llamadas_obj + 1
        if opts.sin_objetivo then return nil, "sin objetivo actual" end
        if opts.hoja_moveto then
            return moveto, moveto.clase,
                { raiz = servicio, cadena = { "ObjectiveAction_ServiceBP_C", "ObjectiveAction_MoveToBP_C" } }
        end
        return objetivo, "ObjectiveActionCargoComponent",
            { raiz = servicio, cadena = { "ObjectiveAction_ServiceBP_C", "ObjectiveActionCargoComponent" } }
    end
    function ue.subacciones(o) return (o and o.subs) or {} end

    -- Formación, geometría de la parada y clima (20261120a). Longitudes en cm, como (se supone) el juego.
    ue.llamadas_tren_l, ue.llamadas_tren_r, ue.llamadas_geo, ue.llamadas_clima = 0, 0, 0, 0
    ue.vel = 10 -- m/s con signo (GetForwardsVelocity)
    ue.long = 120 -- m (proyección centro del coche → objetivo)
    function ue.tren_lento(_, cache)
        ue.llamadas_tren_l = ue.llamadas_tren_l + 1
        if opts.sin_tren then return nil, "sin RailVehicleComponent" end
        if cache then cache.coches = cache.coches or { 1, 2, 3, 4 } end
        return { Longitud = 2600, LongitudFormacion = 10400, MasaFormacion = 196000, MasaCoche = 49000,
                 Coches = 4, IndiceCabina = 1, DecelConfort = 0.447, LadoDesbloqueado = 0, AndenLado = 2 }
    end
    function ue.tren_rapido(_)
        ue.llamadas_tren_r = ue.llamadas_tren_r + 1
        if opts.sin_tren then return nil, "sin RailVehicleComponent" end
        return { VelocidadAdelante = ue.vel, DistanciaFrenado = 9000 }
    end
    function ue.formacion(_)
        if opts.sin_tren then return nil, "sin RailVehicleComponent" end
        return { { clase = "RVM_NYH_MNR_M3a-A_C", cabina = true, longitud = 2600, masa_kg = 49000 },
                 { clase = "RVM_NYH_MNR_M3a-B_C", cabina = false, longitud = 2600, masa_kg = 49000 } }
    end
    function ue.geometria_parada(_, obj)
        ue.llamadas_geo = ue.llamadas_geo + 1
        if not obj then return nil, "sin objetivo" end
        return { recta = math.abs(ue.long) + 0.5, longitudinal = ue.long, lateral = 0.5,
                 precision = 350, puntuacion = 80, en_marcador = false, longitud_formacion = 10400 }
    end
    function ue.clima()
        ue.llamadas_clima = ue.llamadas_clima + 1
        if opts.sin_clima then return nil, "sin WeatherManager2" end
        return { Lluvia = 0.6, Humedad = 0.8, Temperatura = 12 }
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
    -- Panel de ruta del HUD (R-16): las listas como propiedades; se leen con el lector real.
    local ue_real = require("ue")
    local function arr(t) -- un TArray de UE4SS: userdata con :ForEach y elementos envueltos (:get())
        return setmetatable({}, { __index = { ForEach = function(_, fn)
            for i, e in ipairs(t) do fn(i, { get = function() return e end }) end
        end } })
    end
    local w = { IsValid = function() return true end,
                ["Next Speed Limits"] = arr({ { Value = { Value = 20.1168 }, DistanceToNextSpeedLimit = 41000, RestrictionType = 1 },
                                              { Value = { Value = 8.9408 }, DistanceToNextSpeedLimit = 93000, RestrictionType = 1 } }),
                NextFoundSignals = arr({ { Value = 1, DistanceToNextSignal = 60000 } }),
                Stations = arr({ { StationName = texto("Scarsdale"), DistanceToStationCM = 166000, PlatformLength = 18000, MarkerType = 0 } }),
                MaxShown = 3 }
    -- 20261209b: un widget hijo por marca de la barra (las listas de arriba llegan vacías en el juego)
    local function hijo(t) t.IsValid = function() return true end; t.IsVisible = function() return true end; return t end
    local function capa(hijos) return { IsValid = function() return true end, GetAllChildren = function() return hijos end } end
    w.NextSpeeds = capa({ hijo({ ["Speed Quant"] = { Value = 17.8816 }, DistanceToNextSpeedLimit = 54800, RestrictionType = 1, Range = 1500 }),
                          hijo({ ["Speed Quant"] = { Value = 15.6464 }, DistanceToNextSpeedLimit = 120000, RestrictionType = 1, Range = 1500 }) })
    w.NextSignals = capa({ hijo({ AspectClass = 0, DistanceToNextSpeedLimit = 49300, Range = 1500 }) })
    ue.llamadas_ruta = 0
    function ue.ruta_hud()
        ue.llamadas_ruta = ue.llamadas_ruta + 1
        if opts.sin_ruta then return nil, "sin widget de ruta en el HUD" end
        return w, "HUDRouteInfoPanelWidget_C"
    end
    ue.lista_ruta = ue_real.lista_ruta
    ue.recorrer, ue.campo_ruta = ue_real.recorrer, ue_real.campo_ruta
    function ue.ruta_clase(clase) return "/Game/" .. clase end
    ue.hijos_ruta = ue_real.hijos_ruta
    function ue.tamanos_ruta(_, props)
        local out = {}
        for k in pairs(props) do out[k] = 0 end
        return out
    end
    ue.llamadas_marcas = 0
    function ue.marcas_ruta(clase, campos)
        ue.llamadas_marcas = ue.llamadas_marcas + 1
        local capa = clase == "HUDRouteInfoSpeedLimitWidget_C" and w.NextSpeeds or w.NextSignals
        local out = {}
        for i, h in ipairs(capa.GetAllChildren()) do
            local fila = { nombre = clase .. "_" .. i, visible = true, padre = "Overlay" }
            for clave, ruta in pairs(campos) do fila[clave] = ue_real.campo_ruta(h, ruta) end
            out[i] = fila
        end
        return out
    end
    function ue.paneles_ruta()
        return { { nombre = "HUDRouteInfoPanelWidget_C_1", visible = true, n_carteles = 0, n_semaforos = 0,
                   hijos_NextSpeeds = 2, hijos_NextSignals = 1 } }
    end
    ue.llamadas_inst = 0
    function ue.instancias(clases)
        ue.llamadas_inst = ue.llamadas_inst + 1
        local out = {}
        for k in pairs(clases) do out[k] = 2 end
        return out
    end
    function ue.hora() return "06:36:12" end
    function ue.carga(_, _)
        if opts.sin_carga then return nil, "sin PassengerCargoModelComponent" end
        return { Pasajeros = 42, Llenado = 0.35, EnRango = true, Masa = 3150 }
    end
    return ue
end

return M
