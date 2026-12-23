"""
tests/test_escenario.py
========================
Validación, sin conexión, de los escenarios (Hito 11): parámetros editables desde la
pestaña Escenario de la portada (src/escenario.py, src/servidor.py).

  1. Parámetros editables: valores por defecto, validación y cambios.
  2. El escenario llega a cada proceso por VRP_PARAMETROS (src/config.py).
  3. Resumen de la semana: parámetros del escenario y aviso si las corridas se
     hicieron con otros; semana.py --solo-resumen usa el parametros.json de la carpeta.
  4. Portada: pestaña Escenario con todos los parámetros y su valor por defecto.
  5. Servidor: validación del pedido, una corrida a la vez, estado, detener y
     escenarios anteriores (con un proceso de prueba en lugar de semana.py).
  6. API HTTP: estado, correr, origen, tipo de contenido.
  7. main.py --parametros sobre el grafo sintético: la corrida usa y guarda el escenario.

    python -X utf8 tests/test_escenario.py
"""
import http.client
import json
import math
import os
import subprocess
import sys
import tempfile
import threading
import time
sys.path.insert(0, os.getcwd())

from src.config import CONFIG, POR_DEFECTO
from src import escenario, semana, servidor
from src.zonas import cargar_zonas

OK = []


def check(nombre, cond, detalle=""):
    """El detalle solo se muestra si la prueba falla."""
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle and not cond else ""))


# ---------------------------------------------------------------------------
print("1. Parámetros editables")
d = escenario.por_defecto()
check("cada editable existe en CONFIG y su defecto es el de config.py",
      all(k in CONFIG for k in escenario.EDITABLES) and all(d[k] == POR_DEFECTO[k] for k in d))
check("la basura y las rutas de archivos no son editables",
      not {'REPARTO', 'GRAFO_ZONA_PATH', 'ZONAS_PATH', 'POBLACION', 'GPC'} & set(escenario.EDITABLES))
check("cada valor por defecto está dentro de sus límites", escenario.validar(d) == (d, []),
      str(escenario.validar(d)[1]))
limpios, err = escenario.validar({'MAX_CAPACITY': 10, 'LANDFILL_TIME_H': 0.5, 'MAX_TRUCKS': 20.0})
check("acepta valores válidos y convierte los enteros",
      not err and limpios == {'MAX_CAPACITY': 10.0, 'LANDFILL_TIME_H': 0.5, 'MAX_TRUCKS': 20}
      and isinstance(limpios['MAX_TRUCKS'], int))
_, err = escenario.validar({'NO_EXISTE': 1, 'MAX_CAPACITY': True, 'KM_PER_GALLON': float('nan'),
                            'MAX_TRUCKS': 2.5, 'SPEED_COLLECTING': "4"})
check("rechaza claves desconocidas, booleanos, NaN, decimales en enteros y texto", len(err) == 5, str(err))
# Los límites van en la unidad que ve la persona: 300 min de relleno = 5 h, fuera de 0-240 min.
_, err1 = escenario.validar({'LANDFILL_TIME_H': 5.0})
_, err2 = escenario.validar({'LANDFILL_TIME_H': 4.0})
check("los límites se comparan en la unidad mostrada (min, %)", len(err1) == 1 and not err2
      and len(escenario.validar({'OFF_ROUTE_FRACTION': 0.95})[1]) == 1)
try:
    escenario.aplicar({}, {'MAX_CAPACITY': -1})
    check("aplicar rechaza valores no válidos", False)
except ValueError:
    check("aplicar rechaza valores no válidos", True)
cfg = dict(POR_DEFECTO)
escenario.aplicar(cfg, {'MAX_CAPACITY': 10, 'FUEL_PRICE_PER_GALLON': POR_DEFECTO['FUEL_PRICE_PER_GALLON']})
check("cambios() solo lista lo que difiere del defecto", escenario.cambios(cfg) == {'MAX_CAPACITY': 10.0})
check("texto de los cambios en la unidad mostrada",
      escenario.texto_cambios({'LANDFILL_TIME_H': 0.5, 'MAX_CAPACITY': 10.0})
      == "Permanencia en el relleno (pesaje, espera y descarga): 30 min por viaje · Capacidad del camión: 10 t")

