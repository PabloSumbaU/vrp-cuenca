"""
tests/test_reporte_rutas.py
============================
Pruebas, sin conexión, de src/reporte_rutas.py (reporte HTML de una corrida) sobre el
grafo sintético:

  1. Las cifras por camión de la página (km por tipo de tramo, horas, carga)
     coinciden con src/metrics.py, y el costo con src/costos.py.
  2. La geometría se codifica y decodifica sin perder más de ~1 m.
  3. La página trae las pestañas y datos válidos.
  4. Una corrida guardada se reconstruye desde su JSON con las mismas paradas.

    python -X utf8 tests\\test_reporte_rutas.py
"""
import json
import os
import re
import sys
import tempfile
sys.path.insert(0, ".")

import osmnx as ox

from src.config import CONFIG
from src import costos
from src.metrics import calculate_detailed_route_metrics
from src.demanda import calcular_demanda
from src.compactacion import compactar_esquinas
from src.vrp_problem import VRPSystem
from src import reporte_rutas as rr
from src.simulacion import simular_camion
from tests.grafo_sintetico import construir

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


def _ajustar(ruta, relleno, kg, cap_kg):
    """Misma secuencia de paradas; descarga cuando la siguiente no cabe."""
    nueva, carga = [], 0.0
    for n in (x for x in ruta if x != relleno):
        if carga + kg[n] > cap_kg + 1e-9 and carga > 0:
            nueva.append(relleno)
            carga = 0.0
        nueva.append(n)
        carga += kg[n]
    return nueva


# Plan de prueba: 8 camiones, cada uno con una porción de la ciudad; descargas al llenarse.
s = construir()
G, limite = s['G'], s['limite']
dem, st = calcular_demanda(G, limite, verbose=False)
_, kg, _ = compactar_esquinas(G, dem, st['mapa_punto'], verbose=False)
garaje = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
vrp = VRPSystem(G, list(kg), kg, garaje, relleno)
orden = sorted(kg, key=lambda n: (round(G.nodes[n]['y'], 3), G.nodes[n]['x']))
CONFIG['MAX_CAPACITY'] = 4.0          # fuerza varios viajes por camión
rutas = [_ajustar(orden[i::8], relleno, kg, CONFIG['MAX_CAPACITY'] * 1000) for i in range(8)]

print("\n1. Cifras por camión iguales a metrics.py")
dif_km = dif_h = dif_t = dif_sec = 0.0
for r in rutas:
    sim = simular_camion(vrp, r)
    tramos, paradas, viajes = sim['tramos'], sim['paradas'], sim['viajes']
    m = calculate_detailed_route_metrics(vrp, r)
    km = rr._cifras_camion(tramos)
    dif_km = max(dif_km, abs(km['total'] - m['total_distance']))
    dif_h = max(dif_h, abs(tramos[-1][5] - m['total_time']))
    dif_t = max(dif_t, abs(sum(p[1] for p in paradas) / 1000 - m['total_load']))
    dif_sec = max(dif_sec,
                  abs(km['salida'] + km['desde_relleno'] - m['dist_empty_to_zone']),
                  abs(km['recoleccion'] - m['dist_collecting']),
                  abs(km['al_relleno'] - m['dist_full_to_landfill']),
                  abs(km['regreso'] - m['dist_return_empty']))
check("km totales iguales", dif_km < 1e-9, f"dif. máx. {dif_km:.2e} km")
check("km por sección iguales", dif_sec < 1e-9, f"dif. máx. {dif_sec:.2e} km")
check("horas de jornada iguales", dif_h < 1e-9, f"dif. máx. {dif_h:.2e} h")
check("carga igual", dif_t < 1e-9, f"dif. máx. {dif_t:.2e} t")
viajes = [v for r in rutas for v in simular_camion(vrp, r)['viajes']]
check("hay varios viajes por camión y ninguno pasa de la capacidad",
      len(viajes) > len(rutas) and all(v['kg'] <= CONFIG['MAX_CAPACITY'] * 1000 + 1e-6 for v in viajes),
      f"{len(viajes)} viajes")
check("la suma de los viajes da los km del camión",
      all(abs(sum(v['km'] for v in simular_camion(vrp, r)['viajes']) + simular_camion(vrp, r)['tramos'][-1][4]
              - calculate_detailed_route_metrics(vrp, r)['total_distance']) < 1e-9 for r in rutas))

