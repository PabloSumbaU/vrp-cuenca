"""
src/pipeline_demanda.py
========================
Asigna una demanda de basura (kg/día) a cada nodo-cliente, repartiendo
proporcionalmente una meta total según el tipo de establecimiento (POI) más cercano.

correcciones:
  1. Área de búsqueda de POIs = el polígono real de la zona urbana, no un convex hull.
  2. nearest_nodes vectorizado (una sola llamada para todos los POIs).
  3. La categoría 'mercado_pequeno' queda señalada como pendiente de resolver
     (no se usa en la clasificación actual, igual que en el original).
"""

import json
from collections import defaultdict

import numpy as np
import pandas as pd
import osmnx as ox
import geopandas as gpd
from shapely.geometry import shape

PESOS_RESIDUO = {
    'hogar_urbano': 1.0, 'bar': 4.06, 'restaurant': 8.50, 'hotel': 5.69,
    'escuela': 37.09, 'universidad': 111.19,
    'mercado_pequeno': 1149.25, 'mercado_grande': 7208.96, 'otros': 1.0,
}

TAGS_POI = {
    'amenity': ['restaurant', 'cafe', 'fast_food', 'bar', 'pub', 'marketplace', 'school'],
    'shop': True,
    'tourism': ['hotel', 'hostel'],
    'building': ['apartments', 'retail', 'commercial'],
}

MARGEN_BUSQUEDA_GRADOS = 0.002  # ~220 m de margen alrededor del polígono real


def _cargar_poligono(polygon_path):
    with open(polygon_path, "r", encoding="utf-8") as f:
        gj = json.load(f)
    if gj.get("type") == "FeatureCollection":
        gdf = gpd.GeoDataFrame.from_features(gj["features"], crs="EPSG:4326")
    elif gj.get("type") == "Feature":
        gdf = gpd.GeoDataFrame.from_features([gj], crs="EPSG:4326")
    else:
        gdf = gpd.GeoDataFrame(geometry=[shape(gj)], crs="EPSG:4326")
    return gdf.geometry.union_all() if hasattr(gdf.geometry, "union_all") else gdf.geometry.unary_union


def _clasificar_poi(row):
    """Determina a qué categoría de PESOS_RESIDUO pertenece un POI. Devuelve (tipo, peso_extra)."""
    amenity = row.get('amenity', '')
    tourism = row.get('tourism', '')
    building = row.get('building', '')
    shop = row.get('shop', '')

    if tourism in ['hotel', 'hostel']:
        return 'hotel', None
    if amenity in ['restaurant', 'fast_food', 'cafe']:
        return 'restaurant', None
    if amenity in ['bar', 'pub']:
        return 'bar', None
    if amenity == 'university':
        return 'universidad', None
    if amenity in ['school', 'college']:
        return 'escuela', None
    if amenity == 'marketplace':
        # NOTA (pendiente de decisión del equipo, ver docs/03_demanda.md):
        # todo marketplace se clasifica como mercado_grande. 'mercado_pequeno'
        # existe en PESOS_RESIDUO pero nunca se asigna -- igual que en el original.
        return 'mercado_grande', None
    if building == 'apartments':
        return None, 8.0 * PESOS_RESIDUO['hogar_urbano']  # caso especial, peso directo
    if building in ['house', 'residential']:
        return 'hogar_urbano', None
    if shop and not pd.isna(shop):
        return 'otros', None
    return 'otros', None


