---@diagnostic disable: undefined-field
local ue_falso = require("ue_falso")
local catalogo = require("catalogo")
local lectura = require("lectura")
local Captura = require("captura")
local salida = require("salida")
local config = require("config")

describe("catalogo", function()
    local candidatos = {
        "Simulation/BrakeCylinder_1.Pressure",
        "Simulation/BP (AirPipe).Pressure",
        "Simulation/BrakeCylinder_1.Pressure_BAR", -- el nodo existe, el parámetro no
        "Simulation/NodoQueNoExiste.Pressure",
        "MasterController.Property.CurrentInputValue", -- no es de Simulation
    }

    it("enumera mandos con sus valores y los ordena", function()
        local ue = ue_falso.nuevo()
        local cat = catalogo.construir(ue, ue.actor, candidatos, config)
        assert.are.equal(2, #cat.mandos)
        assert.are.equal("MasterController", cat.mandos[1].nombre)
        assert.are.equal(0.27, cat.mandos[1].valores["MasterController.Property.CurrentInputValue"])
        assert.are.equal(2, cat.mandos[1].valores["MasterController.Property.CurrentNotchID"])
        assert.is_true(cat.mandos[1].valores["MasterController.Property.bInputEnabled"])
    end)

    it("cada palanca lleva sus muescas y su mapa; un mando sin ellas no", function()
        local ue = ue_falso.nuevo()
        local cat = catalogo.construir(ue, ue.actor, candidatos, config)
        local mc, rev = cat.mandos[1], cat.mandos[2]
        assert.are.equal(4, #mc.muescas)
        assert.are.same({ MinimumInputValue = 0.27, MaximumInputValue = 0.63, bBlocker = false }, mc.muescas[2])
        assert.is_true(mc.muescas[3].bBlocker)
        assert.are.same({ { InputValue = 0.72, OutputValue = 0, LinearOutputValueInterval = 0 } }, mc.mapa)
        assert.is_nil(rev.muescas)
        assert.is_nil(rev.mapa)
    end)

    it("clasifica cada candidato de Simulation", function()
        local ue = ue_falso.nuevo()
        local cat = catalogo.construir(ue, ue.actor, candidatos, config)
        assert.are.same({ estado = "ok", valor = 101305.8 }, cat.sim["Simulation/BrakeCylinder_1.Pressure"])
        assert.are.equal("ok", cat.sim["Simulation/BP (AirPipe).Pressure"].estado)
        assert.are.equal("error", cat.sim["Simulation/BrakeCylinder_1.Pressure_BAR"].estado)
        assert.are.equal("sin_nodo", cat.sim["Simulation/NodoQueNoExiste.Pressure"].estado)
        assert.are.equal("no_es_sim", cat.sim["MasterController.Property.CurrentInputValue"].estado)
        assert.are.same({ ok = 2, error = 1, sin_nodo = 1, no_es_sim = 1 }, cat.resumen.sim)
        assert.are.equal(2, cat.resumen.nodos)
    end)

    it("no llama al juego para nodos que no existen", function()
        local ue = ue_falso.nuevo()
        catalogo.construir(ue, ue.actor, candidatos, config)
        assert.are.equal(3, ue.llamadas_sim)
    end)

    it("si no hay lista de nodos, lo intenta todo", function()
        local ue = ue_falso.nuevo({ sin_lista_nodos = true })
        local cat = catalogo.construir(ue, ue.actor, candidatos, config)
        assert.are.equal("error", cat.sim["Simulation/NodoQueNoExiste.Pressure"].estado)
    end)

    it("anota los errores sin romperse", function()
        local ue = ue_falso.nuevo({ sin_runtime = true, sin_mandos = true })
        local cat = catalogo.construir(ue, ue.actor, candidatos, config)
        assert.are.equal(0, #cat.mandos)
        assert.are.same({}, cat.sim)
        assert.are.equal(2, #cat.errores)
    end)
end)

describe("lectura", function()
    it("separa nombres válidos e inválidos", function()
        local plan, malos = lectura.plan({ "Simulation/BrakeCylinder_1.Pressure", "basura" })
        assert.are.equal(1, #plan)
        assert.are.same({ "basura" }, malos)
    end)

    it("lee cada tipo y cuenta los fallos", function()
        local ue = ue_falso.nuevo()
        local plan = lectura.plan({
            "Simulation/BrakeCylinder_1.Pressure",
            "MasterController.Property.CurrentInputValue",
            "Function.HUD_GetSpeed.Speed (ms)",
            "Function.HUD_GetNada.X",
            "NoExiste.Property.CurrentInputValue",
        })
        local ctx = { actor = ue.actor, rt = ue.runtime() }
        local v, fallos = lectura.leer(ue, ctx, plan, -1)
        assert.are.equal(101305.8, v["Simulation/BrakeCylinder_1.Pressure"])
        assert.are.equal(0.27, v["MasterController.Property.CurrentInputValue"])
        assert.are.equal(12.5, v["Function.HUD_GetSpeed.Speed (ms)"])
        assert.are.equal(2, fallos)
    end)

    it("sin runtime, los campos de Simulation cuentan como fallo", function()
        local ue = ue_falso.nuevo()
        local plan = lectura.plan({ "Simulation/BrakeCylinder_1.Pressure" })
        local _, fallos = lectura.leer(ue, { actor = ue.actor }, plan, -1)
        assert.are.equal(1, fallos)
    end)
end)

describe("captura", function()
    it("numera muestras, mide tiempo y coste, y resume al parar", function()
        local t = 10.0
        local c = Captura.nueva(function() return t end)
        local ini = c:empezar({ sesion = "S", campos = { "a" }, periodo_ms = 100 })
        assert.are.equal("inicio", ini.tipo)
        assert.is_true(c.activa)
        local m1 = c:muestra({ a = 1 }, 0, 10.1, 10.1025)
        local m2 = c:muestra({}, 1, 10.2, 10.2)
        assert.are.equal(1, m1.seq)
        assert.are.equal(0.1, m1.t)
        assert.are.equal(2.5, m1.ms)
        assert.are.equal(2, m2.seq)
        local fin = c:parar("H")
        assert.are.same({ tipo = "fin", muestras = 2, fallos = 1, hora_utc = "H" }, fin)
        assert.is_false(c.activa)
    end)
end)

describe("salida", function()
    it("usa TSW6_V3_DIR si existe", function()
        local env = { TSW6_V3_DIR = "  D:\\V3  " }
        assert.are.equal("D:\\V3", salida.raiz(config, function(k) return env[k] end, function() return nil end))
    end)

    it("si no, lee el fichero puntero del perfil", function()
        local env = { USERPROFILE = "C:\\Users\\x" }
        local visto
        local raiz = salida.raiz(config, function(k) return env[k] end, function(r)
            visto = r
            return "C:\\repo\\V3\r\n"
        end)
        assert.are.equal("C:\\repo\\V3", raiz)
        assert.are.equal("C:\\Users\\x\\Documents\\TSW6\\v3_root.txt", visto)
    end)

    it("arma las carpetas de sesión", function()
        assert.are.equal("R\\trenes\\m3a_mnr\\investigacion\\S", salida.carpeta_sesion("R", "m3a_mnr", "X", "S"))
        assert.are.equal("R\\trenes\\_sin_paquete\\RVM_X-B_C\\investigacion\\S",
            salida.carpeta_sesion("R", nil, "RVM_X-B_C", "S"))
        assert.are.equal("R\\trenes\\m3a_mnr\\lab", salida.carpeta_lab("R", "m3a_mnr"))
        assert.is_nil(salida.carpeta_lab("R", nil))
    end)

    it("busca el tren en el índice", function()
        local id = salida.tren_id("R", "RVM_NYH_MNR_M3a-A_C", function(r)
            assert.are.equal("R\\trenes\\indice.txt", r)
            return "RVM_NYH_MNR_M3a|m3a_mnr"
        end)
        assert.are.equal("m3a_mnr", id)
    end)
end)

describe("ue.recorrer", function()
    local ue = require("ue")

    it("recorre tablas Lua y desenvuelve los elementos con :get()", function()
        local envuelto = { get = function() return "B" end }
        local vistos = {}
        ue.recorrer({ "A", envuelto }, function(i, v) vistos[i] = v end)
        assert.are.same({ "A", "B" }, vistos)
    end)

    it("falla con un mensaje claro si no sabe recorrer", function()
        assert.has_error(function() ue.recorrer(42, function() end) end)
    end)
end)

describe("ue.lista_structs", function()
    local ue = require("ue")
    local function objeto(props)
        props.IsValid = function() return true end
        return props
    end

    it("lee un TArray de structs con :ForEach (elementos envueltos) y se queda con números y booleanos", function()
        local muescas = {
            { MinimumInputValue = 0.27, MaximumInputValue = 0.63, bBlocker = false, Nombre = "x" },
            { MinimumInputValue = 0.64, MaximumInputValue = 0.64, bBlocker = true },
        }
        local arr = setmetatable({}, { __index = {
            ForEach = function(_, fn)
                for i, m in ipairs(muescas) do fn(i, { get = function() return m end }) end
            end,
        } })
        local l = ue.lista_structs(objeto({ Notches = arr }), "Notches",
            { "MinimumInputValue", "MaximumInputValue", "bBlocker", "Nombre" })
        assert.are.same({
            { MinimumInputValue = 0.27, MaximumInputValue = 0.63, bBlocker = false },
            { MinimumInputValue = 0.64, MaximumInputValue = 0.64, bBlocker = true },
        }, l)
    end)

    it("sin la propiedad, o si no se puede recorrer: nil y el motivo", function()
        local l, err = ue.lista_structs(objeto({}), "Notches", { "MinimumInputValue" })
        assert.is_nil(l)
        assert.are.equal("sin Notches", err)
        l, err = ue.lista_structs(objeto({ Notches = 42 }), "Notches", { "MinimumInputValue" })
        assert.is_nil(l)
        assert.is_truthy(err:find("no sé recorrer"))
    end)
end)
