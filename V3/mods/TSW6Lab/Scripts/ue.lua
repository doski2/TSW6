-- Adaptador UE4SS: TODAS las llamadas al juego están aquí. El resto del lab recibe este módulo
-- como parámetro, y en los tests se sustituye por uno falso (mods/tests/ue_falso.lua).
--
-- Reglas (R-13): todo en pcall; nunca introspección sobre objetos con IsValid() == false;
-- Simulation solo por SimulationRuntime:GetNodePinFloatParameter (los nodos son structs).
local M = {}

local function valido(obj)
    if obj == nil then return false end
    local ok, v = pcall(function() return obj:IsValid() end)
    return ok and v == true
end

local function texto(v)
    if v == nil then return nil end
    if type(v) == "string" then return v end
    local ok, s = pcall(function() return v:ToString() end)
    if ok and type(s) == "string" then return s end
    return nil
end

local function numero_o_bool(v)
    local t = type(v)
    if t == "boolean" then return v end
    if t == "number" and v == v and math.abs(v) < 3.4e38 then return v end
    return nil
end

M.valido = valido

-- Recorre un TArray de UE4SS. Según de dónde venga llega como userdata con :ForEach (propiedad,
-- p. ej. runtime.Nodes) o como tabla Lua (valor devuelto por una UFunction: K2_GetComponentsByClass,
-- comprobado en el juego el 2026-11-13). Cada elemento puede venir envuelto (:get()) o directo.
local function desenvolver(elem)
    local ok, v = pcall(function() return elem:get() end)
    if ok and v ~= nil then return v end
    return elem
end

local function recorrer(arr, fn)
    local ok, tiene = pcall(function() return arr.ForEach ~= nil end)
    if ok and tiene then
        arr:ForEach(function(i, e) fn(i, desenvolver(e)) end)
        return
    end
    if type(arr) == "table" then
        for i, e in ipairs(arr) do fn(i, desenvolver(e)) end
        return
    end
    error("no sé recorrer un " .. type(arr))
end

M.recorrer = recorrer

function M.controlador()
    -- UEHelpers viene con UE4SS (Mods\shared); V2 lo usaba y funcionaba.
    local ok, pc = pcall(function()
        return require("UEHelpers").GetPlayerController()
    end)
    if not ok or not valido(pc) then return nil end
    return pc
end

-- Devuelve actor y controlador.
function M.actor()
    local pc = M.controlador()
    if not pc then return nil, "sin PlayerController" end
    local ok2, a = pcall(function() return pc:GetDrivableActor() end)
    if not ok2 or not valido(a) then return nil, "no estás en cabina" end
    return a, nil, pc
end

-- ¿Son el mismo objeto? UE4SS puede dar otra envoltura Lua del mismo UObject, así que «==» no vale.
-- Si no se puede saber, true: mejor seguir con lo que hay que cambiar sin motivo.
function M.mismo(a, b)
    local ok, x, y = pcall(function() return a:GetAddress(), b:GetAddress() end)
    if not ok or x == nil or y == nil then return true end
    return x == y
end

-- Llama a una función con un único parámetro de salida (struct) y devuelve la tabla rellena.
-- Es la forma que V2 usaba con GetDriverAidData y funcionaba.
local function con_salida(obj, funcion)
    if not valido(obj) then return nil, "objeto no válido" end
    local out = {}
    local ok, e = pcall(function() obj[funcion](obj, out) end)
    if not ok then return nil, tostring(e) end
    return out
end

function M.driver_aid(pc)
    return con_salida(pc, "GetDriverAidData")
end

function M.track_data(pc)
    return con_salida(pc, "GetTrackData")
end

-- Primera instancia viva de una clase (no la plantilla «Default__»).
-- FindAllOf recorre TODOS los objetos del juego: es caro (captura 20261113T230729Z: 67 ms por
-- muestra). Se busca una vez y se guarda mientras siga siendo válida.
local guardadas = {}
local function primera(clase)
    local g = guardadas[clase]
    if g and valido(g) then return g end
    guardadas[clase] = nil
    local ok, lista = pcall(function() return FindAllOf(clase) end)
    if not ok or type(lista) ~= "table" then return nil end
    for _, o in ipairs(lista) do
        if valido(o) then
            local n = M.nombre(o) or ""
            if n:sub(1, 9) ~= "Default__" then
                guardadas[clase] = o
                return o
            end
        end
    end
    return nil
