"""
tests/test_esquinas.py
=======================
Validación, sin conexión y en segundos, de la basura en las esquinas
(src/esquinas.py), la demanda con tasas con fuente y sin grandes generadores
(src/demanda.py, no_domiciliaria='fuentes') y la compactación sobre esquinas
(compactacion.compactar_esquinas). Detalle: docs/02_demanda.md y docs/03_compactacion.md.

    python -X utf8 tests\\test_esquinas.py
"""
import math
import os
import subprocess
import sys
import tempfile
import types

sys.path.insert(0, ".")

import networkx as nx
import geopandas as gpd
from shapely.geometry import Point

from src import parametros_demanda as P
from src.esquinas import construir_red, repartir_domiciliaria, ubicar_puntos
from src.demanda import calcular_demanda_poblacion, cargar_pois
from src.compactacion import compactar_esquinas, validar_cobertura

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


# ---------------------------------------------------------------------------
# Grafo armado a mano (coordenadas en metros alrededor de Cuenca)
# ---------------------------------------------------------------------------
LAT0, LON0 = -2.9, -79.0
KX = 1 / (111320 * math.cos(math.radians(LAT0)))
KY = 1 / 110540


def grafo(nodos, calles, tipo=None):
    """nodos: {id: (x_m, y_m)}; calles: [(u, v, nombre)] de doble sentido."""
    G = nx.MultiDiGraph(crs="EPSG:4326")
    for n, (x, y) in nodos.items():
        G.add_node(n, x=LON0 + x * KX, y=LAT0 + y * KY,
                   tipo_nodo=(tipo or {}).get(n, 'cliente'), parroquia='EL SAGRARIO')
    for u, v, nombre in calles:
        (x1, y1), (x2, y2) = nodos[u], nodos[v]
        L = math.hypot(x2 - x1, y2 - y1)
        G.add_edge(u, v, length=L, name=nombre, oneway=False)
        G.add_edge(v, u, length=L, name=nombre, oneway=False)
    return G


#        N1          N2
#        |           |
#   W -- A -p1--p2-- B -- E        A-B: 100 m con dos nodos de paso (30 / 40 / 30)
#        |           |   \
#        S1          S2   q1 -- q2  callejón desde B (20 + 20 m)
nodos = {'A': (0, 0), 'p1': (30, 0), 'p2': (70, 0), 'B': (100, 0),
         'W': (-50, 0), 'N1': (0, 50), 'S1': (0, -50),
         'E': (150, 0), 'N2': (100, 50), 'S2': (100, -50),
         'q1': (100 + 20 / math.sqrt(2), -20 / math.sqrt(2)),
         'q2': (100 + 40 / math.sqrt(2), -40 / math.sqrt(2))}
calles = [('A', 'p1', 'Larga'), ('p1', 'p2', 'Larga'), ('p2', 'B', 'Larga'),
          ('W', 'A', 'Oeste'), ('N1', 'A', 'Norte1'), ('S1', 'A', 'Sur1'),
          ('B', 'E', 'Este'), ('N2', 'B', 'Norte2'), ('S2', 'B', 'Sur2'),
          ('B', 'q1', 'Callejon'), ('q1', 'q2', 'Callejon')]
G1 = grafo(nodos, calles)

print("\n1. Clasificación de nodos y calles (grafo a mano)")
red = construir_red(G1)
cl = red['clase']
check("A y B son esquinas (3 o más vecinos)", cl['A'] == 'esquina' and cl['B'] == 'esquina')
check("p1, p2 y q1 son nodos de paso", all(cl[n] == 'paso' for n in ('p1', 'p2', 'q1')))
check("W, N1, ..., q2 son fines de calle",
      all(cl[n] == 'fin_calle' for n in ('W', 'N1', 'S1', 'E', 'N2', 'S2', 'q2')))
larga = next(c for c in red['calles'] if set(c['nodos']) >= {'A', 'p1', 'p2', 'B'})
check("la calle A-B es una sola cadena de 100 m con sus dos nodos de paso",
      abs(larga['largo'] - 100) < 1e-6 and larga['nodos'] in (['A', 'p1', 'p2', 'B'],
                                                             ['B', 'p2', 'p1', 'A']),
      f"{larga['nodos']}, {larga['largo']:.1f} m")
check("cada tramo de OSM pertenece a exactamente una calle",
      sum(len(c['tramos']) for c in red['calles']) == len(calles))
check("receptores = solo las esquinas", red['receptores'] == {'A', 'B'})