D = rr.datos_reporte(vrp, rutas, {'semilla': 0, 'desglose': None})
km_m = sum(calculate_detailed_route_metrics(vrp, r)['total_distance'] for r in rutas)
check("costo = desglose de costos.py", abs(D['desglose']['costo_usd'] - costos.desglose(km_m, 8)['costo_usd']) < 1e-6,
      f"{D['desglose']['costo_usd']:,.2f} USD")
check("basura total = demanda", abs(D['kg_total'] - sum(kg.values())) < 1e-6, f"{D['kg_total'] / 1000:,.2f} t")
check("cada parada aparece una vez", sum(len(c['paradas']) for c in D['camiones']) == len(kg))

print("\n2. Geometría")
cs = [(-79.0 + i * 1e-4, -2.9 + (i % 7) * 3e-4) for i in range(50)]
dec, x, y = [], 0, 0
enc = rr._codificar(cs, tol=0)
for i in range(0, len(enc), 2):
    x += enc[i]; y += enc[i + 1]; dec.append((x / 1e5, y / 1e5))
check("codificar y decodificar (sin simplificar) pierde menos de 1e-5 grados",
      len(dec) == len(cs) and max(max(abs(a - c), abs(b - d)) for (a, b), (c, d) in zip(dec, cs)) <= 0.6e-5)
c1 = D['camiones'][0]
check("cada camión tiene líneas de recolección y traslado",
      {rr.TIPOS[l[0]] for l in c1['lineas']} >= {'salida', 'recoleccion', 'al_relleno', 'regreso'})

print("\n3. Página")
D['limite'] = rr._limite_geojson()
H = rr.pagina(D)
check("tiene las cinco pestañas", all(f'id="t-{k}"' in H for k, _ in rr.PESTANAS))
m = re.search(r"const D = (\{.*?\});\n", H, re.S)
datos = json.loads(m.group(1)) if m else {}
check("datos del mapa en JSON válido", len(datos.get('camiones', [])) == 8)
check("modelo: función de aptitud con sus valores",
      f"{costos.costo_variable_km():.4f}" in H and f"{costos.costo_tripulacion_jornada():,.2f}" in H)
check("cada cita apunta a una fuente que existe",
      all(f'id="f-{k}"' in H for k in set(re.findall(r'href="#f-([a-z0-9_]+)"', H))))

check("las rutas se llaman «Ruta» (no «Camión»)",
      "Viajes de cada ruta" in H and "Horario de cada ruta" in H and "<b>Camión " not in H)
check("sin zona: el horario va en horas desde la salida", rr.desfase_h(D, c1) is None and "Ruta 1:" in H)
# Con zona: cada ruta llega a su primera parada al inicio del horario.
Dz = dict(D, zona_info={'zona': 3, 'dias': 'LMV', 'hora_inicio': 15, 'hora_fin': 19})
ok_h = all(abs(rr.tiempos_ruta(c, rr.desfase_h(Dz, c))[1][1] - 15.0) < 1e-9 for c in Dz['camiones'])
check("con zona: la recolección de cada ruta empieza a las 15:00", ok_h)
ts = rr.tiempos_ruta(c1, 0.0)
check("los tramos del horario son consecutivos y terminan con la jornada",
      all(abs(a[2] - b[1]) < 1e-9 for a, b in zip(ts, ts[1:])) and abs(ts[-1][2] - c1['horas']) < 1e-9
      and abs(rr.horas_recoleccion(c1) - simular_camion(vrp, rutas[0])['horas_recoleccion']) < 1e-3)
check("hora del día: pasada la medianoche se marca", rr._reloj(24.5) == "00:30 (+1)" and rr._reloj(15.25) == "15:15")
Hz = rr.pagina(Dz)
check("con zona: la tabla de viajes da horas del día", "ventana de recolección 15:00–19:00" in Hz and "15:00–" in Hz)
tmp_r = tempfile.mkdtemp()
Dz['corrida'] = dict(D['corrida'], zona=3, dia='primero', semilla=1)
rj = rr.exportar_rutas(Dz, os.path.join(tmp_r, "reporte_rutas_zona3_primero_seed1.html"))
with open(rj, encoding="utf-8") as f:
    RJ = json.load(f)
