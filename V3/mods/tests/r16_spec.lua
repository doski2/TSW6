---@diagnostic disable: undefined-field
-- R-16: segundo cartel y segundo semáforo, desde las propiedades del panel de ruta del HUD.
local nombres = require("comun_nombres")
local lectura = require("lectura")
local ue_falso = require("ue_falso")

describe("nombres R-16", function()
    it("reconoce HUD.Ruta", function()
        assert.are.same({ tipo = "ruta", dato = "Carteles" }, nombres.partir("HUD.Ruta.Carteles"))
        assert.are.same({ tipo = "ruta", dato = "Clase" }, nombres.partir("HUD.Ruta.Clase"))
        assert.are.same({ tipo = "ruta", propiedad = "MaxShown" }, nombres.partir("HUD.Ruta.Property.MaxShown"))
        assert.is_nil(nombres.partir("HUD.Ruta.Otro"))
    end)
end)

describe("lectura R-16", function()
    local lista = { "HUD.Ruta.Clase", "HUD.Ruta.Carteles", "HUD.Ruta.Semaforos", "HUD.Ruta.Estaciones",
                    "HUD.Ruta.Property.MaxShown" }

    it("lee las listas del panel de ruta (la propiedad con espacios incluida) con un solo widget por muestra", function()
        local ue = ue_falso.nuevo()
        local v, fallos = lectura.leer(ue, { actor = ue.actor, pc = {} }, lectura.plan(lista), -1)
        assert.are.equal(0, fallos)
        assert.are.equal(1, ue.llamadas_ruta)
        assert.are.equal("HUDRouteInfoPanelWidget_C", v["HUD.Ruta.Clase"])
        assert.are.same({ { v_ms = 20.1168, dist_cm = 41000, tipo = 1 }, { v_ms = 8.9408, dist_cm = 93000, tipo = 1 } },
            v["HUD.Ruta.Carteles"])
        assert.are.same({ { aspecto = 1, dist_cm = 60000 } }, v["HUD.Ruta.Semaforos"])
        assert.are.same({ { nombre = "Scarsdale", dist_cm = 166000, anden_cm = 18000, marcador = 0 } }, v["HUD.Ruta.Estaciones"])
        assert.are.equal(3, v["HUD.Ruta.Property.MaxShown"])
    end)

    it("sin widget de ruta, cuenta fallos sin romperse", function()
        local ue = ue_falso.nuevo({ sin_ruta = true })
        local v, fallos = lectura.leer(ue, { actor = ue.actor, pc = {} }, lectura.plan(lista), -1)
        assert.are.same({}, v)
        assert.are.equal(#lista, fallos)
    end)

    it("20261209b: lee los widgets hijos de la barra de ruta, uno por marca", function()
        local ue = ue_falso.nuevo()
        local plan = lectura.plan({ "HUD.Ruta.CartelesHUD", "HUD.Ruta.SemaforosHUD", "HUD.Ruta.Tamanos", "HUD.Ruta.Instancias" })
        local ctx = { actor = ue.actor, pc = {}, lento_cada = 10 }
        local v, fallos = lectura.leer(ue, ctx, plan, -1)
        assert.are.equal(0, fallos)
        assert.are.same({ { visible = true, v_ms = 17.8816, dist = 54800, tipo = 1, rango = 1500 },
                          { visible = true, v_ms = 15.6464, dist = 120000, tipo = 1, rango = 1500 } },
            v["HUD.Ruta.CartelesHUD"])
        assert.are.same({ { visible = true, aspecto = 0, dist = 49300, rango = 1500 } }, v["HUD.Ruta.SemaforosHUD"])
        assert.are.same({ carteles = 0, semaforos = 0, estaciones = 0 }, v["HUD.Ruta.Tamanos"])
        assert.are.same({ panel = 2, cartel = 2, semaforo = 2 }, v["HUD.Ruta.Instancias"])
        lectura.leer(ue, ctx, plan, -1) -- las instancias son lentas: no se buscan otra vez
        assert.are.equal(1, ue.llamadas_inst)
    end)

    it("20261209c: lee todos los widgets de marca vivos y los paneles, a 1 Hz", function()
        local ue = ue_falso.nuevo()
        local plan = lectura.plan({ "HUD.Ruta.MarcasCarteles", "HUD.Ruta.MarcasSemaforos", "HUD.Ruta.Paneles" })
        local ctx = { actor = ue.actor, pc = {}, lento_cada = 10 }
        local v, fallos = lectura.leer(ue, ctx, plan, -1)
        assert.are.equal(0, fallos)
        assert.are.same({ nombre = "HUDRouteInfoSpeedLimitWidget_C_1", visible = true, padre = "Overlay",
                          v_ms = 17.8816, dist = 54800, tipo = 1, rango = 1500 }, v["HUD.Ruta.MarcasCarteles"][1])
        assert.are.equal(0, v["HUD.Ruta.MarcasSemaforos"][1].aspecto)
        assert.are.equal(2, v["HUD.Ruta.Paneles"][1].hijos_NextSpeeds)
        lectura.leer(ue, ctx, plan, -1)
        assert.are.equal(2, ue.llamadas_marcas) -- una por clase en la 1.ª muestra; la 2.ª repite
    end)
end)
