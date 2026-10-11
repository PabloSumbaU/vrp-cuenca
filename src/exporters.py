"""
Módulo de Exportadores GIS y Mapas Visuales
===========================================
Este módulo gestiona la creación de representaciones espaciales y visuales de las soluciones
del resolvedor VRP. Permite generar mapas web interactivos en HTML usando Folium (con
desplazamiento animado de camiones en el tiempo), exportar capas vectoriales a formatos QGIS
(GeoPackage) y calcular el polígono de cobertura del servicio.

"""

import math
import folium
import osmnx as ox
import geopandas as gpd
import networkx as nx
from datetime import datetime, timedelta
from folium.plugins import TimestampedGeoJson
from shapely.geometry import LineString, Point

from src.config import CONFIG, safe_hours_mins
from src.metrics import calculate_route_metrics, calculate_detailed_route_metrics

def densify_path(path_coords, step_meters=10):
    """
    Interpola puntos intermedios a lo largo de un camino para hacerlo más denso.
    Esto permite que la animación del camión se desplace con fluidez simulando un movimiento real.
    
    Parámetros:
    -----------
    path_coords : list of tuples
        Lista de coordenadas (lat, lon) del camino original.
    step_meters : float, opcional
        Paso de interpolación en metros (defecto 10m).
        
    Retorna:
    --------
    list of tuples
        Lista densificada de coordenadas.
    """
    import numpy as np
    dense_path = []
    for i in range(len(path_coords) - 1):
        p1 = np.array(path_coords[i])
        p2 = np.array(path_coords[i+1])
        dist = np.linalg.norm(p2 - p1) * 111139 
        num_steps = max(1, int(dist / step_meters))
        for s in range(num_steps):
            fraction = s / num_steps
            interp_point = p1 + (p2 - p1) * fraction
            dense_path.append(tuple(interp_point))
    dense_path.append(path_coords[-1]) 
    return dense_path

def get_route_latlon_coords(G_latlon, path_nodes):
    """
    Extrae la secuencia detallada de coordenadas geográficas latitud/longitud (WGS84) 
    para una secuencia de nodos del grafo, respetando la geometría real de las calles de OSMnx.
    """
    coords = []
    for i in range(len(path_nodes) - 1):
        u, v = path_nodes[i], path_nodes[i+1]
        if u in G_latlon.nodes and v in G_latlon.nodes and G_latlon.has_edge(u, v):
            edge_data = G_latlon.get_edge_data(u, v)
            geom = None
            for key, data in edge_data.items():
                if 'geometry' in data and data['geometry'] is not None:
                    geom = data['geometry']
                    break
            if geom is not None:
                pts = list(geom.coords)
                if len(pts) >= 2:
                    coords.extend([(p[1], p[0]) for p in pts[:-1]])
                    continue
        if u in G_latlon.nodes:
            coords.append((G_latlon.nodes[u]['y'], G_latlon.nodes[u]['x']))
            
    if path_nodes:
        last_node = path_nodes[-1]
        if last_node in G_latlon.nodes:
            coords.append((G_latlon.nodes[last_node]['y'], G_latlon.nodes[last_node]['x']))
    return coords

def get_route_projected_coords(G_projected, path_nodes):
    """
    Extrae la secuencia detallada de coordenadas proyectadas (UTM metros) para una secuencia
    de nodos del grafo, respetando la geometría física real de las calles para su uso en QGIS.
    """
    coords = []
    for i in range(len(path_nodes) - 1):
        u, v = path_nodes[i], path_nodes[i+1]
        if u in G_projected.nodes and v in G_projected.nodes and G_projected.has_edge(u, v):
            edge_data = G_projected.get_edge_data(u, v)
            geom = None
            for key, data in edge_data.items():
                if 'geometry' in data and data['geometry'] is not None:
                    geom = data['geometry']
                    break
            if geom is not None:
                pts = list(geom.coords)
                if len(pts) >= 2:
                    coords.extend([(p[0], p[1]) for p in pts[:-1]])
                    continue
        if u in G_projected.nodes:
            coords.append((G_projected.nodes[u]['x'], G_projected.nodes[u]['y']))
            
    if path_nodes:
        last_node = path_nodes[-1]
        if last_node in G_projected.nodes:
            coords.append((G_projected.nodes[last_node]['x'], G_projected.nodes[last_node]['y']))
    return coords

