# Registro de decisiones (ADR)

Cada decisión de diseño importante tiene su archivo `NNNN-titulo-corto.md` con la
[plantilla](0000-plantilla.md). Las decisiones no se borran: si cambian, se crea una nueva que
**sustituye** a la anterior y se marca la vieja como `Sustituida por NNNN`.

Estados: `Propuesta` → `Aceptada` | `Rechazada` → (`Sustituida por NNNN`).

| Nº   | Título                                                        | Estado    |
| ---- | ------------------------------------------------------------- | --------- |
| 0001 | [Base nueva desde cero usando V2 como oráculo](0001-desde-cero-con-oraculo.md) | Aceptada  |
| 0002 | [Empezar V3 por el mod Lua y su contrato](0002-empezar-por-el-mod-lua.md)      | Aceptada  |
| 0003 | [Estructurar antes de construir: carpeta por tren y familias](0003-estructura-por-tren-y-familia.md) | Aceptada  |
| 0004 | [El mod lee todo lo posible; cada tren elige qué usa](0004-el-mod-lee-todo-python-elige.md) | Aceptada  |
| 0005 | [Organización de V3 tras la Fase L](0005-organizacion-tras-fase-l.md) | Aceptada  |
| 0006 | [Freno de la M3A corregido con el lab 20261120a](0006-freno-m3a-tras-lab-20261120a.md) | Aceptada  |
| 0007 | [Pensar en grande: muchos trenes, rutas y configuración por capas](0007-pensar-en-grande-trenes-rutas-configuracion.md) | Aceptada  |
| 0008 | [V2 como oráculo: resultados y episodios, no paridad tick a tick](0008-oraculo-por-resultados-y-episodios.md) | Aceptada  |
| 0009 | [El mod cruza las muescas reaplicando la orden](0009-el-mod-cruza-las-muescas.md) | Aceptada  |
| 0010 | [Árbitro, zona y mando corregidos con el simulador](0010-arbitro-y-mando-tras-el-simulador.md) | Aceptada  |
| 0011 | [El jugador toma la palanca: el mod dice `antes` y V3 cede la frenada](0011-el-jugador-toma-la-palanca.md) | Aceptada  |
| 0012 | [Seguridades: dato directo del sistema, frenar por el ATC y ceder](0012-seguridades-atc.md) | Aceptada  |
| 0013 | [Carteles por delante: V3 frena también para los de detrás del siguiente](0013-carteles-por-delante.md) | Aceptada  |
| 0014 | [V3 para ante un semáforo en rojo](0014-semaforo-en-rojo.md) | Aceptada  |
| 0015 | [Un programa aparte acelera y frena solo para medir un tren](0015-medir-un-tren-conduciendo-solo.md) | Aceptada  |
| 0016 | [Probar la ruta: el programa acelera y V3 frena](0016-probar-la-ruta-con-v3-frenando.md) | Propuesta |
| 0017 | [V3 cuenta lo que el motor sigue empujando al quitar la tracción](0017-contar-el-corte-del-motor.md) | Aceptada  |
| 0018 | [Con muescas sueltas, V3 espera a la muesca y suelta antes](0018-muescas-sueltas-esperar-y-soltar.md) | Propuesta |
