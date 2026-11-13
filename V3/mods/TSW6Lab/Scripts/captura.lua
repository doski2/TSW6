-- Estado de la captura continua y forma de cada línea JSONL (H.12). Sin UE: se prueba en CI.
--   {"tipo":"inicio", ...}    al empezar: sesión, clase, lista de campos, hora del sistema
--   {"tipo":"muestra", ...}   cada PERIODO_MS: seq, t (s desde el inicio), ms (coste), v = valores
--   {"tipo":"fin", ...}       al parar: muestras, fallos totales
local M = {}
M.__index = M

-- reloj: función que devuelve segundos (os.clock en el juego; falsa en tests).
function M.nueva(reloj)
    return setmetatable({ activa = false, seq = 0, fallos = 0, reloj = reloj }, M)
end

function M:empezar(info)
    self.activa = true
    self.seq = 0
    self.fallos = 0
    self.t0 = self.reloj()
    return {
        tipo = "inicio",
        sesion = info.sesion,
        clase = info.clase,
        tren = info.tren,
        build = info.build,
        esquema = info.esquema,
        hora_utc = info.hora_utc,
        periodo_ms = info.periodo_ms,
        campos = info.campos,
    }
end

-- t_antes / t_despues: reloj antes y después de leer (para medir el coste de la muestra).
function M:muestra(valores, fallos, t_antes, t_despues)
    self.seq = self.seq + 1
    self.fallos = self.fallos + (fallos or 0)
    return {
        tipo = "muestra",
        seq = self.seq,
        t = math.floor((t_antes - self.t0) * 1000 + 0.5) / 1000,
        ms = math.floor((t_despues - t_antes) * 100000 + 0.5) / 100,
        fallos = fallos or 0,
        v = valores,
    }
end

function M:parar(hora_utc)
    self.activa = false
    return { tipo = "fin", muestras = self.seq, fallos = self.fallos, hora_utc = hora_utc }
end

return M
