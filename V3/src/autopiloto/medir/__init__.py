"""Medir un tren conduciéndolo (ADR 0015) y probar V3 en la ruta (ADR 0016).

Es lo único de V3 que da tracción. No lo usan ni el núcleo ni el agente.

- ``palanca``: dónde puede ir la palanca de cada tren.
- ``plan``: qué pruebas hay que hacer y cuáles faltan.
- ``conductor``: las fases de cada prueba y cuándo no se puede seguir (puro).
- ``probar``: el conductor de probar: frena V3 y, si no, acelera él.
- ``programa``: lleva al mod lo que pide el conductor y vigila que se cumpla.
- ``numeros``: de lo grabado, los números del tren.
- ``juego_sim``: un juego simulado, con su mod, para probarlo todo sin juego.

Se arranca con ``herramientas.medir_tren`` (``Medir_Tren.bat``) y ``herramientas.probar_tren``
(``Probar_Tren.bat``).
"""
