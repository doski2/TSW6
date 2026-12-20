"""Medir un tren conduciéndolo: acelera, rueda y frena solo (ADR 0015).

Es lo único de V3 que da tracción. No lo usan ni el núcleo ni el agente.

- ``palanca``: dónde puede ir la palanca de cada tren.
- ``plan``: qué pruebas hay que hacer y cuáles faltan.
- ``conductor``: las fases de cada prueba y cuándo no se puede seguir (puro).
- ``programa``: lleva al mod lo que pide el conductor y vigila que se cumpla.
- ``numeros``: de lo grabado, los números del tren.
- ``juego_sim``: un juego simulado, con su mod, para probarlo todo sin juego.

Se arranca con ``herramientas.medir_tren`` (``Medir_Tren.bat``).
"""
