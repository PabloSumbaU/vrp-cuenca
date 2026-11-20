"""
tests/test_demanda.py
======================
Validación, sin conexión y en segundos, de las esquinas (src/esquinas.py), la
demanda con reparto equitativo (src/demanda.py) y la fusión de esquinas
(compactacion.compactar_esquinas). Detalle: docs/02_demanda.md y
docs/03_compactacion.md.

    python -X utf8 tests\\test_demanda.py
"""
import math
import subprocess
import sys
import types
from collections import defaultdict
from unittest import mock

sys.path.insert(0, ".")

import networkx as nx
import geopandas as gpd
from shapely.geometry import Point

import src
from src import parametros_demanda as P
from src.esquinas import construir_red
from src.demanda import calcular_demanda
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

mp = red['mapa_punto']
check("cada punto queda atendido por la esquina más cercana a lo largo de la calle",
      mp['p1'] == 'A' and mp['p2'] == 'B' and mp['q1'] == 'B' and mp['q2'] == 'B'
      and mp['W'] == 'A', str({k: mp[k] for k in ('p1', 'p2', 'q2', 'W')}))

print("\n2. Casos de borde")
# Ciclo de nodos de paso (rotonda aislada): se toma uno como esquina.
G2 = grafo({'r1': (0, 0), 'r2': (40, 0), 'r3': (20, 30)},
           [('r1', 'r2', 'R'), ('r2', 'r3', 'R'), ('r3', 'r1', 'R')])
red2 = construir_red(G2)
check("ciclo sin esquinas: un nodo pasa a esquina y atiende a los demás",
      red2['stats']['ciclos_sin_esquina'] == 1 and len(red2['receptores']) == 1
      and set(red2['mapa_punto'].values()) == red2['receptores'])
# Callejón que cuelga de un nodo de tránsito: queda como su propio punto (regla 3).
G3 = grafo({'T': (0, 0), 'C1': (60, 0), 'C2': (0, 60), 'C3': (-60, 0), 'k1': (0, -30), 'k2': (0, -60)},
           [('T', 'C1', 'a'), ('T', 'C2', 'b'), ('T', 'C3', 'c'), ('T', 'k1', 'd'), ('k1', 'k2', 'd')],
           tipo={'T': 'transito'})
red3 = construir_red(G3)
check("callejón colgado de un nodo de tránsito: su fondo queda como punto propio",
      red3['clase']['k2'] == 'punto_propio' and red3['mapa_punto']['k1'] == 'k2')
check("un nodo que no es cliente nunca recibe basura", 'T' not in red3['receptores'])

# ---------------------------------------------------------------------------
print("\n3. Reparto equitativo en el grafo sintético")
from tests.grafo_sintetico import construir
s = construir()
G, limite = s['G'], s['limite']
dem, st = calcular_demanda(G, limite, verbose=False)
pob_u = P.POBLACION_CANTON_2022 * P.PROPORCION_URBANA
check("total = población urbana x GPC (596,101 x 0.6064 x 0.566)",
      abs(st['total_kg'] - pob_u * P.GPC_URBANA_KG) < 0.001 * len(dem),
      f"{st['total_kg'] / 1000:.2f} t")
tot_p, vals = defaultdict(float), defaultdict(set)
for n, kg in dem.items():
    q = G.nodes[n]['parroquia']
    tot_p[q] += kg
    vals[q].add(kg)
pp = st['por_parroquia']
check("cada parroquia recibe su población x GPC (B_p = P_p x GPC)",
      all(abs(tot_p[q] - pp[q]['poblacion'] * P.GPC_URBANA_KG) < 0.001 * pp[q]['esquinas'] for q in pp))
check("todas las esquinas de una parroquia reciben lo mismo (B_p / Q_p)",
      all(len(v) == 1 for v in vals.values())
      and all(abs(pp[q]['kg_esquina'] - next(iter(vals[q]))) < 0.001 for q in vals))
check("Q_p cuenta las esquinas de la parroquia", sum(v['esquinas'] for v in pp.values()) == len(dem))
clase = st['red']['clase']
check("solo esquinas (o puntos propios) tienen basura",
      all(clase[n] in ('esquina', 'punto_propio') for n in dem))
