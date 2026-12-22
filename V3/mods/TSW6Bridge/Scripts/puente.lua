-- Núcleo del puente TSW6Bridge (V3, paso M2; contrato 3.5: V3/docs/contrato-mod.md).
-- Lee y aplica: no decide nada, salvo el vigilante (§ 8.1) si la config lo trae. No sabe de UE4SS ni de discos: todo le llega en `deps`, así se
-- prueba con el UE falso (mods/tests/puente_spec.lua). main.lua lo engancha al juego.
--
-- deps = {
--   ue          adaptador UE (TSW6Lab/Scripts/ue.lua o el falso)
--   lectura     TSW6Lab/Scripts/lectura.lua
--   actor()     → actor, error, controlador
--   escribir(componente, modo, valor) → true | nil, error   (modo "entrada": SetCurrentInputValue)
--   fs          { leer(nombre) → texto|nil, escribir(nombre, texto), anadir(nombre, linea), vaciar(nombre) }
--   reloj()     segundos (para t, ms y la edad del latido)
--   hora_utc()  "2026-12-05T09:13:57Z"
--   info        { build, ue4ss, max_campos, reaplicar_max, reaplicar_tolerancia }
--   catalogo    opcional: function(ue, actor, pc) → tabla con .resumen (TSW6Lab/Scripts/catalogo.lua)
--   ganchos     opcional: function(datos) → ganchos del HUD (TSW6Lab/Scripts/ganchos.lua) para esos campos
-- }
local json = require("comun_json")
local contrato = require("contrato")

local Puente = {}
Puente.__index = Puente

local MODOS = { "entrada" } -- «peldaño» llega con la 323 (Fase 4)
local PROPIEDAD_LEIDA = { entrada = "CurrentInputValue" }

