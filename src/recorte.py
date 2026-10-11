"""
src/recorte.py
===============
Genera el grafo de la zona urbana de trabajo a partir del grafo raw completo.

Cambios respecto a la versión anterior:
- El polígono se lee con geopandas (GeoJSON, Shapefile o GPKG) y se puede filtrar
  por atributo, p. ej. para quedarse solo con las parroquias urbanas de una capa
  oficial (INEC / GAD Cuenca).
- Se repara la geometría y se aplica un buffer pequeño en metros (UTM 17S) para
  no perder las calles que corren exactamente sobre el límite.
- Se usa `intersects` en vez de `within` (los puntos sobre el borde cuentan).
- Tras el recorte se conserva solo la componente fuertemente conexa que contiene
  al garage y al relleno: los nodos "isla" que quedan sin entrada o salida al
  cortar la red se descartan (darían rutas imposibles más adelante).
- Opción de exportar los nodos etiquetados a GeoJSON para revisarlos en QGIS/CARTO.
- Opción `campo_parroquia`: si la capa viene dividida por parroquias, cada nodo
  cliente guarda su parroquia en el atributo `parroquia` (base para sectorizar).
  El recorte en sí usa siempre la unión de todos los polígonos.
"""

import networkx as nx
import osmnx as ox
import geopandas as gpd

LON_ESTACION, LAT_ESTACION = -78.9814250, -2.8758464
LON_RELLENO, LAT_RELLENO = -78.930210, -2.965480
TOLERANCIA_M = 150
CRS_METRICO = "EPSG:32717"  # WGS84 / UTM zona 17S (cubre Cuenca)


def _union(geoseries):
    return geoseries.union_all() if hasattr(geoseries, "union_all") else geoseries.unary_union


def _cargar_poligono(polygon_path, filtro=None, buffer_m=0.0):
    """
    Lee la capa del límite urbano y devuelve (geometría en EPSG:4326, área km2).

    filtro: expresión para GeoDataFrame.query, p. ej.
            "DPA_PARROQ == '010150'"  o  "nombre in ['SUCRE', 'YANUNCAY', ...]"
    buffer_m: ensanchamiento en metros para capturar calles sobre el límite.
    """
    gdf = gpd.read_file(polygon_path)
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    if filtro:
        gdf = gdf.query(filtro)
    if gdf.empty:
        raise RuntimeError("La capa del límite quedó vacía (revisa el filtro).")

    geom = _union(gdf.to_crs(CRS_METRICO).geometry).buffer(0)  # buffer(0) repara
    if buffer_m:
        geom = geom.buffer(buffer_m)
    area_km2 = geom.area / 1e6

    geom_wgs = gpd.GeoSeries([geom], crs=CRS_METRICO).to_crs("EPSG:4326").iloc[0]
    return geom_wgs, area_km2


def _nodo_validado(G, nombre, lon, lat, tolerancia_m=TOLERANCIA_M):
    nid, dist = ox.distance.nearest_nodes(G, lon, lat, return_dist=True)
    print(f"  {nombre}: nodo {nid} a {dist:.0f} m de la coordenada esperada")
    if dist > tolerancia_m:
        raise RuntimeError(
            f"{nombre}: nodo más cercano a {dist:.0f} m (> {tolerancia_m} m). "
            "Revisa coordenadas o cobertura del grafo raw."
        )
    return nid


def _asignar_parroquia(G, polygon_path, filtro, campo_parroquia):
    """
    Guarda en cada nodo cliente el atributo 'parroquia' (la parroquia que lo
    contiene o, si cae en el buffer del borde, la más cercana). Los nodos de
    tránsito, garage y relleno quedan con parroquia = "".
    """
    parr = gpd.read_file(polygon_path)
    if parr.crs is None:
        parr = parr.set_crs("EPSG:4326")
    if filtro:
        parr = parr.query(filtro)
    if campo_parroquia not in parr.columns:
        raise RuntimeError(f"La capa no tiene la columna '{campo_parroquia}'. "
                           f"Columnas disponibles: {list(parr.columns)}")
    parr = parr[[campo_parroquia, "geometry"]].to_crs(CRS_METRICO)

    clientes = [n for n, d in G.nodes(data=True) if d["tipo_nodo"] == "cliente"]
    nodos = ox.graph_to_gdfs(G, edges=False).loc[clientes, ["geometry"]].to_crs(CRS_METRICO)

    asig = gpd.sjoin_nearest(nodos, parr, how="left")
    asig = asig[~asig.index.duplicated(keep="first")]  # empates exactos en el borde

    for n in G.nodes:
        G.nodes[n]["parroquia"] = ""
    for n, p in asig[campo_parroquia].items():
        G.nodes[n]["parroquia"] = str(p)

    print("  Clientes por parroquia:")
    for nombre, c in asig[campo_parroquia].value_counts().items():
        print(f"    {nombre}: {c}")


