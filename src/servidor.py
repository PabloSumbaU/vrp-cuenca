"""
src/servidor.py
================
Servidor local para abrir las páginas HTML (portada de la semana y reporte de rutas):
algunos fondos de mapa (OpenStreetMap, CARTO) no cargan cuando la página se abre como
archivo suelto. También guarda la clave de los mapas base de CARTO junto a la página.

Escenarios (Hito 11). Con escenarios=True (semana.py --servir), el servidor atiende
además la pestaña Escenario de la portada:

    GET  /api/estado    corrida en curso o última corrida, y escenarios anteriores
    POST /api/correr    {"nombre", "parametros": {...}, "corrida": {...}}: guarda
                        <carpeta>/escenarios/<nombre>/parametros.json y lanza semana.py
                        con --parametros en esa carpeta
    POST /api/detener   detiene la corrida en curso

Una corrida a la vez. Solo escucha en 127.0.0.1, y las peticiones POST deben venir
de la misma página (cabeceras Host y Origin) con Content-Type application/json, para
que otra página abierta en el navegador no pueda lanzar corridas.
"""
import datetime
import json
import os
import re
import subprocess
import sys
import threading
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUBCARPETA = "escenarios"
NOMBRE_VALIDO = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
MAX_CUERPO = 64 * 1024
LINEAS_REGISTRO = 40
INICIALES = "iniciales"      # rutas del plan actual, dentro de la carpeta del escenario


def guardar_clave_carto(carpeta, clave):
    """Escribe clave_carto.js junto a la página. La carpeta resultados/ no se versiona,
    así que la clave no llega al repositorio; pero quien reciba la carpeta podrá verla."""
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, "clave_carto.js")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(f"window.CARTO_KEY = {json.dumps(clave)};\n")
    print(f"  Clave de CARTO guardada en {ruta}")


def nombre_portada(semillas):
    """Nombre de la portada que escribe src/pagina_semana.generar para esas semillas."""
    return (f"semana_seed{semillas[0]}.html" if len(semillas) == 1
            else "semana_seeds" + "-".join(map(str, semillas)) + ".html")


def validar_corrida(c):
    """Opciones de la corrida (argumentos de semana.py). Devuelve (limpias, errores)."""
    from src.escenario import LIMITES_CORRIDA, MAX_SEMILLAS
    if not isinstance(c, dict):
        return {}, ["Faltan las opciones de la corrida."]
    out, err = {}, []

    def entero(clave, nombre, x):
        lo, hi = LIMITES_CORRIDA[clave]
        if isinstance(x, bool) or not isinstance(x, (int, float)) or float(x) != int(x):
            err.append(f"{nombre}: debe ser un número entero.")
            return None
        if not lo <= int(x) <= hi:
            err.append(f"{nombre}: {int(x)} está fuera de {lo}–{hi}.")
            return None
        return int(x)

    for clave, nombre in (('poblacion', "Población"), ('generaciones', "Generaciones"),
                          ('sin_mejora', "Parar sin mejora"), ('paralelo', "Corridas a la vez")):
        out[clave] = entero(clave, nombre, c.get(clave))
    sem = c.get('semillas')
    if not isinstance(sem, list) or not 1 <= len(sem) <= MAX_SEMILLAS:
        err.append(f"Semillas: entre 1 y {MAX_SEMILLAS}.")
    else:
        out['semillas'] = [entero('semilla', "Semilla", s) for s in sem]
        if len(set(out['semillas'])) != len(sem):
            err.append("Semillas: hay repetidas.")
    zonas = c.get('zonas')
    if (not isinstance(zonas, list) or not zonas
            or any(isinstance(z, bool) or not isinstance(z, int) or not 1 <= z <= 8 for z in zonas)):
        err.append("Zonas: elija al menos una, de 1 a 8.")
    else:
        out['zonas'] = sorted(set(zonas))
    out['desde_actual'] = c.get('desde_actual') is True
    return out, err


