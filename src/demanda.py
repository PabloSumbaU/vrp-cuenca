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
   Desde noviembre de 2026 (no_domiciliaria='fuentes', por defecto, docs/18): los
   grandes generadores (mercados, universidades, escuelas, hospitales, centros
   comerciales, supermercados) se excluyen porque la EMAC los atiende aparte, y las
   tasas de los demás salen de un estudio con fuente (Puno 2013). Las tasas
   heredadas se conservan con no_domiciliaria='heredada'.
   Ubicación: con ubicacion='esquinas' (por defecto) la basura de cada calle va a
   sus dos esquinas (src/esquinas.py); con 'puntos', a los nodos de OSM.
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


def clasificar_poi_fuentes(row, area_m2):
    """Tipo de establecimiento (versión con fuentes, docs/18), o None si no aplica.

    Los grandes generadores (P.GRANDES_GENERADORES_EXCLUIDOS) se clasifican para
    poder contarlos y mostrarlos, pero no suman demanda.
    """
    def val(k):
        x = row.get(k)
        return None if x is None or (isinstance(x, float) and math.isnan(x)) else x
    amenity, tourism, shop = val('amenity'), val('tourism'), val('shop')
    if amenity == 'marketplace':
        return 'mercado'
    if amenity == 'university':
        return 'universidad'
    if amenity in ('school', 'college', 'kindergarten'):
        return 'escuela'
    if amenity in ('hospital', 'clinic'):
        return 'hospital'
    if shop in ('mall', 'department_store'):
        return 'centro_comercial'
    if shop == 'supermarket':
        return 'supermercado'
    if amenity in ('restaurant', 'fast_food', 'cafe'):
        return 'restaurante'
    if amenity in ('bar', 'pub'):
        return 'bar'
    if tourism in ('hotel', 'hostel', 'guest_house'):
        return 'hotel'
    if shop in ('bakery', 'pastry'):
        return 'panaderia'
    if shop is not None or amenity == 'pharmacy':
        return 'comercio'
    return None


def etiqueta_osm(row):
    """La etiqueta de OSM que identifica al establecimiento, p. ej. 'amenity=pharmacy'."""
    for k in ('amenity', 'shop', 'tourism'):
        x = row.get(k)
        if x is not None and not (isinstance(x, float) and math.isnan(x)):
            return f"{k}={x}"
    return ""


def cargar_pois(limite_gdf, ruta=None, actualizar=False, verbose=True):
    """Establecimientos de OSM, guardados en un archivo para que todas las corridas
    usen los mismos (TODO_MEJORAS, Bloque A: OSM cambia entre días y la demanda con
    él). Si `ruta` existe y no se pide actualizar, se lee; si no, se descarga y se
    guarda. Con ruta=None se descarga sin guardar.
    """
    if ruta and os.path.exists(ruta) and not actualizar:
        pois = gpd.read_file(ruta)
        if verbose:
            print(f"  Establecimientos leídos de {ruta} ({len(pois):,}); "
                  "para volver a descargarlos: --actualizar-pois")
        return pois
    pois = descargar_pois(limite_gdf)
    if ruta and len(pois):
        cols = [c for c in ('amenity', 'shop', 'tourism', 'name') if c in pois.columns]
        g = pois[cols + ['geometry']].copy()
        for c in cols:
            g[c] = g[c].map(lambda x: None if x is None or (isinstance(x, float) and math.isnan(x))
                            else str(x))
        if isinstance(pois.index, pd.MultiIndex):
            g['osm_tipo'] = [str(i[0]) for i in pois.index]
            g['osm_id'] = [str(i[1]) for i in pois.index]
        g = g.reset_index(drop=True)
        os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
        g.to_file(ruta, driver="GeoJSON")
        if verbose:
            print(f"  Establecimientos descargados y guardados en {ruta} ({len(g):,})")
        return g
    return pois


