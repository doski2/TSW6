---@diagnostic disable: undefined-field
-- Build 20261120a: formación (Tren.*), geometría de la parada, pasos del servicio y clima.
local nombres = require("comun_nombres")
local lectura = require("lectura")
local catalogo = require("catalogo")
local config = require("config")
local pasos = require("pasos")
local ue_falso = require("ue_falso")

describe("nombres 20261120a", function()
    it("reconoce Tren.* (lentos y rápidos) y Clima.*", function()
        assert.are.same({ tipo = "tren", dato = "MasaFormacion", lento = true }, nombres.partir("Tren.MasaFormacion"))
        assert.are.same({ tipo = "tren", dato = "DistanciaFrenado", lento = false }, nombres.partir("Tren.DistanciaFrenado"))
        assert.is_nil(nombres.partir("Tren.Otra"))
        assert.are.same({ tipo = "clima", dato = "Lluvia" }, nombres.partir("Clima.Lluvia"))
        assert.is_nil(nombres.partir("Clima.Otra"))
    end)

    it("reconoce la geometría y el paso de carga del objetivo", function()
        assert.are.same({ tipo = "objetivo", dato = "Cabeza" }, nombres.partir("HUD.Objetivo.Cabeza"))
        assert.are.same({ tipo = "objetivo", dato = "Pasos" }, nombres.partir("HUD.Objetivo.Pasos"))
        assert.are.same({ tipo = "objetivo", carga = true, propiedad = "bIsConditionMet" },
            nombres.partir("HUD.Objetivo.Carga.Property.bIsConditionMet"))
        assert.are.same({ tipo = "objetivo", carga = true, dato = "Indice" }, nombres.partir("HUD.Objetivo.Carga.Indice"))
        assert.is_nil(nombres.partir("HUD.Objetivo.Carga.Otra"))
    end)
end)

describe("pasos.cabeza (distancia desde la cabeza del tren, con signo)", function()
    it("resta medio coche (GetLength en cm) en el sentido de la marcha", function()
        assert.are.equal(120 - 13, pasos.cabeza(120, 10, 2600, {}))
    end)

    it("si el eje del coche apunta hacia atrás, la velocidad negativa da la vuelta al signo", function()
        assert.are.equal(120 - 13, pasos.cabeza(-120, -10, 2600, {}))
    end)

    it("negativa cuando el punto ya se ha pasado", function()
        assert.are.equal(-5 - 13, pasos.cabeza(-5, 3, 2600, {}))
    end)

    it("parado conserva el último sentido de la marcha", function()
        local memo = {}
        pasos.cabeza(50, -8, 2600, memo)
        assert.are.equal(-1, memo.sentido)
        assert.are.equal(-(-13.6) - 13, pasos.cabeza(-13.6, 0, 2600, memo))
    end)

    it("sin marcha previa supone que el punto está delante", function()
        assert.are.equal(13.6 - 13, pasos.cabeza(-13.6, 0, 2600, {}))
    end)

    it("acepta la longitud en metros y sin longitud no resta nada", function()
        assert.are.equal(100 - 13, pasos.cabeza(100, 5, 26, {}))
        assert.are.equal(100, pasos.cabeza(100, 5, nil, {}))
        assert.is_nil(pasos.cabeza(nil, 5, 2600, {}))
    end)
end)

describe("pasos.carga (siguiente paso de cargar viajeros)", function()
    it("si la hoja ya es de carga, la devuelve", function()
        local ue = ue_falso.nuevo()
        local o = ue.objetivo()
        assert.are.equal(o, pasos.carga(ue, ue.pasos.servicio, o))
    end)

    it("busca desde el paso actual hacia delante (no el de la parada anterior)", function()
        local ue = ue_falso.nuevo({ hoja_moveto = true })
        local s, i = pasos.carga(ue, ue.pasos.servicio, ue.pasos.moveto)
        assert.are_not.equal(ue.pasos.carga_vieja, s)
        assert.are.equal(4, i)
        assert.are.equal(2, s.DoorSide)
    end)

    it("encuentra la carga un nivel más abajo del paso actual", function()
        local ue = ue_falso.nuevo({ hoja_moveto = true, carga_anidada = true })
        local s, i = pasos.carga(ue, ue.pasos.servicio, ue.pasos.moveto)
        assert.are.equal(ue.pasos.carga_anidada, s)
        assert.are.equal(3, i)
    end)

    it("sin raíz no hay carga", function()
        local ue = ue_falso.nuevo({ hoja_moveto = true })
        assert.is_nil(pasos.carga(ue, nil, ue.pasos.moveto))
    end)
end)

