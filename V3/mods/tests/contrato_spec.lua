---@diagnostic disable: undefined-field, undefined-global
-- Contrato 3.5 (mod M1): los mismos fixtures que lee Python (tests/test_contrato.py).
local json = require("comun_json")
local nombres = require("comun_nombres")
local texto = require("comun_texto")
local contrato = require("contrato")

local CARPETA = "mods/shared/fixtures/contrato/"

local function fixture(nombre)
    local s = assert(texto.leer_fichero(CARPETA .. nombre), "falta el fixture " .. nombre)
    return assert(json.decode(s))
end

local CAPACIDADES = {
    familias = { "Carga", "Clima", "DriverAid", "Function", "HUD.Objetivo", "HUD.Ruta", "Juego", "Property", "Simulation", "Tren" },
    modos_escritura = { "entrada" },
    max_campos = 200,
}

local function copia(t)
    return json.decode(json.encode(t))
end

describe("comun_json.decode", function()
    it("lee objetos, listas, escalares y escapes", function()
        local v = json.decode('{"a":[1,2.5,-3e2,true,false],"b":"x\\u00e9\\n\\ud83d\\ude00","c":{}}')
        assert.are.same({ 1, 2.5, -300.0, true, false }, v.a)
        assert.are.equal("x\u{e9}\n\u{1F600}", v.b)
        assert.are.same({}, v.c)
    end)

    it("distingue enteros y decimales", function()
        local v = json.decode('{"i":42,"f":0.45,"e":1e2}')
        assert.are.equal("integer", math.type(v.i))
        assert.are.equal("float", math.type(v.f))
        assert.are.equal("float", math.type(v.e))
    end)

    it("null es nil", function()
        assert.are.same({ a = 1 }, json.decode('{"a":1,"b":null}'))
        assert.is_nil((json.decode("null")))
    end)

    it("devuelve nil y la posición si el JSON está mal o a medias", function()
        for _, malo in ipairs({ '{"a":1,}', "[1 2]", '{"a":1} x', '"abc', "", '{"tipo":"orden","id":4' }) do
            local v, err = json.decode(malo)
            assert.is_nil(v)
            assert.matches("^JSON: .* en la posición %d+$", err)
        end
    end)

    it("ida y vuelta con encode", function()
        local t = { tipo = "ciclo", seq = 3, v = { ["Juego.Hora"] = "06:36:12", x = 0.25 }, l = { 1, 2 } }
        assert.are.same(t, json.decode(json.encode(t)))
    end)
end)