def preparar_iniciales(origen, destino, zonas):
    """Copia a destino la mejor corrida (menor costo) de cada zona y día de la carpeta
    origen, con el nombre que espera semana.py --inicial-de. Así el escenario empieza
    desde las rutas del plan actual y su costo se puede comparar con él. Devuelve cuántas."""
    from src.intercambio import nombre_archivo
    n = 0
    for z in zonas:
        for dia in ('primero', 'otro'):
            mejor = None
            patron = re.compile(rf"^zona{z}_{dia}_seed\d+\.json$")
            for nombre in sorted(os.listdir(origen)):
                if not patron.match(nombre):
                    continue
                try:
                    with open(os.path.join(origen, nombre), encoding="utf-8") as f:
                        texto = f.read()
                    datos = json.loads(texto)
                    costo = float(datos['fitness'])
                except (OSError, ValueError, KeyError, TypeError):
                    continue
                if datos.get('rutas') and (mejor is None or costo < mejor[0]):
                    mejor = (costo, texto)
            if mejor:
                os.makedirs(destino, exist_ok=True)
                with open(os.path.join(destino, nombre_archivo(z, dia)), "w", encoding="utf-8") as f:
                    f.write(mejor[1])
                n += 1
    return n


def contar_hechas(registro):
    """Corridas de main.py terminadas según el registro de semana.py (en serie anuncia cada
    una al empezar; en paralelo, al terminar)."""
    try:
        with open(registro, encoding="utf-8", errors="replace") as f:
            lineas = f.read().splitlines()
    except OSError:
        return 0
    paralelas = sum(1 for x in lineas if re.match(r"\[semana\] \d+/\d+ zona \d", x))
    empezadas = sum(1 for x in lineas if re.match(r"\[semana\] zona \d+, día \w+, semilla \d+: main\.py", x))
    if any(x.startswith("[semana] Corridas terminadas") for x in lineas):
        return max(paralelas, empezadas)
    return paralelas or max(0, empezadas - 1)


