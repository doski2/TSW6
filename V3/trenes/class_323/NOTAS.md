# Class 323 (Birmingham Cross-City): lo que se sabe

**Freno medido en TSW 7 el 2026-12-23** (`logs/tsw7/medir/20261223T223939Z`). V3 la ha frenado una vez, 1,2 s para
no pasar de un límite (Probar, `20261223T231854Z`: −0,4, 0,63 m/s²); **aún no ha parado en un andén con ella**. Otras fuentes: el lab de V2 en TSW 6 (`data/lab_exports/exports/20260830T213100Z`)
y 5 logs de V2 (servicio 2O02, 1 h, del 20261023T211407Z al 20261024T064847Z).

## Mando

- FACT (lab de V2): `PowerBrakeHandle`, `IrregularLeverComponent`, como la palanca de la M3A y la M7A. Tracción y freno juntos: −1 emergencia,
  −0,6, −0,4 y −0,2 freno, 0 neutro, 0,25 a 0,75 tracción. No hay zona continua.
- INFERENCE: 1,0 es la cuarta de tracción. El lab no la vio, pero V2 la usaba y sale en los logs.
- FACT (R-10): V2 movía un peldaño por orden. V3 va también de muesca en muesca, una por ciclo.
- FACT (Medir, 20261223T223939Z): obedece en modo `entrada`; llega a la muesca pedida en 0,1–0,2 s.
- FACT (TSW 7, catálogo del puente `20261223m2i`, 2026-12-23, `investigacion/20261223T222858Z_puente_tsw7/`): las 9 muescas, incluida la de 1,0, y
  ninguna con bloqueo.
- FACT (misma sesión): responden palanca, velocidad, límite, semáforo, masa, coches y `Simulation/` (cilindro, eje, zapata) desde Lua.

## Freno

- FACT (Medir en TSW 7, 20261223T223939Z, 121,4 t, seco, dos frenadas por muesca): −0,2 → **0,36**; −0,4 → **0,68**; −0,6 → **0,94** m/s².
  Casi igual a cualquier velocidad (hasta 58 mph) y por debajo de 8 mph (0,36, 0,70 y 0,95).
- FACT (misma sesión): entra en 0,36 s y tau 0,54 (9 veces); se va en 0,50 y tau 1,16 (solo 2 veces). En neutro, 0,0108 + 0,00006·v² y
  9,8 por la cuesta. Tracción casi parado, de 0,25 a 1: 0,21, 0,41, 0,61 y 0,79 m/s²; a tope, 0,42 a 20–25 m/s.
- FACT: aire y motor se reparten el freno (`fuerza_motor_eje_n` negativa) y la suma casi no cambia.
- UNKNOWN: por qué V2 daba un 12–31 % más (otro juego u otra forma de medir). Lo que sigue es lo de V2, ya no se usa.
- FACT (logs de V2, con las cuentas de `medir/numeros.py`): −0,2 → 0,52 m/s² (28 frenadas a más de 8 m/s, 0,47–0,59); −0,4 → 0,82 (4 y 11);
  −0,6 → 1,07 (**una sola**). A menos de 3,5 m/s, −0,2 da lo mismo (0,525, 18 frenadas).
- FACT (V2): entra en 0,30 s de retardo y tau 0,48 (17 veces); se va en 0,26 y tau 1,32 (solo 5 veces).
- FACT (V2): en neutro, 0,0127 + 0,000052·v² y 9,66 por la cuesta (error 0,011 m/s²).
- FACT (V2): tracción de 0,25, 0,5 y 0,75 entre 5 y 10 m/s: 0,10, 0,41 y 0,61 m/s².
- UNKNOWN: lo que tarda el motor en cortarse (0017).

## Paradas

- FACT (20261223T232533Z, dos andenes): del centro del primer coche a la cabeza hay **11,40 m**. La distancia desde la cabeza vale cerca; de lejos
  salta (hasta 500 m de diferencia), como en la M3A.
- FACT (misma sesión): el juego dio por buenas las dos paradas, a 5,1 m y a 0,5 m antes del punto (`HasReachedLocation`, y después «CARGAR VIAJEROS»).
- FACT: por debajo de ~0,3 m/s el juego deja de dar la distancia. Puertas: `LadoDesbloqueado` 0 → 1 al abrir; al cerrarlas vuelve a 0 y
  `Carga…bIsConditionMet` pasa a verdadero 1 s después.

## Seguridad

- FACT (cabeceras del SDK de TSW 7): `BP_AWS_TPWS_Service` (`bIsBrakeDemand`, `bIsAWS_BrakeDemand`, `bIsTPWS_DemandFromOSS`/`TSS`) y
  `BP_DVD_Service` (`WarningState`, `inPenaltyBrakeApplication`). Están en `campos.json`. `bIsBrakeDemand` e
  `inPenaltyBrakeApplication` son además las reglas de `tren.json § seguridad`: con ellas V3 cede. Vistos cambiar: los del AWS y `WarningState`;
  los del TPWS e `inPenaltyBrakeApplication`, no.
- FACT (20261223T223511Z y 223939Z): al reconocer, `AWS_Reset` sube a 1 y `VigilancePedal` baja a 0 a la vez, 0,2–0,3 s.
- FACT (Probar, 20261223T231854Z, 57 mph): AWS sin reconocer. Bocina a t = 408,4; a los **2,9 s** `bIsBrakeDemand` y `bIsAWS_BrakeDemand` pasan a verdadero
  y el freno entra 0,5 s después: 371 kPa y 1,26 m/s² (más que −0,6). Reconocer 9 s más tarde quita `bIsAWS_BrakeDemand`, pero
  **no el freno ni `bIsBrakeDemand`**: siguió frenando hasta parar.
- FACT (20261223T231427Z, parado): el hombre muerto avisa (`WarningState`) a los **60 s** sin tocar nada (62,8 → 122,8). Se quitó al reconocer 1,1 s después. También en marcha, a 45 mph (20261223T232533Z).
- UNKNOWN: cuándo frena el hombre muerto (no se ha dejado), el TPWS, y cuándo suelta el AWS tras parar. 
- FACT (catálogo): hay `AWS_Reset`, `VigilancePedal`, `DSD_HoldOver`, `TPWS_TrianStopOverride`, `DRA_Switch` y `HillStart`.
- V3 manda el freno desde el 2026-12-24 (usuario), sin haber visto frenar al hombre muerto. Quien reconoce el AWS y el hombre muerto es el jugador.
- Parar ante un rojo, apagado en `tren.json`.

## Formaciones

- FACT (TSW 7): 3 coches (DMS_A, PTS, DMS_B), 121,4 t en vacío, 70,17 m; el primer coche mide 22,8 m.
- FACT (20261223T232533Z, 6 coches, 256–262 t con viajeros, 140,34 m): −0,2 da **0,46** (3 frenadas) y −0,4 **0,80** (2), en llano y a +1,25 %.
  Es 1,28 y 1,18 veces lo de 3 coches; se parece a lo de V2 (0,52 y 0,82).
- INFERENCE: en `formaciones.json`, factor 1,18 para 6 coches (el menor de los dos).
- UNKNOWN: por qué frena más; la −0,6 con 6 coches; 3 coches con viajeros; cuántos coches llevaban los logs de V2 (no lo guardaban).
