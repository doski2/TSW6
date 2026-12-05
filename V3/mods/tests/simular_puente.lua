-- Hace de juego para la prueba de extremo a extremo sin juego (tests/test_humo_puente.py):
-- el puente de verdad, con el UE falso y ficheros de verdad en una carpeta.
--   lua mods/tests/simular_puente.lua <carpeta> <segundos>
-- Desde V3/. No es un _spec: busted no lo ejecuta.
package.path = "mods/shared/?.lua;mods/TSW6Lab/Scripts/?.lua;mods/TSW6Bridge/Scripts/?.lua;mods/tests/?.lua;"
    .. package.path

local ficheros = require("ficheros")
local lectura = require("lectura")
local ue_falso = require("ue_falso")
local Puente = require("puente")

local carpeta, segundos = arg[1], tonumber(arg[2] or "3")
assert(carpeta and ficheros.asegurar(carpeta), "no puedo usar la carpeta " .. tostring(carpeta))

local ue = ue_falso.nuevo()
-- os.clock es tiempo de CPU: con la espera activa de abajo avanza como el reloj de pared.
local puente = Puente.nuevo({
    ue = ue,
    lectura = lectura,
    actor = function() return ue.actor, nil, {} end,
    escribir = function(comp, modo, v)
        if modo ~= "entrada" then return nil, "modo no soportado" end
        comp.CurrentInputValue = v
        return true
    end,
    fs = ficheros.nuevo(carpeta),
    reloj = os.clock,
    hora_utc = function() return os.date("!%Y-%m-%dT%H:%M:%SZ") end,
    info = { build = "simulado", ue4ss = "falso", max_campos = 200 },
    catalogo = function() return { resumen = { mandos = 2, nodos = 2 } } end,
})

assert(puente:empezar(os.date("!%Y%m%dT%H%M%SZ")))
local fin = os.clock() + segundos
local siguiente = os.clock()
while os.clock() < fin do
    if os.clock() >= siguiente then
        puente:ciclo()
        siguiente = siguiente + puente:periodo_ms() / 1000
    end
end
print(string.format("simulado: %d ciclos, freno en %s", puente.seq, tostring(ue.actor.MasterController.CurrentInputValue)))
