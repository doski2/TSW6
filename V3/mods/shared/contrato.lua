-- Contrato 3.5 con Python (V3/docs/contrato-mod.md). Puro: sin UE ni ficheros, para poder probarlo
-- con busted y con los mismos fixtures que lee Python (mods/shared/fixtures/contrato/).
--
--   mensajes del mod:   saludo, evento, ciclo, estado_orden  → tablas listas para comun_json.encode
--   lo que manda Python: validar_config, evaluar_orden        → qué hacer, sin aplicar nada
--
-- El mod no decide nada (§ 1): aquí solo se comprueba que lo pedido es legal.
local nombres = require("comun_nombres")

local M = {}

M.VERSION = "3.5"
M.MAYOR = 3

-- Familias de nombres canónicos que una build sabe leer (capacidades.familias del saludo) y los
-- tipos de comun_nombres.tipo que cubre cada una.
M.FAMILIAS = {
    Simulation = { "sim" },
    Property = { "actor", "mando" },
    Function = { "hud" },
    DriverAid = { "driveraid" },
    ["HUD.Objetivo"] = { "objetivo" },
    ["HUD.Ruta"] = { "ruta" }, -- 3.3
    Carga = { "carga" },
    Tren = { "tren" },
    Clima = { "clima" },
    Juego = { "juego" },
}

-- Campos que se publican sin config (§ 4.3, C2): los tiene cualquier tren.
M.BASICOS = { "Function.HUD_GetSpeed.Speed (ms)", "DriverAid.Data.SpeedLimit", "Juego.Hora" }

local function es_entero(x, min, max)
    return math.type(x) == "integer" and x >= min and (max == nil or x <= max)
end

local function copia_ordenada(lista)
    local t = {}
    for i, v in ipairs(lista or {}) do t[i] = v end
    table.sort(t)
    return t
end

-- "3.0" → 3; cualquier otra cosa → nil.
function M.mayor(version)
    if type(version) ~= "string" then return nil end
    local m = version:match("^(%d+)%.%d+$")
    return m and math.tointeger(tonumber(m)) or nil
end

-- ------------------------------------------------------------------ mensajes del mod

-- "…\\Train Sim World 7\\…" → "tsw7"; sin eso en la ruta, nil.
function M.juego_de(ruta)
    local n = type(ruta) == "string" and ruta:match("Train Sim World (%d+)")
    return n and "tsw" .. n or nil
end

-- d = { build, ue4ss, juego, sesion, clase, hora_utc, familias = {...}, modos_escritura = {...}, max_campos }
function M.saludo(d)
    return {
        tipo = "saludo",
        contrato = M.VERSION,
        build = d.build,
        ue4ss = d.ue4ss,
        juego = d.juego, -- 3.5
        sesion = d.sesion,
        clase = d.clase,
        hora_utc = d.hora_utc,
        capacidades = {
            familias = copia_ordenada(d.familias),
            modos_escritura = copia_ordenada(d.modos_escritura),
            max_campos = d.max_campos,
        },
    }
end

-- extra: lo propio de cada evento (generacion, motivos, texto, ms, resumen…).
function M.evento(nombre, t, extra)
    local e = { tipo = "evento", evento = nombre, t = t }
    for k, v in pairs(extra or {}) do e[k] = v end
    return e
end

-- d = { seq, t, ms, config = generación (0 sin config), v, fallos, orden, latido }
-- `fallos` vacío no se manda (§ 6: solo los campos que no han dado valor).
function M.ciclo(d)
    return {
        tipo = "ciclo",
        seq = d.seq,
        t = d.t,
        ms = d.ms,
        config = d.config or 0,
        v = d.v or {},
        fallos = (d.fallos and next(d.fallos)) and d.fallos or nil,
        orden = d.orden,
        latido = d.latido,
    }
end

-- Lo que va en ciclo.orden (§ 7.3). ejes = { freno = { pedido = x, leido = y } }.
function M.estado_orden(id, estado, ejes, motivo)
    return { id = id, estado = estado, ejes = ejes, motivo = motivo }