def export_initial_solution_to_html(vrp, routes, filename="solucion_inicial.html"):
    """
    Genera un mapa web interactivo en HTML de la solución base no optimizada.
    Muestra los camiones asignados a sus zonas iniciales respectivas con marcadores de control.
    """
    print(f"\nGenerando mapa de SOLUCIÓN INICIAL: {filename}...")
    
    try:
        G_latlon = ox.project_graph(vrp.city_graph, to_crs='epsg:4326')
    except:
        G_latlon = vrp.city_graph

    def format_time(decimal_hours):
        if decimal_hours == float('inf') or decimal_hours > 2400: return "N/A"
        h = int(decimal_hours)
        m = int(round((decimal_hours - h) * 60))
        if m == 60: h += 1; m = 0
        return f"{h}h {m:02d}m"

    if vrp.garage in G_latlon.nodes:
        gy, gx = G_latlon.nodes[vrp.garage]['y'], G_latlon.nodes[vrp.garage]['x']
    else:
        gy, gx = -2.9000, -79.0000 
        
    m = folium.Map(location=[gy, gx], zoom_start=15, tiles='CartoDB positron')
    
    colors = [
        '#2196F3', '#F44336', '#4CAF50', '#FF9800', '#9C27B0', 
        '#00BCD4', '#E91E63', '#3F51B5', '#FFC107', '#795548'
    ]

    folium.Marker(
        [gy, gx], popup="<b>GARAGE (Inicio)</b>", 
        icon=folium.Icon(color='green', icon='warehouse', prefix='fa')
    ).add_to(m)
    
    if vrp.landfill in G_latlon.nodes:
        ly, lx = G_latlon.nodes[vrp.landfill]['y'], G_latlon.nodes[vrp.landfill]['x']
        folium.Marker(
            [ly, lx], popup="<b>VERTEDERO (Fin/Descarga)</b>", 
            icon=folium.Icon(color='black', icon='trash', prefix='fa')
        ).add_to(m)

    m.get_root().html.add_child(folium.Element("""
        <style>
            .leaflet-control-timecontrol { display: none; }
            .leaflet-control-timecontrol:last-child { display: block; }
        </style>
    """))

    base_time = datetime.now()
    STEP_METERS = 30
    TIME_INTERVAL_SEC = 1  
    
    table_rows = ""
    total_fleet_dist = 0.0
    total_fleet_load = 0.0
    total_fleet_time = 0.0
    
    for i, route in enumerate(routes):
        if not route: continue
        color = colors[i % len(colors)]
        
        route_fg = folium.FeatureGroup(name=f"Camión {i+1}", show=True)
        features_route = []
        
        r_dist, r_load, r_time = calculate_route_metrics(vrp, route)
        route_total_load = sum(vrp.city_graph.nodes[node].get('demand', 0) 
                               for node in route if node != vrp.landfill)
        
        total_fleet_dist += r_dist
        total_fleet_load += route_total_load
        total_fleet_time += r_time
        
        row_html = f"""
        <tr style="border-bottom: 1px solid #ddd;">
            <td style="padding: 8px;"><span style="color:{color}; font-weight:bold;">⬤ Camión {i+1}</span></td>
            <td style="padding: 8px;">{route_total_load:.2f} t</td>
            <td style="padding: 8px;">{r_dist:.2f} km</td>
            <td style="padding: 8px;">{format_time(r_time)}</td>
        </tr>
        """
        table_rows += row_html

        
        full_path_nodes = []
        full_path_nodes.extend(vrp.get_path(vrp.garage, route[0]))
        
        for j in range(len(route)-1):
            path_segment = vrp.get_path(route[j], route[j+1])
            full_path_nodes.extend(path_segment[1:])
        
        if route[-1] != vrp.landfill:
            full_path_nodes.extend(vrp.get_path(route[-1], vrp.landfill)[1:])
        
        raw_coords = get_route_latlon_coords(G_latlon, full_path_nodes)
        
        return_path = vrp.get_path(vrp.landfill, vrp.garage)
        return_coords = get_route_latlon_coords(G_latlon, return_path)
        folium.PolyLine(return_coords, color=color, weight=2, opacity=0.6, dash_array='5, 10', popup="Retorno a Garage").add_to(route_fg)
        
        raw_coords.extend(return_coords)
        
        smooth_coords = densify_path(raw_coords, step_meters=STEP_METERS)
        
        times_array = [base_time + timedelta(seconds=idx*TIME_INTERVAL_SEC) for idx in range(len(smooth_coords))]
        
        features_route.append({
            'type': 'Feature',
            'geometry': {
                'type': 'LineString',
                'coordinates': [[c[1], c[0]] for c in smooth_coords]
            },
            'properties': {
                'times': [t.isoformat() for t in times_array],
                'style': {'color': color, 'weight': 4, 'opacity': 0.8}
            }
        })
            
        if features_route:
            tgj = TimestampedGeoJson(
                {'type': 'FeatureCollection', 'features': features_route},
                period=f'PT{TIME_INTERVAL_SEC}S',
                transition_time=100,
                auto_play=False,
                loop=True,
                max_speed=20,
                loop_button=True,
                time_slider_drag_update=True,
                add_last_point=True
            )
            tgj.add_to(m)

            m_id = m.get_name()
            fg_id = route_fg.get_name()
            tgj_id = tgj.get_name()

            bind_script = f"""
            <script>
                {m_id}.on('overlayadd', function(e) {{
                    if (e.name === "Camión {i+1}") {{
                        {m_id}.addLayer({tgj_id});
                    }}
                }});
                {m_id}.on('overlayremove', function(e) {{
                    if (e.name === "Camión {i+1}") {{
                        {m_id}.removeLayer({tgj_id});
                    }}
                }});
            </script>
            """
            m.get_root().html.add_child(folium.Element(bind_script))

        route_fg.add_to(m)

    html_table = f"""
    <div style="
        position: fixed; top: 50px; left: 50px; width: 350px;
        background-color: white; z-index:9999; border-radius: 8px; 
        box-shadow: 0 0 15px rgba(0,0,0,0.2); font-family: 'Roboto', sans-serif; 
        font-size: 13px; overflow: hidden;">
        
        <div style="background-color: #B71C1C; color: white; padding: 10px; text-align: center;">
            <h4 style="margin: 0;">SOLUCIÓN INICIAL</h4>
            <small>Estado Aleatorio (Sin Optimizar)</small>
        </div>
        
        <table style="width: 100%; border-collapse: collapse;">
            <thead>
                <tr style="background-color: #f2f2f2; text-align: left;">
                    <th style="padding: 8px;">Vehículo</th>
                    <th style="padding: 8px;">Carga</th>
                    <th style="padding: 8px;">Dist.</th>
                    <th style="padding: 8px;">Tiempo</th>
                </tr>
            </thead>
            <tbody>
                {table_rows}
                <tr style="background-color: #ffebee; font-weight: bold; border-top: 2px solid #ccc;">
                    <td style="padding: 8px;">TOTAL</td>
                    <td style="padding: 8px;">{total_fleet_load:.2f} t</td>
                    <td style="padding: 8px;">{total_fleet_dist:.2f} km</td>
                    <td style="padding: 8px;">{format_time(total_fleet_time)}</td>
                </tr>
            </tbody>
        </table>
    </div>
    """
    
    m.get_root().html.add_child(folium.Element(html_table))
    folium.LayerControl().add_to(m)
    m.save(filename)
    print(f"[OK] Mapa Inicial guardado: {filename}")

