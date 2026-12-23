# 0014 — V3 para ante un semáforo en rojo

- **Estado:** Aceptada (usuario: sí, 2026-12-20). **Hecha en el simulador. Encendida en la M7A (2026-12-23), por probar en el juego; apagada en los demás.**
- **Fecha:** 2026-12-20
- **Pregunta de origen:** aplazada en [0012](0012-seguridades-atc.md)
- **Investigaciones relacionadas:** [R-16](../investigaciones/R-16-segundo-cartel.md)

## Contexto

- **FACT:** el DriverAid da el color y la distancia del semáforo siguiente; el HUD, la lista de los de detrás (R-16).
- **FACT** (sesiones `224017Z`, `212448Z` y `20261220T165348Z`): el ATC cambia de 0,4 a 5 m después de que esa distancia llegue a 0,
  según la velocidad: los dos cuentan desde el mismo sitio.
- **UNKNOWN:** si ese sitio es la cabeza del tren o el centro del primer coche (12,75 m detrás en la M3A, como `dist_parada_m`).
- **FACT:** en los logs solo hay seis acercamientos a un rojo; el más cercano, a 22 m.

## Decisión

1. **Parar a 20 m** del primer rojo (`frenado.margen_senal_m`) y retener hasta que cambie. Arranca el jugador. A **5 m** si el punto de
   parada está a menos de 100 m detrás del semáforo (usuario: como en TSC, V5). En V5 vale cualquier andén posterior, aunque esté a km; aquí
   eso dejaría los 20 m sin usar casi nunca.
2. Hasta medir desde dónde cuenta el juego, nunca menos de 5 m en el peor caso (`senal.sin_medir_m`, 12,75 m, en `tren.json`).
3. **Con un andén antes del rojo manda el andén** hasta que termine el embarque.
4. Si no hay sitio, máximo de servicio. La emergencia es del jugador.
5. Como con los carteles: una distancia que no cambia no vale, y un rojo que desaparece se recuerda 10 s, salvo que se vea en otro
   color. Uno nuevo cuenta al verlo 3 ciclos seguidos (como V5).
6. Se enciende con `frenado.para_en_rojo`.
7. **La M7A, a 35 m y encendida** (usuario: sí, 2026-12-23): `margen_m` y `para_en_rojo` en `tren.senal`, que mandan sobre lo del usuario.
   Los 35 m valen también con un andén justo detrás.
   - **FACT** (`tsw7/20261223T191557Z`): el ACSES cuenta atrás (`acses_tiempo_s`) hacia el rojo y frenó a 32 m y 7 mph.
   - **INFERENCE** (97 puntos, de 8 a 15 mph, error < 0,4 m): esa curva acaba a ~29–31 m del rojo; frenando a 0,45 m/s² con 35 m quedan ~6 m de
     holgura. A más de 15 mph es extrapolación.
   - **UNKNOWN:** la M3A paró a 21,7 m de un rojo con el ACSES inactivo; con él activo no se sabe. Tampoco qué pasa si el punto de
     parada de un andén está a menos de 30 m de un rojo: ahí manda el andén (punto 3).
8. **Si el margen ya no cabe**, se frena para parar al menos a 5 m en el peor caso (`Objetivo.reserva_m`), no en el semáforo mismo.

## Consecuencias

- Simulador, de 10 a 60 mph, pendientes de ±1,5 % y trenes que frenan un ±15 %: 0 de 90 pasan el rojo; para a 7–8 m (si el juego mide
  desde el centro) o a 20 m (desde la cabeza), sin emergencias.
- Un rojo de golpe a 45 mph: a 300 m pasa 1 de 9; a 200 m, los 9.
- V3 puede empezar a frenar por un rojo a más de 800 m que luego se abre: suelta al abrirse.
- Si el tren rebasa el rojo, V3 deja de verlo y suelta: desde ahí, el jugador.