class Corredor:
    """Lanza y sigue una corrida de semana.py por vez, para la pestaña Escenario."""

    def __init__(self, carpeta, raiz=RAIZ, python=sys.executable):
        self.carpeta = os.path.abspath(carpeta)
        self.raiz = raiz
        self.python = python
        self.lock = threading.Lock()
        self.proc = None
        self.info = None          # datos de la corrida en curso o de la última

    def base(self):
        return os.path.join(self.carpeta, SUBCARPETA)

    def comando(self, destino, archivo, c):
        cmd = [self.python, "-X", "utf8", "semana.py", "--carpeta", destino, "--parametros", archivo,
               "--population", str(c['poblacion']), "--generations", str(c['generaciones']),
               "--semillas", *map(str, c['semillas']), "--zonas", *map(str, c['zonas']),
               "--paralelo", str(c['paralelo']), "--sin-reporte", "--reportes"]
        if c['sin_mejora']:
            cmd += ["--sin-mejora", str(c['sin_mejora'])]
        if c.get('desde_actual') and preparar_iniciales(self.carpeta, os.path.join(destino, INICIALES), c['zonas']):
            cmd += ["--inicial-de", os.path.join(destino, INICIALES)]
        return cmd

    def correr(self, pedido):
        """Valida el pedido y lanza la corrida. Devuelve (código HTTP, respuesta)."""
        from src.escenario import ARCHIVO, guardar, validar
        if not isinstance(pedido, dict):
            return 400, {'errores': ["El pedido debe ser un objeto JSON."]}
        nombre = pedido.get('nombre')
        errores = []
        if not isinstance(nombre, str) or not NOMBRE_VALIDO.match(nombre):
            errores.append("Nombre: de 1 a 40 letras sin tilde, números, - o _.")
        parametros, e1 = validar(pedido.get('parametros', {}))
        corrida, e2 = validar_corrida(pedido.get('corrida'))
        errores += e1 + e2
        if not errores and os.path.exists(os.path.join(self.base(), nombre)):
            errores.append(f"Ya hay un escenario «{nombre}»: use otro nombre.")
        if errores:
            return 400, {'errores': errores}
        with self.lock:
            if self.proc is not None and self.proc.poll() is None:
                return 409, {'errores': [f"Ya hay una corrida en curso ({self.info['nombre']})."]}
            destino = os.path.join(self.base(), nombre)
            os.makedirs(destino)
            archivo = guardar(os.path.join(destino, ARCHIVO), parametros,
                              extra={'corrida': corrida,
                                     'creado': datetime.datetime.now().isoformat(timespec='seconds')})
            clave = os.path.join(self.carpeta, "clave_carto.js")
            if os.path.exists(clave):          # los fondos de CARTO también en la portada nueva
                with open(clave, encoding="utf-8") as f, \
                        open(os.path.join(destino, "clave_carto.js"), "w", encoding="utf-8") as g:
                    g.write(f.read())
            cmd = self.comando(destino, archivo, corrida)
            registro = os.path.join(destino, "escenario.log")
            entorno = dict(os.environ, PYTHONUNBUFFERED="1")
            entorno.pop("VRP_PARAMETROS", None)          # el escenario va por --parametros
            opciones = ({'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt'
                        else {'start_new_session': True})
            with open(registro, "w", encoding="utf-8") as f:
                f.write("$ " + " ".join(cmd[1:]) + "\n\n")
                f.flush()
                self.proc = subprocess.Popen(cmd, cwd=self.raiz, stdout=f, stderr=subprocess.STDOUT,
                                             env=entorno, **opciones)
            self.info = {'nombre': nombre, 'carpeta': destino, 'registro': registro,
                         'total': 2 * len(corrida['zonas']) * len(corrida['semillas']),
                         'inicio': time.time(), 'fin': None, 'detenido': False,
                         'pagina': f"{SUBCARPETA}/{nombre}/{nombre_portada(corrida['semillas'])}"}
            print(f"  [escenario] {nombre}: corrida lanzada (registro en {registro})")
        return 200, self.estado()

    def detener(self):
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                return 409, {'errores': ["No hay ninguna corrida en curso."]}
            self.info['detenido'] = True
            _detener_arbol(self.proc)
            print(f"  [escenario] {self.info['nombre']}: corrida detenida")
        return 200, self.estado()

    def estado(self):
        """Estado de la corrida en curso o de la última, el final de su registro y los
        escenarios que ya hay en la carpeta."""
        r = {'estado': 'libre', 'anteriores': self.anteriores()}
        if self.info is None:
            return r
        i = self.info
        codigo = self.proc.poll()
        if codigo is not None and i['fin'] is None:
            i['fin'] = time.time()
        if codigo is None:
            r['estado'] = 'corriendo'
        elif i['detenido']:
            r['estado'] = 'detenido'
        else:
            r['estado'] = 'terminado' if codigo == 0 else 'fallo'
            r['codigo'] = codigo
        r.update({'nombre': i['nombre'], 'minutos': ((i['fin'] or time.time()) - i['inicio']) / 60,
                  'registro': _cola(i['registro'], LINEAS_REGISTRO),
                  'hechas': contar_hechas(i['registro']), 'total': i['total']})
        if r['estado'] == 'terminado' and os.path.exists(os.path.join(self.carpeta, i['pagina'])):
            r['pagina'] = i['pagina']
        return r

    def anteriores(self):
        """[{nombre, creado, pagina, cambios}] de los escenarios de la carpeta, del más nuevo."""
        from src.escenario import ARCHIVO, texto_cambios, validar
        out = []
        base = self.base()
        if not os.path.isdir(base):
            return out
        for nombre in sorted(os.listdir(base)):
            archivo = os.path.join(base, nombre, ARCHIVO)
            if not NOMBRE_VALIDO.match(nombre) or not os.path.exists(archivo):
                continue
            try:
                with open(archivo, encoding="utf-8") as f:
                    datos = json.load(f)
            except (OSError, ValueError):
                continue
            par, _ = validar(datos.get('parametros') or {})
            sem = ((datos.get('corrida') or {}).get('semillas')) or []
            pag = nombre_portada(sem) if sem else None
            out.append({'nombre': nombre, 'creado': datos.get('creado'), 'cambios': texto_cambios(par),
                        'pagina': (f"{SUBCARPETA}/{nombre}/{pag}"
                                   if pag and os.path.exists(os.path.join(base, nombre, pag)) else None)})
        return sorted(out, key=lambda x: x['creado'] or '', reverse=True)

    def cerrar(self):
        """Al cerrar el servidor: detiene la corrida en curso (si no, sus procesos seguirían)."""
        with self.lock:
            if self.proc is not None and self.proc.poll() is None:
                print(f"  [escenario] Se cierra el servidor: se detiene la corrida {self.info['nombre']}.")
                self.info['detenido'] = True
                _detener_arbol(self.proc)


def _detener_arbol(proc):
    """Detiene semana.py y los main.py que lanzó."""
    try:
        if os.name == 'nt':
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            import signal
            os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=10)
    except Exception:
        proc.kill()