end

-- ------------------------------------------------------------------ config (§ 5)

local function tipos_permitidos(capacidades)
    local t = {}
    for _, familia in ipairs(capacidades.familias or {}) do
        for _, tipo in ipairs(M.FAMILIAS[familia] or {}) do t[tipo] = true end
    end
    return t
end

local function en_lista(lista, x)
    for _, v in ipairs(lista or {}) do
        if v == x then return true end
    end
    return false
end

-- Vigilante (3.4, § 8.1): qué escribir si Python deja de responder con la palanca en la mano.
-- Opcional: sin él, nil. Los valores tienen que caber en el rango de su mando.
local function validar_vigilante(v, mandos, mal)
    if v == nil then return nil end
    if type(v) ~= "table" or type(v.ejes) ~= "table" or not next(v.ejes) then
        mal("vigilante sin ejes")
        return nil
    end
    if type(v.plazo_s) ~= "number" or not (v.plazo_s >= 0.5 and v.plazo_s <= 10) then
        mal("vigilante: plazo_s fuera de 0.5–10: %s", tostring(v.plazo_s))
    end
    local ejes = {}
    for eje, x in pairs(v.ejes) do
        local m = mandos[eje]
        if not m then
            mal("vigilante: eje sin mando en la config: %s", tostring(eje))
        elseif type(x) ~= "number" or not (x >= m.min and x <= m.max) then
            mal("vigilante: %s = %s fuera de [%g, %g]", eje, tostring(x), m.min, m.max)
        else
            ejes[eje] = x
        end
    end
    return { plazo_s = v.plazo_s, ejes = ejes }
end

