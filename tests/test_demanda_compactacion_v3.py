"""
tests/test_demanda_compactacion_v3.py
======================================
Validación, SIN conexión a internet y en segundos, de:
  - src/demanda.py               (modelo de demanda por población)
  - src/compactacion.py v3       (búsqueda acotada, destino válido, entrega dividida)
  - src/vrp_problem.py           (aristas paralelas: se usa la más corta)

Usa un grafo sintético en cuadrícula construido DENTRO del límite urbano real
(data/limite_urbano_oficial.json), con atributos como los de OSMnx, y
establecimientos inventados. Cada prueba compara contra un cálculo independiente.

    python tests\\test_demanda_compactacion_v3.py
"""

import sys
import math
import random

sys.path.append(".")

import networkx as nx
import geopandas as gpd
from shapely.geometry import Point, box

from src import parametros_demanda as P
from src.demanda import calcular_demanda_poblacion, longitud_cubierta
from src.compactacion import (compactar, identificar_callejones, nombres_calles,
                              dividir_demandas_grandes, validar_cobertura)
from src.vrp_problem import VRPSystem

random.seed(1)
OK = []


def check(nombre, cond, detalle=""):
    OK.append(cond)
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


# ---------------------------------------------------------------------------
# Grafo sintético dentro del límite real
# ---------------------------------------------------------------------------
limite = gpd.read_file("data/limite_urbano_oficial.json").to_crs("EPSG:4326")
minx, miny, maxx, maxy = limite.total_bounds
paso = 0.0012                        # ~130 m: cuadrícula de manzanas
nx_, ny_ = int((maxx - minx) / paso), int((maxy - miny) / paso)
G = nx.MultiDiGraph(crs="EPSG:4326")
pts = {}
for i in range(nx_):
    for j in range(ny_):
        pts[(i, j)] = (minx + i * paso, miny + j * paso)
gpts = gpd.GeoDataFrame({'k': list(pts)}, geometry=[Point(*v) for v in pts.values()],
                        crs="EPSG:4326")
dentro = gpd.sjoin(gpts, limite[['parroquia', 'geometry']], predicate='within')
dentro = dentro[~dentro.index.duplicated()]
nid = {}
for k, parr in zip(dentro['k'], dentro['parroquia']):
    n = 1000 + len(nid)
    nid[k] = n
    G.add_node(n, x=pts[k][0], y=pts[k][1], tipo_nodo='cliente', parroquia=parr)


def metros(a, b):
    (x1, y1), (x2, y2) = (G.nodes[a]['x'], G.nodes[a]['y']), (G.nodes[b]['x'], G.nodes[b]['y'])
    return math.hypot((x2 - x1) * 111320 * math.cos(math.radians(y1)), (y2 - y1) * 110540)


for (i, j), n in nid.items():
    for di, dj, calle in [(1, 0, f"Calle {j}"), (0, 1, f"Avenida {i}")]:
        m = nid.get((i + di, j + dj))
        if m is None:
            continue
        L = metros(n, m)
        un_sentido = (j % 4 == 0 and di == 1)          # algunas calles de un sentido
        G.add_edge(n, m, length=L, name=calle, oneway=un_sentido)
        if not un_sentido:
            G.add_edge(m, n, length=L, name=calle, oneway=False)

G.remove_nodes_from([n for n in list(G.nodes) if G.degree(n) == 0])

# Puntos intermedios a 40 m dentro de algunas cuadras (para la regla "misma calle").
extra = 0
for (u, v, d) in list(G.edges(data=True)):
    if d['name'].startswith("Calle") and random.random() < 0.15 and G.has_edge(v, u):
        w = 900000 + extra
        extra += 1
        G.add_node(w, x=(G.nodes[u]['x'] + G.nodes[v]['x']) / 2,
                   y=(G.nodes[u]['y'] + G.nodes[v]['y']) / 2,
                   tipo_nodo='cliente', parroquia=G.nodes[u]['parroquia'])
        L = d['length']
        G.remove_edges_from([(u, v), (v, u)])
        for a, b in [(u, w), (w, v), (v, w), (w, u)]:
            G.add_edge(a, b, length=L / 2, name=d['name'], oneway=False)

# Arista paralela más larga (como en OSM: dos vías entre los mismos nodos).
u0, v0, d0 = next((u, v, d) for u, v, d in G.edges(data=True) if G.has_edge(v, u))
G.add_edge(u0, v0, length=d0['length'] * 3, name="Paralela", oneway=False)

# Garaje, relleno y un nodo de tránsito con un callejón colgando de él.
clientes0 = [n for n in nid.values() if n in G]
garaje, relleno, transito, callejon = clientes0[0], 1, 2, 3
G.nodes[garaje]['tipo_nodo'] = 'estacion'
G.add_node(relleno, x=G.nodes[garaje]['x'] + 0.05, y=G.nodes[garaje]['y'] - 0.08,
           tipo_nodo='relleno', parroquia='')
G.add_node(transito, x=G.nodes[garaje]['x'] + 0.02, y=G.nodes[garaje]['y'] - 0.03,
           tipo_nodo='transito', parroquia='')
