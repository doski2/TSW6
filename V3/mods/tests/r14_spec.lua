---@diagnostic disable: undefined-field
-- R-14: DriverAid, TrackData, objetivo del HUD y conversión de valores de UE4SS.
local valor = require("valor")
local nombres = require("comun_nombres")
local lectura = require("lectura")
local catalogo = require("catalogo")
local config = require("config")
local ue_falso = require("ue_falso")

local function userdata_falso(metodos)
    return setmetatable({}, { __index = metodos })
end

describe("valor.aplanar", function()
    it("deja pasar escalares y quita NaN y FLT_MAX (= sin dato)", function()
        assert.are.equal(1.5, valor.aplanar(1.5))
        assert.is_true(valor.aplanar(true))
        assert.are.equal("x", valor.aplanar("x"))
        assert.is_nil(valor.aplanar(0 / 0))
        assert.is_nil(valor.aplanar(3.402823466e38))
    end)

    it("convierte FName/FText con :ToString y desenvuelve :get()", function()
        assert.are.equal("Croton", valor.aplanar(userdata_falso({ ToString = function() return "Croton" end })))
        assert.are.equal(7, valor.aplanar(userdata_falso({ get = function() return 7 end })))
    end)

    it("recorre TArray con :ForEach respetando el tope", function()
        local arr = userdata_falso({ ForEach = function(_, fn) for i = 1, 5 do fn(i, i * 10) end end })
        assert.are.same({ 10, 20, 30 }, valor.aplanar(arr, 4, 3))
    end)

    it("desenvuelve cantidades de un solo número (FSpeedQuantity)", function()
        assert.are.equal(13.4, valor.aplanar({ Value = 13.4 }))
    end)

    it("aplana structs y listas Lua anidadas", function()
        local v = valor.aplanar({ a = 1, b = { 1, 2 }, c = { x = 1, y = 2 }, d = 3.402823466e38 })
        assert.are.same({ a = 1, b = { 1, 2 }, c = { x = 1, y = 2 } }, v)
    end)

    it("busca campos sin importar la primera mayúscula", function()
        assert.are.equal(1, valor.campo({ distanceToSignal = 1 }, "DistanceToSignal"))
        assert.are.equal(2, valor.campo({ Gradient = 2 }, "gradient"))
        assert.is_nil(valor.campo(nil, "x"))
    end)
end)

describe("nombres R-14", function()
    it("reconoce DriverAid y el objetivo del HUD", function()
        assert.are.same({ tipo = "driveraid", grupo = "Data", campo = "DistanceToSignal" },
            nombres.partir("DriverAid.Data.DistanceToSignal"))
        assert.are.same({ tipo = "driveraid", grupo = "TrackData", campo = "Stations" },
            nombres.partir("DriverAid.TrackData.Stations"))
        assert.are.same({ tipo = "objetivo", dato = "Distancia" }, nombres.partir("HUD.Objetivo.Distancia"))
        assert.are.same({ tipo = "objetivo", dato = "Clase" }, nombres.partir("HUD.Objetivo.Clase"))
        assert.are.same({ tipo = "objetivo", propiedad = "bIsConditionMet" },
            nombres.partir("HUD.Objetivo.Property.bIsConditionMet"))
        assert.is_nil(nombres.partir("HUD.Objetivo.Otro"))
    end)
end)