# ---------------------------------------------------------------------------
# Modelo completo
# ---------------------------------------------------------------------------
def calcular_demanda_poblacion(G, limite_gdf, pois=None, dias_acumulados=1.0,
                               modo_no_domiciliario='tasas', no_domiciliaria='fuentes',
                               ubicacion='esquinas', reparto='modelo', campo="parroquia",
                               verbose=True):
    """Devuelve (dict_demandas_kg, stats). No modifica G salvo 'demanda_kg'.

    reparto (solo con ubicacion='esquinas'):
        'modelo'     (por defecto): cada esquina recibe la basura de sus calles y de
                     los locales de esas calles (docs/18, sección 2).
        'equitativo' (propuesta del profesor, docs/18, sección 5): el total de la
                     ciudad B (el mismo del modelo) se reparte entre parroquias solo por
                     población, B_p = B × P_p / P_u, sin tipos de local; luego B_p se
                     divide en partes iguales entre las esquinas de la parroquia.

    pois: GeoDataFrame de OSM ya descargado (para pruebas o reproducibilidad).
          Si es None, se descarga.
    dias_acumulados: días de generación que se recogen en una visita (1 = un día).
    no_domiciliaria:
        'fuentes'  (por defecto, docs/18): se excluyen los grandes generadores
                   (servicio aparte de la EMAC) y se usan tasas con fuente.
        'heredada' (docs/13): tasas heredadas; mercados y centros educativos
                   entran con servicio diario.
    ubicacion:
        'esquinas' (por defecto, docs/18): la basura de cada calle se reparte entre
                   las dos esquinas que la limitan; los establecimientos, según su
                   posición en la calle. Las claves del resultado son esquinas, y
                   stats['mapa_punto'] dice qué esquina atiende cada punto original.
        'puntos'   (docs/13): cada nodo cliente recibe la basura de la mitad de los
                   tramos que llegan a él; cada establecimiento va al nodo cliente
                   más cercano.
    """
    if no_domiciliaria not in ('fuentes', 'heredada'):
        raise ValueError("no_domiciliaria debe ser 'fuentes' o 'heredada'.")
    if ubicacion not in ('esquinas', 'puntos'):
        raise ValueError("ubicacion debe ser 'esquinas' o 'puntos'.")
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
    # Tasa por metro de calle de cada parroquia (kg/m/día): población x GPC / calle.
    kg_m_parr = {p: pob[p] * P.GPC_URBANA_KG / L_parr[p] for p in L_parr}

    red = None
    if ubicacion == 'esquinas':
        from src.esquinas import construir_red, repartir_domiciliaria, ubicar_puntos
        red = construir_red(G, verbose=verbose)

        def kg_por_metro(n):
            d = G.nodes[n]
            return kg_m_parr[d[campo]] if d.get('tipo_nodo') == 'cliente' else 0.0
        dom = repartir_domiciliaria(red, G, kg_por_metro)
        destinos = sorted(red['receptores'], key=str)
    else:
        # Misma fórmula (y mismo orden de operaciones) que la versión del 26 de octubre.
        dom = {n: pob[G.nodes[n][campo]] * P.GPC_URBANA_KG * L[n] / L_parr[G.nodes[n][campo]]
               for n in clientes}
        destinos = clientes
    total_dom = sum(dom.values())

    # --- 2. No domiciliaria ------------------------------------------------
    pob_rural = P.POBLACION_CANTON_2022 * P.PROPORCION_RURAL
    total_rural = pob_rural * P.GPC_RURAL_KG
    residual_emac = P.RECOLECCION_EMAC_T_DIA * 1000 - total_dom - total_rural
    if modo_no_domiciliario not in ('tasas', 'residual'):
        raise ValueError("modo_no_domiciliario debe ser 'tasas' o 'residual'.")
    if modo_no_domiciliario == 'residual' and residual_emac < 0:
        raise RuntimeError("El total no domiciliario resultó negativo: revisar fuentes.")

    if no_domiciliaria == 'fuentes':
        clasificar, tasas = clasificar_poi_fuentes, P.TASAS_NO_DOMICILIARIAS
        excluidos, diarios = P.GRANDES_GENERADORES_EXCLUIDOS, set()
    else:
        clasificar, tasas = clasificar_poi, P.PESOS_NO_DOMICILIARIOS
        excluidos, diarios = set(), P.GRANDES_GENERADORES

    if pois is None:
        pois = descargar_pois(limite_gdf)

    no_dom = defaultdict(float)        # se acumula entre días de recolección
    no_dom_diaria = defaultdict(float) # grandes generadores incluidos (modo heredado)
    conteo = defaultdict(int)
    conteo_excluidos = defaultdict(int)
    peso_tipo = defaultdict(float)
    detalle = []                       # para mapas: un registro por establecimiento
    n_descartados = 0
    if len(pois):
        pm = pois.to_crs(CRS_METRICO)
        areas = pm.geometry.area.values
        centroides = pm.geometry.centroid.to_crs("EPSG:4326")
        tipos = [clasificar(row, a) for (_, row), a in zip(pois.iterrows(), areas)]
        n_descartados = sum(1 for t in tipos if t is None)
        nombres = (pois['name'].tolist() if 'name' in pois.columns else [None] * len(pois))
        etiquetas = [etiqueta_osm(row) for _, row in pois.iterrows()]
        i_exc = [i for i, t in enumerate(tipos) if t in excluidos]
        # Los excluidos no suman basura, pero se ubican igual en su calle para poder
        # decir, en los mapas, junto a qué esquina está cada gran generador.
        ubic_exc = (ubicar_puntos(red, [(centroides.iloc[i].x, centroides.iloc[i].y) for i in i_exc])
                    if ubicacion == 'esquinas' and i_exc else [None] * len(i_exc))
        for i, u in zip(i_exc, ubic_exc):
            conteo_excluidos[tipos[i]] += 1
            detalle.append(dict(lon=centroides.iloc[i].x, lat=centroides.iloc[i].y,
                                tipo=tipos[i], kg=0.0, incluido=False, nombre=nombres[i],
                                osm=etiquetas[i],
                                reparto={} if u is None else {str(n): float(f) for n, f in u['reparto'].items()},
                                t=None if u is None else u['t']))
        idx = [i for i, t in enumerate(tipos) if t is not None and t not in excluidos]
        if idx:
            pesos = np.array([tasas[tipos[i]] for i in idx])
            factor = (residual_emac / pesos.sum() if modo_no_domiciliario == 'residual'
                      else 1.0)
            xy_poi = [(centroides.iloc[i].x, centroides.iloc[i].y) for i in idx]
            if ubicacion == 'esquinas':
                ubic = ubicar_puntos(red, xy_poi)
                repartos = [u['reparto'] for u in ubic]
            else:
                # Nodo cliente más cercano (solo entre clientes, no tránsito/garaje).
                from scipy.spatial import cKDTree
                xy_cli = np.array([[G.nodes[n]['x'], G.nodes[n]['y']] for n in clientes])
                lat0 = math.radians(np.mean(xy_cli[:, 1]))
                esc = np.array([math.cos(lat0), 1.0])
                arbol = cKDTree(xy_cli * esc)
                _, cerc = arbol.query(np.array(xy_poi) * esc)
                ubic = [None] * len(idx)
                repartos = [{clientes[c]: 1.0} for c in cerc]
            for j, i in enumerate(idx):
                kg = pesos[j] * factor
                destino = no_dom_diaria if tipos[i] in diarios else no_dom
                for n, f in repartos[j].items():
                    destino[n] += kg * f
                conteo[tipos[i]] += 1
                peso_tipo[tipos[i]] += kg
                detalle.append(dict(lon=xy_poi[j][0], lat=xy_poi[j][1], tipo=tipos[i],
                                    kg=float(kg), incluido=True, nombre=nombres[i],
                                    osm=etiquetas[i],
                                    reparto={str(n): float(f) for n, f in repartos[j].items()},
                                    t=None if ubic[j] is None else ubic[j]['t']))
    if not len(pois):
        raise RuntimeError("No hay establecimientos: no se puede repartir la demanda "
                           "no domiciliaria (revisar la descarga de OSM).")

    total_no_dom_acum = sum(no_dom.values())
    total_no_dom_diaria = sum(no_dom_diaria.values())
    total_no_dom = total_no_dom_acum + total_no_dom_diaria

    # --- 3. Total y días acumulados ------------------------------------------
    demandas = {n: round((dom.get(n, 0.0) + no_dom.get(n, 0.0)) * dias_acumulados
                         + no_dom_diaria.get(n, 0.0), 3)
                for n in destinos}
    if ubicacion == 'esquinas':
        demandas = {n: kg for n, kg in demandas.items() if kg > 0}
        sin_destino = {p for p, r in red['mapa_punto'].items() if r not in demandas}
        if sin_destino:
            raise RuntimeError(f"{len(sin_destino)} puntos asignados a una esquina sin basura.")
    if reparto not in ('modelo', 'equitativo'):
        raise ValueError("reparto debe ser 'modelo' o 'equitativo'.")
    equitativo = None
    if reparto == 'equitativo':
        if ubicacion != 'esquinas':
            raise ValueError("reparto='equitativo' requiere ubicacion='esquinas'.")
        # B_p = B × P_p / P_u (solo población, sin tipos de local); B_A = B_p / Q_p.
        B = sum(demandas.values())
        esq_p = defaultdict(list)
        for n in demandas:
            esq_p[G.nodes[n][campo]].append(n)
        sin_esq = [p for p in pob if pob[p] > 0 and not esq_p[p]]
        if sin_esq:
            raise RuntimeError(f"Parroquias sin esquinas con basura: {sin_esq}")
        P_u = sum(pob[p] for p in esq_p)
        equitativo = {}
        for p, lista in esq_p.items():
            bp = B * pob[p] / P_u
            equitativo[p] = {'kg_parroquia': bp, 'esquinas': len(lista), 'kg_esquina': bp / len(lista),
                             'poblacion': pob[p]}
        demandas = {n: round(equitativo[G.nodes[n][campo]]['kg_esquina'], 3) for n in demandas}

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
        'reparto': reparto,
        'equitativo_por_parroquia': equitativo,
        'n_clientes': len(clientes),
        'n_destinos': len(demandas),
        'ubicacion': ubicacion,
        'no_domiciliaria': no_domiciliaria,
        'poblacion_urbana': info_pob['poblacion_urbana'],
        'poblacion_densidad_x_area': info_pob['poblacion_densidad_x_area'],
        'poblacion_por_parroquia': pob,
        'area_ha_por_parroquia': info_pob['area_ha'],
        'calle_m_por_parroquia': dict(L_parr),
        'kg_m_por_parroquia': kg_m_parr,
        'total_domiciliario_kg': total_dom * dias_acumulados,
        'total_no_domiciliario_kg': total_no_dom_acum * dias_acumulados + total_no_dom_diaria,
        'total_grandes_generadores_kg': total_no_dom_diaria,
        'grandes_generadores_excluidos': dict(conteo_excluidos),
        'total_rural_descontado_kg': total_rural,
        'modo_no_domiciliario': modo_no_domiciliario,
        'recoleccion_emac_urbana_estimada_kg': (P.RECOLECCION_EMAC_T_DIA * 1000 - total_rural),
        'no_modelado_kg': (P.RECOLECCION_EMAC_T_DIA * 1000 - total_rural - total_dom - total_no_dom),
        'total_kg': total,
        'dias_acumulados': dias_acumulados,
        'pois_por_tipo': dict(conteo),
        'kg_por_tipo': {t: v * (1 if t in diarios else dias_acumulados)
                        for t, v in peso_tipo.items()},
        'pois_descartados': n_descartados,
        'pois_detalle': detalle,
        'demanda_min_kg': vmin,
        'demanda_max_kg': max(demandas.values()),
    }
    if red is not None:
        stats['red'] = red
        stats['mapa_punto'] = red['mapa_punto']
    if verbose:
        imprimir_resumen(stats)
        if equitativo:
            imprimir_equitativo(stats)
    return demandas, stats


