# Class 323 (Birmingham Cross-City): lo que se sabe

Ficha provisional del 2026-12-23, **sin probar en el juego con V3**. Fuentes: el lab de V2 en TSW 6 (`data/lab_exports/exports/20260830T213100Z`)
y 5 logs de V2 (servicio 2O02, 1 h, del 20261023T211407Z al 20261024T064847Z).

## Mando

- FACT (lab de V2): `PowerBrakeHandle`, `IrregularLeverComponent`, como la palanca de la M3A y la M7A. Tracción y freno juntos: −1 emergencia,
  −0,6, −0,4 y −0,2 freno, 0 neutro, 0,25 a 0,75 tracción. No hay zona continua.
- INFERENCE: 1,0 es la cuarta de tracción. El lab no la vio, pero V2 la usaba y sale en los logs.
- FACT (R-10): V2 movía un peldaño por orden. V3 va también de muesca en muesca, una por ciclo.
- UNKNOWN: si obedece a `SetCurrentInputValue` como en los otros trenes (V2 usaba antes `SetCurrentOutputValue`), y qué muescas tienen bloqueo.

## Freno

- FACT (logs de V2, con las cuentas de `medir/numeros.py`): −0,2 → 0,52 m/s² (28 frenadas a más de 8 m/s, 0,47–0,59); −0,4 → 0,82 (4 y 11);
  −0,6 → 1,07 (**una sola**). A menos de 3,5 m/s, −0,2 da lo mismo (0,525, 18 frenadas).
- FACT: entra en 0,30 s de retardo y tau 0,48 (17 veces); se va en 0,26 y tau 1,32 (solo 5 veces).
- FACT: en neutro, 0,0127 + 0,000052·v² y 9,66 por la cuesta (error 0,011 m/s²).
- FACT: tracción de 0,25, 0,5 y 0,75 entre 5 y 10 m/s: 0,10, 0,41 y 0,61 m/s².
- UNKNOWN: lo que tarda el motor en cortarse (0017).

## Paradas

- UNKNOWN: distancia del centro del primer coche a la cabeza. En `tren.json`, 0 hasta medirla.

## Seguridad

- UNKNOWN: AWS, TPWS y hombre muerto: nombres, cuándo frenan y cómo se reconocen. **Mientras no se sepa, V3 no distingue si frena uno de ellos.**
- Parar ante un rojo, apagado en `tren.json`.

## Formaciones

- UNKNOWN: coches y masa. Sin `formaciones.json`: vale la física general. Los 70 m de largo son supuestos.