describe("lectura R-14", function()
    local lista = {
        "DriverAid.Data.DistanceToSignal",
        "DriverAid.Data.SpeedLimit",
        "DriverAid.Data.Gradient",
        "DriverAid.Data.FormationMaxSpeed", -- FLT_MAX → fallo
        "DriverAid.Data.NextSignals",
        "DriverAid.TrackData.Stations",
        "HUD.Objetivo.Clase",
        "HUD.Objetivo.Distancia",
        "HUD.Objetivo.Property.bIsConditionMet",
        "HUD.Objetivo.Property.CurrentTime",
    }

    it("lee cada campo y llama a GetDriverAidData una sola vez por muestra", function()
        local ue = ue_falso.nuevo()
        local plan = lectura.plan(lista)
        local v, fallos = lectura.leer(ue, { actor = ue.actor, pc = {} }, plan, -1)
        assert.are.equal(1, ue.llamadas_da)
        assert.are.equal(46354.5, v["DriverAid.Data.DistanceToSignal"])
        assert.are.equal(13.4112, v["DriverAid.Data.SpeedLimit"])
        assert.are.equal(-0.15, v["DriverAid.Data.Gradient"])
        assert.are.same({ { distanceToNextSignal = 46354.5 }, { distanceToNextSignal = 98000 } }, v["DriverAid.Data.NextSignals"])
        assert.are.same({ { StationName = "Croton-Harmon", DistanceToStationCM = 120000, PlatformLength = 18000, MarkerType = 0 } },
            v["DriverAid.TrackData.Stations"])
        assert.are.equal("ObjectiveActionCargoComponent", v["HUD.Objetivo.Clase"])
        assert.are.equal(1234.5, v["HUD.Objetivo.Distancia"])
        assert.is_false(v["HUD.Objetivo.Property.bIsConditionMet"])
        assert.are.equal(12.5, v["HUD.Objetivo.Property.CurrentTime"])
        assert.are.equal(1, fallos)
    end)

    it("sin controlador ni objetivo, cuenta fallos sin romperse", function()
        local ue = ue_falso.nuevo({ sin_controlador = true, sin_objetivo = true })
        local plan = lectura.plan(lista)
        local v, fallos = lectura.leer(ue, { actor = ue.actor }, plan, -1)
        assert.are.same({}, v)
        assert.are.equal(#lista, fallos)
    end)
end)

describe("catálogo R-14", function()
    it("guarda la foto de DriverAid, TrackData y el objetivo", function()
        local ue = ue_falso.nuevo()
        local cat = catalogo.construir(ue, ue.actor, {}, config, {})
        local c = cat.contexto
        assert.are.equal(46354.5, c.driver_aid.distanceToSignal)
        assert.is_nil(c.driver_aid.formationMaxSpeed)
        assert.are.equal("Croton-Harmon", c.track_data.Stations[1].StationName)
        assert.are.equal("ObjectiveActionCargoComponent", c.objetivo.clase)
        assert.are.same({ Ticks = 300000000 }, c.objetivo.props.MinimumTime) -- FTimespan: ticks de 100 ns
        assert.is_false(c.objetivo.props.bIsConditionMet)
        assert.are.equal(1234.5, c.distancia_objetivo)
        assert.are.same({}, cat.errores)
    end)

    it("anota lo que falta", function()
        local ue = ue_falso.nuevo({ sin_controlador = true, sin_objetivo = true })
        local cat = catalogo.construir(ue, ue.actor, {}, config, nil)
        assert.are.equal(4, #cat.errores)
    end)
end)

describe("objetivo: cadena desde el servicio hasta el paso", function()
    it("lee nombre, descripción, servicio y cadena", function()
        local ue = ue_falso.nuevo()
        local plan = lectura.plan({ "HUD.Objetivo.Cadena", "HUD.Objetivo.Nombre", "HUD.Objetivo.Descripcion",
                                    "HUD.Objetivo.Servicio" })
        local v, fallos = lectura.leer(ue, { actor = ue.actor, pc = {} }, plan, -1)
        assert.are.same({ "ObjectiveAction_ServiceBP_C", "ObjectiveActionCargoComponent" }, v["HUD.Objetivo.Cadena"])
        assert.are.equal("Intercambio de pasajeros", v["HUD.Objetivo.Nombre"])
        assert.are.equal("Croton-Harmon", v["HUD.Objetivo.Descripcion"])
        assert.are.equal("2000", v["HUD.Objetivo.Servicio"])
        assert.are.equal(0, fallos)
    end)

    it("el catálogo guarda el paso, la cadena y las propiedades del servicio", function()
        local ue = ue_falso.nuevo()
        local o = catalogo.construir(ue, ue.actor, {}, config, {}).contexto.objetivo
        assert.are.equal("Intercambio de pasajeros", o.props.ObjectiveName)
        assert.are.equal(2, #o.cadena)
        assert.are.equal("2000", o.servicio.ServiceName)
        assert.are.equal(3, o.servicio.CurrentSubActionIndex)
    end)
end)

describe("lectura lenta (TrackData y objetivo, 1 de cada N muestras)", function()
    it("lee el objetivo 1 vez cada 10 muestras y repite el último valor entre medias", function()
        local ue = ue_falso.nuevo()
        local plan = lectura.plan({ "HUD.Objetivo.Clase", "DriverAid.Data.DistanceToSignal" })
        local ctx = { actor = ue.actor, pc = {}, lento_cada = 10 }
        for _ = 1, 25 do
            local v, fallos = lectura.leer(ue, ctx, plan, -1)
            assert.are.equal("ObjectiveActionCargoComponent", v["HUD.Objetivo.Clase"])
            assert.are.equal(0, fallos)
        end
        assert.are.equal(3, ue.llamadas_obj) -- muestras 1, 11 y 21
        assert.are.equal(25, ue.llamadas_da) -- DriverAid es barato: en todas
    end)
end)

describe("distancia a la parada y carga de pasajeros", function()
    it("calcula la distancia en cada muestra aunque el objetivo se busque a 1 Hz", function()
        local ue = ue_falso.nuevo()
        local plan = lectura.plan({ "HUD.Objetivo.DistanciaParada" })
        local ctx = { actor = ue.actor, pc = {}, lento_cada = 10 }
        local d = {}
        for i = 1, 12 do d[i] = lectura.leer(ue, ctx, plan, -1)["HUD.Objetivo.DistanciaParada"] end
        assert.are.equal(2, ue.llamadas_obj)   -- muestras 1 y 11
        assert.are.equal(12, ue.llamadas_dpar) -- en todas
        assert.are.equal(249, d[1])
        assert.are.equal(238, d[12])
    end)

    it("lee la carga del coche de cabina", function()
        local ue = ue_falso.nuevo()
        local plan = lectura.plan({ "Carga.Pasajeros", "Carga.Llenado", "Carga.EnRango", "Carga.Masa" })
        local v, fallos = lectura.leer(ue, { actor = ue.actor }, plan, -1)
        assert.are.same({ ["Carga.Pasajeros"] = 42, ["Carga.Llenado"] = 0.35, ["Carga.EnRango"] = true, ["Carga.Masa"] = 3150 }, v)
        assert.are.equal(0, fallos)
    end)

    it("sin carga, cuenta fallos", function()
        local ue = ue_falso.nuevo({ sin_carga = true })
        local _, fallos = lectura.leer(ue, { actor = ue.actor }, lectura.plan({ "Carga.Pasajeros" }), -1)
        assert.are.equal(1, fallos)
    end)

    it("reconoce los nombres nuevos", function()
        assert.are.same({ tipo = "carga", dato = "Pasajeros" }, nombres.partir("Carga.Pasajeros"))
        assert.is_nil(nombres.partir("Carga.Otra"))
        assert.are.same({ tipo = "objetivo", dato = "DistanciaParada" }, nombres.partir("HUD.Objetivo.DistanciaParada"))
    end)
end)

describe("hora del juego", function()
    it("lee Juego.Hora a 1 Hz", function()
        local ue = ue_falso.nuevo()
        local v = lectura.leer(ue, { actor = ue.actor }, lectura.plan({ "Juego.Hora" }), -1)
        assert.are.equal("06:36:12", v["Juego.Hora"])
        assert.are.same({ tipo = "juego", dato = "Hora" }, nombres.partir("Juego.Hora"))
        assert.is_nil(nombres.partir("Juego.Otra"))
    end)
end)

describe("ue.tren_lento: el lado con las puertas desbloqueadas", function()
    local ue = require("ue")
    local function actor(puertas)
        local rv = { IsValid = function() return true end, GetDoorSidesForDoorLockState = puertas }
        return { RailVehiclePhysicsComponent = rv }
    end

    it("TSW 6: un parámetro", function()
        local r = ue.tren_lento(actor(function(_, estado, ...)
            assert(select("#", ...) == 0, "sobran parámetros")
            return estado == 0 and 2 or 0
        end))
        assert.are.equal(2, r.LadoDesbloqueado)
    end)

    it("TSW 7: dos, y el segundo pide toda la formación", function()
        local r = ue.tren_lento(actor(function(_, estado, formacion)
            assert(formacion ~= nil, "falta un parámetro")
            return estado == 0 and formacion and 1 or 0
        end))
        assert.are.equal(1, r.LadoDesbloqueado)
    end)
end)
