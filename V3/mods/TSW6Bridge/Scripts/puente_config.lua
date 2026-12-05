-- Datos de esta build del puente. Lo que depende del tren llega de Python en config.json (§ 5).
local M = {}

M.BUILD = "20261205m2" -- M2 sin juego: sin probar en el juego
M.MAX_CAMPOS = 200
M.REINTENTO_TREN_MS = 1000 -- sin tren todavía: se vuelve a mirar cada segundo
M.CATALOGO = true          -- catálogo al cargar el tren (§ 4.2, H.9a)

return M