print("\n2. Reparto de la basura domiciliaria (1 kg por metro de calle)")
dom = repartir_domiciliaria(red, G1, lambda n: 1.0)
# A: tres calles de 50 m enteras + la mitad de A-B = 200; B: 150 + 50 + callejón 40 = 240.
check("A recibe sus tres calles sin salida y la mitad de A-B", abs(dom['A'] - 200) < 1e-6,
      f"{dom['A']:.2f} kg")
check("B recibe la otra mitad de A-B y todo el callejón", abs(dom['B'] - 240) < 1e-6,
      f"{dom['B']:.2f} kg")
check("la masa se conserva (440 m de calle = 440 kg)", abs(sum(dom.values()) - 440) < 1e-6)
check("los nodos de paso y los fines de calle no reciben basura",
      set(dom) == {'A', 'B'})
mp = red['mapa_punto']
check("cada punto queda atendido por la esquina más cercana a lo largo de la calle",
      mp['p1'] == 'A' and mp['p2'] == 'B' and mp['q1'] == 'B' and mp['q2'] == 'B'
      and mp['W'] == 'A', str({k: mp[k] for k in ('p1', 'p2', 'q2', 'W')}))

print("\n3. Establecimientos según su posición en la calle")
xy = lambda x, y: (LON0 + x * KX, LAT0 + y * KY)
u = ubicar_puntos(red, [xy(25, 5), xy(80, -4), xy(-30, 3), xy(115, -15)])
check("a 25 m de A sobre A-B: 75 % a A y 25 % a B",
      abs(u[0]['reparto'].get('A', 0) - 0.75) < 0.01 and abs(u[0]['reparto'].get('B', 0) - 0.25) < 0.01,
      str({k: round(v, 3) for k, v in u[0]['reparto'].items()}))
check("a 80 m de A: 20 % a A y 80 % a B",
      abs(u[1]['reparto'].get('B', 0) - 0.80) < 0.01, str({k: round(v, 3) for k, v in u[1]['reparto'].items()}))
check("en una calle sin salida: todo a su esquina", u[2]['reparto'] == {'A': 1.0})
check("en el callejón: todo a B", u[3]['reparto'] == {'B': 1.0})

print("\n4. Casos de borde")
# Ciclo de nodos de paso (rotonda aislada): se toma uno como esquina.
G2 = grafo({'r1': (0, 0), 'r2': (40, 0), 'r3': (20, 30)},
           [('r1', 'r2', 'R'), ('r2', 'r3', 'R'), ('r3', 'r1', 'R')])
red2 = construir_red(G2)
d2 = repartir_domiciliaria(red2, G2, lambda n: 1.0)
check("ciclo sin esquinas: un nodo pasa a esquina y recibe todo",
      red2['stats']['ciclos_sin_esquina'] == 1 and len(d2) == 1
      and abs(sum(d2.values()) - sum(c['largo'] for c in red2['calles'])) < 1e-6)
# Callejón que cuelga de un nodo de tránsito: queda como su propio punto (regla 3).
G3 = grafo({'T': (0, 0), 'C1': (60, 0), 'C2': (0, 60), 'C3': (-60, 0), 'k1': (0, -30), 'k2': (0, -60)},
           [('T', 'C1', 'a'), ('T', 'C2', 'b'), ('T', 'C3', 'c'), ('T', 'k1', 'd'), ('k1', 'k2', 'd')],
           tipo={'T': 'transito'})
red3 = construir_red(G3)
check("callejón colgado de un nodo de tránsito: su fondo queda como punto propio",
      red3['clase']['k2'] == 'punto_propio' and red3['mapa_punto']['k1'] == 'k2')
d3 = repartir_domiciliaria(red3, G3, lambda n: 1.0 if G3.nodes[n]['tipo_nodo'] == 'cliente' else 0.0)
check("la basura nunca va a un nodo que no es cliente", 'T' not in d3)

# ---------------------------------------------------------------------------
print("\n5. Modelo completo en el grafo sintético")
from tests.grafo_sintetico import construir
s = construir()
G, limite, pois = s['G'], s['limite'], s['pois']
dem, st = calcular_demanda_poblacion(G, limite, pois=pois, verbose=False)
pob_u = P.POBLACION_CANTON_2022 * P.PROPORCION_URBANA
check("domiciliaria total = población urbana x GPC",
      abs(st['total_domiciliario_kg'] - pob_u * P.GPC_URBANA_KG) < 1,
      f"{st['total_domiciliario_kg'] / 1000:.1f} t")
dem_p, st_p = calcular_demanda_poblacion(G, limite, pois=pois.iloc[-1:], ubicacion='puntos',
                                         verbose=False)
