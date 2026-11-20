"""
src/servidor.py
================
Servidor local para abrir las páginas HTML (reporte de rutas): algunos fondos de
mapa (OpenStreetMap, CARTO) no cargan cuando la página se abre como archivo suelto.
También guarda la clave de los mapas base de CARTO junto a la página.
"""
import json
import os


def guardar_clave_carto(carpeta, clave):
    """Escribe clave_carto.js junto a la página. La carpeta resultados/ no se versiona,
    así que la clave no llega al repositorio; pero quien reciba la carpeta podrá verla."""
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, "clave_carto.js")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(f"window.CARTO_KEY = {json.dumps(clave)};\n")
    print(f"  Clave de CARTO guardada en {ruta}")


def servir(carpeta, archivo, puerto=8000):
    """Abre la página desde un servidor local: algunos fondos de mapa (OpenStreetMap,
    CARTO) no cargan cuando la página se abre como archivo suelto."""
    import functools
    import http.server
    import webbrowser
    import socket

    class Servidor(http.server.ThreadingHTTPServer):
        # En Windows, SO_REUSEADDR deja que dos servidores tomen el mismo puerto y el
        # navegador termina en el viejo (404). Se pide el puerto en exclusiva.
        allow_reuse_address = False

        def server_bind(self):
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            super().server_bind()

    if not os.path.exists(os.path.join(carpeta, archivo)):
        print(f"\n  [ERROR] No existe {os.path.join(carpeta, archivo)}: genere la página primero.")
        return
    manejador = functools.partial(http.server.SimpleHTTPRequestHandler, directory=carpeta)
    srv = None
    for p in range(puerto, puerto + 20):
        try:
            srv = Servidor(("127.0.0.1", p), manejador)
            break
        except OSError:
            print(f"  El puerto {p} está ocupado (¿otra página abierta?); se prueba el {p + 1}.")
    if srv is None:
        print("  [ERROR] No hay puertos libres; cierre los otros servidores con Ctrl+C.")
        return
    puerto = p
    with srv:
        url = f"http://127.0.0.1:{puerto}/{archivo}"
        print(f"\n  Abriendo {url}  (Ctrl+C para cerrar el servidor)")
        webbrowser.open(url)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
