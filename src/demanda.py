"""
src/demanda.py
===============
Modelo de demanda por población: asigna a cada punto de recolección (nodo
`cliente` del grafo) los kg/día de basura que se recogen en él.

Reemplaza al reparto heredado (src/pipeline_demanda.py, que se conserva para
reproducir el programa anterior). Corrige el hallazgo H2 del informe de
observaciones: meta total arbitraria, concentración del 81 % en 22 mercados y una
demanda negativa. Metodología completa: docs/13_demanda_poblacion.md.

Resumen del modelo
------------------
  demanda(nodo) = domiciliaria(nodo) + no_domiciliaria(nodo)

1. Domiciliaria. La población urbana del censo se reparte entre parroquias en
   proporción a densidad x área; dentro de cada parroquia, entre sus nodos en
   proporción a la longitud de calle que cubre cada nodo (la mitad de cada calle
   que llega a él). Se multiplica por la generación per cápita.
2. No domiciliaria. Cada establecimiento de OSM aporta según su tipo y se asigna
   al nodo cliente más cercano. Dos modos:
     'tasas'    (por defecto): los pesos por tipo se usan como kg/día por
                establecimiento. La diferencia con el total recolectado por la EMAC
                se reporta como demanda no modelada (barrido, industria, grandes
                generadores no presentes en OSM).
     'residual': el total no domiciliario se fija en recolección EMAC -
                domiciliaria urbana - domiciliaria rural, y se reparte con los
                pesos como proporciones.
3. Opcionalmente, se multiplica por los días acumulados entre dos recolecciones.
   No se aplica a los grandes generadores (mercados, centros educativos), que la
   EMAC atiende todos los días con un servicio aparte.

Todas las demandas resultan > 0 por construcción (todo nodo cliente tiene calle),
y se valida antes de devolverlas.
"""

import math
import os
import sys
from collections import defaultdict

if __name__ == "__main__":
    # Permite correr "python src\demanda.py" desde la raíz del proyecto.
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd
import geopandas as gpd

from src import parametros_demanda as P

CRS_METRICO = "EPSG:32717"


# ---------------------------------------------------------------------------
# Piezas
# ---------------------------------------------------------------------------
def poblacion_por_parroquia(limite_gdf, campo="parroquia"):
    """Población urbana del censo 2022 repartida por densidad x área."""
    g = limite_gdf.to_crs(CRS_METRICO)
    area_ha = dict(zip(g[campo], g.geometry.area / 1e4))
    faltan = set(area_ha) - set(P.DENSIDAD_HAB_HA_2024)
    if faltan:
        raise RuntimeError(f"Parroquias sin densidad: {sorted(faltan)}")
    bruta = {p: P.DENSIDAD_HAB_HA_2024[p] * a for p, a in area_ha.items()}
    total_bruto = sum(bruta.values())
    pob_urbana = P.POBLACION_CANTON_2022 * P.PROPORCION_URBANA
    pob = {p: pob_urbana * b / total_bruto for p, b in bruta.items()}
    return pob, {'poblacion_urbana': pob_urbana,
                 'poblacion_densidad_x_area': total_bruto,
                 'area_ha': area_ha}


def longitud_cubierta(G, nodos):
    """Metros de calle que cubre cada nodo: la mitad de cada tramo que llega a él.

    Una calle de doble sentido tiene dos aristas (ida y vuelta) en el grafo
    dirigido; se cuenta una sola vez por par de nodos, con la longitud menor.
    """
    tramos = {}
    for u, v, d in G.edges(data=True):
        if u == v:
            continue
        k = (u, v) if str(u) < str(v) else (v, u)
        L = float(d.get('length', 0.0))
        tramos[k] = min(L, tramos.get(k, math.inf))
    nodos = set(nodos)
    cubierta = defaultdict(float)
    for (u, v), L in tramos.items():
        if u in nodos:
            cubierta[u] += L / 2
        if v in nodos:
            cubierta[v] += L / 2
    return {n: cubierta.get(n, 0.0) for n in nodos}