clientes = [n for n, d in G.nodes(data=True) if d['tipo_nodo'] == 'cliente']
check("todo punto original queda asignado a una esquina con basura",
      set(st['mapa_punto']) == set(clientes) and all(st['mapa_punto'][c] in dem for c in clientes),
      f"{len(clientes)} puntos -> {len(dem)} esquinas")
for dias in (2.0, 3.0):
    d_n, s_n = calcular_demanda(G, limite, dias_acumulados=dias, verbose=False)
    check(f"{dias:g} días acumulados multiplican la basura de cada esquina por {dias:g}",
          set(d_n) == set(dem) and max(abs(d_n[n] - dias * dem[n]) for n in dem) < 0.002)
try:
    calcular_demanda(G, limite, dias_acumulados=0, verbose=False)
    ok_err = False
except ValueError:
    ok_err = True
check("días acumulados no positivos se rechazan", ok_err)

print("\n4. Igual al reparto equitativo anterior (commit 05d9cba), escalado a la GPC nueva")


def modulo_git(rev, ruta, nombre):
    codigo = subprocess.run(["git", "show", f"{rev}:{ruta}"], capture_output=True,
                            text=True, check=True, encoding="utf-8").stdout
    mod = types.ModuleType(nombre)
    mod.__dict__['__name__'] = nombre
    return mod, codigo


try:
    REV = "05d9cba"
    P_old, c_p = modulo_git(REV, "src/parametros_demanda.py", "src.parametros_demanda")
    E_old, c_e = modulo_git(REV, "src/esquinas.py", "src.esquinas")
    D_old, c_d = modulo_git(REV, "src/demanda.py", "demanda_anterior")
    exec(compile(c_p, "parametros_anterior.py", "exec"), P_old.__dict__)
    exec(compile(c_e, "esquinas_anterior.py", "exec"), E_old.__dict__)
    with mock.patch.dict(sys.modules, {'src.parametros_demanda': P_old, 'src.esquinas': E_old}), \
            mock.patch.object(src, 'parametros_demanda', P_old, create=True), \
            mock.patch.object(src, 'esquinas', E_old, create=True):
        exec(compile(c_d, "demanda_anterior.py", "exec"), D_old.__dict__)
        # Un establecimiento sin tipo: la versión anterior exige al menos uno, y así su
        # total es solo la basura domiciliaria (P_u x 0.576).
        sin_tipo = gpd.GeoDataFrame([{'amenity': 'parking'}],
                                    geometry=[Point(G.nodes[clientes[0]]['x'], G.nodes[clientes[0]]['y'])],
                                    crs="EPSG:4326")
        d_old, _ = D_old.calcular_demanda_poblacion(G, limite, pois=sin_tipo, reparto='equitativo',
                                                    verbose=False)
    f = P.GPC_URBANA_KG / P_old.GPC_URBANA_KG
    dif = max(abs(dem[n] - d_old[n] * f) for n in dem)
    check("mismas esquinas y misma basura por esquina (x 0.566 / 0.576)",
          set(d_old) == set(dem) and dif < 0.002, f"diferencia máx {dif:.4f} kg")
except subprocess.CalledProcessError as e:
    print(f"  (omitida: no se pudo leer el commit con git: {e})")

print("\n5. Fusión de esquinas")
# Dos esquinas de la misma calle a 50 m (ambos sentidos) se fusionan; a 100 m no.
nod = {'A': (0, 0), 'B': (50, 0), 'C': (150, 0),
       'a1': (0, 40), 'a2': (0, -40), 'b1': (50, 40), 'b2': (50, -40), 'c1': (150, 40), 'c2': (150, -40)}
cal = [('A', 'B', 'Principal'), ('B', 'C', 'Principal'),
       ('a1', 'A', 'x'), ('A', 'a2', 'x'), ('b1', 'B', 'y'), ('B', 'b2', 'y'),
       ('c1', 'C', 'z'), ('C', 'c2', 'z')]
G4 = grafo(nod, cal)
red4 = construir_red(G4)
d4 = {e: 1.0 for e in red4['receptores']}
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

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