def generar_grafo_zona(raw_path, polygon_path, out_path,
                       filtro=None, buffer_m=10.0, qa_path=None,
                       campo_parroquia=None):
    """
    Recorta el grafo raw a la zona definida por polygon_path, conservando el
    corredor vial hacia el relleno, y guarda el resultado en out_path.

    Retorna un dict con las cifras clave (para imprimir o para pruebas).
    """
    print(f"Cargando grafo raw: {raw_path}")
    G_raw = ox.load_graphml(raw_path)
    if str(G_raw.graph.get("crs", "")).upper() != "EPSG:4326":
        G_raw = ox.project_graph(G_raw, to_crs="epsg:4326")
    print(f"  Raw: {G_raw.number_of_nodes()} nodos, {G_raw.number_of_edges()} aristas")

    polygon, area_km2 = _cargar_poligono(polygon_path, filtro=filtro, buffer_m=buffer_m)
    print(f"  Polígono: {area_km2:.1f} km2 (buffer {buffer_m:.0f} m)")

    nodes_gdf = ox.graph_to_gdfs(G_raw, edges=False)
    dentro = set(nodes_gdf[nodes_gdf.geometry.intersects(polygon)].index)
    print(f"  Nodos dentro del polígono: {len(dentro)} / {G_raw.number_of_nodes()}")
    if len(dentro) < 100:
        raise RuntimeError("Muy pocos nodos dentro del polígono: revisa CRS/ubicación de la capa.")

    id_estacion = _nodo_validado(G_raw, "Estación (Garage)", LON_ESTACION, LAT_ESTACION)
    id_relleno = _nodo_validado(G_raw, "Relleno (Pichacay)", LON_RELLENO, LAT_RELLENO)

    ida = nx.shortest_path(G_raw, id_estacion, id_relleno, weight="length")
    vuelta = nx.shortest_path(G_raw, id_relleno, id_estacion, weight="length")
    corredor = set(ida) | set(vuelta)
    print(f"  Corredor Garage<->Relleno: {len(corredor)} nodos "
          f"({len(corredor - dentro)} fuera del polígono)")

    G_zona = G_raw.subgraph(dentro | corredor).copy()

    # Al cortar la red quedan nodos a los que no se puede entrar o de los que no
    # se puede salir sin pasar por fuera de la zona. Nos quedamos con la
    # componente fuertemente conexa que contiene al garage.
    comp = next(c for c in nx.strongly_connected_components(G_zona) if id_estacion in c)
    if id_relleno not in comp:
        raise RuntimeError("Garage y relleno no quedaron en la misma componente conexa.")
    descartados = G_zona.number_of_nodes() - len(comp)
    G_zona = G_zona.subgraph(comp).copy()
    print(f"  Nodos descartados por quedar aislados tras el recorte: {descartados}")

    for n, data in G_zona.nodes(data=True):
        data["tipo_nodo"] = "cliente" if n in dentro else "transito"
    G_zona.nodes[id_estacion]["tipo_nodo"] = "estacion"
    G_zona.nodes[id_relleno]["tipo_nodo"] = "relleno"

    n_cli = sum(1 for _, d in G_zona.nodes(data=True) if d["tipo_nodo"] == "cliente")
    print(f"  Zona: {G_zona.number_of_nodes()} nodos totales | {n_cli} clientes potenciales")

    if campo_parroquia:
        _asignar_parroquia(G_zona, polygon_path, filtro, campo_parroquia)

    dist_garage_relleno = nx.shortest_path_length(G_zona, id_estacion, id_relleno, weight="length")
    print(f"  [OK] Garage -> Relleno: {dist_garage_relleno/1000:.2f} km")

    ox.save_graphml(G_zona, out_path)
    print(f"  [OK] Guardado: {out_path}")

    if qa_path:
        cols = ["tipo_nodo", "parroquia", "geometry"] if campo_parroquia else ["tipo_nodo", "geometry"]
        gdf_qa = ox.graph_to_gdfs(G_zona, edges=False)[cols]
        gdf_qa.reset_index().to_file(qa_path, driver="GeoJSON")
        print(f"  [OK] Nodos para revisión visual: {qa_path}")

    return {
        "area_poligono_km2": area_km2,
        "nodos_totales": G_zona.number_of_nodes(),
        "clientes": n_cli,
        "descartados_aislados": descartados,
        "garage": id_estacion,
        "relleno": id_relleno,
        "dist_garage_relleno_km": dist_garage_relleno / 1000,
    }


# TODO: Ajustar rutas de archivos

if __name__ == "__main__":
    resultado = generar_grafo_zona(
        raw_path="data/cuenca_graph.graphml",
        # Capa oficial del límite urbano / parroquias urbanas (ver notas)
        # Capa ide:limites_parroquias_urbanas descargada por WFS del GeoServer municipal
        polygon_path="data/limite_urbano_oficial.json",
        filtro=None,
        buffer_m=10.0,
        campo_parroquia="parroquia",  # pon aquí el nombre real de la columna, p. ej. "nombre"
        out_path="data/grafo_urbano_cuenca.graphml",
        qa_path="data/qa_nodos_zona.geojson",
    )
    print("\nResultado:", resultado)