def export_routes_to_html(vrp, routes, filename="rutas_optimizadas.html"):
    """
    Genera el mapa interactivo web final de las rutas optimizadas.
    Muestra marcadores para clientes, el garage y relleno, incorpora animaciones fluidas del 
    recorrido temporal de los camiones usando TimestampedGeoJson y dibuja una tarjeta de control
    con el resumen financiero y operacional consolidado del VRP.
    """
    print(f"\nGenerando mapa interactivo UNIFICADO (Multi-Trip): {filename}...")
    
    try:
        G_latlon = ox.project_graph(vrp.city_graph, to_crs='epsg:4326')
    except:
        G_latlon = vrp.city_graph

    def format_time(decimal_hours):
        if decimal_hours == float('inf') or decimal_hours > 2400: return "N/A"
        h = int(decimal_hours)
        m = int(round((decimal_hours - h) * 60))
        if m == 60: h += 1; m = 0
        return f"{h}h {m:02d}m"

    if vrp.garage in G_latlon.nodes:
        gy, gx = G_latlon.nodes[vrp.garage]['y'], G_latlon.nodes[vrp.garage]['x']
    else:
        gy, gx = -2.876, -78.989 
        
    m = folium.Map(location=[gy, gx], zoom_start=15, tiles='CartoDB positron')
    
    m.get_root().html.add_child(folium.Element("""
        <style>
            .leaflet-control-timecontrol { display: none; }
            .leaflet-control-timecontrol:last-child { display: block; }
        </style>
    """))

    colors = [
        '#2196F3', '#F44336', '#4CAF50', '#FF9800', '#9C27B0', 
        '#00BCD4', '#E91E63', '#3F51B5', '#FFC107', '#795548'
    ]

    folium.Marker(
        [gy, gx], popup="<b>GARAGE (Inicio)</b>", 
        icon=folium.Icon(color='green', icon='warehouse', prefix='fa')
    ).add_to(m)
    
    if vrp.landfill in G_latlon.nodes:
        ly, lx = G_latlon.nodes[vrp.landfill]['y'], G_latlon.nodes[vrp.landfill]['x']
        folium.Marker(
            [ly, lx], popup="<b>VERTEDERO (Fin/Descarga)</b>", 
            icon=folium.Icon(color='black', icon='trash', prefix='fa')
        ).add_to(m)

    base_time = datetime.now()
    STEP_METERS = 20       
    TIME_INTERVAL_SEC = 1  
    
    table_rows = ""
    total_fleet_dist = 0.0
    total_fleet_load = 0.0
    total_fleet_time = 0.0
    
    for i, route in enumerate(routes):
        if not route: continue
        
        features_route = []
        color = colors[i % len(colors)]
        route_fg = folium.FeatureGroup(name=f"Camión {i+1}", show=True)
        
        r_dist, r_load, r_time = calculate_route_metrics(vrp, route)
        route_total_load = sum(vrp.city_graph.nodes[node].get('demand', 0) 
                               for node in route if node != vrp.landfill)
        
        total_fleet_dist += r_dist
        total_fleet_load += route_total_load
        total_fleet_time += r_time
        
        row_html = f"""
        <tr style="border-bottom: 1px solid #ddd;">
            <td style="padding: 8px;"><span style="color:{color}; font-weight:bold;">⬤ Camión {i+1}</span></td>
            <td style="padding: 8px;">{route_total_load:.2f} ton</td>
            <td style="padding: 8px;">{r_dist:.2f} km</td>
            <td style="padding: 8px;">{format_time(r_time)}</td>
        </tr>
        """
        table_rows += row_html

        for cust in route:
            if cust == vrp.landfill:
                if vrp.landfill in G_latlon.nodes:
                    ly, lx = G_latlon.nodes[vrp.landfill]['y'], G_latlon.nodes[vrp.landfill]['x']
                    folium.Marker(
                        [ly, lx], 
                        popup=f"<b>Camión {i+1}:</b> Descarga Intermedia", 
                        icon=folium.Icon(color='gray', icon='refresh', prefix='fa')
                    ).add_to(route_fg)
                continue        
        full_path_nodes = []
        full_path_nodes.extend(vrp.get_path(vrp.garage, route[0])) 
        
        for j in range(len(route)-1):
            path_segment = vrp.get_path(route[j], route[j+1])
            full_path_nodes.extend(path_segment[1:]) 
        
        if route[-1] != vrp.landfill:
            full_path_nodes.extend(vrp.get_path(route[-1], vrp.landfill)[1:]) 
        
        raw_coords = get_route_latlon_coords(G_latlon, full_path_nodes)
        
        return_path = vrp.get_path(vrp.landfill, vrp.garage)
        return_coords = get_route_latlon_coords(G_latlon, return_path)
        folium.PolyLine(return_coords, color=color, weight=2, opacity=0.6, dash_array='5, 10', popup="Retorno a Garage").add_to(route_fg)
        
        raw_coords.extend(return_coords)
        
        smooth_coords = densify_path(raw_coords, step_meters=STEP_METERS)
        
        times_array = [base_time + timedelta(seconds=i*TIME_INTERVAL_SEC) for i in range(len(smooth_coords))]
        
        features_route.append({
            'type': 'Feature',
            'geometry': {
                'type': 'LineString',
                'coordinates': [[c[1], c[0]] for c in smooth_coords]
            },
            'properties': {
                'times': [t.isoformat() for t in times_array],
                'style': {'color': color, 'weight': 4, 'opacity': 0.8}
            }
        })
            
        if features_route:
            tgj = TimestampedGeoJson(
                {'type': 'FeatureCollection', 'features': features_route},
                period=f'PT{TIME_INTERVAL_SEC}S',
                transition_time=100,  
                auto_play=False,
                loop=True,
                max_speed=20,
                loop_button=True,
                time_slider_drag_update=True,
                add_last_point=True
            )
            tgj.add_to(m)

            m_id = m.get_name()
            fg_id = route_fg.get_name()
            tgj_id = tgj.get_name()

            bind_script = f"""
            <script>
                {m_id}.on('overlayadd', function(e) {{
                    if (e.layer === {fg_id}) {{
                        {tgj_id}.addTo({m_id});
                    }}
                }});
                {m_id}.on('overlayremove', function(e) {{
                    if (e.layer === {fg_id}) {{
                        {m_id}.removeLayer({tgj_id});
                    }}
                }});
            </script>
            """
            m.get_root().html.add_child(folium.Element(bind_script))

        route_fg.add_to(m)

    html_table = f"""
    <div style="
        position: fixed; bottom: 50px; right: 50px; width: 350px;
        background-color: white; z-index:9999; border-radius: 8px; 
        box-shadow: 0 0 15px rgba(0,0,0,0.2); font-family: 'Roboto', sans-serif; 
        font-size: 13px; overflow: hidden;">
        
        <div style="background-color: #333; color: white; padding: 10px; text-align: center;">
            <h4 style="margin: 0;">Resumen VRP (Multi-Trip)</h4>
            <small>Optimización de Flota Reducida</small>
        </div>
        
        <table style="width: 100%; border-collapse: collapse;">
            <thead>
                <tr style="background-color: #f2f2f2; text-align: left;">
                    <th style="padding: 8px;">Vehículo</th>
                    <th style="padding: 8px;">Carga Total</th>
                    <th style="padding: 8px;">Dist.</th>
                    <th style="padding: 8px;">Turno</th>
                </tr>
            </thead>
            <tbody>
                {table_rows}
                <tr style="background-color: #e8f5e9; font-weight: bold; border-top: 2px solid #ccc;">
                    <td style="padding: 8px;">TOTAL FLOTA</td>
                    <td style="padding: 8px;">{total_fleet_load:.2f} t</td>
                    <td style="padding: 8px;">{total_fleet_dist:.2f} km</td>
                    <td style="padding: 8px;">{format_time(total_fleet_time)}</td>
                </tr>
                 <tr style="background-color: #fff3e0; font-weight: bold; border-top: 1px dashed #ccc;">
                    <td style="padding: 8px;">CALIFICACIÓN</td>
                    <td colspan="3" style="padding: 8px; text-align: center; color: #E65100;">
                        Indice: {(total_fleet_load / total_fleet_dist if total_fleet_dist > 0 else 0):.4f} t/km
                    </td>
                </tr>
            </tbody>
        </table>
    </div>
    """
    
    m.get_root().html.add_child(folium.Element(html_table))
    folium.LayerControl().add_to(m)
    m.save(filename)
    print(f"[OK] Mapa Multi-Trip guardado: {filename}")