check("exporta las rutas para la portada (.rutas.json)",
      rj.endswith("reporte_rutas_zona3_primero_seed1.rutas.json") and len(RJ['rutas']) == 8 and RJ['con_hora']
      and all(r['l'] and abs(r['h'][0] - (15 - (c['primera_h'] - c['viajes'][0]['inicio_h']))) < 1e-3
              for r, c in zip(RJ['rutas'], Dz['camiones'])))
check("el .rutas.json trae lo que usa la verificación: viajes y salida-regreso = jornada",
      all(r['v'] == len(c['viajes']) and abs((r['h'][1] - r['h'][0]) - c['horas']) < 1e-3
          for r, c in zip(RJ['rutas'], Dz['camiones'])) and any(r['v'] > 1 for r in RJ['rutas']))
from src.simulacion import resumen_horas  # noqa: E402
rh = resumen_horas(vrp, rutas, hora_inicio=15)
check("resumen_horas (JSON de main.py) da la misma salida, regreso y viajes que el .rutas.json",
      len(rh['horario']) == len(RJ['rutas'])
      and all(abs(a - b) < 1e-3 for h, r in zip(rh['horario'], RJ['rutas']) for a, b in zip(h, r['h']))
      and rh['viajes'] == [r['v'] for r in RJ['rutas']] and 'horario' not in resumen_horas(vrp, rutas))

pista, estados, cargas = rr.pista_ruta(vrp, rutas[0])
sim0 = simular_camion(vrp, rutas[0])
check("animación: el tiempo de la pista avanza y termina con la jornada",
      all(b[2] >= a[2] - 1e-9 for a, b in zip(pista, pista[1:])) and abs(pista[-1][2] - sim0['horas']) < 1e-9
      and pista[0][:2] == tuple(D['garaje']))
subidas = sum(max(0.0, b[1] - a[1]) for a, b in zip([(0, 0.0)] + cargas, cargas))
check("animación: la carga sube en cada parada y se vacía en el relleno",
      cargas[-1][1] == 0.0 and abs(subidas - sim0['carga_t'] * 1000) < 1e-6
      and max(c[1] for c in cargas) <= CONFIG['MAX_CAPACITY'] * 1000 + 1e-6)
check("animación: estados en orden, de la salida al garaje",
      rr.ESTADOS[estados[0][1]] == 'salida' and rr.ESTADOS[estados[-1][1]] == 'fin'
      and sum(1 for _, e in estados if rr.ESTADOS[e] == 'descarga') == len(sim0['viajes']))
cod = rr.codificar_pista(pista)
check("animación: la pista codificada guarda segundos y 1e-5 grados",
      len(cod) == 3 * len(pista) and abs(sum(cod[2::3]) - round(sim0['horas'] * 3600)) <= 1)
check("la ficha de una ruta define sus horas antes de usarlas (sin error de JavaScript)",
      H.index("const hv = h =>") < H.index("const filasV ="))

print("\n4. Reconstruir una corrida guardada")
CONFIG['MAX_CAPACITY'] = 12.0
ruta_g = os.path.join(tempfile.mkdtemp(), "grafo_sintetico.graphml")
ox.save_graphml(construir()['G'], ruta_g)
CONFIG['GRAFO_ZONA_PATH'] = ruta_g
rutas12 = [_ajustar(orden[i::8], relleno, kg, 12000) for i in range(8)]
plan = {'semilla': 0, 'rutas': [[str(n) for n in r] for r in rutas12]}
vrp2, rutas2, mapa = rr.reconstruir(plan)
check("mismas rutas y paradas", [[str(n) for n in r] for r in rutas2] == plan['rutas'])
km2 = sum(calculate_detailed_route_metrics(vrp2, r)['total_distance'] for r in rutas2)
km1 = sum(calculate_detailed_route_metrics(vrp, r)['total_distance'] for r in rutas12)
check("mismos km que con la instancia original", abs(km1 - km2) < 1e-6, f"{km2:,.2f} km")
try:
    rr.reconstruir(dict(plan, rutas=plan['rutas'][1:]))
    avisa = False
except RuntimeError:
    avisa = True
check("avisa si el plan no tiene las mismas paradas", avisa)

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