dem_e, st_e = calcular_demanda_poblacion(G, limite, pois=pois.iloc[-1:], verbose=False)
check("trasladar a esquinas conserva la masa del modelo por puntos",
      abs(sum(dem_p.values()) - sum(dem_e.values())) < 1,
      f"{sum(dem_p.values()):.1f} vs {sum(dem_e.values()):.1f} kg")
clase = st['red']['clase']
check("solo esquinas (o puntos propios) tienen basura",
      all(clase[n] in ('esquina', 'punto_propio') for n in dem))
clientes = [n for n, d in G.nodes(data=True) if d['tipo_nodo'] == 'cliente']
check("todo punto original queda asignado a una esquina con basura",
      set(st['mapa_punto']) == set(clientes) and all(st['mapa_punto'][c] in dem for c in clientes),
      f"{len(clientes)} puntos -> {len(dem)} esquinas")
check("mercados excluidos (servicio aparte de la EMAC)",
      st['grandes_generadores_excluidos'].get('mercado') == 2 and 'mercado' not in st['pois_por_tipo'])
esperado = 40 * P.TASAS_NO_DOMICILIARIAS['restaurante'] + 60 * P.TASAS_NO_DOMICILIARIAS['comercio']
check("no domiciliaria = 40 restaurantes x 6.79 + 60 comercios x 0.40",
      abs(st['total_no_domiciliario_kg'] - esperado) < 0.01, f"{esperado:.1f} kg")
check("cada establecimiento se reparte en fracciones que suman 1",
      all(abs(sum(p['reparto'].values()) - 1) < 1e-9 for p in st['pois_detalle'] if p['incluido']))
exc = [p for p in st['pois_detalle'] if not p['incluido']]
check("los excluidos no suman basura, pero se ubican junto a una esquina (para los mapas)",
      all(p['kg'] == 0 and abs(sum(p['reparto'].values()) - 1) < 1e-9 for p in exc) and len(exc) == 2)
check("cada establecimiento guarda su etiqueta de OSM",
      all(p['osm'] in ('amenity=marketplace', 'amenity=restaurant', 'shop=convenience')
          for p in st['pois_detalle']))
from src.demanda import clasificar_poi_fuentes, clasificar_poi, etiqueta_osm
check("farmacia (amenity=pharmacy) cuenta como comercio; en el modo heredado se descarta",
      clasificar_poi_fuentes({'amenity': 'pharmacy'}, 0) == 'comercio'
      and clasificar_poi({'amenity': 'pharmacy'}, 0) is None
      and etiqueta_osm({'amenity': 'pharmacy', 'shop': None}) == 'amenity=pharmacy')
check("cada tasa es kg / locales de Puno 2013, redondeada a 2 decimales",
      all(round(P.PUNO_2013[t]['kg_dia'] / P.PUNO_2013[t]['locales'], 2) == P.TASAS_NO_DOMICILIARIAS[t]
          for t in P.TASAS_NO_DOMICILIARIAS),
      ", ".join(f"{t} {P.PUNO_2013[t]['kg_dia'] / P.PUNO_2013[t]['locales']:.3f}" for t in P.TASAS_NO_DOMICILIARIAS))
deq, steq = calcular_demanda_poblacion(G, limite, pois=pois, reparto='equitativo', verbose=False)
from collections import defaultdict as _dd
tm, te, vals = _dd(float), _dd(float), _dd(set)
for n in dem:
    pq = G.nodes[n]['parroquia']; tm[pq] += dem[n]; te[pq] += deq[n]; vals[pq].add(deq[n])
pob_eq = {q: v['poblacion'] for q, v in steq['equitativo_por_parroquia'].items()}
B_tot, P_tot = sum(dem.values()), sum(pob_eq.values())
check("equitativo: mismas esquinas, mismo total de la ciudad y B_p = B × P_p / P_u",
      set(deq) == set(dem) and abs(sum(deq.values()) - B_tot) < 0.01 * len(dem)
      and all(abs(te[q] - B_tot * pob_eq[q] / P_tot) < 0.01 * len(dem) for q in te))
check("equitativo: todas las esquinas de una parroquia reciben lo mismo (B_p / Q_p)",
      all(len(v) == 1 for v in vals.values())
      and all(abs(steq['equitativo_por_parroquia'][q]['kg_esquina'] - next(iter(vals[q]))) < 0.001 for q in vals))
try:
    calcular_demanda_poblacion(G, limite, pois=pois, ubicacion='puntos', reparto='equitativo', verbose=False)
    ok_err = False
