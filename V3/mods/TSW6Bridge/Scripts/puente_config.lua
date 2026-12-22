-- Datos de esta build del puente. Lo que depende del tren llega de Python en config.json (§ 5).
local M = {}

M.BUILD = "20261223m2i" -- contrato 3.5: el saludo dice el juego; puertas en TSW 7
-- 20261220m2h: contrato 3.4, vigilante (§ 8.1), solo si la config lo trae; sin probar
-- 20261220m2g: contrato 3.3, próximos carteles con un gancho en el HUD (R-16)
-- 20261208m2f: m2e + cambio de cabina (contrato 3.2)
M.MAX_CAMPOS = 200
M.REINTENTO_TREN_MS = 1000 -- sin tren todavía: se vuelve a mirar cada segundo
M.MIRAR_CABINA_CICLOS = 10 -- cada cuántos ciclos se mira si el jugador ha cambiado de cabina
M.CATALOGO = true          -- catálogo al cargar el tren (§ 4.2, H.9a)
-- Ganchos en el HUD (HUD.Ruta.Gancho*, TSW6Lab/ganchos.lua). Si el juego se cierra o va a tirones,
-- false: esos campos salen «ausente» y V3 frena solo con el cartel siguiente, como antes.
M.GANCHOS = true
M.REINTENTO_GANCHO_S = 5 -- buscar el panel del HUD es caro; sin él, se mira cada 5 s
-- Modo «entrada» (§ 7.2): si lo leído tras escribir no es lo pedido (una muesca paró la palanca),
-- se vuelve a escribir en los ciclos siguientes, como mucho REAPLICAR_MAX veces.
M.REAPLICAR_MAX = 5
M.REAPLICAR_TOLERANCIA = 0.005

return M
