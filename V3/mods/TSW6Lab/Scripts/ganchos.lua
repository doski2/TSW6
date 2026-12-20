-- R-16: enganchar las funciones con las que el HUD pinta la barra de ruta y copiar lo que reciben.
-- Solo lee. Lo usan el lab (los cuatro, durante la captura) y el puente (solo los que pide la config).
--
--   panel:UpdateSpeedLimitInfo / UpdateNextSignalInfo  reciben la LISTA de próximos carteles / semáforos
--       (FACT, captura 20261220T163049Z: llega entera, de cerca a lejos, en m/s y cm).
--   marca:SetSpeed / SetSignalColor                    una llamada por marca, con valores sueltos.
--
-- Reglas: solo se ponen los que hacen falta; la llamada copia números y no guarda ningún objeto del
-- juego (los parámetros dejan de valer al volver); todo en pcall.
local M = {}
M.__index = M

-- El HUD llama en cada fotograma. Se copia una ráfaga (un fotograma) de cada PERIODO_S.
M.PERIODO_S = 0.1
M.RAFAGA_S = 0.005
-- Más viejo que esto no se da: el HUD ha dejado de pintarlo.
M.CADUCA_S = 1.0
M.REINTENTO_S = 1.0
M.MAX = 24

local CARTEL = { v_ms = "Value.Value", dist = "DistanceToNextSpeedLimit", tipo = "RestrictionType" }
local SEMAFORO = { aspecto = "Value", dist = "DistanceToNextSignal" }

local function quitar_envoltura(p)
    local ok, v = pcall(function() return p:get() end)
    if ok and v ~= nil then return v end
    return p
end

-- Cada gancho: de qué clase y función es, en qué lista deja lo que lee y cómo lo lee.
-- leer(ue, ...) recibe los parámetros de la función sin envoltura y devuelve una lista de filas.
local function de_lista(campos)
    return function(ue, lista)
        local filas = {}
        ue.recorrer(lista, function(_, e)
            local f = {}
            for clave, ruta in pairs(campos) do f[clave] = ue.campo_ruta(e, ruta) end
            filas[#filas + 1] = f
        end)
        return filas
    end
end

-- El juego repite cada cartel de la misma velocidad (45, 45, 45…): solo interesan los cambios.
local function solo_cambios(filas)
    local out = {}
    for _, f in ipairs(filas) do
        if #out == 0 or out[#out].v_ms ~= f.v_ms then out[#out + 1] = f end
    end
    return out
end

M.GANCHOS = {
    { clase = "HUDRouteInfoPanelWidget_C", funcion = "UpdateSpeedLimitInfo", dato = "GanchoCarteles",
      leer = function(ue, _, _, limites) return solo_cambios(de_lista(CARTEL)(ue, limites)) end },
    { clase = "HUDRouteInfoPanelWidget_C", funcion = "UpdateNextSignalInfo", dato = "GanchoSemaforos",
      leer = function(ue, _, _, senales) return de_lista(SEMAFORO)(ue, senales) end },
    { clase = "HUDRouteInfoSpeedLimitWidget_C", funcion = "SetSpeed", dato = "GanchoMarcasCarteles",
      leer = function(ue, _, velocidad, dist, tipo)
          return { { v_ms = ue.campo_ruta(velocidad, "Value"), dist = dist, tipo = tipo } }
      end },
    { clase = "HUDRouteInfoSignaleWidget_C", funcion = "SetSignalColor", dato = "GanchoMarcasSemaforos",
      leer = function(ue, senal)
          local f = {}
          for clave, ruta in pairs(SEMAFORO) do f[clave] = ue.campo_ruta(senal, ruta) end
          return { f }
      end },
}

-- opts = { datos = { GanchoCarteles = true, … } (sin ella, todos), reintento_s }
-- registrar / desregistrar: RegisterHook y UnregisterHook (en los tests, falsos).
function M.nuevo(ue, registrar, desregistrar, reloj, opts)
    opts = opts or {}
    local self = setmetatable({ ue = ue, registrar = registrar, desregistrar = desregistrar, reloj = reloj,
                                estados = {}, intento = nil,
                                reintento_s = opts.reintento_s or M.REINTENTO_S }, M)
    for _, g in ipairs(M.GANCHOS) do
        if not opts.datos or opts.datos[g.dato] then
            self.estados[g.dato] = { gancho = g, llamadas = 0, errores = 0, s = 0, filas = {} }
        end
    end
    return self
end

local function repetida(filas, f)
    for _, x in ipairs(filas) do
        if x.v_ms == f.v_ms and x.aspecto == f.aspecto and x.dist == f.dist then return true end
    end
    return false
end

function M:_llega(e, ...)
    e.llamadas = e.llamadas + 1
    local ahora = self.reloj()
    local desde = e.t and ahora - e.t or math.huge
    if desde > M.RAFAGA_S and desde < M.PERIODO_S then return end
    if desde >= M.PERIODO_S then e.t, e.filas = ahora, {} end -- ráfaga nueva
    local args = table.pack(...)
    for i = 1, args.n do args[i] = quitar_envoltura(args[i]) end
    local ok, filas = pcall(e.gancho.leer, self.ue, table.unpack(args, 1, args.n))
    -- os.clock va de ms en ms: una llamada no se mide, pero la suma de muchas sí.
    e.s = e.s + (self.reloj() - ahora)
    if not ok then
        e.errores, e.error = e.errores + 1, tostring(filas)
        return
    end
    for _, f in ipairs(filas) do
        -- Hay dos paneles vivos: si los dos pintan lo mismo, una sola vez.
        if #e.filas < M.MAX and next(f) ~= nil and not repetida(e.filas, f) then e.filas[#e.filas + 1] = f end
    end
end

-- Pone los ganchos que falten. Las clases de las marcas no existen hasta que el HUD pinta la primera,
-- así que se reintenta (buscar es caro: como mucho cada REINTENTO_S).
function M:poner()
    local ahora = self.reloj()
    if self.intento and ahora - self.intento < self.reintento_s then return end
    self.intento = ahora
    for _, g in ipairs(M.GANCHOS) do
        local e = self.estados[g.dato]
        if e and not e.ruta then
            local clase, err = self.ue.ruta_clase(g.clase)
            if not clase then
                e.error = err
            else
                local ruta = clase .. ":" .. g.funcion
                local ok, pre, post = pcall(self.registrar, ruta, function(_, ...)
                    pcall(self._llega, self, e, ...)
                end)
                if ok then
                    e.ruta, e.pre, e.post, e.error = ruta, pre, post, nil
                else
                    e.error = tostring(pre)
                end
            end
        end
    end
end

function M:quitar()
    for _, e in pairs(self.estados) do
        if e.ruta then
            pcall(self.desregistrar, e.ruta, e.pre, e.post)
            e.ruta = nil
        end
    end
end

-- dato = "Ganchos": el diagnóstico de cada uno. Si no, la última lista (nil: nunca llamó o caducó).
function M:leer(dato)
    if dato == "Ganchos" then
        local out = {}
        for clave, e in pairs(self.estados) do
            out[clave] = { puesto = e.ruta or false, llamadas = e.llamadas, errores = e.errores, error = e.error,
                           ms_total = math.floor(e.s * 1000 + 0.5) }
        end
        return out
    end
    local e = self.estados[dato]
    if not e or not e.t or self.reloj() - e.t > M.CADUCA_S then return nil end
    return e.filas
end

return M
