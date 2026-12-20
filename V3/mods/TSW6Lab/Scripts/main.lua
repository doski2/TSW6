-- TSW6Lab (V3) — laboratorio. Solo lee: no mueve mandos ni decide nada.
--   F9        catálogo del tren (mandos, nodos de Simulation, candidatos) → catalogo.json
--   Shift+F9  empezar / parar captura continua (captura.txt) → captura_<hora>.jsonl
-- Mientras se usa, el probe de V2 debe estar desactivado en mods.txt (H.11).
local config = require("config")
local ue = require("ue")
local json = require("comun_json")
local texto = require("comun_texto")
local catalogo = require("catalogo")
local lectura = require("lectura")
local Captura = require("captura")
local salida = require("salida")
local ganchos = require("ganchos")

local function log(fmt, ...)
    print("[TSW6Lab] " .. string.format(fmt, ...) .. "\n")
end

local sesion = salida.id_sesion()
local estado = { captura = nil, escritor = nil, plan = nil, ctx = nil, ocupado = false }
local ultima_tecla = {}

local function antirrebote(tecla)
    local ahora = os.clock()
    if ahora - (ultima_tecla[tecla] or -1e9) < config.ANTIRREBOTE_S then return false end
    ultima_tecla[tecla] = ahora
    return true
end

local function hora_utc()
    return os.date("!%Y-%m-%dT%H:%M:%SZ")
end

-- Actor, clase, raíz de V3, id del tren y carpetas.
local function preparar()
    local actor, err, pc = ue.actor()
    if not actor then return nil, err end
    local raiz = salida.raiz(config)
    if not raiz then return nil, "no sé dónde está V3: ejecuta herramientas\\lab_instalar.ps1" end
    local clase = ue.clase(actor)
    local tren = salida.tren_id(raiz, clase)
    local dir = salida.carpeta_sesion(raiz, tren, clase, sesion)
    if not salida.asegurar_carpeta(dir) then return nil, "no puedo crear " .. dir end
    return { actor = actor, pc = pc, clase = clase, raiz = raiz, tren = tren, dir = dir,
             lab = salida.carpeta_lab(raiz, tren) }
end

local function leer_lista(info, fichero)
    if not info.lab then return {} end
    return texto.lineas_utiles(texto.leer_fichero(salida.unir(info.lab, fichero)) or "")
end

local function hacer_catalogo()
    local info, err = preparar()
    if not info then return log("catálogo: %s", err) end
    local candidatos = leer_lista(info, "candidatos.txt")
    local t0 = os.clock()
    local cat = catalogo.construir(ue, info.actor, candidatos, config, info.pc)
    cat.ms = math.floor((os.clock() - t0) * 1000 + 0.5)
    cat.sesion, cat.tren, cat.build, cat.esquema, cat.hora_utc =
        sesion, info.tren, config.BUILD, config.ESQUEMA, hora_utc()
    local ruta = salida.unir(info.dir, "catalogo.json")
    local ok, e = salida.escribir(ruta, json.encode_bonito(cat))
    if not ok then return log("catálogo: no puedo escribir %s (%s)", ruta, tostring(e)) end
    local s = cat.resumen.sim or {}
    log("catálogo %s: %d mandos, %d nodos, sim ok=%d sin_nodo=%d error=%d, %d ms -> %s",
        tostring(info.tren or info.clase), cat.resumen.mandos, cat.resumen.nodos,
        s.ok or 0, s.sin_nodo or 0, s.error or 0, cat.ms, ruta)
    for _, aviso in ipairs(cat.errores) do log("catálogo, aviso: %s", aviso) end
end

local function quitar_ganchos()
    local g = estado.ctx and estado.ctx.ganchos
    if g then g:quitar() end
end