-- Valida una config entera. Devuelve la config normalizada, o nil y la lista de motivos: un solo
-- fallo rechaza todo (§ 5: no se aplica a medias). Las claves desconocidas se ignoran (§ 2, MENOR).
-- capacidades = { familias, modos_escritura, max_campos } (las del saludo de esta build).
function M.validar_config(c, capacidades)
    local motivos = {}
    local function mal(fmt, ...) motivos[#motivos + 1] = string.format(fmt, ...) end
    if type(c) ~= "table" or c.tipo ~= "config" then return nil, { "no es una config" } end

    if M.mayor(c.contrato) ~= M.MAYOR then
        mal("contrato %s: este mod habla %s", tostring(c.contrato), M.VERSION)
    end
    if not es_entero(c.generacion, 1) then mal("generacion no válida: %s", tostring(c.generacion)) end
    if not es_entero(c.periodo_ms, 20, 1000) then mal("periodo_ms fuera de 20–1000: %s", tostring(c.periodo_ms)) end
    if not es_entero(c.lento_cada, 1, 100) then mal("lento_cada fuera de 1–100: %s", tostring(c.lento_cada)) end

    local permitidos = tipos_permitidos(capacidades)
    local suscripcion, vistos = {}, {}
    if type(c.suscripcion) ~= "table" or #c.suscripcion == 0 then
        mal("suscripcion vacía")
    else
        for i, s in ipairs(c.suscripcion) do
            local nombre = type(s) == "table" and s.nombre or nil
            if type(nombre) ~= "string" then
                mal("suscripcion[%d] sin nombre", i)
            elseif vistos[nombre] then
                mal("nombre repetido: %s", nombre)
            else
                vistos[nombre] = true
                local partes = nombres.partir(nombre)
                if not partes then
                    mal("nombre no reconocido: %s", nombre)
                elseif not permitidos[partes.tipo] then
                    mal("familia no soportada por esta build: %s", nombre)
                else
                    suscripcion[#suscripcion + 1] = { nombre = nombre, lento = s.lento == true, partes = partes }
                end
            end
        end
        if #c.suscripcion > (capacidades.max_campos or math.huge) then
            mal("%d campos: esta build acepta %d", #c.suscripcion, capacidades.max_campos)
        end
    end

    local mandos = {}
    if type(c.mandos) ~= "table" then
        mal("mandos no es un objeto")
    else
        for eje, m in pairs(c.mandos) do
            if type(m) ~= "table" or type(m.componente) ~= "string" or m.componente == "" then
                mal("mando %s sin componente", tostring(eje))
            elseif not en_lista(capacidades.modos_escritura, m.modo) then
                mal("mando %s: modo %s no soportado por esta build", eje, tostring(m.modo))
            elseif type(m.rango) ~= "table" or type(m.rango[1]) ~= "number" or type(m.rango[2]) ~= "number"
                or m.rango[1] >= m.rango[2] then
                mal("mando %s: rango no válido", eje)
            else
                mandos[eje] = { componente = m.componente, modo = m.modo, min = m.rango[1], max = m.rango[2] }
            end
        end
    end

    local vigilante = validar_vigilante(c.vigilante, mandos, mal)

    if #motivos > 0 then
        table.sort(motivos)
        return nil, motivos
    end
    local ancho = type(c.ancho) == "table" and c.ancho.activo == true
    return {
        generacion = c.generacion,
        periodo_ms = c.periodo_ms,
        lento_cada = c.lento_cada,
        suscripcion = suscripcion,
        mandos = mandos,
        vigilante = vigilante,
        ancho = ancho,
    }
end

-- ------------------------------------------------------------------ orden (§ 7)

-- Qué hacer con orden.json. Devuelve una tabla con `accion`:
--   "ignorar"        no es una orden (JSON a medias o de otro tipo): se espera a la siguiente
--   "nada"           mismo id: solo se anota el latido
--   "releer_config"  la orden viene de otra generación: releer config.json y volver a evaluar
--   "rechazar"       con `motivo`; nunca se recorta en silencio
--   "aplicar"        con `ejes` = { eje = valor }
-- y `latido` e `id` cuando la orden los trae. estado = { config = validada o nil, ultimo_id,
-- vigilado = el vigilante ya ha saltado con esta config: solo se admite «suelto» (§ 8.1) }.
-- ya_releida = true tras releer config.json: si la generación sigue sin coincidir, se rechaza.
function M.evaluar_orden(o, estado, ya_releida)
    if type(o) ~= "table" or o.tipo ~= "orden" then return { accion = "ignorar" } end
    local r = { latido = math.type(o.latido) == "integer" and o.latido or nil, id = o.id }
    if math.type(o.id) ~= "integer" then
        r.accion, r.motivo = "ignorar", "orden sin id"
        return r
    end
    if o.id == estado.ultimo_id then
        r.accion = "nada"
        return r
    end
    local cfg = estado.config
    if not cfg then
        r.accion, r.motivo = "rechazar", "sin configuración válida"
        return r
    end
    if o.config ~= cfg.generacion then
        if not ya_releida then
            r.accion = "releer_config"
        else
            r.accion = "rechazar"
            r.motivo = string.format("la orden es de la config %s y el mod tiene la %d", tostring(o.config), cfg.generacion)
        end
        return r
    end
    if type(o.ejes) ~= "table" then
        r.accion, r.motivo = "rechazar", "orden sin ejes"
        return r
    end
    if estado.vigilado and next(o.ejes) then
        r.accion, r.motivo = "rechazar", "el vigilante ha frenado: hace falta una config nueva"
        return r
    end
    local ejes = {}
    local claves = {}
    for eje in pairs(o.ejes) do claves[#claves + 1] = eje end
    table.sort(claves)
    for _, eje in ipairs(claves) do
        local v, m = o.ejes[eje], cfg.mandos[eje]
        if not m then
            r.accion, r.motivo = "rechazar", "eje sin mando en la config: " .. tostring(eje)
            return r
        end
        if type(v) ~= "number" or v ~= v or v < m.min or v > m.max then
            r.accion = "rechazar"
            r.motivo = string.format("%s = %s fuera de [%g, %g]", eje, tostring(v), m.min, m.max)
            return r
        end
        ejes[eje] = v
    end
    r.accion, r.ejes = "aplicar", ejes
    return r
end

return M