describe("contrato: lo que manda el mod (fixtures que lee Python)", function()
    it("saludo", function()
        local s = contrato.saludo({
            build = "20261205a", ue4ss = "4.0.0", juego = "tsw6", sesion = "20261205T091138Z",
            clase = "RVM_NYH_MNR_M3a-A_C", hora_utc = "2026-12-05T09:13:57Z",
            familias = { "Simulation", "Property", "Function", "DriverAid", "HUD.Objetivo", "HUD.Ruta", "Carga", "Tren", "Clima", "Juego" },
            modos_escritura = { "entrada" }, max_campos = 200,
        })
        assert.are.same(fixture("saludo.json"), copia(s))
    end)

    it("saca el juego de la carpeta donde está el mod", function()
        local ruta = "@C:\\Steam\\steamapps\\common\\Train Sim World %s\\ue4ss\\Mods\\TSW6Bridge\\Scripts\\main.lua"
        assert.are.equal("tsw7", contrato.juego_de(ruta:format("7")))
        assert.are.equal("tsw6", contrato.juego_de(ruta:format("6")))
        assert.is_nil(contrato.juego_de("@mods/TSW6Bridge/Scripts/main.lua"))
        assert.is_nil(contrato.juego_de(nil))
    end)

    it("las familias del saludo son las que sabe el contrato", function()
        for _, f in ipairs(fixture("saludo.json").capacidades.familias) do
            assert.is_not_nil(contrato.FAMILIAS[f], f)
        end
    end)

    it("ciclo con orden aplicada", function()
        local c = contrato.ciclo({
            seq = 1234, t = 123.4, ms = 4.1, config = 1,
            v = {
                ["Function.HUD_GetSpeed.Speed (ms)"] = 10.03,
                ["MasterController.Property.CurrentInputValue"] = 0.45,
                ["Simulation/A-23 Braking Computer.BrakePos"] = -1.8,
                ["Juego.Hora"] = "06:36:12",
            },
            fallos = { ["HUD.Objetivo.DistanciaParada"] = "ausente" },
            orden = contrato.estado_orden(42, "aplicada", { freno = { pedido = 0.45, leido = 0.45 } }),
            latido = { ultimo = 1201, edad_s = 0.1 },
        })
        assert.are.same(fixture("ciclo.json"), copia(c))
    end)

    it("ciclo sin config: solo los básicos y sin fallos", function()
        local c = contrato.ciclo({
            seq = 1, t = 0.1, ms = 0.6, fallos = {},
            v = { ["Function.HUD_GetSpeed.Speed (ms)"] = 0, ["DriverAid.Data.SpeedLimit"] = 26.82, ["Juego.Hora"] = "06:30:00" },
        })
        assert.are.same(fixture("ciclo_sin_config.json"), copia(c))
        local v = fixture("ciclo_sin_config.json").v
        for _, b in ipairs(contrato.BASICOS) do assert.is_not_nil(v[b], b) end
    end)

    it("ciclo con la orden rechazada", function()
        local c = contrato.ciclo({
            seq = 1240, t = 124.0, ms = 3.9, config = 1,
            v = { ["Function.HUD_GetSpeed.Speed (ms)"] = 9.8 },
            orden = contrato.estado_orden(43, "rechazada", nil, "freno = 0.1 fuera de [0.27, 0.72]"),
            latido = { ultimo = 1207, edad_s = 0.1 },
        })
        assert.are.same(fixture("ciclo_orden_rechazada.json"), copia(c))
    end)

    it("evento config_rechazada", function()
        local config = copia(fixture("config_m3a.json"))
        config.generacion = 2
        config.mandos.freno.modo = "peldaño"
        config.suscripcion[#config.suscripcion + 1] = { nombre = "Nada.X" }
        local ok, motivos = contrato.validar_config(config, CAPACIDADES)
        assert.is_nil(ok)
        local e = contrato.evento("config_rechazada", 2.5, { generacion = 2, motivos = motivos })
        assert.are.same(fixture("evento_config_rechazada.json"), copia(e))
    end)
end)

describe("contrato: config de Python (config_m3a.json)", function()
    it("la build acepta la config de la M3A: entiende todos sus campos", function()
        local cfg, motivos = contrato.validar_config(fixture("config_m3a.json"), CAPACIDADES)
        assert.is_nil(motivos)
        assert.are.equal(1, cfg.generacion)
        assert.are.same({ componente = "MasterController", modo = "entrada", min = 0.27, max = 0.72 }, cfg.mandos.freno)
        assert.is_true(#cfg.suscripcion > 20)
    end)

    it("una generación en milisegundos Unix (la de Python desde 2026-12-06) sigue siendo entera", function()
        local texto_config = texto.leer_fichero(CARPETA .. "config_m3a.json")
        local config = json.decode((texto_config:gsub('"generacion": 1,', '"generacion": 1796500000123,')))
        local cfg, motivos = contrato.validar_config(config, CAPACIDADES)
        assert.is_nil(motivos)
        assert.are.equal(1796500000123, cfg.generacion)
        assert.are.equal("integer", math.type(cfg.generacion))
        local o = { tipo = "orden", contrato = "3.5", latido = 1, config = 1796500000123, id = 0, ejes = {} }
        local r = contrato.evaluar_orden(json.decode(json.encode(o)), { config = cfg, ultimo_id = nil }, true)
        assert.are_not.equal("releer_config", r.accion)
    end)

    it("lento coincide con lo que el mod sabe de cada campo", function()
        for _, s in ipairs(fixture("config_m3a.json").suscripcion) do
            local p = nombres.partir(s.nombre)
            local esperado = p.tipo == "objetivo" or p.tipo == "clima" or p.tipo == "juego"
                or (p.tipo == "driveraid" and p.grupo == "TrackData") or (p.tipo == "tren" and p.lento)
            assert.are.equal(esperado, s.lento == true, s.nombre)
        end
    end)

    it("lleva los campos básicos", function()
        local hay = {}
        for _, s in ipairs(fixture("config_m3a.json").suscripcion) do hay[s.nombre] = true end
        for _, b in ipairs(contrato.BASICOS) do assert.is_true(hay[b], b) end
    end)

    it("rechaza entera una config con algo mal, con todos los motivos", function()
        local c = copia(fixture("config_m3a.json"))
        c.contrato = "4.0"
        c.periodo_ms = 5
        c.mandos.freno.rango = { 0.72, 0.27 }
        c.suscripcion[1] = c.suscripcion[2]
        local ok, motivos = contrato.validar_config(c, CAPACIDADES)
        assert.is_nil(ok)
        assert.are.same({
            "contrato 4.0: este mod habla 3.5",
            "mando freno: rango no válido",
            "nombre repetido: " .. c.suscripcion[2].nombre,
            "periodo_ms fuera de 20–1000: 5",
        }, motivos)
    end)

    it("una build sin la familia rechaza sus campos", function()
        local cap = copia(CAPACIDADES)
        cap.familias = { "Function", "DriverAid", "Property", "Simulation", "Juego" }
        local _, motivos = contrato.validar_config(fixture("config_m3a.json"), cap)
        assert.matches("familia no soportada por esta build: HUD.Objetivo", table.concat(motivos, "|"))
        assert.matches("familia no soportada por esta build: Tren", table.concat(motivos, "|"))
    end)

    it("demasiados campos", function()
        local cap = copia(CAPACIDADES)
        cap.max_campos = 3
        local _, motivos = contrato.validar_config(fixture("config_m3a.json"), cap)
        assert.matches("campos: esta build acepta 3", table.concat(motivos, "|"))
    end)

    it("ignora claves que no conoce (versión MENOR)", function()
        local c = copia(fixture("config_m3a.json"))
        c.contrato = "3.7"
        c.algo_nuevo = { x = 1 }
        assert.is_not_nil((contrato.validar_config(c, CAPACIDADES)))
    end)
end)

describe("contrato: orden de Python (orden.json)", function()
    local cfg = assert(contrato.validar_config(fixture("config_m3a.json"), CAPACIDADES))
    local orden = fixture("orden.json")

    it("aplica una orden nueva dentro del rango", function()
        local r = contrato.evaluar_orden(orden, { config = cfg, ultimo_id = 41 })
        assert.are.same({ accion = "aplicar", id = 42, latido = 1201, ejes = { freno = 0.45 } }, r)
    end)

    it("mismo id: solo el latido", function()
        local r = contrato.evaluar_orden(orden, { config = cfg, ultimo_id = 42 })
        assert.are.same({ accion = "nada", id = 42, latido = 1201 }, r)
    end)

    it("sin config no acepta órdenes", function()
        local r = contrato.evaluar_orden(orden, { config = nil })
        assert.are.equal("rechazar", r.accion)
    end)

    it("otra generación: relee la config y, si sigue sin cuadrar, rechaza", function()
        local o = copia(orden)
        o.config = 2
        assert.are.equal("releer_config", contrato.evaluar_orden(o, { config = cfg }).accion)
        local r = contrato.evaluar_orden(o, { config = cfg }, true)
        assert.are.same({ accion = "rechazar", id = 42, latido = 1201,
                          motivo = "la orden es de la config 2 y el mod tiene la 1" }, r)
    end)

    it("fuera de rango o eje desconocido: rechaza, no recorta", function()
        local o = copia(orden)
        o.ejes.freno = 0.1
        assert.are.equal("freno = 0.1 fuera de [0.27, 0.72]", contrato.evaluar_orden(o, { config = cfg }).motivo)
        o.ejes = { traccion = 0.5 }
        assert.are.equal("eje sin mando en la config: traccion", contrato.evaluar_orden(o, { config = cfg }).motivo)
    end)

    it("una orden a medias (JSON ilegible) se ignora", function()
        assert.are.same({ accion = "ignorar" }, contrato.evaluar_orden(nil, { config = cfg }))
        assert.are.same({ accion = "ignorar" }, contrato.evaluar_orden({ tipo = "config" }, { config = cfg }))
    end)

    it("versión MAYOR", function()
        assert.are.equal(3, contrato.mayor("3.0"))
        assert.are.equal(3, contrato.mayor("3.12"))
        assert.is_nil(contrato.mayor("3"))
        assert.is_nil(contrato.mayor(3))
    end)
end)

describe("config con vigilante (3.4)", function()
    local function validar(cambio)
        local c = fixture("config_m3a_medir.json")
        if cambio then cambio(c) end
        return contrato.validar_config(c, CAPACIDADES)
    end

    it("la del programa de medir se acepta", function()
        assert.are.same({ plazo_s = 2.0, ejes = { freno = 0.27 } }, validar().vigilante)
        assert.is_nil(assert(contrato.validar_config(fixture("config_m3a.json"), CAPACIDADES)).vigilante)
    end)

    it("una mal hecha rechaza la config entera: sin vigilante no hay tracción", function()
        for motivo, cambio in pairs({
            ["vigilante sin ejes"] = function(c) c.vigilante.ejes = {} end,
            ["vigilante: plazo_s fuera de 0.5–10: 60"] = function(c) c.vigilante.plazo_s = 60 end,
            ["vigilante: freno = 0.1 fuera de [0.27, 1]"] = function(c) c.vigilante.ejes.freno = 0.1 end,
            ["vigilante: eje sin mando en la config: otro"] = function(c) c.vigilante.ejes = { otro = 0.5 } end,
        }) do
            local cfg, motivos = validar(cambio)
            assert.is_nil(cfg)
            assert.are.same({ motivo }, motivos)
        end
    end)
end)
