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
end)