end

-- Objetivo actual del HUD. El HUD apunta al objetivo del SERVICIO (ObjectiveAction_ServiceBP_C,
-- comprobado 2026-11-14); el paso concreto (parar, pasajeros…) se encuentra bajando por
-- GetSubActionList()[CurrentSubActionIndex] (índice desde 0 en UE).
-- Devuelve (hoja, clase de la hoja, { raiz = objetivo del servicio, cadena = {clases} }) o nil, motivo.
function M.objetivo()
    local hud = primera("TS2GameHUDWidget")
    if not hud then return nil, "sin TS2GameHUDWidget" end
    local ok, raiz = pcall(function() return hud.CurrentObjectiveAction end)
    if not ok or not valido(raiz) then return nil, "sin objetivo actual" end
    local actual, cadena = raiz, {}
    for _ = 1, 5 do
        cadena[#cadena + 1] = M.clase(actual)
        local subs = {}
        local ok_l = pcall(function()
            recorrer(actual:GetSubActionList(), function(_, s) subs[#subs + 1] = s end)
        end)
        local ok_i, idx = pcall(function() return actual.CurrentSubActionIndex end)
        if not ok_l or #subs == 0 or not ok_i or type(idx) ~= "number" then break end
        local sub = subs[idx + 1]
        if not valido(sub) then break end
        actual = sub
    end
    return actual, M.clase(actual), { raiz = raiz, cadena = cadena }
end

-- Distancia que muestra el HUD hasta el objetivo (GetDistanceToObjective(float& OutDistance)).
function M.distancia_objetivo()
    local w = primera("TS2HUDObjectiveWidget")
    if not w then return nil, "sin TS2HUDObjectiveWidget" end
    local out = {}
    local ok, r = pcall(function() return w:GetDistanceToObjective(out) end)
    if not ok then return nil, tostring(r) end
    local d = out.OutDistance or out.outDistance
    if type(d) ~= "number" then return nil, "sin distancia (¿HUD sin objetivo?)" end
    return d, nil, r
end

function M.clase(obj)
    if not valido(obj) then return nil end
    local ok, s = pcall(function() return texto(obj:GetClass():GetFName()) end)
    return ok and s or nil
end

function M.nombre(obj)
    if not valido(obj) then return nil end
    local ok, s = pcall(function() return texto(obj:GetFName()) end)
    return ok and s or nil
end

-- Componentes del actor de una clase de /Script/TS2Prototype: { {nombre, clase, obj}, ... }
function M.componentes_de(actor, clase)
    local out, err = {}, nil
    local ok, e = pcall(function()
        local cls = StaticFindObject("/Script/TS2Prototype." .. clase)
        if not valido(cls) then error("no encuentro la clase " .. clase) end
        local arr = actor:K2_GetComponentsByClass(cls)
        recorrer(arr, function(_, c)
            if valido(c) then
                out[#out + 1] = { nombre = M.nombre(c), clase = M.clase(c), obj = c }
            end
        end)
    end)
    if not ok then err = tostring(e) end
    return out, err
end

-- Carga de pasajeros del coche de cabina (UPassengerCargoModelComponent, R-14): sirve para saber
-- cuándo termina el intercambio (el número deja de cambiar) y la masa que lleva el coche.
function M.carga(actor, cache)
    cache = cache or {}
    if not cache.comps then cache.comps = M.componentes_de(actor, "PassengerCargoModelComponent") end
    if #cache.comps == 0 then return nil, "sin PassengerCargoModelComponent" end
    local r = { Pasajeros = 0, Masa = 0, EnRango = false, Llenado = 0 }
    local n = 0
    for _, c in ipairs(cache.comps) do
        local o = c.obj
        if valido(o) then
            n = n + 1
            local ok1, p = pcall(function() return o:GetPassengerCount() end)
            if ok1 and type(p) == "number" then r.Pasajeros = r.Pasajeros + p end
            local ok2, m = pcall(function() return o:GetCurrentMass() end)
            if ok2 and type(m) == "number" then r.Masa = r.Masa + m end
            local ok3, f = pcall(function() return o:GetFillLevel() end)
            if ok3 and type(f) == "number" then r.Llenado = r.Llenado + f end
            local ok4, en = pcall(function() return o.InLoadingRange end)
            if ok4 and en == true then r.EnRango = true end
        end
    end
    if n == 0 then return nil, "componentes de carga no válidos" end
    r.Llenado = r.Llenado / n
    return r
end

local function xyz(v)
    if v == nil then return nil end
    local function c(n)
        local ok, x = pcall(function() return v[n] end)
        if ok and type(x) == "number" then return x end
        ok, x = pcall(function() return v[n:lower()] end)
        if ok and type(x) == "number" then return x end
        return nil
    end
    local x, y, z = c("X"), c("Y"), c("Z")
    if x and y and z then return x, y, z end
    return nil
end

-- Distancia en línea recta (m) entre el tren (ARailVehicle:GetFarLocation) y el punto del objetivo
-- (UObjectiveActionComponent:GetWorldLocation). Las dos son FFarVector en cm del mismo sistema.
-- Cerca del andén ≈ distancia por la vía; lejos, en curva, es menor que la real.
function M.distancia_parada(actor, obj)
    if not valido(actor) or not valido(obj) then return nil, "sin tren u objetivo" end
    local ok_h, hay = pcall(function() return obj:HasWorldLocation(false) end)
    if ok_h and hay == false then return nil, "el objetivo no tiene posición" end
    local ok1, a = pcall(function() return actor:GetFarLocation() end)
    local ok2, b = pcall(function() return obj:GetWorldLocation() end)
    if not ok1 or not ok2 then return nil, tostring(not ok1 and a or b) end
    local ax, ay, az = xyz(a)
    local bx, by, bz = xyz(b)
    if not ax or not bx then return nil, "posición sin X/Y/Z" end
    return math.sqrt((ax - bx) ^ 2 + (ay - by) ^ 2 + (az - bz) ^ 2) / 100
end

-- Hora local del juego como texto («06:36:12»), para comparar con el horario de tsw_hud.db.
-- UTimeOfDayBPLibrary es una librería estática: se llama sobre su objeto por defecto.
local lib_hora
function M.hora()
    if not (lib_hora and valido(lib_hora)) then
        local ok, o = pcall(function() return StaticFindObject("/Script/TimeOfDay.Default__TimeOfDayBPLibrary") end)
        if not ok or not valido(o) then return nil, "sin TimeOfDayBPLibrary" end
        lib_hora = o
    end
    local ok, s = pcall(function() return lib_hora:GetLocalTimeOfDayAsString() end)
    if not ok then return nil, tostring(s) end
    s = texto(s)
    if not s or s == "" then return nil, "hora vacía" end
    return s
end

-- ---------------------------------------------------------------------------------------------
-- Build 20261120a (sin juego, por probar): formación, geometría de la parada, pasos del servicio y
-- clima. Fuente: cabeceras UE4SS (URailVehicleComponent, UObjectiveActionMoveToComponent,
-- UObjectiveActionCargoComponent, AWeatherManager2). Ver R-14 § Build 20261120a.
-- ---------------------------------------------------------------------------------------------

-- Llama a obj:fn(...) y devuelve el valor solo si es número o booleano.
local function llamar_num(obj, fn, ...)
    if not valido(obj) then return nil end
    local args = table.pack(...)
    local ok, v = pcall(function() return obj[fn](obj, table.unpack(args, 1, args.n)) end)
    if not ok then return nil end
    return numero_o_bool(v)
end

-- Igual, pero devuelve el valor tal cual (structs, listas, objetos).
local function llamar(obj, fn, ...)
    if not valido(obj) then return nil end
    local args = table.pack(...)
    local ok, v = pcall(function() return obj[fn](obj, table.unpack(args, 1, args.n)) end)
    if not ok then return nil, tostring(v) end
    return v
end

M.llamar_num = llamar_num

-- URailVehicleComponent del actor (física del coche). ARailVehicle lo tiene en la propiedad
-- RailVehiclePhysicsComponent (la HTTPAPI lo llamaba «RailVehiclePhysicsComponent0»).
function M.vehiculo(actor)
    local ok, rv = pcall(function() return actor.RailVehiclePhysicsComponent end)
    if ok and valido(rv) then return rv end
    local comps = M.componentes_de(actor, "RailVehicleComponent")
    if comps[1] then return comps[1].obj end
    return nil, "sin RailVehicleComponent"
end

local function direccion(obj)
    if not valido(obj) then return nil end
    local ok, a = pcall(function() return obj:GetAddress() end)
    if ok and a ~= nil then return a end
    return M.nombre(obj)
end

-- Coches de la formación de delante a detrás (EActorConnectionIterationMode.FrontToBack = 2).
-- Devuelve { {obj, clase, nombre, cabina = bool}, ... } o nil, motivo.
function M.coches(actor, rv)
    rv = rv or M.vehiculo(actor)
    if not rv then return nil, "sin RailVehicleComponent" end
    local arr, e = llamar(rv, "GetFormation", 2)
    if arr == nil then return nil, "GetFormation: " .. tostring(e) end
    local propio = direccion(actor)
    local out = {}
    local ok, e2 = pcall(function()
        recorrer(arr, function(_, a)
            if valido(a) then
                out[#out + 1] = { obj = a, clase = M.clase(a), nombre = M.nombre(a), cabina = direccion(a) == propio }
            end
        end)
    end)
    if not ok then return nil, tostring(e2) end
    return out
end

-- El lado con las puertas desbloqueadas en toda la formación. TSW 7 (cabeceras del 2026-12-23) le
-- añadió un segundo parámetro obligatorio, bWholeFormation; con uno solo, allí da error.
local function lado_desbloqueado(rv)
    local lado = llamar_num(rv, "GetDoorSidesForDoorLockState", 0)
    if lado == nil then lado = llamar_num(rv, "GetDoorSidesForDoorLockState", 0, true) end
    return lado
end

-- Datos de la formación que casi no cambian (se leen a 1 Hz). Unidades sin confirmar: se guardan
-- tal cual las da el juego (INFERENCE: longitudes en cm, masas en kg).
function M.tren_lento(actor, cache)
    cache = cache or {}
    local rv = M.vehiculo(actor)
    if not rv then return nil, "sin RailVehicleComponent" end
    local r = {
        Longitud = llamar_num(rv, "GetLength"),
        LongitudEnFormacion = llamar_num(rv, "GetLengthWithinFormation"),
        LongitudEntreTopes = llamar_num(rv, "GetLengthBetweenCouplers"),
        LongitudFormacion = llamar_num(rv, "GetFormationLength"),
        MasaFormacion = llamar_num(rv, "GetFormationMassInKg", true),
        MasaFormacionVacia = llamar_num(rv, "GetFormationMassInKg", false),
        MasaCoche = llamar_num(rv, "GetMassOfRailVehicleInKg", true),
        MasaCarga = llamar_num(rv, "GetMassOfCargo"),
        DecelConfort = llamar_num(rv, "GetTargetMaxComfortableDeceleration", true),
        AcelConfort = llamar_num(rv, "GetTargetMaxComfortableAcceleration", true),
        VelMaxFormacion = llamar_num(rv, "GetFormationMaxSpeed"),
        Ejes = llamar_num(rv, "GetAxleCount"),
        -- EDoorSide: 0 None · 1 Left · 2 Right · 3 Both. LockState 0 = Unlocked.
        LadoDesbloqueado = lado_desbloqueado(rv),
        PuertasDesbloqueadas = llamar_num(rv, "AreDoorsInFormationUnlocked", 3),
    }
    -- La lista de coches se busca una vez por captura (no cambia salvo acoplar/desacoplar).
    if cache.coches == nil then cache.coches = M.coches(actor, rv) or false end
    if cache.coches then
        r.Coches = #cache.coches
        for i, c in ipairs(cache.coches) do
            if c.cabina then r.IndiceCabina = i end
        end
    end
    -- Andén ocupado: GetOccupiedPlatformMarkerData(VehicleOffset, out Clase, out bDentro, out DoorSide).
    -- UNKNOWN: cómo devuelve UE4SS parámetros de salida que no son struct. Se prueban dos formas.
    if cache.sin_anden then return r end
    local o1, o2, o3 = {}, {}, {}
    local ok, ret, _, x3, x4 = pcall(function() return rv:GetOccupiedPlatformMarkerData(0, o1, o2, o3) end)
    if ok then
        r.EnAnden = numero_o_bool(ret)
        local function primero(t, ...)
            for _, k in ipairs({ ... }) do
                local v = numero_o_bool(t[k])
                if v ~= nil then return v end
            end
            return nil
        end
        r.AndenDentro = primero(o2, "bIsWithinPlatform", "bisWithinPlatform") or numero_o_bool(x3)
        r.AndenLado = primero(o3, "DoorSide", "doorSide") or numero_o_bool(x4)
    end
    return r
end

-- Lo que cambia con la marcha (cada muestra).
function M.tren_rapido(actor)
    local rv = M.vehiculo(actor)
    if not rv then return nil, "sin RailVehicleComponent" end
    return {
        VelocidadAdelante = llamar_num(rv, "GetForwardsVelocity"),
        DistanciaFrenado = llamar_num(rv, "GetStoppingDisplacement", true),
        DistanciaFrenado2 = llamar_num(rv, "GetStoppingDisplacement2", true),
        DistanciaRecorrida = M.leer_prop(rv, "DistanceTravelled"),
    }
end

-- Por coche, para el catálogo (F9).
function M.formacion(actor)
    local coches, e = M.coches(actor)
    if not coches then return nil, e end
    local out = {}
    for i, c in ipairs(coches) do
        local rv = M.vehiculo(c.obj)
        out[i] = {
            clase = c.clase, nombre = c.nombre, cabina = c.cabina,
            longitud = llamar_num(rv, "GetLength"),
            longitud_en_formacion = llamar_num(rv, "GetLengthWithinFormation"),
            masa_kg = llamar_num(rv, "GetMassOfRailVehicleInKg", true),
            masa_vacio_kg = llamar_num(rv, "GetMassOfRailVehicleInKg", false),
            ejes = llamar_num(rv, "GetAxleCount"),
        }
    end
    return out
end

-- Geometría de la parada: vector tren → objetivo proyectado sobre el eje del coche de cabina.
--   recta        = distancia en línea recta (m), la misma que DistanciaParada
--   longitudinal = proyección sobre GetForwardVector del coche (m, con signo)
--   lateral      = lo que queda fuera del eje (m): crece en curva o si el objetivo no está en la vía
-- Además, lo que el propio MoveTo sabe de la parada (precisión y puntuación con las que el juego
-- califica la parada; INFERENCE: Accuracy en cm desde la posición perfecta).
function M.geometria_parada(actor, obj)
    if not valido(actor) or not valido(obj) then return nil, "sin tren u objetivo" end
    local r = {}
    local ok_h, hay = pcall(function() return obj:HasWorldLocation(false) end)
    if not (ok_h and hay == false) then
        local ok1, a = pcall(function() return actor:GetFarLocation() end)
        local ok2, b = pcall(function() return obj:GetWorldLocation() end)
        local ax, ay, az, bx, by, bz
        if ok1 then ax, ay, az = xyz(a) end
        if ok2 then bx, by, bz = xyz(b) end
        if ax and bx then
            local dx, dy, dz = bx - ax, by - ay, bz - az
            r.recta = math.sqrt(dx * dx + dy * dy + dz * dz) / 100
            local rv = M.vehiculo(actor)
            local f = rv and llamar(rv, "GetForwardVector")
            if f == nil then
                local okf, ff = pcall(function() return actor:GetActorForwardVector() end)
                if okf then f = ff end
            end
            local fx, fy, fz = xyz(f)
            if fx then
                local n = math.sqrt(fx * fx + fy * fy + fz * fz)
                if n > 0 then
                    r.longitudinal = (dx * fx + dy * fy + dz * fz) / n / 100
                    r.lateral = math.sqrt(math.max(0, r.recta ^ 2 - r.longitudinal ^ 2))
                end
            end
        end
    end
    r.precision = llamar_num(obj, "GetStopAtPlacementAccuracy")
    r.puntuacion = llamar_num(obj, "GetStopAtPlacementScorePercentage")
    r.en_marcador = llamar_num(obj, "IsVehicleIntersectingNetworkMarker")
    local ok_c, cp = pcall(function() return obj.CachedStopAtPlacement end)
    if ok_c and cp ~= nil then
        local ok_l, l = pcall(function() return cp.FormationLength end)
        if ok_l then r.longitud_formacion = numero_o_bool(l) end
        local ok_r, rr = pcall(function() return cp.AccuracyRangeLength end)
        if ok_r then r.rango_precision = numero_o_bool(rr) end
    end
    return r
end

-- Subacciones de un objetivo (lista Lua) y su índice actual (desde 0 en UE).
function M.subacciones(obj)
    local subs = {}
    if not valido(obj) then return subs end
    pcall(function()
        recorrer(obj:GetSubActionList(), function(_, s) if valido(s) then subs[#subs + 1] = s end end)
    end)
    return subs
end

-- Clima: AWeatherManager2 (TimeOfDay). Se llega por GameState.WeatherManager; si no, se busca.
local clima_mgr
local function gestor_clima()
    if clima_mgr and valido(clima_mgr) then return clima_mgr end
    clima_mgr = nil
    local ok, gs = pcall(function()
        local h = require("UEHelpers")
        return h.GetGameplayStatics():GetGameState(h.GetWorldContextObject())
    end)
    if ok and valido(gs) then
        local ok2, w = pcall(function() return gs.WeatherManager end)
        if ok2 and valido(w) then clima_mgr = w; return w end
    end
    for _, clase in ipairs({ "WeatherManager2", "BP_WeatherManager_C", "WeatherManager2_BP_C" }) do
        local w = primera(clase)
        if w then clima_mgr = w; return w end
    end
    return nil
end

function M.clima()
    local w = gestor_clima()
    if not w then return nil, "sin WeatherManager2" end
    return {
        Lluvia = llamar_num(w, "GetPrecipitation"),
        Humedad = llamar_num(w, "GetWetness"),
        Temperatura = llamar_num(w, "GetTemperature"),
        NieveSuelo = llamar_num(w, "GetGroundSnow"),
        NieveAcumulada = llamar_num(w, "GetPiledSnow"),
        Tormenta = llamar_num(w, "GetStormIntensity"),
        Nubes = llamar_num(w, "GetCloudiness"),
        Viento = llamar_num(w, "GetWindStrength"),
    }
end

-- Lista de componentes de mando del actor: { {nombre, clase, obj}, ... }
function M.componentes_mando(actor)
    return M.componentes_de(actor, "VirtualHIDComponent")
end

function M.componente(actor, nombre)
    local ok, c = pcall(function() return actor[nombre] end)
    if ok and valido(c) then return c end
    return nil
end

function M.leer_prop(obj, prop)
    if not valido(obj) then return nil end
    local ok, v = pcall(function() return obj[prop] end)
    if not ok then return nil end
    return numero_o_bool(v)
end

-- Un TArray de structs (p. ej. IrregularLeverComponent.Notches): por elemento, los campos pedidos
-- que sean número o booleano. nil y el motivo si la propiedad no existe o no se puede recorrer.
function M.lista_structs(obj, prop, campos, max)
    if not valido(obj) then return nil, "objeto no válido" end
    local ok, arr = pcall(function() return obj[prop] end)
    if not ok or arr == nil then return nil, "sin " .. prop end
    local out = {}
    local ok_r, err = pcall(recorrer, arr, function(_, e)
        if #out >= (max or 32) then return end
        local fila = {}
        for _, c in ipairs(campos) do
            local ok_c, v = pcall(function() return e[c] end)
            if ok_c then fila[c] = numero_o_bool(v) end
        end
        out[#out + 1] = fila
    end)
    if not ok_r then return nil, tostring(err) end
    return out
end

-- Valor sin filtrar (para aplanarlo en el catálogo: structs, FName, FTimespan…).
function M.leer_crudo(obj, prop)
    if not valido(obj) then return nil end
    local ok, v = pcall(function() return obj[prop] end)
    if ok then return v end
    return nil
end

function M.runtime(actor)
    local sim = M.componente(actor, "Simulation")
    if not sim then return nil, "el actor no tiene Simulation" end
    local ok, rt = pcall(function() return sim:GetSimulation() end)
    if not ok or not valido(rt) then return nil, "GetSimulation no devolvió un runtime válido" end
    return rt
end

-- Nombres de todos los nodos del grafo (structs dentro de un objeto válido: se leen sin reflect).
function M.nodos_sim(rt)
    local out = {}
    local ok, e = pcall(function()
        recorrer(rt.Nodes, function(_, nodo)
            local n = texto(nodo.Name)
            if n then out[#out + 1] = n end
        end)
    end)
    if not ok then return out, tostring(e) end
    return out
end

function M.leer_sim(rt, nodo, param, pin)
    local ok, v = pcall(function()
        return rt:GetNodePinFloatParameter(FName(nodo), FName(param), pin)
    end)
    if not ok then return nil, tostring(v) end
    local n = numero_o_bool(v)
    if n == nil then return nil, "valor no numérico" end
    return n
end

-- Funciones HUD_*: rellenan tablas de salida. Devuelve { campo = valor } aplanado.
local SALIDAS_HUD = {
    HUD_GetPowerHandle = 3, HUD_GetMaxPermittedSpeed = 3,
    HUD_GetTrainBrakeHandle = 2, HUD_GetLocomotiveBrakeHandle = 2,
    HUD_GetElectricBrakeHandle = 2, HUD_GetDirection = 2,
    HUD_GetBrakeGauge_1 = 2, HUD_GetBrakeGauge_2 = 2,
}

function M.hud(actor, funcion)
    local n = SALIDAS_HUD[funcion] or 1
    local tablas = {}
    for i = 1, n do tablas[i] = {} end
    local ok, e = pcall(function() actor[funcion](actor, table.unpack(tablas)) end)
    if not ok then return nil, tostring(e) end
    local out = {}
    for _, t in ipairs(tablas) do
        for k, v in pairs(t) do
            local x = numero_o_bool(v)
            if type(k) == "string" and x ~= nil then out[k] = x end
        end
    end
    return out
end

-- R-16: el panel de ruta del HUD guarda en propiedades las listas que GetDriverAidData no rellena
-- (cabecera UHUDRouteInfoPanelWidget_C: «Next Speed Limits», NextFoundSignals, Stations).
-- Las propiedades TArray sí se recorren desde Lua (runtime.Nodes); las de salida llegaban vacías.
M.WIDGETS_RUTA = { "HUDRouteInfoPanelWidget_C", "HUDRouteInfoWidget_C" }

function M.ruta_hud()
    for _, clase in ipairs(M.WIDGETS_RUTA) do
        local w = primera(clase)
        if w then return w, clase end
    end
    return nil, "sin widget de ruta en el HUD"
end

-- Ruta de una clase del HUD («/Game/…/X.X_C»), para enganchar sus funciones: de una instancia viva.
function M.ruta_clase(clase)
    local w = primera(clase)
    if not w then return nil, "sin " .. clase end
    local ok, s = pcall(function() return w:GetClass():GetFullName() end)
    local ruta = ok and type(s) == "string" and s:match("(/%S+)$")
    if not ruta then return nil, "sin ruta de " .. clase .. ": " .. tostring(s) end
    return ruta
end

-- Un campo de un struct por ruta con puntos («Value.Value»): número, booleano o texto.
local function campo_ruta(e, ruta)
    local v = e
    for parte in ruta:gmatch("[^%.]+") do
        local ok, x = pcall(function() return v[parte] end)
        if not ok or x == nil then return nil end
        v = x
    end
    local n = numero_o_bool(v)
    if n ~= nil then return n end
    return texto(v)
end
M.campo_ruta = campo_ruta

-- Una lista del panel de ruta: por elemento, los campos pedidos ({ clave = "ruta.del.campo" }).
-- Prueba los nombres de la propiedad en orden (el de la cabecera lleva espacios).
function M.lista_ruta(w, props, campos, max)
    if not valido(w) then return nil, "widget no válido" end
    local arr, usado
    for _, prop in ipairs(props) do
        local ok, a = pcall(function() return w[prop] end)
        if ok and a ~= nil then arr, usado = a, prop; break end
    end
    if arr == nil then return nil, "sin " .. table.concat(props, " / ") end
    local out = {}
    local ok_r, err = pcall(recorrer, arr, function(_, e)
        if #out >= (max or 16) then return end
        local fila = {}
        for clave, ruta in pairs(campos) do fila[clave] = campo_ruta(e, ruta) end
        out[#out + 1] = fila
    end)
    if not ok_r then return nil, tostring(err) end
    return out, usado
end

-- R-16, build 20261209b: las listas del panel llegan vacías (captura 20261209T222153Z), pero cada
-- marca de la barra de ruta es un widget hijo con sus datos (UHUDRouteInfoSpeedLimitWidget_C:
-- «Speed Quant», DistanceToNextSpeedLimit; UHUDRouteInfoSignaleWidget_C: AspectClass), dentro de
-- las capas NextSpeeds y NextSignals del panel. Se leen los hijos con UPanelWidget:GetAllChildren().
function M.hijos_ruta(w, capa, campos, max)
    if not valido(w) then return nil, "widget no válido" end
    local ok, ov = pcall(function() return w[capa] end)
    if not ok or not valido(ov) then return nil, "sin " .. capa end
    local ok_h, hijos = pcall(function() return ov:GetAllChildren() end)
    if not ok_h or hijos == nil then return nil, "GetAllChildren: " .. tostring(hijos) end
    local out = {}
    local ok_r, err = pcall(recorrer, hijos, function(_, h)
        if #out >= (max or 16) or not valido(h) then return end
        local fila = { clase = M.clase(h) }
        local ok_v, vis = pcall(function() return h:IsVisible() end)
        if ok_v then fila.visible = vis end
        for clave, ruta in pairs(campos) do fila[clave] = campo_ruta(h, ruta) end
        out[#out + 1] = fila
    end)
    if not ok_r then return nil, tostring(err) end
    return out
end

-- Tamaño de cada lista del panel (GetArrayNum): ¿vacías de verdad o no se pueden recorrer?
function M.tamanos_ruta(w, props)
    if not valido(w) then return nil, "widget no válido" end
    local out, n = {}, 0
    for clave, prop in pairs(props) do
        local ok, num = pcall(function() return w[prop]:GetArrayNum() end)
        if ok and type(num) == "number" then out[clave] = num; n = n + 1 end
    end
    if n == 0 then return nil, "GetArrayNum no responde" end
    return out
end

-- Cuántos objetos vivos hay de cada clase de la barra de ruta (FindAllOf: caro, solo a 1 Hz).
function M.instancias(clases)
    local out = {}
    for clave, clase in pairs(clases) do
        local ok, lista = pcall(function() return FindAllOf(clase) end)
        local n = 0
        if ok and type(lista) == "table" then
            for _, o in ipairs(lista) do
                if valido(o) and (M.nombre(o) or ""):sub(1, 9) ~= "Default__" then n = n + 1 end
            end
        end
        out[clave] = n
    end
    return out
end

-- R-16, build 20261209c: hay DOS paneles de ruta vivos y el primero no es el de la pantalla (sus
-- listas miden 0 y no tiene hijos; captura 20261209T223945Z). Los widgets de cada marca sí viven
-- (3–4 carteles, 5–8 semáforos, cambian con la marcha): se leen todos, con su visibilidad y su
-- padre, sin pasar por el panel. FindAllOf es caro: solo a 1 Hz.
local function vivos(clase)
    local ok, lista = pcall(function() return FindAllOf(clase) end)
    local out = {}
    if not ok or type(lista) ~= "table" then return out end
    for _, o in ipairs(lista) do
        if valido(o) and (M.nombre(o) or ""):sub(1, 9) ~= "Default__" then out[#out + 1] = o end
    end
    return out
end

local function visible(w)
    local ok, v = pcall(function() return w:IsVisible() end)
    if ok then return v end
    return nil
end

local function padre(w)
    local ok, p = pcall(function() return w:GetParent() end)
    if ok and valido(p) then return M.nombre(p) end
    return nil
end

function M.marcas_ruta(clase, campos, max)
    local out = {}
    for _, w in ipairs(vivos(clase)) do
        if #out >= (max or 24) then break end
        local fila = { nombre = M.nombre(w), visible = visible(w), padre = padre(w) }
        for clave, ruta in pairs(campos) do fila[clave] = campo_ruta(w, ruta) end
        out[#out + 1] = fila
    end
    return out
end

-- Por cada panel de ruta vivo: nombre, si se ve, tamaño de sus listas y cuántos hijos tiene cada capa
-- (o el error, si no se pueden leer).
function M.paneles_ruta()
    local out = {}
    for _, w in ipairs(vivos("HUDRouteInfoPanelWidget_C")) do
        local fila = { nombre = M.nombre(w), visible = visible(w), padre = padre(w) }
        for clave, prop in pairs({ carteles = "Next Speed Limits", semaforos = "NextFoundSignals" }) do
            local ok, n = pcall(function() return w[prop]:GetArrayNum() end)
            fila["n_" .. clave] = ok and n or ("error: " .. tostring(n))
        end
        for _, capa in ipairs({ "NextSpeeds", "NextSignals" }) do
            local ok, n = pcall(function()
                local c = 0
                recorrer(w[capa]:GetAllChildren(), function() c = c + 1 end)
                return c
            end)
            fila["hijos_" .. capa] = ok and n or ("error: " .. tostring(n))
        end
        out[#out + 1] = fila
    end
    return out
end

return M
