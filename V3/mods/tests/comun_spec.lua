---@diagnostic disable: undefined-field
local json = require("comun_json")
local nombres = require("comun_nombres")
local texto = require("comun_texto")

describe("comun_json", function()
    it("codifica escalares", function()
        assert.are.equal("null", json.encode(nil))
        assert.are.equal("true", json.encode(true))
        assert.are.equal("3", json.encode(3))
        assert.are.equal("0.25", json.encode(0.25))
        assert.are.equal('"a\\"b\\\\c\\n"', json.encode('a"b\\c\n'))
    end)

    it("convierte NaN e infinito en null", function()
        assert.are.equal("[null,null]", json.encode({ 0 / 0, math.huge }))
    end)

    it("ordena las claves para que la salida sea estable", function()
        assert.are.equal('{"a":1,"b":{"x":[1,2]},"c":"z"}', json.encode({ c = "z", a = 1, b = { x = { 1, 2 } } }))
    end)

    it("tabla vacía es objeto y las listas con huecos son objetos", function()
        assert.are.equal("{}", json.encode({}))
        assert.are.equal('{"1":"a","3":"c"}', json.encode({ [1] = "a", [3] = "c" }))
    end)

    it("no se cuelga con ciclos", function()
        local t = {}
        t.yo = t
        assert.are.equal('{"yo":"<ciclo>"}', json.encode(t))
    end)

    it("escapa caracteres de control", function()
        assert.are.equal('"\\u0001"', json.encode("\1"))
    end)

    it("encode_bonito pone sangría", function()
        assert.are.equal('{\n  "a": [\n    1\n  ]\n}', json.encode_bonito({ a = { 1 } }))
    end)
end)

describe("comun_nombres (H.10)", function()
    it("construye nombres canónicos", function()
        assert.are.equal("Simulation/BrakeCylinder_1.Pressure", nombres.sim("BrakeCylinder_1", "Pressure"))
        assert.are.equal("MasterController.Property.CurrentInputValue", nombres.mando("MasterController", "CurrentInputValue"))
        assert.are.equal("Function.HUD_GetSpeed.Speed (ms)", nombres.hud("HUD_GetSpeed", "Speed (ms)"))
    end)

    it("quita el prefijo HTTP del actor", function()
        assert.are.equal("Simulation/BP (AirPipe).Pressure_BAR",
            nombres.desde_http("CurrentDrivableActor/Simulation/BP (AirPipe).Pressure_BAR"))
        assert.are.equal("Property.Enum_Brake", nombres.desde_http("CurrentDrivableActor.Property.Enum_Brake"))
        assert.is_nil(nombres.desde_http("DriverAid.Data"))
        assert.is_nil(nombres.desde_http("CurrentDrivableActor"))
    end)

    it("parte nodos con espacios, paréntesis y guiones", function()
        local p = nombres.partir("Simulation/BP (AirPipe).Pressure_BAR")
        assert.are.same({ tipo = "sim", nodo = "BP (AirPipe)", param = "Pressure_BAR" }, p)
        p = nombres.partir("Simulation/A-23 Braking Computer.Output")
        assert.are.equal("A-23 Braking Computer", p.nodo)
    end)

    it("parte mandos, HUD y propiedades del actor", function()
        assert.are.same({ tipo = "mando", componente = "MasterController", propiedad = "CurrentInputValue" },
            nombres.partir("MasterController.Property.CurrentInputValue"))
        assert.are.same({ tipo = "hud", funcion = "HUD_GetBrakeGauge_1", campo = "RedNeedle (Pa)" },
            nombres.partir("Function.HUD_GetBrakeGauge_1.RedNeedle (Pa)"))
        assert.are.same({ tipo = "hud", funcion = "HUD_GetSpeed" }, nombres.partir("Function.HUD_GetSpeed"))
        assert.are.same({ tipo = "actor", propiedad = "bTractionLock" }, nombres.partir("Property.bTractionLock"))
    end)

    it("rechaza lo que no reconoce", function()
        assert.is_nil(nombres.partir("cualquier cosa"))
        assert.is_nil(nombres.partir("Simulation/SinPunto"))
    end)
end)

describe("comun_texto", function()
    it("ignora vacías, comentarios, BOM y CRLF", function()
        local t = "\239\187\191# cabecera\r\nuno\r\n\r\n  dos  \n# fin"
        assert.are.same({ "uno", "dos" }, texto.lineas_utiles(t))
        assert.are.same({}, texto.lineas_utiles(nil))
    end)

    it("elige el tren por el prefijo más largo", function()
        local indice = "RVM_NYH_MNR|mnr_generico\nRVM_NYH_MNR_M3a|m3a_mnr\nRVM_BCC_WRM_Class323|class_323"
        assert.are.equal("m3a_mnr", texto.tren_por_clase(indice, "RVM_NYH_MNR_M3a-B_C"))
        assert.are.equal("class_323", texto.tren_por_clase(indice, "RVM_BCC_WRM_Class323_DMS_A_C"))
        assert.are.equal("mnr_generico", texto.tren_por_clase(indice, "RVM_NYH_MNR_M7a_C"))
        assert.is_nil(texto.tren_por_clase(indice, "RVM_OTRO"))
        assert.is_nil(texto.tren_por_clase(indice, nil))
    end)
end)