local function familias()
    local t = {}
    for f in pairs(contrato.FAMILIAS) do t[#t + 1] = f end
    return t
end

function Puente.nuevo(deps)
    local p = setmetatable({ deps = deps, activo = false }, Puente)
    p.capacidades = { familias = familias(), modos_escritura = MODOS, max_campos = deps.info.max_campos or 200 }
    p.mirar_cabina = deps.info.mirar_cabina or 10
    p.reaplicar_max = deps.info.reaplicar_max or 5
    p.reaplicar_tolerancia = deps.info.reaplicar_tolerancia or 0.005
    return p
end

function Puente:evento(nombre, extra)
    self.deps.fs.anadir("mod.jsonl", json.encode(contrato.evento(nombre, self:t(), extra)))
end

function Puente:t()
    return math.max(0, self.deps.reloj() - (self.t0 or self.deps.reloj()))
end

function Puente:periodo_ms()
    return self.config and self.config.periodo_ms or 100
end

-- Plan de lectura: los básicos sin config (§ 4.3); con config, su suscripción.
function Puente:planificar()
    local lista = {}
    if self.config then
        for i, s in ipairs(self.config.suscripcion) do lista[i] = s.nombre end
    else
        for i, n in ipairs(contrato.BASICOS) do lista[i] = n end
    end
    self.plan = self.deps.lectura.plan(lista)
    self.ctx.lento_cada = self.config and self.config.lento_cada or 10
    self:preparar_ganchos()
end

-- Solo los ganchos que pide la config (contrato 3.3). Se ponen en el ciclo, cuando el HUD exista.
function Puente:preparar_ganchos()
    self:quitar_ganchos()
    local datos = {}
    for _, p in ipairs(self.plan) do
        if p.gancho then datos[p.dato] = true end
    end
    if next(datos) and self.deps.ganchos then self.ganchos = self.deps.ganchos(datos) end
    self.ctx.ganchos = self.ganchos
end

function Puente:quitar_ganchos()
    if self.ganchos then pcall(self.ganchos.quitar, self.ganchos) end
    self.ganchos = nil
end

-- Al cargar el tren (§ 4): saludo, catálogo y vuelta a «sin config».
-- Devuelve true, o nil y el motivo (no hay tren todavía: se reintenta más tarde).
function Puente:empezar(sesion)
    local d = self.deps
    local actor, err, pc = d.actor()
    if not actor or not d.ue.valido(actor) then return nil, err or "sin tren" end
    self.actor, self.pc, self.clase = actor, pc, d.ue.clase(actor)
    self.t0, self.seq, self.activo = d.reloj(), 0, true
    self.config, self.ultimo_id, self.estado_orden, self.latido = nil, nil, nil, nil
    self.vigilado, self.vigilando, self.lleva = false, false, false
    self.otra_cabina = 0
    -- La config que ya estaba en el disco es de antes de este saludo: no vale. Si no, la orden de la
    -- cabina vieja se aplicaría en la nueva. Python manda una generación nueva con cada saludo.
    local texto = d.fs.leer("config.json")
    local vieja = texto and json.decode(texto)
    self.gen_vista = type(vieja) == "table" and vieja.generacion or nil
    self.ctx = { actor = actor, pc = pc, rt = d.ue.runtime(actor), comps = {}, tren = {} }
    self:planificar()

    d.fs.vaciar("mod.jsonl")
    d.fs.anadir("mod.jsonl", json.encode(contrato.saludo({
        build = d.info.build, ue4ss = d.info.ue4ss, juego = d.info.juego, sesion = sesion, clase = self.clase,
        hora_utc = d.hora_utc(), familias = self.capacidades.familias,
        modos_escritura = self.capacidades.modos_escritura, max_campos = self.capacidades.max_campos,
    })))
    if d.catalogo then
        local t = d.reloj()
        local ok, cat = pcall(d.catalogo, d.ue, actor, pc)
        if ok and type(cat) == "table" then
            d.fs.escribir("catalogo.json", json.encode_bonito(cat))
            self:evento("catalogo", { ms = math.floor((d.reloj() - t) * 1000 + 0.5), resumen = cat.resumen })
        else
            self:evento("error", { texto = "catálogo: " .. tostring(cat) })
        end
    end
    return true
end

-- Cambio de partida (InitGameState) o de cabina: se deja de leer y de escribir hasta el próximo empezar().
function Puente:fin_partida()
    self:quitar_ganchos()
    if self.activo then self:evento("fin_partida") end
    self.activo = false
end

-- ¿El jugador conduce ahora desde otro coche? Se exige verlo dos veces seguidas. Fuera de cabina
-- (andando por el tren) no hay actor: se sigue con el de antes.
function Puente:cambio_de_cabina()
    if self.seq % self.mirar_cabina ~= 0 then return false end
    local d = self.deps
    local actor = d.actor()
    if actor and d.ue.valido(actor) and not d.ue.mismo(actor, self.actor) then
        self.otra_cabina = self.otra_cabina + 1
    else
        self.otra_cabina = 0
    end
    return self.otra_cabina >= 2
end

-- Lee config.json una vez. Una config mala se rechaza entera; la de antes sigue (o ninguna).
function Puente:leer_config()
    local texto = self.deps.fs.leer("config.json")
    local c = texto and json.decode(texto)
    if type(c) ~= "table" then return end -- a medias o todavía no está: se reintenta
    if c.generacion ~= nil and c.generacion == self.gen_vista then return end
    self.gen_vista = c.generacion
    local cfg, motivos = contrato.validar_config(c, self.capacidades)
    if cfg then
        motivos = {}
        for eje, m in pairs(cfg.mandos) do
            if not self.deps.ue.componente(self.actor, m.componente) then
                motivos[#motivos + 1] = string.format("mando %s: el tren no tiene el componente %s", eje, m.componente)
            end
        end
        if #motivos > 0 then cfg = nil end
    end
    if not cfg then
        table.sort(motivos)
        self:evento("config_rechazada", { generacion = math.type(c.generacion) == "integer" and c.generacion or 0,
                                          motivos = motivos })
        return
    end
    self.config = cfg
    self.vigilado, self.vigilando = false, false
    self.ctx.comps = {}
    self:planificar()
    self:evento("config_aplicada", { generacion = cfg.generacion })
end

-- Escribe los ejes de una orden aceptada y deja el estado para ciclo.orden (§ 7.3).
function Puente:aplicar(r)
    self.lleva = true -- Python tiene la palanca, aunque la escritura falle: la de antes sigue puesta
    local ejes, claves = {}, {}
    for eje in pairs(r.ejes) do claves[#claves + 1] = eje end
    table.sort(claves)
    for _, eje in ipairs(claves) do
        local m = self.config.mandos[eje]
        local comp = self.deps.ue.componente(self.actor, m.componente)
        local ok, err = false, "el tren no tiene el componente " .. m.componente
        if comp then ok, err = self.deps.escribir(comp, m.modo, r.ejes[eje]) end
        if not ok then
            self.estado_orden = contrato.estado_orden(r.id, "fallo", nil, string.format("%s: %s", eje, tostring(err)))
            return
        end
        ejes[eje] = { pedido = r.ejes[eje] }
    end
    self.estado_orden = contrato.estado_orden(r.id, "aplicada", ejes)
end

-- Modo «entrada» (§ 7.2): la palanca puede pararse en una muesca al cruzarla (M3A: 0,64) y no
-- llegar a lo pedido. Si lo leído en el ciclo anterior no es lo pedido, se vuelve a escribir, como
-- mucho `reaplicar_max` veces por orden. No decide nada: escribe lo mismo que pidió Python.
function Puente:reaplicar()
    local o = self.estado_orden
    if not (o and o.estado == "aplicada" and o.ejes and self.config) then return end
    local claves = {}
    for eje in pairs(o.ejes) do claves[#claves + 1] = eje end
    table.sort(claves)
    for _, eje in ipairs(claves) do
        local e, m = o.ejes[eje], self.config.mandos[eje]
        local lejos = type(e.leido) == "number" and math.abs(e.leido - e.pedido) > self.reaplicar_tolerancia
        if m and m.modo == "entrada" and lejos and (e.reaplicada or 0) < self.reaplicar_max then
            local comp = self.deps.ue.componente(self.actor, m.componente)
            local ok, err = false, "el tren no tiene el componente " .. m.componente
            if comp then ok, err = self.deps.escribir(comp, m.modo, e.pedido) end
            if not ok then
                self.estado_orden = contrato.estado_orden(o.id, "fallo", nil, string.format("%s: %s", eje, tostring(err)))
                return
            end
            e.reaplicada = (e.reaplicada or 0) + 1
        end
    end
end

-- Contrato 3.2 (§ 7.3): lo que tienen los mandos de la config al empezar el ciclo, antes de
-- escribir nada. Si no es lo leído al final del ciclo anterior, alguien la ha movido entre medias
-- (el jugador): Python lo decide. Sin esto no se ve, porque el mod la reescribe antes de leerla.
function Puente:leer_antes()
    if not self.config then return nil end
    local antes = {}
    for eje, m in pairs(self.config.mandos) do
        local comp = self.deps.ue.componente(self.actor, m.componente)
        antes[eje] = comp and self.deps.ue.leer_prop(comp, PROPIEDAD_LEIDA[m.modo]) or nil
    end
    return antes
end

function Puente:anotar_antes(antes)
    local o = self.estado_orden
    if not (antes and o and o.estado == "aplicada" and o.ejes) then return end
    for eje, e in pairs(o.ejes) do e.antes = antes[eje] end
end

-- Lo que leen ahora los mandos de la última orden aplicada (confirmación, § 7.3).
function Puente:releer_mandos()
    local o = self.estado_orden
    if not (o and o.estado == "aplicada" and o.ejes and self.config) then return end
    for eje, e in pairs(o.ejes) do
        local m = self.config.mandos[eje]
        local comp = m and self.deps.ue.componente(self.actor, m.componente)
        e.leido = comp and self.deps.ue.leer_prop(comp, PROPIEDAD_LEIDA[m.modo]) or nil
    end
end

function Puente:atender_orden()
    local texto = self.deps.fs.leer("orden.json")
    local o = texto and json.decode(texto)
    if type(o) == "table" and o.tipo == "orden"
        and (not self.config or o.config ~= self.config.generacion) then
        self:leer_config()
    end
    local r = contrato.evaluar_orden(o, { config = self.config, ultimo_id = self.ultimo_id,
                                         vigilado = self.vigilado }, true)
    if r.latido and (not self.latido or self.latido.ultimo ~= r.latido) then
        self.latido = { ultimo = r.latido, t = self.deps.reloj() }
    end
    if r.accion == "aplicar" then
        self.ultimo_id = r.id
        if next(r.ejes) then
            self:aplicar(r)
        elseif r.id ~= 0 then
            -- Orden «suelto» (§ 7.1, contrato 3.1): no se escribe nada y se deja de reaplicar la
            -- anterior; la palanca vuelve a ser del jugador. Con id 0 es «todavía nada que pedir».
            self.estado_orden, self.lleva = contrato.estado_orden(r.id, "aplicada"), false
        end
    elseif r.accion == "rechazar" then
        self.ultimo_id = r.id
        self.estado_orden = contrato.estado_orden(r.id, "rechazada", nil, r.motivo)
    end
end

-- Vigilante (contrato 3.4, § 8.1). Si la config lo trae, Python lleva la palanca (la última orden
-- aplicada tiene ejes) y su latido no cambia en `plazo_s`, se escriben una vez los valores seguros
-- que dio Python. Desde ahí no se admiten órdenes con ejes hasta otra config. Devuelve si ha saltado.
function Puente:vigilar()
    local v = self.config and self.config.vigilante
    -- `lleva`: con «suelto», o sin orden todavía, la palanca es del jugador.
    if not (v and self.lleva and self.latido) then return false end
    if self.vigilado and not (self.vigilando and self.estado_orden.estado == "fallo") then return false end
    local edad = self.deps.reloj() - self.latido.t
    if edad <= v.plazo_s then return false end
    local primera = not self.vigilado
    self.vigilado, self.vigilando = true, true
    self:aplicar({ id = self.ultimo_id, ejes = v.ejes })
    if not primera then return true end -- el juego no dejó escribir: se insiste en cada ciclo
    self:evento("vigilante", { generacion = self.config.generacion, edad_s = edad, ejes = v.ejes,
                               estado = self.estado_orden.estado, motivo = self.estado_orden.motivo })
    return true
end

-- Cuando la palanca llega a lo seguro (puede pararse antes en una muesca), es del jugador: sin esto,
-- el mod se la quitaría al moverla.
function Puente:soltar_vigilante()
    if not self.vigilando then return end
    local o = self.estado_orden
    if o.estado == "fallo" then return end
    for _, e in pairs(o.ejes or {}) do
        local lejos = type(e.leido) ~= "number" or math.abs(e.leido - e.pedido) > self.reaplicar_tolerancia
        if lejos and (e.reaplicada or 0) < self.reaplicar_max then return end
    end
    self.vigilando, self.lleva = false, false
    if o.estado == "aplicada" then self.estado_orden = contrato.estado_orden(o.id, "aplicada") end
end

-- Una vuelta (en el hilo del juego): orden → lectura → ciclo.json. Devuelve false si ya no hay tren.
function Puente:ciclo()
    if not self.activo then return false end
    local d = self.deps
    if not d.ue.valido(self.actor) then
        self.activo = false
        self:quitar_ganchos()
        self:evento("actor_invalido")
        return false
    end
    if self:cambio_de_cabina() then
        self:fin_partida() -- contrato § 8: main.lua vuelve a empezar() con el coche nuevo
        return false
    end
    local a = d.reloj()
    local antes = self:leer_antes()
    local id_antes = self.ultimo_id
    self:atender_orden()
    if not self:vigilar() and self.ultimo_id == id_antes then self:reaplicar() end
    if self.ganchos then pcall(self.ganchos.poner, self.ganchos) end -- sin ganchos se sigue igual
    local valores, _, fallidos = d.lectura.leer(d.ue, self.ctx, self.plan, -1)
    self:releer_mandos()
    self:anotar_antes(antes)
    self:soltar_vigilante()
    local fallos = {}
    for _, n in ipairs(fallidos or {}) do fallos[n] = "ausente" end
    self.seq = self.seq + 1
    local latido
    if self.latido then
        latido = { ultimo = self.latido.ultimo, edad_s = math.max(0, d.reloj() - self.latido.t) }
    end
    local msg = contrato.ciclo({
        seq = self.seq, t = self:t(), ms = (d.reloj() - a) * 1000,
        config = self.config and self.config.generacion or 0,
        v = valores, fallos = fallos, orden = self.estado_orden, latido = latido,
    })
    d.fs.escribir("ciclo.json", json.encode(msg))
    return true
end

return Puente