def clasificar_poi(row, area_m2):
    """Tipo de establecimiento de un POI de OSM, o None si no aplica."""
    def val(k):
        x = row.get(k)
        return None if x is None or (isinstance(x, float) and math.isnan(x)) else x
    amenity, tourism, shop = val('amenity'), val('tourism'), val('shop')
    if amenity == 'marketplace':
        return ('mercado_grande' if area_m2 >= P.AREA_MERCADO_GRANDE_M2
                else 'mercado_pequeno')
    if amenity == 'university':
        return 'universidad'
    if amenity in ('school', 'college'):
        return 'escuela'
    if amenity in ('restaurant', 'fast_food', 'cafe'):
        return 'restaurante'
    if amenity in ('bar', 'pub'):
        return 'bar'
    if tourism in ('hotel', 'hostel', 'guest_house'):
        return 'hotel'
    if shop is not None:
        return 'comercio'
    return None


def descargar_pois(limite_gdf):
    """Establecimientos de OSM dentro del límite urbano (usa la caché local de OSMnx).

    La consulta a Overpass lleva las coordenadas del polígono en el texto. La unión
    de las 15 parroquias oficiales tiene demasiados vértices y el servidor la
    rechaza (HTTP 413). Por eso se consulta con una versión ampliada 100 m y
    simplificada (unas decenas de vértices), y DESPUÉS se conservan solo los
    establecimientos cuyo centroide cae dentro del límite real (+10 m, el mismo
    margen del recorte). Así el resultado no depende de la simplificación.
    """
    import osmnx as ox
    lim_m = gpd.GeoSeries([_union(limite_gdf.to_crs(CRS_METRICO).geometry)], crs=CRS_METRICO)
    consulta = lim_m.buffer(100).simplify(50).to_crs("EPSG:4326").iloc[0]
    pois = ox.features_from_polygon(consulta, P.TAGS_POI)
    if len(pois) == 0:
        return pois
    dentro = lim_m.buffer(10).iloc[0]
    centroides = pois.to_crs(CRS_METRICO).geometry.centroid
    return pois[centroides.within(dentro).values]


def _union(geoseries):
    return geoseries.union_all() if hasattr(geoseries, "union_all") else geoseries.unary_union


