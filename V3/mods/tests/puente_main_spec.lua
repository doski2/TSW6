---@diagnostic disable: undefined-field, undefined-global
-- main.lua del puente con UE4SS de mentira: que cargue, enganche los hooks y arranque el ciclo.
-- No prueba el juego (eso es la prueba de humo de M2); prueba el pegamento.
local json = require("comun_json")
local ue_falso = require("ue_falso")

local function cargar_main()
    local g = { bucles = {}, hooks = {}, logs = {} }
    local disco = {}
    local guardado = {}
    local function sustituir(nombre, valor)
        guardado[nombre] = package.loaded[nombre]
        package.loaded[nombre] = valor
    end
    local ue = ue_falso.nuevo()
    ue.actor_falso = ue.actor
    local real_ue = setmetatable({ actor = function() return ue.actor_falso, nil, {} end }, { __index = ue })
    sustituir("ue", real_ue)
    sustituir("ficheros", {
        carpeta_por_defecto = function() return "MEMORIA" end,
        asegurar = function() return true end,
        nuevo = function()
            return {
                leer = function(n) return disco[n] end,
                escribir = function(n, s) disco[n] = s; return true end,
                anadir = function(n, l) disco[n] = (disco[n] or "") .. l .. "\n"; return true end,
                vaciar = function(n) disco[n] = "" end,
            }
        end,
    })
    _G.ExecuteInGameThread = function(fn) fn() end
    _G.LoopAsync = function(ms, fn) g.bucles[#g.bucles + 1] = { ms = ms, fn = fn } end
    _G.RegisterInitGameStatePostHook = function(fn) g.hooks[#g.hooks + 1] = fn end
    _G.print = function(s) g.logs[#g.logs + 1] = s end -- se restaura en after_each
    local ok, err = pcall(dofile, "mods/TSW6Bridge/Scripts/main.lua")
    for k, v in pairs(guardado) do package.loaded[k] = v end
    package.loaded["ue"], package.loaded["ficheros"] = guardado.ue, guardado.ficheros
    assert(ok, err)
    return g, disco, ue
end

local PRINT = print

describe("main.lua del puente (UE4SS de mentira)", function()
    after_each(function() _G.print = PRINT end)

    it("carga, engancha InitGameState y espera al tren", function()
        local g = cargar_main()
        assert.are.equal(1, #g.hooks)
        assert.are.equal(1, #g.bucles) -- esperar_tren al cargar
        assert.matches("cargado %(build .*, contrato 3%.5%)", g.logs[1])
    end)

    it("con tren: saludo, catálogo y bucle del ciclo a 100 ms que escribe ciclo.json", function()
        local g, disco = cargar_main()
        assert.is_true(g.bucles[1].fn()) -- encuentra el tren a la primera
        local saludo = json.decode(disco["mod.jsonl"]:match("^[^\n]+"))
        assert.are.equal("saludo", saludo.tipo)
        assert.is_not_nil(disco["catalogo.json"])
        assert.are.equal(2, #g.bucles)
        assert.are.equal(100, g.bucles[2].ms)
        assert.is_false(g.bucles[2].fn())
        assert.are.equal(1, json.decode(disco["ciclo.json"]).seq)
    end)

    it("cambio de cabina: vuelve a esperar y saluda con el coche nuevo", function()
        local g, disco, ue = cargar_main()
        g.bucles[1].fn()
        ue.actor_falso = setmetatable({ clase = "RVM_NYH_MNR_M3a-A_C" }, { __index = ue.actor })
        local i = 0
        while not g.bucles[2].fn() and i < 50 do i = i + 1 end
        assert.are.equal(3, #g.bucles) -- la espera nueva
        assert.is_true(g.bucles[3].fn())
        assert.matches("M3a%-A_C", disco["mod.jsonl"])
        assert.are.equal(4, #g.bucles) -- un solo ciclo nuevo
        assert.is_false(g.bucles[4].fn())
    end)

    it("con la config de la M3A pone los ganchos de carteles y semáforos y los quita al cambiar de partida", function()
        local puestos = {}
        _G.RegisterHook = function(ruta, fn) puestos[ruta] = fn; return 1, 2 end
        _G.UnregisterHook = function(ruta) puestos[ruta] = nil end
        local g, disco = cargar_main()
        g.bucles[1].fn()
        local CARPETA = "mods/shared/fixtures/contrato/"
        disco["config.json"] = require("comun_texto").leer_fichero(CARPETA .. "config_m3a.json")
        disco["orden.json"] = '{"tipo":"orden","latido":1,"config":1,"id":0,"ejes":{}}'
        g.bucles[2].fn()
        local ruta = "/Game/HUDRouteInfoPanelWidget_C:UpdateSpeedLimitInfo"
        local semaforos = "/Game/HUDRouteInfoPanelWidget_C:UpdateNextSignalInfo"
        local rutas = {}
        for r in pairs(puestos) do rutas[r] = true end
        assert.are.same({ [ruta] = true, [semaforos] = true }, rutas) -- solo esos
        puestos[ruta]({}, 100, {}, { { Value = { Value = 20 }, DistanceToNextSpeedLimit = 100, RestrictionType = 0 } }, {})
        puestos[semaforos]({}, 100, {}, { { Value = 2, DistanceToNextSignal = 900 } }, {})
        g.bucles[2].fn()
        local v = json.decode(disco["ciclo.json"]).v
        assert.are.same({ { v_ms = 20, dist = 100, tipo = 0 } }, v["HUD.Ruta.GanchoCarteles"])
        assert.are.same({ { aspecto = 2, dist = 900 } }, v["HUD.Ruta.GanchoSemaforos"])
        g.hooks[1]()
        assert.is_nil(next(puestos))
        _G.RegisterHook, _G.UnregisterHook = nil, nil
    end)

    it("cambio de partida: fin_partida y vuelta a esperar el tren", function()
        local g, disco = cargar_main()
        g.bucles[1].fn()
        g.hooks[1]()
        assert.matches('"evento":"fin_partida"', disco["mod.jsonl"])
        assert.is_true(g.bucles[2].fn()) -- el ciclo viejo se para
        assert.are.equal(3, #g.bucles)   -- y hay una espera nueva
    end)
end)