G.add_node(callejon, x=G.nodes[transito]['x'] + 0.0005, y=G.nodes[transito]['y'],
           tipo_nodo='cliente', parroquia=G.nodes[clientes0[1]]['parroquia'])
for a, b, L in [(garaje, transito, 4000), (transito, relleno, 6000), (transito, callejon, 50)]:
    G.add_edge(a, b, length=L, name="Corredor", oneway=False)
    G.add_edge(b, a, length=L, name="Corredor", oneway=False)

print(f"Grafo sintético: {G.number_of_nodes()} nodos, {G.number_of_edges()} aristas, "
      f"{len(set(nx.get_node_attributes(G, 'parroquia').values()) - {''})} parroquias")

# Establecimientos inventados: 2 mercados (uno grande, uno chico), restaurantes, tiendas.
c_ref = [n for n, d in G.nodes(data=True) if d['tipo_nodo'] == 'cliente']
def punto(n):
    return Point(G.nodes[n]['x'], G.nodes[n]['y'])
filas, geoms = [], []
xg, yg = G.nodes[c_ref[50]]['x'], G.nodes[c_ref[50]]['y']
filas.append({'amenity': 'marketplace'}); geoms.append(box(xg, yg, xg + 0.0006, yg + 0.0006))  # ~4,400 m2
filas.append({'amenity': 'marketplace'}); geoms.append(punto(c_ref[80]))
for n in random.sample(c_ref, 40):
    filas.append({'amenity': 'restaurant'}); geoms.append(punto(n))
for n in random.sample(c_ref, 60):
    filas.append({'shop': 'convenience'}); geoms.append(punto(n))
filas.append({'amenity': 'parking'}); geoms.append(punto(c_ref[5]))          # sin tipo
pois = gpd.GeoDataFrame(filas, geometry=geoms, crs="EPSG:4326")

# ---------------------------------------------------------------------------
print("\n1. Demanda por población")
dem, st = calcular_demanda_poblacion(G, limite, pois=pois, verbose=False)
check("ninguna demanda <= 0", min(dem.values()) > 0, f"mín {min(dem.values()):.3f} kg")
pob_u = P.POBLACION_CANTON_2022 * P.PROPORCION_URBANA
check("domiciliaria = población urbana x GPC",
      abs(st['total_domiciliario_kg'] - pob_u * P.GPC_URBANA_KG) < 1,
      f"{st['total_domiciliario_kg'] / 1000:.1f} t")
esperado_nd = (P.PESOS_NO_DOMICILIARIOS['mercado_grande'] + P.PESOS_NO_DOMICILIARIOS['mercado_pequeno']
               + 40 * P.PESOS_NO_DOMICILIARIOS['restaurante'] + 60 * P.PESOS_NO_DOMICILIARIOS['comercio'])
check("no domiciliaria (modo tasas) = suma de tasas",
      abs(st['total_no_domiciliario_kg'] - esperado_nd) < 0.01, f"{esperado_nd:.1f} kg")
check("mercado de polígono grande -> 'mercado_grande', punto -> 'mercado_pequeno'",
      st['pois_por_tipo'].get('mercado_grande') == 1 and st['pois_por_tipo'].get('mercado_pequeno') == 1)
check("establecimiento sin tipo descartado", st['pois_descartados'] == 1)
check("total = domiciliaria + no domiciliaria",
      abs(sum(dem.values()) - st['total_domiciliario_kg'] - st['total_no_domiciliario_kg']) < 1)
por_parr = {}
for n, kg in dem.items():
    por_parr[G.nodes[n]['parroquia']] = por_parr.get(G.nodes[n]['parroquia'], 0) + kg
# Sin establecimientos, cada parroquia debe recibir población x GPC exactamente.
dem_sin, st_sin = calcular_demanda_poblacion(G, limite, pois=pois.iloc[-1:], verbose=False)
err = max(abs(sum(kg for n, kg in dem_sin.items() if G.nodes[n]['parroquia'] == p)
              - st_sin['poblacion_por_parroquia'][p] * P.GPC_URBANA_KG)
          for p in st_sin['poblacion_por_parroquia'] if p in por_parr)
check("cada parroquia recibe su población x GPC (salvo redondeo a gramos por nodo)", err < 1.0, f"error máx {err:.4f} kg")
L = longitud_cubierta(G, list(dem))
ref = 0.0
pares = {}
for u, v, d in G.edges(data=True):
    k = tuple(sorted((u, v), key=str))
    pares[k] = min(d['length'], pares.get(k, math.inf))
for (u, v), Lk in pares.items():
    ref += Lk / 2 * ((u in dem) + (v in dem))
check("longitud cubierta: ida y vuelta contadas una vez, paralela más corta",
      abs(sum(L.values()) - ref) < 1e-6, f"{sum(L.values()) / 1000:.1f} km")
dem2, st2 = calcular_demanda_poblacion(G, limite, pois=pois, dias_acumulados=2.0, verbose=False)
gg = st['total_grandes_generadores_kg']
check("dos días acumulados duplican todo salvo los grandes generadores (servicio diario)",
      abs(st2['total_kg'] - (2 * (st['total_kg'] - gg) + gg)) < 1 and gg > 0,
      f"grandes generadores {gg:.0f} kg")