# ---------------------------------------------------------------------------
print("\n2. VRP_PARAMETROS en cada proceso")
tmp = tempfile.mkdtemp()
arch = escenario.guardar(os.path.join(tmp, "p.json"), {'MAX_CAPACITY': 9.5, 'SPEED_COLLECTING': 4.2},
                         extra={'corrida': {'semillas': [1]}})
check("cargar() lee el archivo con 'parametros' y sus datos extra",
      escenario.cargar(arch) == {'MAX_CAPACITY': 9.5, 'SPEED_COLLECTING': 4.2})
codigo = ("from src.config import CONFIG, POR_DEFECTO; from src.costos import costo_variable_km; "
          "print(CONFIG['MAX_CAPACITY'], CONFIG['SPEED_COLLECTING'], POR_DEFECTO['MAX_CAPACITY'])")
r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True,
                   env=dict(os.environ, VRP_PARAMETROS=arch), cwd=os.getcwd())
check("config.py aplica el escenario al importarse y conserva el defecto",
      r.stdout.split() == ['9.5', '4.2', '12.0'], r.stdout + r.stderr[-300:])
r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True,
                   env={k: v for k, v in os.environ.items() if k != escenario.ENTORNO}, cwd=os.getcwd())
check("sin VRP_PARAMETROS, los valores de config.py", r.stdout.split() == ['12.0', '3.8', '12.0'])
r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True,
                   env=dict(os.environ, VRP_PARAMETROS=os.path.join(tmp, "no_existe.json")), cwd=os.getcwd())
check("un VRP_PARAMETROS que no existe detiene el programa", r.returncode != 0 and "no existe" in r.stderr)
malo = os.path.join(tmp, "malo.json")
with open(malo, "w", encoding="utf-8") as f:
    json.dump({'parametros': {'MAX_CAPACITY': 0}}, f)
r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True,
                   env=dict(os.environ, VRP_PARAMETROS=malo), cwd=os.getcwd())
check("un escenario con valores fuera de límites detiene el programa",
      r.returncode != 0 and "Capacidad del camión" in r.stderr)

# ---------------------------------------------------------------------------
print("\n3. Resumen de la semana")
Z = cargar_zonas()
car = os.path.join(tmp, "semana")
os.makedirs(car)


def escribir(parametros, zona_distinta=None):
    for _, z in Z.iterrows():
        zz, h0 = int(z['zona']), int(z['hora_inicio'])
        for dia in ('primero', 'otro'):
            c = {'camiones': 3, 'fitness': 500.0, 'toneladas': 30.0, 'dias_acumulados': 3.0, 'reparto': 'zona',
                 'desglose': {'km': 100.0, 'costo_usd': 500.0, 'galones': 40.0, 'co2_kg': 400.0, 'co_kg': 1.0},
                 'horas': {'total': 18.0, 'recoleccion': 9.0, 'horario': [[h0 - 0.75, h0 + 5.25]] * 3},
                 'parametros': {} if zz == zona_distinta else parametros}
            if parametros is None:
                c.pop('parametros')
            with open(semana.ruta_resultado(car, zz, dia, 1), "w", encoding="utf-8") as f:
                json.dump(c, f)


escribir(None)            # corridas anteriores al Hito 11: sin 'parametros'
R = semana.resumir(car, 1, zonas=Z)
check("corridas sin 'parametros' cuentan como valores por defecto",
      R['parametros'] == {} and R['parametros_distintos'] == []
      and "Parámetros: los de src/config.py" in semana.tabla_md(R))