def calcular_demanda(grafo_zona_path, polygon_path, total_basura_ton, seed=40):
    """
    Carga el grafo de zona (salida del paso 1), descarga POIs dentro del polígono real
    de la zona urbana, y calcula la demanda (kg/día) de cada nodo-cliente.

    Retorna (G, dict_demandas, stats) -- el grafo con 'demanda_kg' agregado a cada
    nodo-cliente, el diccionario nodo->kg, y un dict de estadísticas para loguear.
    """
    np.random.seed(seed)

    print(f"Cargando grafo de zona: {grafo_zona_path}")
    G = ox.load_graphml(grafo_zona_path)
    if str(G.graph.get("crs", "")).upper() != "EPSG:4326":
        print("  Grafo no estaba en WGS84 -- reproyectando (ver docs/03_demanda.md)...")
        G = ox.project_graph(G, to_crs="epsg:4326")

    nodos_clientes = [n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'cliente']
    print(f"  Clientes a procesar: {len(nodos_clientes)}")

    # --- CORRECCIÓN 1: polígono real de la zona urbana, no convex hull ---
    poligono_zona = _cargar_poligono(polygon_path)
    poly_query = poligono_zona.buffer(MARGEN_BUSQUEDA_GRADOS)

    total_basura_kg = total_basura_ton * 1000.0

    print("  Descargando POIs desde OSM dentro del polígono de zona urbana...")
    try:
        pois = ox.features_from_polygon(poly_query, TAGS_POI)
        print(f"  POIs descargados: {len(pois)}")
    except Exception as e:
        pois = pd.DataFrame()
        print(f"  ADVERTENCIA: no se pudieron descargar POIs ({e})")
        print("  Todos los nodos quedarán con peso base 1.0 (sin diferenciación por tipo)")

    pesos = {n: 1.0 for n in nodos_clientes}
    conteo_tipos = defaultdict(int)
    n_asignados = 0
    n_error = 0

    if not pois.empty:
        pois = pois.copy()
        # Centroide calculado en CRS proyectado (metros), no directo en WGS84 (grados) --
        # geopandas avisa que el centroide en grados puede quedar desplazado. Se reproyecta
        # a UTM 17S para el cálculo y se vuelve a WGS84 para buscar el nodo más cercano
        # (el grafo de zona está en WGS84, ver paso 1).
        pois['centroid'] = pois.geometry.to_crs('epsg:32717').centroid.to_crs('epsg:4326')

        # --- CORRECCIÓN 2: nearest_nodes vectorizado (una sola llamada) ---
        xs = pois['centroid'].x.values
        ys = pois['centroid'].y.values
        nearest_ids = ox.distance.nearest_nodes(G, xs, ys)

        for (_, row), nn in zip(pois.iterrows(), nearest_ids):
            try:
                if nn not in pesos:
                    continue  # POI cayó cerca de un nodo que no es cliente (garage/transito)
                tipo_gen, peso_directo = _clasificar_poi(row)
                if peso_directo is not None:
                    pesos[nn] += peso_directo
                    conteo_tipos['apartments'] += 1
                else:
                    pesos[nn] += PESOS_RESIDUO[tipo_gen]
                    conteo_tipos[tipo_gen] += 1
                n_asignados += 1
            except Exception:
                n_error += 1

        print(f"  POIs asignados a clientes: {n_asignados} | errores: {n_error} "
              f"| fuera del área de clientes: {len(pois) - n_asignados - n_error}")
        for tipo, cnt in sorted(conteo_tipos.items(), key=lambda x: -x[1]):
            print(f"    {tipo:20s}: {cnt}")

    # --- Reparto proporcional (igual que el original) ---
    factor = total_basura_kg / sum(pesos.values())
    dict_demandas = {}
    for n in nodos_clientes:
        dict_demandas[n] = max(round(pesos[n] * factor * np.random.uniform(0.95, 1.05), 2), 1.0)

    diff = total_basura_kg - sum(dict_demandas.values())
    dict_demandas[max(dict_demandas, key=dict_demandas.get)] += round(diff, 2)

    for n, kg in dict_demandas.items():
        G.nodes[n]['demanda_kg'] = kg

    stats = {
        'n_clientes': len(nodos_clientes),
        'n_pois_descargados': 0 if pois.empty else len(pois),
        'n_pois_asignados': n_asignados,
        'total_basura_kg': sum(dict_demandas.values()),
    }
    print(f"  Total basura asignada: {stats['total_basura_kg']:.2f} kg "
          f"(meta: {total_basura_kg:.2f} kg)")

    return G, dict_demandas, stats


if __name__ == "__main__":
    import sys
    sys.path.append(".")
    from src.config import CONFIG

    G, dict_demandas, stats = calcular_demanda(
        grafo_zona_path=CONFIG['GRAFO_ZONA_PATH'],
        polygon_path=CONFIG['POLIGONO_ZONA_PATH'],
        total_basura_ton=CONFIG['MAX_BASURA_SUBGRAFO'],
    )
    print("\nStats:", stats)