def export_area_recoleccion(vrp, filename="solucion_gis.gpkg"):
    """
    Calcula el polígono envolvente de los clientes del subgrafo (Convex Hull y Alpha Shape/Cóncavo)
    y lo exporta como una capa vectorial independiente 'area_recoleccion' a solucion_gis.gpkg.
    """
    print(f"\n[GIS] Calculando y exportando área de recolección a {filename}...")
    from shapely.geometry import MultiPoint, Point
    from shapely.ops import unary_union
    import geopandas as gpd
    
    pts_projected = []
    for node in vrp.customers:
        if node in vrp.city_graph.nodes:
            x = vrp.city_graph.nodes[node]['x']
            y = vrp.city_graph.nodes[node]['y']
            pts_projected.append((x, y))
            
    if not pts_projected:
        print("[GIS WARNING] No hay clientes para calcular el área de recolección.")
        return 0.0, 0.0
        
    multipoint = MultiPoint(pts_projected)
    convex_hull = multipoint.convex_hull
    
    try:
        points_geom = [Point(x, y) for x, y in pts_projected]
        gs_points = gpd.GeoSeries(points_geom, crs="EPSG:32717")
        buffered = gs_points.buffer(50)  # Buffer de 50 metros
        concave_approx = unary_union(buffered).convex_hull
        area_polygon = concave_approx
    except Exception as e:
        print(f"[GIS WARNING] No se pudo calcular aproximación cóncava: {e}")
        area_polygon = convex_hull
        
    area_m2 = area_polygon.area
    
    gdf_area = gpd.GeoDataFrame(
        {
            'tipo': ['area_recoleccion'],
            'area_m2': [area_m2],
            'area_km2': [area_m2 / 1_000_000],
            'area_ha': [area_m2 / 10_000],
            'num_clientes': [len(vrp.customers)]
        },
        geometry=[area_polygon],
        crs="EPSG:32717"
    )
    
    gdf_area_wgs84 = gdf_area.to_crs("EPSG:4326")
    
    try:
        gdf_area_wgs84.to_file(filename, layer="area_recoleccion", driver="GPKG")
        print(f"[GIS] Capa 'area_recoleccion' guardada correctamente: {area_m2 / 1_000_000.0:.4f} km² ({area_m2/10_000.0:.2f} ha).")
    except Exception as e:
        print(f"[GIS ERROR] No se pudo guardar la capa area_recoleccion: {e}")
        
    return area_m2 / 1_000_000.0, area_m2 / 10_000.0