except ValueError:
    ok_err = True
check("equitativo requiere la basura en esquinas", ok_err)
dem2, st2 = calcular_demanda_poblacion(G, limite, pois=pois, dias_acumulados=2.0, verbose=False)
check("dos días acumulados duplican todo (ya no hay grandes generadores con servicio diario)",
      abs(st2['total_kg'] - 2 * st['total_kg']) < 2)

print("\n6. El modo anterior reproduce la demanda de la versión c8e3af4")
try:
    viejo = subprocess.run(["git", "show", "c8e3af4:src/demanda.py"], capture_output=True,
                           text=True, check=True, encoding="utf-8").stdout
    mod = types.ModuleType("demanda_c8e3af4")
    exec(compile(viejo, "demanda_c8e3af4.py", "exec"), mod.__dict__)
    d_old, s_old = mod.calcular_demanda_poblacion(G, limite, pois=pois, verbose=False)
    d_new, s_new = calcular_demanda_poblacion(G, limite, pois=pois, ubicacion='puntos',
                                              no_domiciliaria='heredada', verbose=False)
    dif = max(abs(d_old[n] - d_new.get(n, -1)) for n in d_old)
    check("ubicacion='puntos', no_domiciliaria='heredada' = versión c8e3af4, nodo por nodo",
          set(d_old) == set(d_new) and dif < 1e-9, f"diferencia máx {dif:.3g} kg")
except Exception as e:
    print(f"  (omitida: no se pudo leer la versión c8e3af4 con git: {e})")

print("\n7. Compactación sobre esquinas")
# Dos esquinas de la misma calle a 50 m (ambos sentidos) se fusionan; a 100 m no.
nod = {'A': (0, 0), 'B': (50, 0), 'C': (150, 0),
       'a1': (0, 40), 'a2': (0, -40), 'b1': (50, 40), 'b2': (50, -40), 'c1': (150, 40), 'c2': (150, -40)}
cal = [('A', 'B', 'Principal'), ('B', 'C', 'Principal'),
       ('a1', 'A', 'x'), ('A', 'a2', 'x'), ('b1', 'B', 'y'), ('B', 'b2', 'y'),
       ('c1', 'C', 'z'), ('C', 'c2', 'z')]
G4 = grafo(nod, cal)
red4 = construir_red(G4)
d4 = repartir_domiciliaria(red4, G4, lambda n: 1.0)
cf, dc, mapa = compactar_esquinas(G4, d4, red4['mapa_punto'], verbose=False)
check("A y B (50 m, misma calle) se fusionan; C (100 m) no",
      len(cf) == 2 and mapa['A'] == mapa['B'] and mapa['C'] != mapa['A'])
check("la fusión conserva el total", abs(sum(dc.values()) - sum(d4.values())) < 1e-6)
cf0, dc0, mapa0 = compactar_esquinas(G4, d4, red4['mapa_punto'], umbral_lateral_m=0, verbose=False)
check("con umbral 0 (--fusion-m 0) cada esquina es su propio cliente",
      len(cf0) == len(d4) and all(mapa0[e] == e for e in d4))
check("el mapa va de cada punto original a su cliente final (pasando por su esquina)",
      mapa['a1'] == mapa['A'] and mapa['c2'] == 'C' and len(mapa) == len(nod))
cf5, dc5, mapa5 = compactar_esquinas(G, dem, st['mapa_punto'], verbose=False)
check("validar_cobertura acepta una solución que visita todos los clientes finales",
      validar_cobertura([cf5], mapa5, G)[0])

print("\n8. Establecimientos guardados en un archivo")
ruta = os.path.join(tempfile.mkdtemp(), "pois.geojson")
import src.demanda as demanda_mod
original = demanda_mod.descargar_pois
demanda_mod.descargar_pois = lambda lim: pois
try:
    p1 = cargar_pois(limite, ruta, verbose=False)
    demanda_mod.descargar_pois = lambda lim: (_ for _ in ()).throw(RuntimeError("no debía descargar"))
    p2 = cargar_pois(limite, ruta, verbose=False)
finally:
    demanda_mod.descargar_pois = original
dA, _ = calcular_demanda_poblacion(G, limite, pois=pois, verbose=False)
dB, _ = calcular_demanda_poblacion(G, limite, pois=p2, verbose=False)
check("la segunda vez se lee del archivo, sin descargar", len(p2) == len(pois))
check("misma demanda con los establecimientos leídos del archivo",
      set(dA) == set(dB) and max(abs(dA[n] - dB[n]) for n in dA) < 1e-6)

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
