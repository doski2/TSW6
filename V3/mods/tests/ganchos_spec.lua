---@diagnostic disable: undefined-field
-- R-16, vía 2: los ganchos en las funciones que pintan la barra de ruta.
local nombres = require("comun_nombres")
local lectura = require("lectura")
local ganchos = require("ganchos")
local ue_real = require("ue")
local ue_falso = require("ue_falso")

local function envuelto(v) return { get = function() return v end } end
local function arr(t)
    return envuelto(setmetatable({}, { __index = { ForEach = function(_, fn)
        for i, e in ipairs(t) do fn(i, envuelto(e)) end
    end } }))
end

-- Juego falso: guarda los ganchos registrados y deja llamarlos como lo haría el HUD.
local function montar(opts)
    opts = opts or {}
    local j = { t = 10, puestos = {}, buscadas = 0, sin = opts.sin or {} }
    local ue = { recorrer = ue_real.recorrer, campo_ruta = ue_real.campo_ruta }
    function ue.ruta_clase(clase)
        j.buscadas = j.buscadas + 1
        if j.sin[clase] then return nil, "sin " .. clase end
        return "/Game/HUD/X.X_C/" .. clase
    end
    local g = ganchos.nuevo(ue, function(ruta, fn)
        if opts.falla then error("no existe la función") end
        j.puestos[ruta] = fn
        return 1, 2
    end, function(ruta, pre, post)
        assert(pre == 1 and post == 2)
        j.puestos[ruta] = nil
    end, function() return j.t end, { datos = opts.datos })
    function j.llamar(funcion, ...)
        for ruta, fn in pairs(j.puestos) do
            if ruta:match(":" .. funcion .. "$") then fn(envuelto({}), ...) end
        end
    end
    function j.cuantos() local n = 0; for _ in pairs(j.puestos) do n = n + 1 end; return n end
    function j.cartel(mph, dist) j.llamar("SetSpeed", envuelto(mph), envuelto({ Value = mph * 0.44704 }), envuelto(dist), envuelto(1), envuelto({})) end
    return g, j
end

