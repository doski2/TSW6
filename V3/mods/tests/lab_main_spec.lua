---@diagnostic disable: undefined-field, undefined-global
-- main.lua del lab con un juego falso: Shift+F9 pone los ganchos (R-16) y al parar los quita.
local ue_falso = require("ue_falso")

local GLOBALES = { "ExecuteInGameThread", "LoopAsync", "RegisterInitGameStatePostHook", "RegisterKeyBind", "Key",
                   "ModifierKey", "RegisterHook", "UnregisterHook", "print" }

describe("main del lab", function()
    local antes, modulos, teclas, bucle, partida, puestos, lineas

    before_each(function()
        antes, modulos, teclas, puestos, lineas = {}, {}, {}, {}, {}
        for _, g in ipairs(GLOBALES) do antes[g] = rawget(_G, g) end
        for _, m in ipairs({ "main", "ue", "salida", "config" }) do modulos[m] = package.loaded[m] end

        local ue = ue_falso.nuevo()
        local real = require("ue")
        local actor = ue.actor
        function ue.actor() return actor, nil, {} end
        function ue.valido() return true end
        function ue.clase() return "M3A_C" end
        function ue.runtime() return nil end
        ue.recorrer, ue.campo_ruta = real.recorrer, real.campo_ruta
        function ue.ruta_clase(c) return "/Game/" .. c end
        package.loaded.ue = ue
        package.loaded.config = nil
        package.loaded.salida = {
            id_sesion = function() return "S" end, raiz = function() return "R" end,
            tren_id = function() return "m3a_mnr" end, carpeta_sesion = function() return "D" end,
            asegurar_carpeta = function() return true end, carpeta_lab = function() return "trenes/m3a_mnr/lab" end,
            unir = function(a, b) return a .. "/" .. b end,
            abrir_jsonl = function()
                return { linea = function(l) lineas[#lineas + 1] = l end, cerrar = function() end }
            end,
        }
        rawset(_G, "print", function(s) if s:find("muestra:", 1, true) then error(s) end end)
        rawset(_G, "ExecuteInGameThread", function(fn) fn() end)
        rawset(_G, "LoopAsync", function(_, fn) bucle = fn end)
        rawset(_G, "RegisterInitGameStatePostHook", function(fn) partida = fn end)
        rawset(_G, "Key", { F9 = "F9" })
        rawset(_G, "ModifierKey", { SHIFT = "SHIFT" })
        rawset(_G, "RegisterKeyBind", function(_, mods, fn) teclas[#mods == 0 and "F9" or "Shift+F9"] = fn end)
        rawset(_G, "RegisterHook", function(ruta, fn) puestos[ruta] = fn; return 1, 2 end)
        rawset(_G, "UnregisterHook", function(ruta) puestos[ruta] = nil end)
        package.loaded.main = nil
    end)

    after_each(function()
        for _, g in ipairs(GLOBALES) do rawset(_G, g, antes[g]) end
        for _, m in ipairs({ "main", "ue", "salida", "config" }) do package.loaded[m] = modulos[m] end
    end)

    local function cuantos() local n = 0; for _ in pairs(puestos) do n = n + 1 end; return n end

    it("con la captura de la M3A, una marca pintada por el HUD llega al fichero", function()
        require("main")
        assert.are.equal(0, cuantos())
        teclas["Shift+F9"]()
        assert.is_false(bucle())
        assert.are.equal(4, cuantos())
        puestos["/Game/HUDRouteInfoSpeedLimitWidget_C:SetSpeed"]({}, 45, { Value = 20.5 }, 41234, 1, {})
        assert.is_false(bucle())
        local ultima = lineas[#lineas]
        assert.is_truthy(ultima:find('"HUD.Ruta.GanchoMarcasCarteles":[{', 1, true))
        assert.is_truthy(ultima:find("41234", 1, true))
        partida() -- cambio de partida: para la captura y quita los ganchos
        assert.are.equal(0, cuantos())
        assert.is_true(bucle())
    end)

    it("con GANCHOS = false no toca las funciones del juego", function()
        require("config").GANCHOS = false
        require("main")
        teclas["Shift+F9"]()
        assert.is_false(bucle())
        assert.are.equal(0, cuantos())
        assert.is_truthy(lineas[2]:find('"muestra"', 1, true))
        partida()
    end)
end)
