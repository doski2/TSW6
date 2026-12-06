"""Servidor del panel: ``http.server`` de la librería estándar en un hilo aparte (0007 § Enmienda).

Solo ``GET``: ``/`` da la página (``panel.html``), ``/estado`` la foto en JSON y ``/sesiones`` la
comparación de las sesiones del tren (``sesiones.py``). No escribe nada ni habla con el mod. El
hilo es *daemon*: si el agente termina, el panel se va con él; si el panel falla, el agente no se
entera.

Por defecto escucha solo en este equipo (``127.0.0.1``). Para verlo desde el móvil, ``red=True``
escucha en todas las interfaces (``0.0.0.0``): cualquiera de la red local podría verlo (solo leer).
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from autopiloto.panel.estado import EstadoPanel
from autopiloto.panel.sesiones import Sesiones

PAGINA = Path(__file__).with_name("panel.html")
PUERTO = 8765


class _Http(ThreadingHTTPServer):
    allow_reuse_address = False
    """``http.server`` lo pone a ``True``: en Windows, dos agentes compartirían el puerto."""
    daemon_threads = True


class Servidor:
    def __init__(self, estado: EstadoPanel, puerto: int = PUERTO, red: bool = False) -> None:
        self.estado = estado
        self.sesiones = Sesiones()
        self.host = "0.0.0.0" if red else "127.0.0.1"
        self.puerto = puerto
        self._http: ThreadingHTTPServer | None = None
        self._hilo: threading.Thread | None = None

    def arrancar(self) -> str:
        """Arranca el hilo y devuelve la dirección. ``OSError`` si el puerto está ocupado."""
        estado, sesiones, pagina = self.estado, self.sesiones, PAGINA.read_bytes()

        class Manejador(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                ruta = self.path.split("?", 1)[0]
                if ruta == "/":
                    self._enviar(200, "text/html; charset=utf-8", pagina)
                elif ruta == "/estado":
                    self._json(estado.foto())
                elif ruta == "/sesiones":
                    self._json(sesiones.foto(estado.carpeta_logs()))
                else:
                    self._enviar(404, "text/plain; charset=utf-8", b"no existe")

            def _json(self, d: object) -> None:
                cuerpo = json.dumps(d, ensure_ascii=False).encode("utf-8")
                self._enviar(200, "application/json; charset=utf-8", cuerpo)

            def _enviar(self, codigo: int, tipo: str, cuerpo: bytes) -> None:
                self.send_response(codigo)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(cuerpo)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(cuerpo)

            def log_message(self, format: str, *args: object) -> None:
                pass  # la consola es del agente

        self._http = _Http((self.host, self.puerto), Manejador)
        self.puerto = self._http.server_address[1]  # con puerto 0, el que tocó
        self._hilo = threading.Thread(target=self._http.serve_forever, name="panel", daemon=True)
        self._hilo.start()
        host = "localhost" if self.host == "127.0.0.1" else self.host
        return f"http://{host}:{self.puerto}/"

    def parar(self) -> None:
        if self._http is not None:
            self._http.shutdown()
            self._http.server_close()
            self._http = None