# ---------------------------------------------------------------------------
# Modelo completo
# ---------------------------------------------------------------------------
def calcular_demanda_poblacion(G, limite_gdf, pois=None, dias_acumulados=1.0,
                               modo_no_domiciliario='tasas',
                               campo="parroquia", verbose=True):
    """Devuelve (dict_demandas_kg, stats). No modifica G salvo 'demanda_kg'.

    pois: GeoDataFrame de OSM ya descargado (para pruebas o reproducibilidad).
          Si es None, se descarga.
    dias_acumulados: días de generación que se recogen en una visita (1 = un día).
    """
    clientes = [n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'cliente']
    if not clientes:
        raise RuntimeError("El grafo no tiene nodos 'cliente'.")
    sin_parroquia = [n for n in clientes if not G.nodes[n].get(campo)]
    if sin_parroquia:
        raise RuntimeError(f"{len(sin_parroquia)} clientes sin '{campo}'. "
                           "Generar el grafo con recorte.py y campo_parroquia.")

    # --- 1. Domiciliaria ---------------------------------------------------
    pob, info_pob = poblacion_por_parroquia(limite_gdf, campo)
    L = longitud_cubierta(G, clientes)
    if any(v <= 0 for v in L.values()):
        n0 = sum(1 for v in L.values() if v <= 0)
        raise RuntimeError(f"{n0} clientes sin longitud de calle cubierta.")
    L_parr = defaultdict(float)
    for n in clientes:
        L_parr[G.nodes[n][campo]] += L[n]
    dom = {}
    for n in clientes:
        p = G.nodes[n][campo]
        dom[n] = pob[p] * P.GPC_URBANA_KG * L[n] / L_parr[p]
    total_dom = sum(dom.values())

    # --- 2. No domiciliaria ------------------------------------------------
    pob_rural = P.POBLACION_CANTON_2022 * P.PROPORCION_RURAL
    total_rural = pob_rural * P.GPC_RURAL_KG
    residual_emac = P.RECOLECCION_EMAC_T_DIA * 1000 - total_dom - total_rural
    if modo_no_domiciliario not in ('tasas', 'residual'):
        raise ValueError("modo_no_domiciliario debe ser 'tasas' o 'residual'.")
    if modo_no_domiciliario == 'residual' and residual_emac < 0:
        raise RuntimeError("El total no domiciliario resultó negativo: revisar fuentes.")

    if pois is None:
        pois = descargar_pois(limite_gdf)

    no_dom = defaultdict(float)        # se acumula entre días de recolección
    no_dom_diaria = defaultdict(float) # grandes generadores: servicio diario
    conteo = defaultdict(int)
    peso_tipo = defaultdict(float)
    n_descartados = 0
    if len(pois):
        pm = pois.to_crs(CRS_METRICO)
        areas = pm.geometry.area.values
        centroides = pm.geometry.centroid.to_crs("EPSG:4326")
        tipos = [clasificar_poi(row, a) for (_, row), a in zip(pois.iterrows(), areas)]
        idx = [i for i, t in enumerate(tipos) if t is not None]
        n_descartados = len(tipos) - len(idx)
        if idx:
            # Nodo cliente más cercano (solo entre clientes, no tránsito/garaje).
            from scipy.spatial import cKDTree
            xy_cli = np.array([[G.nodes[n]['x'], G.nodes[n]['y']] for n in clientes])
            lat0 = math.radians(np.mean(xy_cli[:, 1]))
            esc = np.array([math.cos(lat0), 1.0])
            arbol = cKDTree(xy_cli * esc)
            xy_poi = np.array([[centroides.iloc[i].x, centroides.iloc[i].y] for i in idx])
            _, cerc = arbol.query(xy_poi * esc)
            pesos = np.array([P.PESOS_NO_DOMICILIARIOS[tipos[i]] for i in idx])
            factor = (residual_emac / pesos.sum() if modo_no_domiciliario == 'residual'
                      else 1.0)
            for j, i in enumerate(idx):
                n = clientes[cerc[j]]
                destino = no_dom_diaria if tipos[i] in P.GRANDES_GENERADORES else no_dom
                destino[n] += pesos[j] * factor
                conteo[tipos[i]] += 1
                peso_tipo[tipos[i]] += pesos[j] * factor
    else:
        raise RuntimeError("No hay establecimientos: no se puede repartir la demanda "
                           "no domiciliaria (revisar la descarga de OSM).")

    total_no_dom_acum = sum(no_dom.values())
    total_no_dom_diaria = sum(no_dom_diaria.values())
    total_no_dom = total_no_dom_acum + total_no_dom_diaria

    # --- 3. Total y días acumulados ------------------------------------------
    demandas = {n: round((dom[n] + no_dom.get(n, 0.0)) * dias_acumulados
                         + no_dom_diaria.get(n, 0.0), 3)
                for n in clientes}

    # --- Validaciones -------------------------------------------------------
    vmin = min(demandas.values())
    if vmin <= 0:
        raise RuntimeError(f"Demanda no positiva ({vmin} kg): error del modelo.")
    total = sum(demandas.values())
    esperado = (total_dom + total_no_dom_acum) * dias_acumulados + total_no_dom_diaria
    if abs(total - esperado) > 0.001 * esperado:
        raise RuntimeError(f"Total {total:.0f} kg distinto del esperado {esperado:.0f} kg.")

    for n, kg in demandas.items():
        G.nodes[n]['demanda_kg'] = kg

    stats = {
        'n_clientes': len(clientes),
        'poblacion_urbana': info_pob['poblacion_urbana'],
        'poblacion_densidad_x_area': info_pob['poblacion_densidad_x_area'],
        'poblacion_por_parroquia': pob,
        'total_domiciliario_kg': total_dom * dias_acumulados,
        'total_no_domiciliario_kg': total_no_dom_acum * dias_acumulados + total_no_dom_diaria,
        'total_grandes_generadores_kg': total_no_dom_diaria,
        'total_rural_descontado_kg': total_rural,
        'modo_no_domiciliario': modo_no_domiciliario,
        'recoleccion_emac_urbana_estimada_kg': (P.RECOLECCION_EMAC_T_DIA * 1000 - total_rural),
        'no_modelado_kg': (P.RECOLECCION_EMAC_T_DIA * 1000 - total_rural - total_dom - total_no_dom),
        'total_kg': total,
        'dias_acumulados': dias_acumulados,
        'pois_por_tipo': dict(conteo),
        'kg_por_tipo': {t: v * (1 if t in P.GRANDES_GENERADORES else dias_acumulados)
                        for t, v in peso_tipo.items()},
        'pois_descartados': n_descartados,
        'demanda_min_kg': vmin,
        'demanda_max_kg': max(demandas.values()),
    }
    if verbose:
        imprimir_resumen(stats)
    return demandas, stats


