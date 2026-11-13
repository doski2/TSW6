"""Abre el panel del laboratorio con una captura ya cargada.

Uso:
    python -I lab_panel.py                    # la captura más reciente de V3/trenes/*/investigacion
    python -I lab_panel.py <captura.jsonl>    # una captura concreta
    python -I lab_panel.py <captura> --no-abrir

Escribe <carpeta de la captura>/panel_<captura>.html (fuera de git, junto a los datos) y lo abre
en el navegador. El panel también funciona solo: abre herramientas/panel_lab.html y arrastra el
fichero.
"""
import html
import pathlib
import sys
import webbrowser

AQUI = pathlib.Path(__file__).resolve().parent
V3 = AQUI.parent
MARCA = '<script type="application/jsonl" id="captura-incrustada"></script>'


def ultima_captura():
    capturas = sorted(V3.glob("trenes/*/investigacion/*/captura_*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not capturas:
        sys.exit("No hay capturas en V3/trenes/*/investigacion/.")
    return capturas[-1]


def main(args):
    abrir = "--no-abrir" not in args
    args = [a for a in args if a != "--no-abrir"]
    captura = pathlib.Path(args[0]).resolve() if args else ultima_captura()
    datos = captura.read_text(encoding="utf-8")
    if "</script" in datos.lower():
        sys.exit("La captura contiene '</script': no se puede incrustar.")
    plantilla = (AQUI / "panel_lab.html").read_text(encoding="utf-8")
    if MARCA not in plantilla:
        sys.exit("panel_lab.html no tiene el hueco para la captura.")
    nombre = html.escape(f"{captura.parent.name}/{captura.name}", quote=True)
    bloque = f'<script type="application/jsonl" id="captura-incrustada" data-nombre="{nombre}">\n{datos}</script>'
    salida = captura.parent / f"panel_{captura.stem}.html"
    salida.write_text(plantilla.replace(MARCA, bloque), encoding="utf-8")
    print(salida)
    if abrir:
        webbrowser.open(salida.as_uri())


if __name__ == "__main__":
    main(sys.argv[1:])
