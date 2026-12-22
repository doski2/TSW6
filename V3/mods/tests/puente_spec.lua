---@diagnostic disable: undefined-field, undefined-global
-- Puente TSW6Bridge (M2) con el UE falso, un disco en memoria y un reloj a mano.
local json = require("comun_json")
local texto = require("comun_texto")
local lectura = require("lectura")
local ue_falso = require("ue_falso")
local Puente = require("puente")

local FIXTURES = "mods/shared/fixtures/contrato/"

local function fixture_texto(nombre)
    return assert(texto.leer_fichero(FIXTURES .. nombre))
end

local function disco()
    local d = { ficheros = {}, escrituras = {} }
    d.fs = {
        leer = function(n) return d.ficheros[n] end,
        escribir = function(n, s)
            d.ficheros[n] = s .. "\n"
            d.escrituras[n] = (d.escrituras[n] or 0) + 1
            return true
        end,
        anadir = function(n, l)
            d.ficheros[n] = (d.ficheros[n] or "") .. l .. "\n"
            return true
        end,
        vaciar = function(n) d.ficheros[n] = "" end,
    }
    function d.lineas(n)
        local out = {}
        for l in (d.ficheros[n] or ""):gmatch("[^\n]+") do out[#out + 1] = assert(json.decode(l)) end
        return out
    end
    function d.json(n) return assert(json.decode(d.ficheros[n])) end
    function d.eventos(nombre)
        local out = {}
        for _, e in ipairs(d.lineas("mod.jsonl")) do
            if e.tipo == "evento" and e.evento == nombre then out[#out + 1] = e end
        end
        return out
    end
    return d
end

-- Como la M3A en el juego (trenes/m3a_mnr/NOTAS.md § Mando): al cruzar la muesca 0,64, en
-- cualquier sentido, la palanca se para en ella.
local function con_muesca(actual, v)
    if (actual > 0.64 and v < 0.64) or (actual < 0.64 and v > 0.64) then return 0.64 end
    return v
end

-- opts: sin_tren, falla_escritura, catalogo, mover(actual, pedido) → dónde queda la palanca
local function montar(opts)
    opts = opts or {}
    local ue = ue_falso.nuevo()
    local d = disco()
    local reloj = { t = 100.0 }
    local escritas = {}
    local p = Puente.nuevo({
        ue = ue,
        lectura = lectura,
        actor = function()
            if opts.sin_tren then return nil, "sin controlador" end
            return ue.actor_actual or ue.actor, nil, {}
        end,
        escribir = function(comp, modo, v)
            if opts.falla_escritura then return nil, "SetCurrentInputValue: acceso denegado" end
            escritas[#escritas + 1] = { modo = modo, v = v }
            comp.CurrentInputValue = opts.mover and opts.mover(comp.CurrentInputValue, v) or v
            return true
        end,
        fs = d.fs,
        reloj = function() return reloj.t end,
        hora_utc = function() return "2026-12-05T09:13:57Z" end,
        info = { build = "prueba", ue4ss = "4.0.0", max_campos = 200 },
        catalogo = opts.catalogo,
        ganchos = opts.ganchos,
    })
    return p, d, ue, reloj, escritas
end

local function con_config_y_orden(d, cambiar_orden)
    d.fs.escribir("config.json", fixture_texto("config_m3a.json"))
    local o = json.decode(fixture_texto("orden.json"))
    if cambiar_orden then cambiar_orden(o) end
    d.fs.escribir("orden.json", json.encode(o))
end

describe("puente: ganchos del HUD (contrato 3.3)", function()
    local function falso()
        local g = { puestos = 0, quitados = 0 }
        function g:poner() self.puestos = self.puestos + 1; if self.rompe then error("x") end end
        function g:quitar() self.quitados = self.quitados + 1 end
        function g:leer(dato) return dato == "GanchoCarteles" and { { v_ms = 20, dist = 100 } } or {} end
        return g
    end

    it("pone solo los que pide la config, los lee y los quita al acabar la partida", function()
        local g, pedidos = falso(), nil
        local p, d = montar({ ganchos = function(datos) pedidos = datos; return g end })
        p:empezar("S")
        p:ciclo()
        assert.is_nil(pedidos) -- sin config, ninguno
        con_config_y_orden(d)
        p:ciclo()
        assert.are.same({ GanchoCarteles = true, GanchoSemaforos = true, Ganchos = true }, pedidos)
        assert.are.same({ { v_ms = 20, dist = 100 } }, json.decode(d.ficheros["ciclo.json"]).v["HUD.Ruta.GanchoCarteles"])
        p:fin_partida()
        assert.are.equal(1, g.quitados)
        assert.is_nil(p.ganchos)
    end)

    it("si fallan o no los hay, el ciclo sigue", function()
        local g = falso()
        g.rompe = true
        for _, fabrica in ipairs({ function() return g end, false }) do
            local p, d = montar({ ganchos = fabrica or nil })
            p:empezar("S")
            con_config_y_orden(d)
            assert.is_true(p:ciclo())
            assert.is_true(p:ciclo())
            assert.are.equal(2, json.decode(d.ficheros["ciclo.json"]).seq)
        end
    end)
end)

describe("puente: al cargar el tren", function()
    it("sin tren no escribe nada y dice por qué", function()
        local p, d = montar({ sin_tren = true })
        local ok, err = p:empezar("S")
        assert.is_nil(ok)
        assert.are.equal("sin controlador", err)
        assert.is_nil(d.ficheros["mod.jsonl"])
        assert.is_false(p:ciclo())
    end)

    it("vacía mod.jsonl y saluda con la clase y lo que sabe hacer", function()
        local p, d = montar()
        d.fs.anadir("mod.jsonl", '{"tipo":"evento","evento":"viejo","t":0}')
        assert.is_true(p:empezar("20261205T091138Z"))
        local l = d.lineas("mod.jsonl")
        assert.are.equal(1, #l)
        local s = l[1]
        assert.are.same({ "saludo", "3.5", "RVM_NYH_MNR_M3a-B_C", "20261205T091138Z" }, { s.tipo, s.contrato, s.clase, s.sesion })
        assert.are.same({ "entrada" }, s.capacidades.modos_escritura)
        assert.are.equal(10, #s.capacidades.familias)
    end)

    it("escribe el catálogo y su evento", function()
        local p, d = montar({ catalogo = function() return { resumen = { mandos = 2, nodos = 2 } } end })
        p:empezar("S")
        assert.are.same({ mandos = 2, nodos = 2 }, d.json("catalogo.json").resumen)
        assert.are.equal(1, #d.eventos("catalogo"))
    end)

    it("un catálogo que falla no impide el saludo", function()
        local p, d = montar({ catalogo = function() error("UObject no válido") end })
        assert.is_true(p:empezar("S"))
        assert.matches("catálogo: .*UObject no válido", d.eventos("error")[1].texto)
    end)
end)

describe("puente: ciclo", function()
    it("sin config publica los básicos y no acepta órdenes", function()
        local p, d = montar()
        p:empezar("S")
        d.fs.escribir("orden.json", fixture_texto("orden.json"))
        assert.is_true(p:ciclo())
        local c = d.json("ciclo.json")
        assert.are.same({ "ciclo", 1, 0 }, { c.tipo, c.seq, c.config })
        assert.are.equal(12.5, c.v["Function.HUD_GetSpeed.Speed (ms)"])
        assert.are.equal("06:36:12", c.v["Juego.Hora"])
        assert.are.equal("rechazada", c.orden.estado)
        assert.are.equal("sin configuración válida", c.orden.motivo)
    end)

    it("con la config de la M3A aplica la orden del freno y la confirma", function()
        local p, d, ue, reloj, escritas = montar()
        p:empezar("S")
        con_config_y_orden(d)
        reloj.t = reloj.t + 0.1
        p:ciclo()
        assert.are.same({ { modo = "entrada", v = 0.45 } }, escritas)
        assert.are.equal(0.45, ue.actor.MasterController.CurrentInputValue)
        local c = d.json("ciclo.json")
        assert.are.equal(1, c.config)
        assert.are.same({ id = 42, estado = "aplicada", ejes = { freno = { pedido = 0.45, leido = 0.45 } } }, c.orden)
        assert.are.same({ ultimo = 1201, edad_s = 0 }, c.latido)
        assert.are.equal(1, #d.eventos("config_aplicada"))
        assert.are.equal(0.45, c.v["MasterController.Property.CurrentInputValue"])
    end)

    it("los campos que el tren no da van a fallos como ausentes", function()
        local p, d = montar()
        p:empezar("S")
        con_config_y_orden(d)
        p:ciclo()
        local c = d.json("ciclo.json")
        assert.are.equal("ausente", c.fallos["Function.HUD_GetAmmeter.Amps"])
        assert.is_nil(c.fallos["Function.HUD_GetSpeed.Speed (ms)"])
    end)

    it("la misma orden no se vuelve a escribir; el latido envejece", function()
        local p, d, _, reloj, escritas = montar()
        p:empezar("S")
        con_config_y_orden(d)
        p:ciclo()
        reloj.t = reloj.t + 2.5
        p:ciclo()
        assert.are.equal(1, #escritas)
        local c = d.json("ciclo.json")
        assert.are.equal(2, c.seq)
        assert.are.equal(2.5, c.latido.edad_s)
        assert.are.equal(1, #d.eventos("config_aplicada")) -- no relee la config en cada ciclo
    end)

    it("una orden nueva con el latido nuevo se aplica", function()
        local p, d, ue = montar()
        p:empezar("S")
        con_config_y_orden(d)
        p:ciclo()
        con_config_y_orden(d, function(o) o.id, o.latido, o.ejes.freno = 43, 1202, 0.6 end)
        p:ciclo()
        assert.are.equal(0.6, ue.actor.MasterController.CurrentInputValue)
        assert.are.equal(1202, d.json("ciclo.json").latido.ultimo)
    end)

    it("una muesca para la palanca: la vuelve a escribir en el ciclo siguiente hasta llegar", function()
        local p, d, ue, _, escritas = montar({ mover = con_muesca })
        ue.actor.MasterController.CurrentInputValue = 0.72
        p:empezar("S")
        con_config_y_orden(d) -- 0,45
        p:ciclo()
        assert.are.equal(0.64, ue.actor.MasterController.CurrentInputValue)
        -- sin «antes»: la config llegó en este mismo ciclo
        assert.are.same({ pedido = 0.45, leido = 0.64 }, d.json("ciclo.json").orden.ejes.freno)
        p:ciclo()
        assert.are.equal(0.45, ue.actor.MasterController.CurrentInputValue)
        assert.are.same({ pedido = 0.45, leido = 0.45, reaplicada = 1, antes = 0.64 }, d.json("ciclo.json").orden.ejes.freno)
        p:ciclo()
        assert.are.equal(2, #escritas) -- ya llegó: no se escribe más
        assert.are.equal("aplicada", d.json("ciclo.json").orden.estado)
    end)

    it("si nunca llega, se rinde tras REAPLICAR_MAX escrituras y lo deja a Python", function()
        local p, d, _, _, escritas = montar({ mover = function() return 0.72 end })
        p:empezar("S")
        con_config_y_orden(d)
        for _ = 1, 10 do p:ciclo() end
        assert.are.equal(1 + 5, #escritas)
        assert.are.same({ pedido = 0.45, leido = 0.72, reaplicada = 5, antes = 0.72 }, d.json("ciclo.json").orden.ejes.freno)
    end)

    it("una orden nueva empieza la cuenta de nuevo", function()
        local p, d, ue, _, escritas = montar({ mover = con_muesca })
        ue.actor.MasterController.CurrentInputValue = 0.72
        p:empezar("S")
        con_config_y_orden(d)
        p:ciclo()
        p:ciclo()
        con_config_y_orden(d, function(o) o.id, o.latido, o.ejes.freno = 43, 1202, 0.72 end)
        p:ciclo()
        assert.are.equal(0.64, ue.actor.MasterController.CurrentInputValue)
        p:ciclo()
        assert.are.equal(0.72, ue.actor.MasterController.CurrentInputValue)
        assert.are.equal(4, #escritas)
        assert.are.same({ pedido = 0.72, leido = 0.72, reaplicada = 1, antes = 0.64 }, d.json("ciclo.json").orden.ejes.freno)
    end)

    it("antes (3.2): lo que tenía la palanca al empezar el ciclo, aunque la orden nueva la mueva", function()
        local p, d, ue = montar()
        p:empezar("S")
        con_config_y_orden(d) -- 0,45
        p:ciclo()
        p:ciclo()
        assert.are.same({ pedido = 0.45, leido = 0.45, antes = 0.45 }, d.json("ciclo.json").orden.ejes.freno)
        ue.actor.MasterController.CurrentInputValue = 0.9 -- el jugador, entre dos ciclos
        con_config_y_orden(d, function(o) o.id, o.latido, o.ejes.freno = 43, 1202, 0.5 end)
        p:ciclo()
        local e = d.json("ciclo.json").orden.ejes.freno
        assert.are.same({ pedido = 0.5, leido = 0.5, antes = 0.9 }, e) -- sin «antes» no se vería
    end)

    it("orden «suelto» (ejes vacíos): no escribe y deja de reaplicar la anterior", function()
        local p, d, ue, _, escritas = montar({ mover = con_muesca })
        ue.actor.MasterController.CurrentInputValue = 0.72
        p:empezar("S")
        con_config_y_orden(d) -- 0,45: la muesca la para en 0,64
        p:ciclo()
        assert.are.equal(1, #escritas)
        con_config_y_orden(d, function(o) o.id, o.latido, o.ejes = 43, 1202, {} end)
        p:ciclo()
        p:ciclo()
        assert.are.equal(1, #escritas) -- no se ha reaplicado la 42
        assert.are.equal(0.64, ue.actor.MasterController.CurrentInputValue)
        local o = d.json("ciclo.json").orden
        assert.are.same({ 43, "aplicada" }, { o.id, o.estado })
        assert.is_nil(o.ejes)
    end)

    it("fuera de rango: rechaza y no toca el mando", function()
        local p, d, ue, _, escritas = montar()
        p:empezar("S")
        con_config_y_orden(d, function(o) o.ejes.freno = 0.1 end)
        p:ciclo()
        assert.are.equal(0, #escritas)
        assert.are.equal(0.27, ue.actor.MasterController.CurrentInputValue)
        local o = d.json("ciclo.json").orden
        assert.are.same({ "rechazada", "freno = 0.1 fuera de [0.27, 0.72]" }, { o.estado, o.motivo })
    end)

    it("si el juego da error al escribir: estado fallo con el motivo", function()
        local p, d = montar({ falla_escritura = true })
        p:empezar("S")
        con_config_y_orden(d)
        p:ciclo()
        local o = d.json("ciclo.json").orden
        assert.are.same({ "fallo", "freno: SetCurrentInputValue: acceso denegado" }, { o.estado, o.motivo })
    end)

    it("orden con id 0 y sin ejes: carga la config sin mover nada", function()
        local p, d, _, _, escritas = montar()
        p:empezar("S")
        con_config_y_orden(d, function(o) o.id, o.ejes = 0, {} end)
        p:ciclo()
        assert.are.equal(0, #escritas)
        assert.are.equal(1, d.json("ciclo.json").config)
        assert.is_nil(d.json("ciclo.json").orden)
    end)
end)

describe("puente: config mala y casos raros", function()
    it("un componente que el tren no tiene rechaza la config, una sola vez", function()
        local p, d = montar()
        p:empezar("S")
        local c = json.decode(fixture_texto("config_m3a.json"))
        c.mandos.freno.componente = "NoExiste"
        d.fs.escribir("config.json", json.encode(c))
        d.fs.escribir("orden.json", fixture_texto("orden.json"))
        p:ciclo()
        p:ciclo()
        local r = d.eventos("config_rechazada")
        assert.are.equal(1, #r)
        assert.are.same({ "mando freno: el tren no tiene el componente NoExiste" }, r[1].motivos)
        assert.are.equal(0, d.json("ciclo.json").config)
    end)

    it("config.json a medias: se reintenta en el ciclo siguiente", function()
        local p, d = montar()
        p:empezar("S")
        d.fs.escribir("config.json", fixture_texto("config_m3a.json"):sub(1, 80))
        d.fs.escribir("orden.json", fixture_texto("orden.json"))
        p:ciclo()
        assert.are.equal(0, d.json("ciclo.json").config)
        assert.are.equal(0, #d.eventos("config_rechazada"))
        con_config_y_orden(d, function(o) o.id = 43 end)
        p:ciclo()
        assert.are.equal(1, d.json("ciclo.json").config)
    end)

    it("orden.json a medias se ignora", function()
        local p, d = montar()
        p:empezar("S")
        con_config_y_orden(d)
        p:ciclo()
        d.fs.escribir("orden.json", '{"tipo":"orden","latido":12')
        p:ciclo()
        assert.are.equal("aplicada", d.json("ciclo.json").orden.estado)
    end)

    it("el actor deja de ser válido: evento y deja de escribir", function()
        local p, d, ue = montar()
        p:empezar("S")
        p:ciclo()
        ue.valido = function() return false end
        assert.is_false(p:ciclo())
        assert.are.equal(1, #d.eventos("actor_invalido"))
        assert.are.equal(1, d.json("ciclo.json").seq)
        assert.is_false(p:ciclo())
    end)

    it("cambio de partida: evento y vuelta a empezar sin config", function()
        local p, d = montar()
        p:empezar("S")
        con_config_y_orden(d)
        p:ciclo()
        p:fin_partida()
        assert.are.equal(1, #d.eventos("fin_partida"))
        assert.is_true(p:empezar("S2"))
        p:ciclo()
        assert.are.equal(1, d.json("ciclo.json").seq)
    end)

    it("cambio de cabina: para, y empieza con el coche nuevo sin la orden del viejo", function()
        local p, d, ue, _, escritas = montar()
        p:empezar("S")
        con_config_y_orden(d)
        p:ciclo()
        local n = #escritas
        assert.is_true(n > 0)
        ue.actor_actual = { clase = "RVM_NYH_MNR_M3a-A_C", MasterController = { CurrentInputValue = 0.72 },
                            hud = { HUD_GetSpeed = { ["Speed (ms)"] = 3 } } }
        local vueltas = 0
        while p:ciclo() and vueltas < 50 do vueltas = vueltas + 1 end
        assert.is_true(vueltas <= 20) -- ~2 s
        assert.is_false(p.activo)
        assert.are.equal(1, #d.eventos("fin_partida"))

        assert.is_true(p:empezar("S2"))
        assert.are.equal("RVM_NYH_MNR_M3a-A_C", p.clase)
        n = #escritas
        p:ciclo()
        assert.are.equal(n, #escritas) -- config.json y orden.json siguen en el disco: no valen
        assert.are.equal(0.72, ue.actor_actual.MasterController.CurrentInputValue)

        local c, o = json.decode(fixture_texto("config_m3a.json")), json.decode(fixture_texto("orden.json"))
        c.generacion, o.config, o.id = 2, 2, o.id + 1
        d.fs.escribir("config.json", json.encode(c))
        d.fs.escribir("orden.json", json.encode(o))
        p:ciclo()
        assert.are.equal(0.45, ue.actor_actual.MasterController.CurrentInputValue)
    end)

    it("fuera de cabina o un solo vistazo a otro coche: sigue con el suyo", function()
        local opts = {}
        local p, d, ue = montar(opts)
        p:empezar("S")
        opts.sin_tren = true
        for _ = 1, 50 do assert.is_true(p:ciclo()) end
        opts.sin_tren = nil
        ue.actor_actual = {}
        for _ = 1, 10 do assert.is_true(p:ciclo()) end
        ue.actor_actual = nil
        for _ = 1, 50 do assert.is_true(p:ciclo()) end
        assert.are.equal(0, #d.eventos("fin_partida"))
    end)

    it("el periodo sale de la config", function()
        local p, d = montar()
        p:empezar("S")
        assert.are.equal(100, p:periodo_ms())
        local c = json.decode(fixture_texto("config_m3a.json"))
        c.periodo_ms = 50
        d.fs.escribir("config.json", json.encode(c))
        d.fs.escribir("orden.json", fixture_texto("orden.json"))
        p:ciclo()
        assert.are.equal(50, p:periodo_ms())
    end)
end)

describe("puente: vigilante (contrato 3.4, § 8.1)", function()
    local opts, p, d, ue, reloj, escritas, latido
    local function ordenar(id, ejes)
        latido = latido + 1
        d.fs.escribir("orden.json", json.encode({ tipo = "orden", latido = latido, config = 2, id = id, ejes = ejes }))
    end
    local function ciclos(n, dt)
        for _ = 1, n do
            reloj.t = reloj.t + (dt or 0.1)
            p:ciclo()
        end
    end
    local function palanca() return ue.actor.MasterController.CurrentInputValue end

    before_each(function()
        opts = { mover = con_muesca }
        p, d, ue, reloj, escritas = montar(opts)
        latido = 0
        ue.actor.MasterController.CurrentInputValue = 0.72
        p:empezar("S")
        d.fs.escribir("config.json", fixture_texto("config_m3a_medir.json"))
    end)

    it("Python se calla con tracción puesta: a los 2 s, freno máximo, aunque una muesca la pare", function()
        ordenar(1, { freno = 1.0 })
        ciclos(19)
        assert.are.equal(1.0, palanca())
        assert.are.equal(0, #d.eventos("vigilante"))
        ciclos(4)
        assert.are.equal(0.27, palanca())
        local e = d.eventos("vigilante")
        assert.are.equal(1, #e)
        assert.are.same({ 2, { freno = 0.27 }, "aplicada" }, { e[1].generacion, e[1].ejes, e[1].estado })
        assert.is_true(e[1].edad_s > 2)
    end)

    it("con Python vivo no salta nunca, aunque la orden no cambie", function()
        for _ = 1, 100 do
            ordenar(1, { freno = 0.9 })
            ciclos(1)
        end
        assert.are.equal(0.9, palanca())
        assert.are.equal(0, #d.eventos("vigilante"))
    end)

    it("tras frenar, la palanca es del jugador: no se la vuelve a quitar", function()
        ordenar(1, { freno = 1.0 })
        ciclos(30)
        local n = #escritas
        ue.actor.MasterController.CurrentInputValue = 0.72
        ciclos(30)
        assert.are.equal(0.72, palanca())
        assert.are.equal(n, #escritas)
        assert.are.equal(1, #d.eventos("vigilante"))
    end)

    it("si Python vuelve, no da tracción hasta otra config; soltar sí", function()
        ordenar(1, { freno = 1.0 })
        ciclos(30)
        ordenar(2, { freno = 0.9 })
        ciclos(1)
        assert.are.equal(0.27, palanca())
        assert.are.equal("rechazada", d.json("ciclo.json").orden.estado)
        ordenar(3, {})
        ciclos(1)
        assert.are.equal("aplicada", d.json("ciclo.json").orden.estado)
        local c = json.decode(fixture_texto("config_m3a_medir.json"))
        c.generacion = 3
        d.fs.escribir("config.json", json.encode(c))
        d.fs.escribir("orden.json", json.encode({ tipo = "orden", latido = 99, config = 3, id = 4, ejes = { freno = 0.72 } }))
        ciclos(2)
        assert.are.equal(0.72, palanca())
    end)

    it("con la palanca suelta, o sin haber mandado nada, no hace nada", function()
        ordenar(0, {})
        ciclos(30)
        ordenar(1, { freno = 0.9 })
        ciclos(1)
        ordenar(2, {})
        ciclos(30)
        assert.are.equal(0.9, palanca())
        assert.are.equal(0, #d.eventos("vigilante"))
    end)

    it("una orden rechazada después no lo apaga: la de antes sigue puesta", function()
        ordenar(1, { freno = 1.0 })
        ciclos(1)
        ordenar(2, { freno = 1.5 })
        ciclos(1)
        assert.are.equal(1.0, palanca())
        ciclos(30)
        assert.are.equal(0.27, palanca())
    end)

    it("si el juego no deja escribir, insiste hasta que frena", function()
        ordenar(1, { freno = 1.0 })
        ciclos(1)
        opts.falla_escritura = true
        ciclos(30)
        assert.are.equal(1.0, palanca())
        opts.falla_escritura = nil
        ciclos(3)
        assert.are.equal(0.27, palanca())
        assert.are.equal(1, #d.eventos("vigilante"))
    end)

    it("con la config de conducir (sin vigilante) sigue como antes: el último mando se queda", function()
        con_config_y_orden(d)
        ciclos(60)
        assert.are.equal(0.45, palanca())
        assert.are.equal(0, #d.eventos("vigilante"))
    end)
end)