describe("pasos.resumen", function()
    it("lista los pasos con índice UE, clase, nombre y estado", function()
        local ue = ue_falso.nuevo({ carga_anidada = true })
        local r = pasos.resumen(ue, ue.pasos.servicio, 2)
        assert.are.equal(5, #r)
        assert.are.equal(0, r[1].i)
        assert.are.equal("ObjectiveAction_MoveToBP_C", r[1].clase)
        assert.are.equal(8, r[1].State)
        assert.is_true(r[2].bIsConditionMet)
        assert.are.equal("DETÉNGASE EN EL LUGAR", r[4].nombre)
        assert.are.equal("ObjectiveActionCargoComponent", r[4].subs[1].clase)
        assert.are.equal("Intercambio de pasajeros", r[5].nombre)
    end)

    it("respeta el tope de pasos", function()
        local ue = ue_falso.nuevo()
        assert.are.equal(2, #pasos.resumen(ue, ue.pasos.servicio, 1, 2))
    end)
end)

describe("lectura 20261120a", function()
    it("lee Tren.* lentos a 1 Hz y rápidos en cada muestra", function()
        local ue = ue_falso.nuevo()
        local plan = lectura.plan({ "Tren.MasaFormacion", "Tren.Coches", "Tren.DistanciaFrenado", "Tren.VelocidadAdelante" })
        local ctx = { actor = ue.actor, lento_cada = 10 }
        local v
        for _ = 1, 12 do v = lectura.leer(ue, ctx, plan, -1) end
        assert.are.equal(196000, v["Tren.MasaFormacion"])
        assert.are.equal(4, v["Tren.Coches"])
        assert.are.equal(9000, v["Tren.DistanciaFrenado"])
        assert.are.equal(2, ue.llamadas_tren_l)  -- muestras 1 y 11
        assert.are.equal(12, ue.llamadas_tren_r) -- todas, y una sola vez por muestra
    end)

    it("calcula la geometría en cada muestra y la cabeza con el sentido de la marcha", function()
        local ue = ue_falso.nuevo()
        local plan = lectura.plan({ "HUD.Objetivo.Longitudinal", "HUD.Objetivo.Lateral", "HUD.Objetivo.Cabeza",
                                    "HUD.Objetivo.Precision", "HUD.Objetivo.Puntuacion" })
        local ctx = { actor = ue.actor, pc = {}, lento_cada = 10 }
        local v, fallos = lectura.leer(ue, ctx, plan, -1)
        assert.are.equal(0, fallos)
        assert.are.equal(120, v["HUD.Objetivo.Longitudinal"])
        assert.are.equal(0.5, v["HUD.Objetivo.Lateral"])
        assert.are.equal(107, v["HUD.Objetivo.Cabeza"])
        assert.are.equal(350, v["HUD.Objetivo.Precision"])
        assert.are.equal(80, v["HUD.Objetivo.Puntuacion"])
        assert.are.equal(1, ue.llamadas_geo) -- una sola vez por muestra
        -- Se pasa del punto y para: la cabeza queda por detrás (negativa)
        ue.long, ue.vel = -2, 0
        v = lectura.leer(ue, ctx, plan, -1)
        assert.are.equal(-15, v["HUD.Objetivo.Cabeza"])
        assert.are.equal(2, ue.llamadas_geo)
    end)

    it("lee el paso de carga siguiente y la lista de pasos", function()
        local ue = ue_falso.nuevo({ hoja_moveto = true })
        local plan = lectura.plan({ "HUD.Objetivo.Carga.Clase", "HUD.Objetivo.Carga.Indice",
                                    "HUD.Objetivo.Carga.Property.DoorSide", "HUD.Objetivo.Carga.Property.MinimumTime",
                                    "HUD.Objetivo.Pasos" })
        local v, fallos = lectura.leer(ue, { actor = ue.actor, pc = {} }, plan, -1)
        assert.are.equal(0, fallos)
        assert.are.equal("ObjectiveActionCargoComponent", v["HUD.Objetivo.Carga.Clase"])
        assert.are.equal(4, v["HUD.Objetivo.Carga.Indice"])
        assert.are.equal(2, v["HUD.Objetivo.Carga.Property.DoorSide"])
        assert.are.same({ Ticks = 300000000 }, v["HUD.Objetivo.Carga.Property.MinimumTime"])
        assert.are.equal(5, #v["HUD.Objetivo.Pasos"])
    end)

    it("escribe los pasos solo cuando cambian, sin contar fallos", function()
        local ue = ue_falso.nuevo({ hoja_moveto = true })
        local plan = lectura.plan({ "HUD.Objetivo.Pasos" })
        local ctx = { actor = ue.actor, pc = {}, lento_cada = 10 }
        local v1, f1 = lectura.leer(ue, ctx, plan, -1)
        local v2, f2 = lectura.leer(ue, ctx, plan, -1)
        assert.is_table(v1["HUD.Objetivo.Pasos"])
        assert.is_nil(v2["HUD.Objetivo.Pasos"])
        assert.are.equal(0, f1 + f2)
        ue.pasos.moveto.HasReachedLocation = true -- cambia un paso
        for _ = 3, 11 do lectura.leer(ue, ctx, plan, -1) end -- la muestra 11 vuelve a leer
        local v12 = lectura.leer(ue, ctx, plan, -1)
        assert.is_nil(v12["HUD.Objetivo.Pasos"])
        assert.is_true(ctx.firma_pasos:find("HasReachedLocation=true", 1, true) ~= nil)
    end)

    it("lee el clima a 1 Hz", function()
        local ue = ue_falso.nuevo()
        local plan = lectura.plan({ "Clima.Lluvia", "Clima.Humedad" })
        local ctx = { actor = ue.actor, lento_cada = 10 }
        local v
        for _ = 1, 10 do v = lectura.leer(ue, ctx, plan, -1) end
        assert.are.equal(0.6, v["Clima.Lluvia"])
        assert.are.equal(1, ue.llamadas_clima)
    end)

    it("sin tren ni clima cuenta fallos sin romperse", function()
        local ue = ue_falso.nuevo({ sin_tren = true, sin_clima = true })
        local plan = lectura.plan({ "Tren.Coches", "Tren.DistanciaFrenado", "Clima.Lluvia", "HUD.Objetivo.Cabeza" })
        local _, fallos = lectura.leer(ue, { actor = ue.actor, pc = {} }, plan, -1)
        -- Cabeza sin tren: hay geometría, así que da la longitudinal sin restar el coche (no falla)
        assert.are.equal(3, fallos)
    end)
end)

describe("catálogo 20261120a", function()
    it("guarda pasos, paso de carga, parada, tren, formación y clima", function()
        local ue = ue_falso.nuevo({ hoja_moveto = true })
        local cat = catalogo.construir(ue, ue.actor, {}, config, {})
        local c = cat.contexto
        assert.are.equal(5, #c.pasos)
        assert.are.equal(4, c.paso_carga.indice)
        assert.are.equal(2, c.paso_carga.props.DoorSide)
        assert.are.equal(120, c.parada.longitudinal)
        assert.are.equal(4, c.tren.Coches)
        assert.are.equal(9000, c.tren_marcha.DistanciaFrenado)
        assert.are.equal(2, #c.formacion)
        assert.are.equal(0.6, c.clima.Lluvia)
        assert.are.same({}, cat.errores)
    end)

    it("anota lo que falta del tren y el clima", function()
        local ue = ue_falso.nuevo({ sin_tren = true, sin_clima = true })
        local cat = catalogo.construir(ue, ue.actor, {}, config, {})
        assert.are.equal(3, #cat.errores) -- tren, formación, clima
    end)
end)
