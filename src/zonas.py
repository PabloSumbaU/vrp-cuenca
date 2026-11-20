"""
src/zonas.py
=============
Zonas de recolección de la EMAC (docs/propuesta_zonas.md).

El mapa público de la EMAC divide la ciudad en 8 zonas, cada una con sus días
(LMV o MJS) y su horario de 4 h. Está en data/zonas_emac.geojson.

  cargar_zonas()          las 8 zonas, en metros (EPSG:32717).
  asignar_zonas(G, Z)     zona de cada nodo cliente: la del polígono que lo
                          contiene o, si no cae en ninguno, la más cercana.
  dias_acumulados(dia)    'primero' (lunes o martes) = 3 días; 'otro' = 2.
  filtrar_zona(...)       esquinas de una zona y los puntos que atienden.

La cantidad de basura no sale del mapa: sigue siendo población x GPC por
parroquia, repartida en partes iguales entre las esquinas (src/demanda.py). La
zona de una esquina decide cuándo se recoge. El camión puede usar todas las
calles: solo se filtran los clientes.
"""

import geopandas as gpd

from src.config import CONFIG

CRS_METRICO = "EPSG:32717"
DIAS_TIPO = {'primero': 3.0, 'otro': 2.0}
# Día de la semana de cada grupo y tipo de día (el domingo no se recoge).
CALENDARIO = {
    'LMV': {'primero': ['L'], 'otro': ['X', 'V']},
    'MJS': {'primero': ['M'], 'otro': ['J', 'S']},
}


def cargar_zonas(ruta=None):
    """GeoDataFrame con zona, dias, hora_inicio, hora_fin, en EPSG:32717."""
    Z = gpd.read_file(ruta or CONFIG['ZONAS_PATH'])
    faltan = {'zona', 'dias', 'hora_inicio', 'hora_fin'} - set(Z.columns)
    if faltan:
        raise RuntimeError(f"El archivo de zonas no tiene las columnas {sorted(faltan)}.")
    Z['zona'] = Z['zona'].astype(int)
    return Z.to_crs(CRS_METRICO).sort_values('zona').reset_index(drop=True)


def info_zona(Z, zona):
    fila = Z[Z['zona'] == zona]
    if fila.empty:
        raise RuntimeError(f"No existe la zona {zona}; hay {sorted(Z['zona'])}.")
    f = fila.iloc[0]
    return {'zona': int(f['zona']), 'dias': f['dias'],
            'hora_inicio': int(f['hora_inicio']), 'hora_fin': int(f['hora_fin'])}


def asignar_zonas(G, Z, guardar=True):
    """{nodo cliente: zona}. Si un nodo no cae en ninguna zona, va a la más cercana.

    Con guardar=True escribe el atributo 'zona' en cada nodo cliente.
    Devuelve (zona_de, n_fuera): n_fuera es cuántos nodos quedaron fuera de todas
    las zonas y se asignaron a la más cercana.
    """
    clientes = [n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'cliente']
    pts = gpd.GeoDataFrame(
        {'nodo': clientes},
        geometry=gpd.points_from_xy([G.nodes[n]['x'] for n in clientes],
                                    [G.nodes[n]['y'] for n in clientes]),
        crs="EPSG:4326").to_crs(CRS_METRICO)
    # sjoin_nearest da distancia 0 a los puntos dentro de un polígono. Si dos zonas
    # se tocan o se solapan, se queda la de número menor.
    j = gpd.sjoin_nearest(pts, Z[['zona', 'geometry']], how='left', distance_col='dist_m')
    j = j.sort_values(['nodo', 'zona']).drop_duplicates('nodo')
    zona_de = dict(zip(j['nodo'], j['zona'].astype(int)))
    n_fuera = int((j['dist_m'] > 0).sum())
    if guardar:
        for n, z in zona_de.items():
            G.nodes[n]['zona'] = z
    return zona_de, n_fuera


def dias_acumulados(dia):
    if dia not in DIAS_TIPO:
        raise RuntimeError(f"Día '{dia}' desconocido; use {list(DIAS_TIPO)}.")
    return DIAS_TIPO[dia]


def filtrar_zona(dict_demandas, mapa_punto, zona_de, zona):
    """Esquinas de la zona con su basura, y los puntos originales que atienden."""
    esq = {e: kg for e, kg in dict_demandas.items() if zona_de.get(e) == zona}
    mapa = {c: e for c, e in mapa_punto.items() if e in esq}
    return esq, mapa
