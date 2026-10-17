"""
tests/grafo_sintetico.py
=========================
Grafo de prueba en cuadrícula construido DENTRO del límite urbano real, con
atributos como los de OSMnx (x, y, length, name, oneway, tipo_nodo, parroquia),
calles de un sentido, puntos intermedios, una arista paralela, garaje, relleno,
un nodo de tránsito con un callejón, y establecimientos inventados.
Lo usan las pruebas que deben correr sin conexión y en segundos.
"""
import math
import random

import networkx as nx
import geopandas as gpd
from shapely.geometry import Point, box


def construir(semilla=1):
    random.seed(semilla)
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


    return dict(G=G, limite=limite, pois=pois, garaje=garaje, relleno=relleno,
                transito=transito, callejon=callejon, u0=u0, v0=v0, metros=metros)
