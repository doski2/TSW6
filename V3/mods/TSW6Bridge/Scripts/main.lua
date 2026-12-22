-- TSW6Bridge (V3) — puente con Python por ficheros (contrato 3.5, V3/docs/contrato-mod.md).
-- Lee y aplica: no decide nada. Todo lo que se puede probar sin juego está en puente.lua; aquí solo
-- se engancha a UE4SS (hooks, bucles, hilo del juego).
-- Con el juego: solo uno de los dos mods de producción activo en mods.txt (V2 o este, mod-lua.md).
local cfg = require("puente_config")
local lab = require("config") -- config del lab: el catálogo la usa (PROPS_MANDO, PROPS_OBJETIVO…)
local ue = require("ue")
local lectura = require("lectura")
local catalogo = require("catalogo")
local ficheros = require("ficheros")
local ganchos = require("ganchos")
local Puente = require("puente")
local contrato = require("contrato")

local function log(fmt, ...)
    print("[TSW6Bridge] " .. string.format(fmt, ...) .. "\n")
end

local carpeta = ficheros.carpeta_por_defecto()
if not ficheros.asegurar(carpeta) then log("no puedo crear %s", carpeta) end

local function escribir(comp, modo, valor)
    if modo ~= "entrada" then return nil, "modo no soportado: " .. tostring(modo) end
    -- Nunca BeginChangingVHID en el ciclo (regla heredada de V2): solo SetCurrentInputValue.
    local ok, err = pcall(function() comp:SetCurrentInputValue(valor) end)
    if not ok then return nil, tostring(err) end
    return true
end

-- De qué juego es este mod: UE4SS lo carga de la carpeta del juego.
local juego = contrato.juego_de(debug.getinfo(1, "S").source) or contrato.juego_de(package.path)

local puente = Puente.nuevo({
    ue = ue,
    lectura = lectura,
    actor = function() return ue.actor() end,
    escribir = escribir,
    fs = ficheros.nuevo(carpeta),
    -- FACT (humo M2 en el juego, 2026-12-05): os.clock avanza como el reloj de pared (×1,00).
    reloj = os.clock,
    hora_utc = function() return os.date("!%Y-%m-%dT%H:%M:%SZ") end,
    info = {
        build = cfg.BUILD, ue4ss = nil, juego = juego, max_campos = cfg.MAX_CAMPOS, mirar_cabina = cfg.MIRAR_CABINA_CICLOS,
        reaplicar_max = cfg.REAPLICAR_MAX, reaplicar_tolerancia = cfg.REAPLICAR_TOLERANCIA,
    },
    ganchos = cfg.GANCHOS and function(datos)
        return ganchos.nuevo(ue, RegisterHook, UnregisterHook, os.clock,
            { datos = datos, reintento_s = cfg.REINTENTO_GANCHO_S })
    end or nil,
    catalogo = cfg.CATALOGO and function(u, actor, pc) return catalogo.construir(u, actor, {}, lab, pc) end or nil,
})

local ocupado = false
local function sesion_id() return os.date("!%Y%m%dT%H%M%SZ") end

local function en_juego(fn, nombre)
    if ocupado then return end
    ocupado = true
    ExecuteInGameThread(function()
        local ok, e = pcall(fn)
        if not ok then
            log("%s: %s", nombre, tostring(e))
            pcall(function() puente:evento("error", { texto = nombre .. ": " .. tostring(e) }) end)
        end
        ocupado = false
    end)
end

local esperar_tren

-- Bucle del ciclo: se rehace si la config cambia el periodo. Si el puente se para (cambio de cabina
-- o el coche deja de existir), se vuelve a esperar al tren.
local function arrancar_ciclo()
    local periodo = puente:periodo_ms()
    LoopAsync(periodo, function()
        if not puente.activo then
            esperar_tren()
            return true
        end
        if puente:periodo_ms() ~= periodo then
            arrancar_ciclo()
            return true
        end
        en_juego(function() puente:ciclo() end, "ciclo")
        return false
    end)
end

-- Espera a que haya tren; entonces saludo, catálogo y ciclo.
local esperando = false
function esperar_tren()
    if esperando then return end
    esperando = true
    local sesion = sesion_id()
    LoopAsync(cfg.REINTENTO_TREN_MS, function()
        if not puente.activo then
            en_juego(function()
                if puente:empezar(sesion) then
                    log("tren %s: saludo y ciclo cada %d ms en %s", tostring(puente.clase), puente:periodo_ms(), carpeta)
                    arrancar_ciclo()
                end
            end, "empezar")
        end
        -- La guarda se baja siempre que este bucle termina: si no, tras el primer cambio de
        -- partida no habría una espera nueva (lo encontró puente_main_spec).
        if puente.activo then esperando = false end
        return puente.activo
    end)
end

RegisterInitGameStatePostHook(function()
    puente:fin_partida()
    esperar_tren()
end)

log("cargado (build %s, contrato %s) en %s -> %s", cfg.BUILD, contrato.VERSION, juego or "un juego que no conozco", carpeta)
esperar_tren() -- por si el mod se carga con la partida ya empezada
