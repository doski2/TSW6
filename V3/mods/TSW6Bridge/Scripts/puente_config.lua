-- Datos de esta build del puente. Lo que depende del tren llega de Python en config.json (§ 5).
local M = {}

M.BUILD = "20261206m2d" -- m2c + orden «suelto» (ejes vacíos: deja de reaplicar; contrato 3.1)
M.MAX_CAMPOS = 200
M.REINTENTO_TREN_MS = 1000 -- sin tren todavía: se vuelve a mirar cada segundo
M.CATALOGO = true          -- catálogo al cargar el tren (§ 4.2, H.9a)
-- Modo «entrada» (§ 7.2): si lo leído tras escribir no es lo pedido (una muesca paró la palanca),
-- se vuelve a escribir en los ciclos siguientes, como mucho REAPLICAR_MAX veces.
M.REAPLICAR_MAX = 5
M.REAPLICAR_TOLERANCIA = 0.005

return M