CONFIG['MAX_CAPACITY'] = 10.0
try:
    R = semana.resumir(car, 1, zonas=Z)
    check("si el resumen usa otros parámetros que las corridas, lo avisa",
          len(R['parametros_distintos']) == 16 and "**Aviso:** 16 corridas" in semana.tabla_md(R))
    escribir({'MAX_CAPACITY': 10.0}, zona_distinta=4)
    R = semana.resumir(car, 1, zonas=Z)
    check("señala solo las corridas con otros parámetros",
          R['parametros'] == {'MAX_CAPACITY': 10.0} and len(R['parametros_distintos']) == 2
          and all("zona 4" in x for x in R['parametros_distintos']))
    escribir({'MAX_CAPACITY': 10.0})
    R = semana.resumir(car, 1, zonas=Z)
    md = semana.tabla_md(R)
    check("mismo escenario en todas: sin aviso, y el resumen lo nombra",
          R['parametros_distintos'] == [] and "Parámetros: escenario; Capacidad del camión: 10 t" in md
          and "Aviso" not in md)
    # rutas de un viaje con la capacidad del escenario: techo(30 / 10) = 3
    check("el resumen usa la capacidad del escenario", all(f['rutas_min'] == 3 for f in R['filas']))
finally:
    CONFIG['MAX_CAPACITY'] = POR_DEFECTO['MAX_CAPACITY']
escenario.guardar(os.path.join(car, escenario.ARCHIVO), {'MAX_CAPACITY': 10.0})
r = subprocess.run([sys.executable, "-X", "utf8", "semana.py", "--solo-resumen", "--carpeta", car, "--seed", "1"],
                   capture_output=True, text=True, cwd=os.getcwd(),
                   env={k: v for k, v in os.environ.items() if k != escenario.ENTORNO})
with open(os.path.join(car, "semana_seed1.md"), encoding="utf-8") as f:
    md = f.read()
check("semana.py --solo-resumen usa el parametros.json de la carpeta",
      r.returncode == 0 and "La carpeta tiene un escenario" in r.stdout
      and "Capacidad del camión: 10 t" in md and "Aviso" not in md, r.stderr[-400:])

# ---------------------------------------------------------------------------
print("\n4. Portada: pestaña Escenario")
with open(os.path.join(car, "semana_seed1.html"), encoding="utf-8") as f:
    pag = f.read()
claves = [k for k in escenario.EDITABLES if f'data-clave="{k}"' in pag]
check("hay un campo por cada parámetro editable", len(claves) == len(escenario.EDITABLES))


def atributo(html, k, attr):
    i = html.index(f'data-clave="{k}"')
    j = html.index(f'{attr}="', i) + len(attr) + 2
    return html[j:html.index('"', j)]


check("cada campo empieza con el valor por defecto, en la unidad mostrada",
      atributo(pag, 'MAX_CAPACITY', 'value') == "12" and atributo(pag, 'LANDFILL_TIME_H', 'value') == "20"
      and atributo(pag, 'OFF_ROUTE_FRACTION', 'value') == "15"
      and all(math.isclose(float(atributo(pag, k, 'data-defecto')) / p['escala'], POR_DEFECTO[k], rel_tol=1e-3)
              for k, p in escenario.EDITABLES.items()))
check("en la portada de un escenario: sus valores para 'partir de esta portada' y el aviso",
      atributo(pag, 'MAX_CAPACITY', 'data-pagina') == "10" and 'id="esc-pagina"' in pag
      and "Esta portada es de un <b>escenario</b>" in pag and "· escenario" in pag)
check("la pestaña está en el menú y en el guion",
      'data-p="escenario"' in pag and "'escenario']" in pag and "fetch('/api/' + ruta" in pag
      and "La basura no se cambia aquí" in pag)
check("el guion conserva la expresión de las semillas", "split(/[\\s,;]+/)" in pag)

# ---------------------------------------------------------------------------
print("\n5. Servidor: corridas de escenarios")


class CorredorPrueba(servidor.Corredor):
    """En lugar de semana.py, un proceso que espera y escribe la portada."""
    espera = 0.0

    def comando(self, destino, archivo, c):
        codigo = ("import os, sys, time; print('corrida de prueba', flush=True); time.sleep(float(sys.argv[3])); "
                  "open(os.path.join(sys.argv[1], sys.argv[2]), 'w').write('<html></html>')")
        return [self.python, "-c", codigo, destino, servidor.nombre_portada(c['semillas']), str(self.espera)]