local function parar(motivo)
    if not (estado.captura and estado.captura.activa) then return end
    quitar_ganchos()
    local fin = estado.captura:parar(hora_utc())
    fin.motivo = motivo
    estado.escritor.linea(json.encode(fin))
    estado.escritor.cerrar()
    log("captura parada (%s): %d muestras, %d fallos", motivo, fin.muestras, fin.fallos)
end

local function muestrear()
    if estado.ocupado then return end
    estado.ocupado = true
    ExecuteInGameThread(function()
        local ok, e = pcall(function()
            local c = estado.captura
            if not (c and c.activa) then return end
            if not ue.valido(estado.ctx.actor) then return parar("el actor ya no es válido") end
            if estado.ctx.ganchos then estado.ctx.ganchos:poner() end
            local a = os.clock()
            local valores, fallos = lectura.leer(ue, estado.ctx, estado.plan, config.PIN_SIM)
            local b = os.clock()
            estado.escritor.linea(json.encode(c:muestra(valores, fallos, a, b)))
        end)
        if not ok then log("muestra: %s", tostring(e)) end
        estado.ocupado = false
    end)
end

local function empezar()
    local info, err = preparar()
    if not info then return log("captura: %s", err) end
    local lista = leer_lista(info, "captura.txt")
    if #lista == 0 then return log("captura: no hay captura.txt para %s", tostring(info.tren or info.clase)) end
    local plan, malos = lectura.plan(lista)
    for _, m in ipairs(malos) do log("captura: nombre no válido «%s»", m) end
    local ruta = salida.unir(info.dir, "captura_" .. os.date("!%H%M%S") .. ".jsonl")
    local escritor, e = salida.abrir_jsonl(ruta, 10)
    if not escritor then return log("captura: no puedo abrir %s (%s)", ruta, tostring(e)) end
    local campos = {}
    for i, p in ipairs(plan) do campos[i] = p.nombre end
    estado.plan = plan
    estado.ctx = { actor = info.actor, pc = info.pc, rt = ue.runtime(info.actor), comps = {},
                   lento_cada = config.LENTO_CADA, tren = { sin_anden = not config.LEER_ANDEN } }
    for _, p in ipairs(plan) do
        if p.gancho and config.GANCHOS and not estado.ctx.ganchos then
            estado.ctx.ganchos = ganchos.nuevo(ue, RegisterHook, UnregisterHook, os.clock)
        end
    end
    estado.escritor = escritor
    estado.captura = Captura.nueva(os.clock)
    escritor.linea(json.encode(estado.captura:empezar({
        sesion = sesion, clase = info.clase, tren = info.tren, build = config.BUILD,
        esquema = config.ESQUEMA, hora_utc = hora_utc(), periodo_ms = config.PERIODO_MS,
        campos = campos,
    })))
    log("captura en marcha: %d campos cada %d ms -> %s", #plan, config.PERIODO_MS, ruta)
    LoopAsync(config.PERIODO_MS, function()
        if not (estado.captura and estado.captura.activa) then return true end
        muestrear()
        return false
    end)
end

local function en_juego(fn, nombre)
    ExecuteInGameThread(function()
        local ok, e = pcall(fn)
        if not ok then log("%s: %s", nombre, tostring(e)) end
    end)
end

RegisterInitGameStatePostHook(function()
    en_juego(function() parar("cambio de partida") end, "parar")
    sesion = salida.id_sesion()
    log("build %s, sesión %s. F9 catálogo · Shift+F9 captura", config.BUILD, sesion)
end)

RegisterKeyBind(Key.F9, {}, function()
    if antirrebote("F9") then en_juego(hacer_catalogo, "catálogo") end
end)

RegisterKeyBind(Key.F9, { ModifierKey.SHIFT }, function()
    if not antirrebote("Shift+F9") then return end
    en_juego(function()
        if estado.captura and estado.captura.activa then parar("Shift+F9") else empezar() end
    end, "captura")
end)

log("cargado (build %s, solo laboratorio)", config.BUILD)