def _cola(ruta, n):
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            lineas = f.read().splitlines()
    except OSError:
        return ""
    return "\n".join(lineas[-n:])


def manejador_con_api(carpeta, corredor):
    """Clase de manejador: archivos de la carpeta y, bajo /api/, la pestaña Escenario."""
    import http.server

    class Manejador(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=carpeta, **k)

        def _json(self, codigo, datos):
            cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(cuerpo)

        def _mismo_origen(self):
            """Host y Origin deben ser este servidor (evita que otra página lance corridas)."""
            puerto = self.server.server_address[1]
            propios = {f"127.0.0.1:{puerto}", f"localhost:{puerto}"}
            if self.headers.get("Host") not in propios:
                return False
            origen = self.headers.get("Origin")
            return origen is None or origen in {f"http://{h}" for h in propios}

        def do_GET(self):
            if self.path.split("?")[0] == "/api/estado":
                if not self._mismo_origen():
                    return self._json(403, {'errores': ["Origen no permitido."]})
                return self._json(200, corredor.estado())
            if self.path.startswith("/api/"):
                return self._json(404, {'errores': ["No existe."]})
            return super().do_GET()

        def do_POST(self):
            ruta = self.path.split("?")[0]
            if ruta not in ("/api/correr", "/api/detener"):
                return self._json(404, {'errores': ["No existe."]})
            if not self._mismo_origen():
                return self._json(403, {'errores': ["Origen no permitido."]})
            if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                return self._json(415, {'errores': ["Se espera application/json."]})
            try:
                largo = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                largo = -1
            if not 0 <= largo <= MAX_CUERPO:
                return self._json(413, {'errores': ["Pedido demasiado grande."]})
            try:
                pedido = json.loads(self.rfile.read(largo) or b"{}")
            except ValueError:
                return self._json(400, {'errores': ["El pedido no es JSON válido."]})
            if ruta == "/api/detener":
                return self._json(*corredor.detener())
            try:
                return self._json(*corredor.correr(pedido))
            except OSError as e:
                return self._json(500, {'errores': [f"No se pudo lanzar la corrida: {e}"]})

        def log_message(self, formato, *args):
            if not self.path.startswith("/api/estado"):    # el sondeo de estado no llena la consola
                super().log_message(formato, *args)

    return Manejador


def servir(carpeta, archivo, puerto=8000, escenarios=False):
    """Abre la página desde un servidor local: algunos fondos de mapa (OpenStreetMap,
    CARTO) no cargan cuando la página se abre como archivo suelto. Con escenarios=True
    atiende también la pestaña Escenario de la portada (/api/)."""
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
    corredor = Corredor(carpeta) if escenarios else None
    manejador = (manejador_con_api(carpeta, corredor) if escenarios
                 else functools.partial(http.server.SimpleHTTPRequestHandler, directory=carpeta))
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
        if escenarios:
            print(f"  Pestaña Escenario: {url}#escenario (las corridas van a {os.path.join(carpeta, SUBCARPETA)})")
        webbrowser.open(url)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if corredor is not None:
                corredor.cerrar()