def esperar(cr, segundos=20):
    t = time.time()
    while cr.estado()['estado'] == 'corriendo' and time.time() - t < segundos:
        time.sleep(0.1)
    return cr.estado()


base = os.path.join(tmp, "servidor")
os.makedirs(base)
cr = CorredorPrueba(base)
corrida = {'poblacion': 20, 'generaciones': 50, 'sin_mejora': 0, 'semillas': [1, 2], 'zonas': [3, 1, 3],
           'paralelo': 2}
check("sin corridas: estado libre y sin escenarios", cr.estado() == {'estado': 'libre', 'anteriores': []})
cod, r = cr.correr({'nombre': 'mal nombre', 'parametros': {'MAX_CAPACITY': 0, 'OTRO': 1},
                    'corrida': dict(corrida, poblacion=2, semillas=[1, 1], zonas=[9])})
check("rechaza nombre, parámetros y opciones no válidos, con todos los errores",
      cod == 400 and len(r['errores']) == 6 and not os.path.exists(cr.base()), str(r))
cod, r = cr.correr({'nombre': 'cap10', 'parametros': {'MAX_CAPACITY': 10}, 'corrida': corrida})
check("lanza la corrida", cod == 200 and r['estado'] in ('corriendo', 'terminado'), str(r))
with open(os.path.join(cr.base(), "cap10", escenario.ARCHIVO), encoding="utf-8") as f:
    guardado = json.load(f)
check("guarda el escenario con solo los cambios y las opciones de la corrida",
      guardado['parametros'] == {'MAX_CAPACITY': 10.0} and guardado['corrida']['zonas'] == [1, 3]
      and guardado['corrida']['semillas'] == [1, 2] and guardado.get('creado'))
r = esperar(cr)
check("al terminar: estado, registro y enlace a la portada del escenario",
      r['estado'] == 'terminado' and r['pagina'] == "escenarios/cap10/semana_seeds1-2.html"
      and "corrida de prueba" in r['registro'], str(r))
check("el escenario aparece entre los anteriores, con sus cambios y su portada",
      r['anteriores'] == [{'nombre': 'cap10', 'creado': guardado['creado'], 'cambios': "Capacidad del camión: 10 t",
                           'pagina': "escenarios/cap10/semana_seeds1-2.html"}], str(r['anteriores']))
cod, r = cr.correr({'nombre': 'cap10', 'parametros': {}, 'corrida': corrida})
check("no repite un nombre (no mezcla corridas de dos escenarios)", cod == 400 and "Ya hay" in r['errores'][0])
cmd = servidor.Corredor(base).comando("D", "A", dict(corrida, zonas=[1, 3], sin_mejora=500))
check("el comando de semana.py lleva el escenario y las opciones",
      cmd[2:] == ["utf8", "semana.py", "--carpeta", "D", "--parametros", "A", "--population", "20",
                  "--generations", "50", "--semillas", "1", "2", "--zonas", "1", "3", "--paralelo", "2",
                  "--sin-reporte", "--reportes", "--sin-mejora", "500"], " ".join(cmd))
cr.espera = 30
cod, r = cr.correr({'nombre': 'largo', 'parametros': {}, 'corrida': corrida})
cod2, r2 = cr.correr({'nombre': 'otro', 'parametros': {}, 'corrida': corrida})
check("una corrida a la vez", cod == 200 and r['estado'] == 'corriendo' and cod2 == 409)
cod, r = cr.detener()
check("detener la corrida en curso", cod == 200 and r['estado'] == 'detenido' and cr.detener()[0] == 409, str(r))

# ---------------------------------------------------------------------------
print("\n6. API HTTP")
import http.server  # noqa: E402

cr.espera = 0
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), servidor.manejador_con_api(base, cr))
puerto = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
with open(os.path.join(base, "portada.html"), "w", encoding="utf-8") as f:
    f.write("<p>portada</p>")