def imprimir_equitativo(s):
    eq = s['equitativo_por_parroquia']
    B = s['total_kg']
    print("\n  REPARTO EQUITATIVO (docs/18, sección 5)")
    print(f"  Total de la ciudad B = {B / 1000:,.1f} t/día (el mismo del modelo). Por parroquia:")
    print("  B_p = B × P_p / P_u (solo población)  |  cada esquina: B_A = B_p / Q_p")
    print(f"  {'Parroquia':<22}{'P_p (hab)':>11}{'B_p (kg)':>11}{'Q_p':>7}{'B_A (kg)':>10}")
    for p, v in sorted(eq.items(), key=lambda kv: -kv[1]['kg_parroquia']):
        print(f"  {p:<22}{v['poblacion']:>11,.0f}{v['kg_parroquia']:>11,.1f}{v['esquinas']:>7,}"
              f"{v['kg_esquina']:>10.2f}")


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
    if s.get('grandes_generadores_excluidos'):
        exc = ", ".join(f"{t} {n}" for t, n in sorted(s['grandes_generadores_excluidos'].items()))
        print(f"  Grandes generadores excluidos (servicio aparte de la EMAC): {exc}")
    print(f"  Establecimientos descartados (sin tipo): {s['pois_descartados']}")
    print(f"  Ubicación: {s['ubicacion']} ({s['n_destinos']:,} puntos con basura de "
          f"{s['n_clientes']:,} nodos cliente) | tasas: {s['no_domiciliaria']}")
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