dem_r, st_r = calcular_demanda_poblacion(G, limite, pois=pois, modo_no_domiciliario='residual',
                                         verbose=False)
check("modo residual: total = 475 t - rural",
      abs(st_r['total_kg'] - (P.RECOLECCION_EMAC_T_DIA * 1000 - st_r['total_rural_descontado_kg'])) < 1,
      f"{st_r['total_kg'] / 1000:.1f} t")

# ---------------------------------------------------------------------------
print("\n2. Compactación v3")
clientes = list(dem)
lad_ref = {}
# Referencia independiente: regla 2 de la v2 con Dijkstra completo por par.
calles = {}
for c in clientes:
    for nm in nombres_calles(G, c):
        calles.setdefault(nm, []).append(c)
cj, _ = identificar_callejones(G, clientes, [garaje], [relleno], exigir_destino_cliente=False)
pares_ref = set()
for nm, miembros in calles.items():
    miembros = [m for m in miembros if m not in cj]
    for i, a in enumerate(miembros):
        for b in miembros[i + 1:]:
            if metros(a, b) > 100:      # la distancia por red nunca es menor que la recta
                continue
            try:
                ok = (nx.shortest_path_length(G, a, b, weight='length') <= 80 and
                      nx.shortest_path_length(G, b, a, weight='length') <= 80)
            except nx.NetworkXNoPath:
                ok = False
            if ok:
                pares_ref.add((a, b))
uf = {c: c for c in clientes if c not in cj}
def f(x):
    while uf[x] != x:
        x = uf[x]
    return x
for a, b in pares_ref:
    ra, rb = f(a), f(b)
    if ra != rb:
        uf[min(ra, rb)] = max(ra, rb)
grupos_ref = {c: f(c) for c in uf}
cf2, dc2, mapa2 = compactar(G, dem, exigir_destino_cliente=False, devolver_mapa=True, verbose=False)
grupos_v3 = {c: mapa2[c] for c in uf}
check("búsqueda acotada da los mismos grupos que Dijkstra completo por par",
      grupos_v3 == grupos_ref, f"{len(pares_ref)} pares a <= 80 m")
check("compactación conserva el total de basura", abs(sum(dc2.values()) - sum(dem.values())) < 0.1)
check("v2: el callejón colgado del nodo de tránsito se fusiona en él (defecto)",
      mapa2[callejon] == transito)
cf3, dc3, mapa3 = compactar(G, dem, devolver_mapa=True, verbose=False)
check("v3: ese callejón queda como su propio punto", mapa3[callejon] == callejon)
check("v3: todo representante es un punto de recolección",
      all(G.nodes[p]['tipo_nodo'] == 'cliente' for p in dc3))
cf4, _ = compactar(G, dem, solo_un_sentido=True, verbose=False)
check("variante 'solo un sentido' compacta menos", len(cf4) > len(cf3), f"{len(cf3)} vs {len(cf4)}")

# ---------------------------------------------------------------------------
print("\n3. Entrega dividida y matriz de distancias")
grande = cf3[10]
dc3[grande] = 30_000.0
cfv, dcv = dividir_demandas_grandes(G, cf3, dc3, 12_000, verbose=False)
virt = [n for n in cfv if G.nodes[n].get('virtual_de') == grande]
check("30 t con capacidad 12 t -> 3 clientes de 10 t",
      len(virt) == 2 and all(abs(dcv[n] - 10_000) < 1e-6 for n in virt + [grande]))
check("la división conserva el total", abs(sum(dcv.values()) - sum(dc3.values())) < 0.01)
vrp = VRPSystem(G, cfv, dcv, garaje, relleno)
check("distancia a un cliente virtual = distancia a su nodo real",
      abs(vrp.get_dist_km(garaje, virt[0]) - vrp.get_dist_km(garaje, grande)) < 1e-9)
otro = cfv[200]
camino = vrp.get_path(garaje, otro)
check("ningún cliente virtual aparece como nodo intermedio de un camino",
      not any(G.nodes[n].get('virtual_de') for n in camino[1:-1]))
d_nx = nx.shortest_path_length(G, u0, v0, weight='length') / 1000
check("arista paralela: se usa la más corta (antes se sumaban)",
      abs(vrp.get_dist_km(u0, v0) - d_nx) < 1e-9 if u0 in vrp._interest_pos else True,
      f"{vrp.n_aristas_paralelas} paralelas")
muestra = random.sample(cfv[:300], 15)
err = max(abs(vrp.get_dist_km(a, b) - nx.shortest_path_length(G, a, b, weight='length') / 1000)
          for a in muestra for b in muestra)
check("matriz scipy = networkx en una muestra", err < 1e-9, f"error máx {err:.2e} km")
ok, falt = validar_cobertura([cfv], mapa3, G)
check("validar_cobertura: solución completa", ok)
ok2, falt2 = validar_cobertura([[n for n in cfv if n != grande and n not in virt]], mapa3, G)
check("validar_cobertura detecta un punto no visitado", not ok2 and len(falt2) >= 1)

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