def save_solution_to_gpkg(vrp, routes, filename="solucion_gis.gpkg", layer_name="rutas_optimizadas", export_trajectory=False):
    """
    Exporta las rutas de la flota óptima a capas vectoriales QGIS en formato GeoPackage.
    Calcula costos financieros detallados y consumo de diésel por tramo y los inyecta en la 
    tabla de atributos de la capa de líneas. Opcionalmente genera una capa de puntos temporal 
    'trayectoria_puntos' con los timestamps secuenciales de avance del camión.
    """
    print(f"\n[GIS] Exportando capa '{layer_name}' a {filename}...")
    
    data = []
    trajectory_data = []
    
    for i, route in enumerate(routes):
        if not route: continue
        
        full_path_nodes = []
        full_path_nodes.extend(vrp.get_path(vrp.garage, route[0]))
        
        for j in range(len(route)-1):
            path_segment = vrp.get_path(route[j], route[j+1])
            full_path_nodes.extend(path_segment[1:])
            
        if route[-1] != vrp.landfill:
            path_segment = vrp.get_path(route[-1], vrp.landfill)
            full_path_nodes.extend(path_segment[1:])
            
        path_return = vrp.get_path(vrp.landfill, vrp.garage)
        full_path_nodes.extend(path_return[1:])
        
        coords = get_route_projected_coords(vrp.city_graph, full_path_nodes)
        
        if len(coords) >= 2:
            geometry = LineString(coords)
            dist, load, time = calculate_route_metrics(vrp, route)
            
            fuel_consumption_gal = dist / CONFIG['KM_PER_GALLON']
            fuel_cost_usd = fuel_consumption_gal * CONFIG['FUEL_PRICE_PER_GALLON']
            
            data.append({
                'camion_id': i + 1,
                'carga_total': load,
                'distancia_km': dist,
                'tiempo_h': time,
                'num_clientes': len(route),
                'consumo_gal': fuel_consumption_gal,
                'costo_usd': fuel_cost_usd,
                'geometry': geometry
            })
            
            seq_counter = 0
            current_time = datetime.now().replace(hour=8, minute=0, second=0, microsecond=0)
            
            for node in full_path_nodes:
                if node in vrp.city_graph.nodes:
                    x = vrp.city_graph.nodes[node]['x']
                    y = vrp.city_graph.nodes[node]['y']
                    
                    trajectory_data.append({
                        'camion_id': i + 1,
                        'secuencia': seq_counter,
                        'timestamp': current_time,
                        'geometry': Point(x, y)
                    })
                    seq_counter += 1
                    current_time += timedelta(seconds=10)
            
    if data:
        graph_crs = vrp.city_graph.graph.get('crs', "EPSG:4326")
        gdf = gpd.GeoDataFrame(data, crs=graph_crs)
        
        if graph_crs != "EPSG:4326":
            gdf = gdf.to_crs("EPSG:4326")

        try:
            gdf.to_file(filename, layer=layer_name, driver="GPKG")
            print(f"[GIS] Capa '{layer_name}' guardada correctamente.")
            
            if 'camion_id' in gdf.columns and len(gdf['camion_id'].unique()) > 1:
                print("   -> Generando capas individuales por camión para visualización...")
                for cid in sorted(gdf['camion_id'].unique()):
                    sub_gdf = gdf[gdf['camion_id'] == cid]
                    truck_layer = f"{layer_name}_C{cid}"
                    sub_gdf.to_file(filename, layer=truck_layer, driver="GPKG")
                    
        except Exception as e:
            print(f"[GIS ERROR] No se pudo guardar la capa: {e}")
            
        if trajectory_data:
            try:
                gdf_traj = gpd.GeoDataFrame(trajectory_data, crs=graph_crs)
                if graph_crs != "EPSG:4326":
                    gdf_traj = gdf_traj.to_crs("EPSG:4326")
                
                gdf_traj.to_file(filename, layer="trayectoria_puntos", driver="GPKG")
                print(f"[GIS] Capa 'trayectoria_puntos' guardada ({len(gdf_traj)} puntos).")
            except Exception as e:
                print(f"[GIS ERROR] Falló trayectoria: {e}")
                
        # Exportar automáticamente el polígono del área de recolección
        try:
            export_area_recoleccion(vrp, filename)
        except Exception as e:
            print(f"[GIS ERROR] Falló exportación del área de recolección: {e}")
    else:
        print("[GIS WARNING] No hay rutas para exportar.")