describe("ganchos R-16", function()
    it("reconoce los nombres", function()
        assert.are.same({ tipo = "ruta", dato = "GanchoCarteles", gancho = true }, nombres.partir("HUD.Ruta.GanchoCarteles"))
        assert.are.same({ tipo = "ruta", dato = "Ganchos", gancho = true }, nombres.partir("HUD.Ruta.Ganchos"))
    end)

    it("copia las listas que recibe el panel", function()
        local g, j = montar()
        g:poner()
        j.llamar("UpdateSpeedLimitInfo", envuelto(41000), envuelto({ Value = 20.1 }),
            arr({ { Value = { Value = 20.1 }, DistanceToNextSpeedLimit = 41000, RestrictionType = 1 },
                  { Value = { Value = 8.9 }, DistanceToNextSpeedLimit = 93000, RestrictionType = 1 } }), envuelto({ Value = 26.8 }))
        j.llamar("UpdateNextSignalInfo", envuelto(60000), envuelto(1), arr({ { Value = 1, DistanceToNextSignal = 60000 } }))
        assert.are.same({ { v_ms = 20.1, dist = 41000, tipo = 1 }, { v_ms = 8.9, dist = 93000, tipo = 1 } }, g:leer("GanchoCarteles"))
        assert.are.same({ { aspecto = 1, dist = 60000 } }, g:leer("GanchoSemaforos"))
    end)

    it("de los carteles, solo los cambios de velocidad, también si pintan los dos paneles", function()
        local g, j = montar()
        g:poner()
        local function c(v, d) return { Value = { Value = v }, DistanceToNextSpeedLimit = d, RestrictionType = 0 } end
        for _ = 1, 2 do
            j.llamar("UpdateSpeedLimitInfo", envuelto(1), envuelto({}),
                arr({ c(20, 100), c(20, 200), c(9, 300), c(9, 400), c(20, 500) }), envuelto({}))
        end
        local d = {}
        for i, f in ipairs(g:leer("GanchoCarteles")) do d[i] = f.dist end
        assert.are.same({ 100, 300, 500 }, d)
    end)

    it("con opts.datos solo pone los que se piden (el puente)", function()
        local g, j = montar({ datos = { GanchoCarteles = true } })
        g:poner()
        assert.are.equal(1, j.cuantos())
        assert.is_nil(g:leer("GanchoSemaforos"))
    end)

    it("junta las marcas de un fotograma, sin las repetidas del otro panel, y no mezcla fotogramas", function()
        local g, j = montar()
        g:poner()
        j.cartel(45, 400); j.cartel(20, 900); j.cartel(45, 400); j.cartel(20, 900)
        j.llamar("SetSignalColor", envuelto({ Value = 2, DistanceToNextSignal = 700 }))
        assert.are.equal(2, #g:leer("GanchoMarcasCarteles"))
        assert.are.same({ { aspecto = 2, dist = 700 } }, g:leer("GanchoMarcasSemaforos"))
        j.t = j.t + 0.016 -- el fotograma siguiente no toca: solo se cuenta
        j.cartel(45, 399)
        assert.are.equal(2, #g:leer("GanchoMarcasCarteles"))
        j.t = j.t + 0.1
        j.cartel(20, 850)
        assert.are.equal(850, g:leer("GanchoMarcasCarteles")[1].dist)
        assert.are.equal(1, #g:leer("GanchoMarcasCarteles"))
        assert.are.equal(6, g:leer("Ganchos").GanchoMarcasCarteles.llamadas)
        j.t = j.t + 2 -- el HUD ya no pinta: nada viejo
        assert.is_nil(g:leer("GanchoMarcasCarteles"))
    end)

    it("reintenta cada segundo la clase que aún no existe y no repite las puestas", function()
        local g, j = montar({ sin = { HUDRouteInfoSpeedLimitWidget_C = true } })
        g:poner()
        assert.are.equal(3, j.cuantos())
        assert.are.equal("sin HUDRouteInfoSpeedLimitWidget_C", g:leer("Ganchos").GanchoMarcasCarteles.error)
        j.sin = {}
        g:poner() -- demasiado pronto
        assert.are.equal(4, j.buscadas)
        j.t = j.t + 1
        g:poner()
        assert.are.equal(5, j.buscadas)
        assert.are.equal(4, j.cuantos())
        g:quitar()
        assert.are.equal(0, j.cuantos())
    end)

    it("un fallo se apunta y no sale del gancho", function()
        local g = montar({ falla = true })
        g:poner()
        assert.is_false(g:leer("Ganchos").GanchoCarteles.puesto)
        assert.is_truthy(g:leer("Ganchos").GanchoCarteles.error:find("no existe la función", 1, true))
        local g2, j2 = montar()
        g2:poner()
        j2.llamar("UpdateSpeedLimitInfo", envuelto(1), envuelto({}), envuelto(5), envuelto({})) -- no es una lista
        assert.are.equal(1, g2:leer("Ganchos").GanchoCarteles.errores)
    end)

    it("la lectura los da si el lab los pone y, sin ellos (puente), cuentan como fallo", function()
        local g, j = montar()
        g:poner()
        j.cartel(45, 400)
        local ue = ue_falso.nuevo()
        local plan = lectura.plan({ "HUD.Ruta.GanchoMarcasCarteles", "HUD.Ruta.Ganchos" })
        local ctx = { actor = ue.actor, pc = {}, lento_cada = 10, ganchos = g }
        local v, fallos = lectura.leer(ue, ctx, plan, -1)
        assert.are.equal(0, fallos)
        assert.are.equal(400, v["HUD.Ruta.GanchoMarcasCarteles"][1].dist)
        assert.are.equal(1, v["HUD.Ruta.Ganchos"].GanchoMarcasCarteles.llamadas)
        v, fallos = lectura.leer(ue, ctx, plan, -1) -- el diagnóstico, a 1 Hz
        assert.is_nil(v["HUD.Ruta.Ganchos"])
        assert.are.equal(0, fallos)
        _, fallos = lectura.leer(ue, { actor = ue.actor, pc = {} }, plan, -1)
        assert.are.equal(2, fallos)
    end)

    it("saca la ruta de la clase de un widget vivo", function()
        local w = { IsValid = function() return true end,
                    GetFullName = function() return "X_C /Engine/Transient.X_C_1" end,
                    GetFName = function() return { ToString = function() return "X_C_1" end } end,
                    GetClass = function() return { GetFullName = function() return "WidgetBlueprintGeneratedClass /Game/UI/X.X_C" end } end }
        local antes = rawget(_G, "FindAllOf")
        rawset(_G, "FindAllOf", function(c) return c == "X_C" and { w } or nil end)
        local ruta = ue_real.ruta_clase("X_C")
        local nada, err = ue_real.ruta_clase("Y_C")
        rawset(_G, "FindAllOf", antes)
        assert.are.equal("/Game/UI/X.X_C", ruta)
        assert.is_nil(nada)
        assert.are.equal("sin Y_C", err)
    end)
end)
