"""
src/mapa_grafo.py
Capas del grafo para el mapa de la portada (semana.py): las calles (aristas), los
nodos del grafo según su clase y las paradas de recolección (los clientes del
algoritmo, después de la compactación), con las esquinas que se fusionaron en cada
una.

Los datos van en un archivo aparte, grafo_mapa.js, junto a la portada. La página lo
carga solo cuando se enciende una capa, así la portada no se vuelve pesada. Es un
.js (y no un .json) para que funcione también al abrir la portada sin servidor.

Las paradas se arman como en main.py (preparar_instancia): basura de un día por
esquina, filtro por zona y fusión de esquinas cercanas de la misma calle. Por eso
son las mismas paradas que usa cada corrida.
"""
import json
import os

from src.config import CONFIG
from src.reporte_rutas import _coords_arista, _codificar

ARCHIVO = "grafo_mapa.js"
VERSION = 1
FUSION_M = 80.0            # el valor por defecto de main.py --fusion-m

# Clases de nodo de src/esquinas.construir_red, en el orden de la leyenda.
CLASES = {
    'esquina': "Esquina (3 o más calles)",
    'fin_calle': "Fin de calle",
    'paso': "Punto intermedio de una calle",
    'punto_propio': "Punto propio (calle sin esquina)",
    'transito': "Nodo de tránsito (fuera del área urbana)",
    'estacion': "Garaje",
    'relleno': "Relleno",
}


def _puntos(xy):
    """Lista de (lon, lat) codificada como enteros (1e-5 grados) con diferencias, sin simplificar."""
    out, px, py = [], 0, 0
    for x, y in xy:
        ix, iy = round(x * 1e5), round(y * 1e5)
        out += [ix - px, iy - py]
        px, py = ix, iy
    return out


def calles(G):
    """Aristas sin repetir el sentido contrario: {'doble': [...], 'un_sentido': [...]}, polilíneas codificadas."""
    vistas, out = set(), {'doble': [], 'un_sentido': []}
    for u, v in G.edges():
        k = frozenset((u, v))
        if k in vistas or u == v:
            continue
        vistas.add(k)
        tipo = 'doble' if G.has_edge(v, u) else 'un_sentido'
        out[tipo].append(_codificar(_coords_arista(G, u, v)))
    return out


def nodos(G, clase):
    """{clase: puntos codificados} de todos los nodos del grafo."""
    por = {}
    for n, d in G.nodes(data=True):
        c = clase.get(n, d.get('tipo_nodo') or 'otro')
        por.setdefault(c, []).append((d['x'], d['y']))
    return {c: _puntos(xy) for c, xy in por.items()}


def paradas(G, Z, reparto=None, fusion_m=FUSION_M, limite=None):
    """Paradas de cada zona con la basura de un día.

    Devuelve (lista, fusiones): cada parada es [lon, lat, zona, kg_dia, esquinas,
    puntos], donde esquinas cuenta las esquinas que atiende (1 si no se fusionó) y
    puntos los nodos cliente originales. fusiones son segmentos [lon, lat, lon, lat]
    de cada esquina fusionada a su parada.
    """
    import geopandas as gpd
    from src.compactacion import compactar_esquinas
    from src.demanda import calcular_demanda
    from src.zonas import asignar_zonas, filtrar_zona

    reparto = reparto or CONFIG['REPARTO']
    if limite is None:
        limite = gpd.read_file(CONFIG['POLIGONO_ZONA_PATH'])
    dem, st = calcular_demanda(G, limite, dias_acumulados=1.0, reparto=reparto, zonas=Z, verbose=False)
    zona_de, _ = asignar_zonas(G, Z, guardar=False)
    xy = lambda n: (round(G.nodes[n]['x'], 6), round(G.nodes[n]['y'], 6))
    lista, fusiones = [], []
    for z in sorted(int(x) for x in Z['zona']):
        esq, mapa = filtrar_zona(dem, st['mapa_punto'], zona_de, z)
        if not esq:
            continue
        clientes, kg, mapa_c = compactar_esquinas(G, esq, mapa, umbral_lateral_m=fusion_m, verbose=False)
        n_esq, n_pun = {}, {}
        for e in esq:
            p = mapa_c.get(e, e)
            n_esq[p] = n_esq.get(p, 0) + 1
            if p != e:
                fusiones.append([*xy(e), *xy(p)])
        for c, p in mapa_c.items():
            n_pun[p] = n_pun.get(p, 0) + 1
        for p in clientes:
            lista.append([*xy(p), z, round(kg[p], 1), n_esq.get(p, 1), n_pun.get(p, 0)])
    return lista, fusiones


def datos(G, Z, reparto=None, fusion_m=FUSION_M, limite=None):
    """Todo lo que dibuja la página, en un dict listo para JSON."""
    from src.esquinas import construir_red
    clase = construir_red(G)['clase']
    lista, fusiones = paradas(G, Z, reparto, fusion_m, limite)
    cal = calles(G)
    nod = nodos(G, clase)
    return {
        'version': VERSION, 'reparto': reparto or CONFIG['REPARTO'], 'fusion_m': fusion_m,
        'grafo': {'nodos': G.number_of_nodes(), 'aristas': G.number_of_edges(),
                  'calles': sum(len(v) for v in cal.values())},
        'clases': [[c, CLASES.get(c, c), len(nod[c]) // 2] for c in list(CLASES) + sorted(set(nod) - set(CLASES)) if c in nod],
        'calles': cal, 'nodos': nod, 'paradas': lista, 'fusiones': fusiones,
    }


def _clave(reparto, fusion_m):
    ruta = CONFIG['GRAFO_ZONA_PATH']
    return {'version': VERSION, 'reparto': reparto or CONFIG['REPARTO'], 'fusion_m': fusion_m,
            'grafo_bytes': os.path.getsize(ruta), 'grafo_mtime': int(os.path.getmtime(ruta))}


def vigente(carpeta, reparto=None, fusion_m=FUSION_M):
    """True si grafo_mapa.js existe y se hizo con el mismo grafo, reparto y fusión."""
    ruta = os.path.join(carpeta, ARCHIVO)
    if not os.path.exists(ruta) or not os.path.exists(CONFIG['GRAFO_ZONA_PATH']):
        return os.path.exists(ruta)
    try:
        with open(ruta, encoding="utf-8") as f:
            primera = f.readline()
        return json.loads(primera.split("=", 1)[1].strip().rstrip(";")) == _clave(reparto, fusion_m)
    except (ValueError, IndexError):
        return False


def escribir(carpeta, G, Z, reparto=None, fusion_m=FUSION_M, limite=None):
    """Escribe grafo_mapa.js en la carpeta. Devuelve (ruta, datos)."""
    d = datos(G, Z, reparto, fusion_m, limite)
    ruta = os.path.join(carpeta, ARCHIVO)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write("window.GRAFO_CLAVE = " + json.dumps(_clave(reparto, fusion_m)) + ";\n")
        f.write("window.GRAFO = " + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n")
    return ruta, d
