-- Datos de esta build del puente. Lo que depende del tren llega de Python en config.json (§ 5).
local M = {}

M.BUILD = "20261205m2c" -- m2b (reaplicar la orden) + muescas y mapa de cada palanca en el catálogo
M.MAX_CAMPOS = 200
M.REINTENTO_TREN_MS = 1000 -- sin tren todavía: se vuelve a mirar cada segundo
M.CATALOGO = true          -- catálogo al cargar el tren (§ 4.2, H.9a)
-- Modo «entrada» (§ 7.2): si lo leído tras escribir no es lo pedido (una muesca paró la palanca),
-- se vuelve a escribir en los ciclos siguientes, como mucho REAPLICAR_MAX veces.
M.REAPLICAR_MAX = 5
M.REAPLICAR_TOLERANCIA = 0.005

return M