def pedir(metodo, ruta, cuerpo=None, cab=None):
    c = http.client.HTTPConnection("127.0.0.1", puerto, timeout=10)
    datos = None if cuerpo is None else json.dumps(cuerpo).encode()
    c.request(metodo, ruta, body=datos, headers=cab or {})
    r = c.getresponse()
    texto = r.read().decode("utf-8")
    c.close()
    try:
        return r.status, json.loads(texto)
    except ValueError:
        return r.status, texto


JSON_CAB = {'Content-Type': 'application/json'}
st, r = pedir("GET", "/api/estado")
check("GET /api/estado", st == 200 and r['estado'] == 'detenido' and len(r['anteriores']) == 2)
check("sigue sirviendo los archivos de la carpeta", pedir("GET", "/portada.html") == (200, "<p>portada</p>"))
st, r = pedir("POST", "/api/correr", {'nombre': 'x', 'parametros': {}, 'corrida': corrida})
check("POST sin application/json: 415 (otra página no puede enviarlo sin permiso)", st == 415)
st, r = pedir("POST", "/api/correr", {'nombre': 'x', 'parametros': {}, 'corrida': corrida},
              dict(JSON_CAB, Origin="http://ejemplo.com"))
check("POST desde otro origen: 403", st == 403)
st, r = pedir("POST", "/api/correr", {'nombre': 'x', 'parametros': {}, 'corrida': corrida},
              dict(JSON_CAB, Host="ejemplo.com"))
check("Host ajeno (DNS rebinding): 403", st == 403 and pedir("GET", "/api/estado", cab={'Host': 'ejemplo.com'})[0] == 403)
st, r = pedir("POST", "/api/correr", {'nombre': 'http1', 'parametros': {'SPEED_COLLECTING': 4.5}, 'corrida': corrida},
              dict(JSON_CAB, Origin=f"http://127.0.0.1:{puerto}"))
check("POST /api/correr desde la misma página", st == 200 and r['nombre'] == 'http1', str(r))
r = esperar(cr)
check("la corrida lanzada por HTTP termina con su portada", r['estado'] == 'terminado' and r['pagina'], str(r))
st, r = pedir("POST", "/api/correr", {'nombre': 'y', 'parametros': {'MAX_CAPACITY': 'diez'}, 'corrida': corrida},
              JSON_CAB)
check("errores de validación: 400 con la lista", st == 400 and "Capacidad del camión" in r['errores'][0])
check("rutas desconocidas bajo /api/: 404", pedir("GET", "/api/otra")[0] == 404)
srv.shutdown()

# ---------------------------------------------------------------------------
print("\n7. main.py --parametros (grafo sintético)")
sal = os.path.join(tmp, "main")
esc_main = escenario.guardar(os.path.join(tmp, "main.json"), {'MAX_CAPACITY': 8.0, 'FUEL_PRICE_PER_GALLON': 3.5})
r = subprocess.run([sys.executable, "-X", "utf8", os.path.join("tests", "humo_main_sintetico.py"),
                    "--zona", "1", "--parametros", esc_main, "--carpeta", sal, "--sin-reporte",
                    "--generations", "2"], capture_output=True, text=True, cwd=os.getcwd(),
                   env={k: v for k, v in os.environ.items() if k != escenario.ENTORNO})
res = os.path.join(sal, "zona1_primero_seed3.json")
ok = r.returncode == 0 and os.path.exists(res)
c = json.load(open(res, encoding="utf-8")) if ok else {}
check("la corrida termina y guarda los parámetros del escenario",
      ok and c.get('parametros') == {'MAX_CAPACITY': 8.0, 'FUEL_PRICE_PER_GALLON': 3.5},
      (r.stdout[-300:] + r.stderr[-600:]) if not ok else "")
check("la consola nombra el escenario", "[escenario]" in r.stdout and "Capacidad del camión: 8 t" in r.stdout)
check("el costo usa el precio del escenario (diésel = km ÷ km/gal × 3.5)",
      ok and math.isclose(c['desglose']['combustible_usd'],
                          c['desglose']['km'] / POR_DEFECTO['KM_PER_GALLON'] * 3.5, rel_tol=1e-9), str(c.get('desglose')))

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