def export_full_network(vrp, filename="solucion_gis.gpkg", layer_name="red_vial_completa"):
    """
    Exporta la red vial completa (calles y avenidas del subgrafo) como una capa vectorial de fondo
    llamada 'red_vial_completa' en solucion_gis.gpkg para servir de contexto visual en QGIS.
    """
    print(f"\n[GIS] Exportando red vial completa (Fondo) a '{layer_name}'...")
    
    try:
        _, gdf_edges = ox.graph_to_gdfs(vrp.city_graph)
        
        keep_cols = ['osmid', 'name', 'highway', 'length', 'oneway', 'geometry']
        final_cols = [c for c in keep_cols if c in gdf_edges.columns]
        gdf_edges = gdf_edges[final_cols].copy()
        
        for col in ['name', 'highway', 'oneway']:
            if col in gdf_edges.columns:
                gdf_edges[col] = gdf_edges[col].astype(str)
        
        gdf_edges = gdf_edges.reset_index(drop=True)
        gdf_edges.to_file(filename, layer=layer_name, driver="GPKG")
        print(f"[GIS] Capa de contexto '{layer_name}' guardada ({len(gdf_edges)} tramos).")
        
    except Exception as e:
        print(f"[GIS ERROR] Falló exportación de red completa: {e}")