def imprimir_resumen(s):
    print(f"  Población urbana (censo 2022): {s['poblacion_urbana']:,.0f} hab "
          f"(densidad x área: {s['poblacion_densidad_x_area']:,.0f}, "
          f"{(s['poblacion_densidad_x_area'] / s['poblacion_urbana'] - 1) * 100:+.1f} %)")
    t = s['total_kg']
    print(f"  Total: {t / 1000:,.1f} t "
          f"(x{s['dias_acumulados']:g} días) | domiciliaria {s['total_domiciliario_kg'] / 1000:,.1f} t "
          f"({s['total_domiciliario_kg'] / t * 100:.0f} %) | no domiciliaria "
          f"{s['total_no_domiciliario_kg'] / 1000:,.1f} t "
          f"({s['total_no_domiciliario_kg'] / t * 100:.0f} %)")
    print(f"  No domiciliaria en modo '{s['modo_no_domiciliario']}'. Recolección EMAC urbana "
          f"estimada: {s['recoleccion_emac_urbana_estimada_kg'] / 1000:,.1f} t/día "
          f"(475 t del cantón - {s['total_rural_descontado_kg'] / 1000:,.1f} t rurales); "
          f"no modelado: {s['no_modelado_kg'] / 1000:,.1f} t/día")
    for tipo, n in sorted(s['pois_por_tipo'].items(), key=lambda x: -s['kg_por_tipo'][x[0]]):
        kg = s['kg_por_tipo'][tipo]
        print(f"    {tipo:16s}: {n:5d} establecimientos | {kg / 1000:8.2f} t "
              f"({kg / t * 100:5.1f} % del total)")
    print(f"  Establecimientos descartados (sin tipo): {s['pois_descartados']}")
    print(f"  Demanda por nodo: mín {s['demanda_min_kg']:.2f} kg | "
          f"máx {s['demanda_max_kg']:,.1f} kg")


if __name__ == "__main__":
    import osmnx as ox
    from src.config import CONFIG

    G = ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])
    limite = gpd.read_file(CONFIG['POLIGONO_ZONA_PATH'])
    demandas, stats = calcular_demanda_poblacion(G, limite)
    print("\nPoblación estimada por parroquia:")
    for p, v in sorted(stats['poblacion_por_parroquia'].items(), key=lambda x: -x[1]):
        print(f"    {p:22s} {v:9,.0f}")