def export_routes_to_json(vrp, routes, filename="rutas_optimizadas.json"):
    """
    Exporta las rutas optimizadas de la flota a un archivo JSON estructurado.
    Incluye métricas detalladas por camión y totales de la flota para los entregables.
    
    Parámetros:
    -----------
    vrp : VRPSystem
        Instancia del sistema VRP.
    routes : list of lists
        Rutas optimizadas.
    filename : str, opcional
        Nombre del archivo JSON (defecto 'rutas_optimizadas.json').
    """
    print(f"\n[Exportador] Guardando rutas optimizadas a JSON: {filename}...")
    import json
    
    total_fleet_dist = 0.0
    total_fleet_load = 0.0
    total_fleet_time = 0.0
    
    routes_data = {}
    for i, route in enumerate(routes, 1):
        if not route: continue
        r_dist, r_load, r_time = calculate_route_metrics(vrp, route)
        
        # Calcular los nodos secuenciales completos (incluyendo retorno a garage)
        full_seq = [vrp.garage] + route
        if route[-1] != vrp.landfill:
            full_seq.append(vrp.landfill)
        full_seq.append(vrp.garage)
        
        # Agrupar la ruta en viajes individuales
        trips = []
        current_trip_nodes = []
        for node in route:
            current_trip_nodes.append(node)
            if node == vrp.landfill:
                trips.append(current_trip_nodes)
                current_trip_nodes = []
        if current_trip_nodes:
            trips.append(current_trip_nodes)
            
        trips_list_json = []
        current_node = vrp.garage
        stop_time_sec = CONFIG['STOP_TIME_SEC']
        km_per_gallon = CONFIG['KM_PER_GALLON']
        fuel_price = CONFIG['FUEL_PRICE_PER_GALLON']
        speed_return_empty = CONFIG['SPEED_RETURN_EMPTY']
        speed_empty_to_zone = CONFIG['SPEED_EMPTY_TO_ZONE']
        speed_collecting = CONFIG['SPEED_COLLECTING']
        speed_full_to_landfill = CONFIG['SPEED_FULL_TO_LANDFILL']
        
        for trip_idx, trip_nodes in enumerate(trips, 1):
            trip_dist = 0.0
            trip_time = 0.0
            trip_clients = 0
            trip_load_kg = 0.0
            
            origin = "Estación" if current_node == vrp.garage else "Relleno"
            
            for node in trip_nodes:
                dist = vrp.get_dist_km(current_node, node)
                trip_dist += dist
                
                if current_node == vrp.garage:
                    speed = speed_empty_to_zone
                elif current_node == vrp.landfill:
                    speed = speed_empty_to_zone
                elif node == vrp.landfill:
                    speed = speed_full_to_landfill
                else:
                    if dist <= 0.25:
                        speed = speed_collecting
                    else:
                        speed = speed_full_to_landfill
                        
                trip_time += dist / speed
                
                if node == vrp.landfill:
                    pass
                else:
                    demand = vrp.city_graph.nodes[node].get('demand', 0.0)
                    trip_load_kg += demand * 1000.0
                    trip_clients += 1
                    service_time = (stop_time_sec + 0.122 * (demand * 1000.0)) / 3600.0
                    trip_time += service_time
                    
                current_node = node
                
            if current_node != vrp.landfill:
                dist_to_dump = vrp.get_dist_km(current_node, vrp.landfill)
                trip_dist += dist_to_dump
                trip_time += dist_to_dump / speed_full_to_landfill
                current_node = vrp.landfill
                
            gal = trip_dist / km_per_gallon
            cost = gal * fuel_price
            _, _, dur_str = safe_hours_mins(trip_time)
            
            trips_list_json.append({
                "viaje_nro": trip_idx,
                "tipo": "Recolección",
                "origen": origin,
                "destino": "Relleno",
                "clientes_visitados": trip_clients,
                "carga_kg": round(trip_load_kg, 2),
                "distancia_km": round(trip_dist, 2),
                "galones": round(gal, 2),
                "costo_combustible_usd": round(cost, 2),
                "duracion": dur_str
            })
            
        # Viaje de Retorno final
        dist_return = vrp.get_dist_km(vrp.landfill, vrp.garage)
        time_return = dist_return / speed_return_empty
        gal_return = dist_return / km_per_gallon
        cost_return = gal_return * fuel_price
        _, _, dur_return_str = safe_hours_mins(time_return)
        
        trips_list_json.append({
            "viaje_nro": "FIN",
            "tipo": "Retorno Directo",
            "origen": "Relleno",
            "destino": "Estación",
            "clientes_visitados": "—",
            "carga_kg": "—",
            "distancia_km": round(dist_return, 2),
            "galones": round(gal_return, 2),
            "costo_combustible_usd": round(cost_return, 2),
            "duracion": dur_return_str
        })
        
        routes_data[f"camion_{i}"] = {
            "secuencia_nodos": full_seq,
            "distancia_km": round(r_dist, 3),
            "carga_recolectada_ton": round(r_load, 3),
            "tiempo_turno_horas": round(r_time, 3),
            "numero_paradas": len(route),
            "viajes": trips_list_json
        }
        total_fleet_dist += r_dist
        total_fleet_load += r_load
        total_fleet_time += r_time
        
    output = {
        "resumen_flota": {
            "total_camiones": len(routes_data),
            "distancia_total_km": round(total_fleet_dist, 3),
            "carga_total_recolectada_ton": round(total_fleet_load, 3),
            "tiempo_total_horas": round(total_fleet_time, 3),
            "indice_eficiencia_ton_km": round(total_fleet_load / total_fleet_dist if total_fleet_dist > 0 else 0, 4)
        },
        "rutas_por_vehiculo": routes_data
    }
    
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(output, f, indent=4, ensure_ascii=False)
        print(f"[OK] Archivo JSON guardado correctamente: {filename}")
    except Exception as e:
        print(f"[ERROR] No se pudo escribir el JSON: {e}")