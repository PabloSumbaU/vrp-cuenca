"""
src/compactacion.py  (v2 -- migración fiel del original)
===========================================================
CORRECCIÓN IMPORTANTE: la primera versión de este archivo fue una reconstrucción
"a ciegas" basada solo en la descripción de explicacion_codigo.md, porque se asumió
por error que no se tenía el código original de la Celda 2.5. Sí se tenía -- estaba
en pipeline_compactación.py, archivo que ya se había compartido al inicio de la
conversación. Esta versión es una migración fiel de ese código real, adaptada solo
en forma (funciones reutilizables) pero NO en lógica.

Dos diferencias clave que explican por qué la primera versión fallaba (ver
docs/04_accesibilidad_compactacion.md para el detalle):
  1. identificar_callejones usa el grafo DIRIGIDO (predecessors/successors), no
     "grado 1" sobre el grafo no dirigido -- es más estricto.
  2. identificar_lados_calle SÍ filtra por nombre de calle (atributo 'name' de OSM).
     Esto es lo que faltaba en la primera versión y causaba que se fusionaran nodos
     de calles distintas que solo estaban geográficamente cerca.
"""

import threading
from collections import defaultdict

import networkx as nx


# -----------------------------------------------------------------------
# Colapso de callejones sin salida
# -----------------------------------------------------------------------
def identificar_callejones(G, clientes, depositos, vertederos):
    """
    Un cliente es candidato a colapsar si:
      - tiene exactamente 1 predecesor y 1 sucesor, y son el MISMO nodo (entras y
        sales por el mismo vecino -- callejón real), o
      - no tiene predecesores y tiene 1 sucesor (nodo fuente, típico de sentido único), o
      - tiene 1 predecesor y no tiene sucesores (nodo sumidero).
    Las cadenas de candidatos se siguen hasta llegar a un nodo que NO sea candidato
    (una intersección real), que es el destino final.
    """
    no_fijos = set(depositos) | set(vertederos)
    padre_directo = {}
    for c in clientes:
        if c in no_fijos:
            continue
        pred = set(G.predecessors(c))
        suc = set(G.successors(c))
        if len(pred) == 1 and len(suc) == 1 and pred == suc:
            padre_directo[c] = next(iter(pred))
        elif len(pred) == 0 and len(suc) == 1:
            padre_directo[c] = next(iter(suc))
        elif len(pred) == 1 and len(suc) == 0:
            padre_directo[c] = next(iter(pred))

    mapa_final = {}
    for hoja in padre_directo:
        actual = padre_directo[hoja]
        visitados = {hoja}
        while actual in padre_directo and actual not in visitados:
            visitados.add(actual)
            actual = padre_directo[actual]
        mapa_final[hoja] = actual
    return mapa_final


# -----------------------------------------------------------------------
# Fusión lateral (misma calle, <80 m en ambos sentidos)
# -----------------------------------------------------------------------
def _nombres_calles_oneway(G, nodo):
    """Nombres de calle de todas las aristas (entrantes y salientes) incidentes al nodo."""
    nombres_oneway = set()
    nombres_doble = set()

    for _, _, data in list(G.edges(nodo, data=True)) + list(G.in_edges(nodo, data=True)):
        oneway = data.get("oneway", False)
        if isinstance(oneway, str):
            oneway = oneway.lower() in ("true", "yes", "1")
        else:
            oneway = bool(oneway)

        name = data.get("name")
        if name is None:
            continue
        names_set = set(str(x) for x in name) if isinstance(name, list) else {str(name)}

        if oneway:
            nombres_oneway.update(names_set)
        else:
            nombres_doble.update(names_set)

    return nombres_oneway | nombres_doble


class MatrizDistancias:
    """Caché de distancias de red (Dijkstra) entre pares de nodos, thread-safe."""

    def __init__(self, G):
        self.G = G
        self.cache = {}
        self._lock = threading.Lock()

    def get_distance(self, a, b):
        key = (a, b)
        with self._lock:
            if key in self.cache:
                return self.cache[key]
        try:
            d = nx.shortest_path_length(self.G, a, b, weight='length')
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            d = float('inf')
        with self._lock:
            self.cache[key] = d
        return d


def identificar_lados_calle(G, clientes, matriz, umbral_metros=80, excluir=None):
    """
    Agrupa clientes que comparten nombre de calle Y están a <=umbral_metros en AMBOS
    sentidos (la red es dirigida, así que get_distance(a,b) puede diferir de
    get_distance(b,a) por calles de sentido único).
    """
    excluir = set(excluir or [])
    cli_set = [c for c in clientes if c not in excluir]

    cli_a_calles = {c: (_nombres_calles_oneway(G, c) if c in G.nodes else set())
                     for c in cli_set}

    calle_a_cli = defaultdict(list)
    for c, nombres in cli_a_calles.items():
        for n in nombres:
            calle_a_cli[n].append(c)

    parent = {c: c for c in cli_set}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[(ra if ra < rb else rb)] = (rb if ra < rb else ra)

    for _, miembros in calle_a_cli.items():
        if len(miembros) < 2:
            continue
        for i, a in enumerate(miembros):
            for b in miembros[i + 1:]:
                if (matriz.get_distance(a, b) <= umbral_metros and
                        matriz.get_distance(b, a) <= umbral_metros):
                    union(a, b)

    return {c: find(c) for c in cli_set if find(c) != c}


# -----------------------------------------------------------------------
# Orquestador (equivalente a compactar_clientes_operativos del original)
# -----------------------------------------------------------------------
def compactar(G, dict_demandas, umbral_lateral_m=80.0, verbose=True):
    """
    Misma firma que la v1 (para no romper nada aguas abajo), pero con la lógica real
    del original por dentro.
    """
    garage = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
    relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
    clientes_orig = [n for n, d in G.nodes(data=True)
                      if d.get('tipo_nodo') == 'cliente' and n in dict_demandas]

    callejones = identificar_callejones(G, clientes_orig, [garage], [relleno])
    if verbose:
        print(f"  Callejones detectados: {len(callejones)}")

    matriz = MatrizDistancias(G)
    lados = identificar_lados_calle(G, clientes_orig, matriz,
                                     umbral_metros=umbral_lateral_m,
                                     excluir=set(callejones.keys()))
    if verbose:
        print(f"  Compactaciones laterales: {len(lados)}")

    mapa_c2p = {}
    for c in clientes_orig:
        if c in callejones:
            dest = callejones[c]
            while dest in callejones:
                dest = callejones[dest]
            while dest in lados:
                dest = lados[dest]
        elif c in lados:
            dest = lados[c]
            while dest in callejones:
                dest = callejones[dest]
            while dest in lados:
                dest = lados[dest]
        else:
            dest = c
        mapa_c2p[c] = dest

    mapa_p2c = defaultdict(list)
    for c, p in mapa_c2p.items():
        mapa_p2c[p].append(c)

    dict_demandas_compactado = {
        p: round(sum(dict_demandas.get(c, 0) for c in miembros), 2)
        for p, miembros in mapa_p2c.items()
    }

    if verbose:
        n_o, n_c = len(clientes_orig), len(dict_demandas_compactado)
        print(f"  Compactación: {n_o} -> {n_c} (-{n_o - n_c}, {(n_o - n_c) / n_o * 100:.1f}%)")

    clientes_finales = list(dict_demandas_compactado.keys())
    return clientes_finales, dict_demandas_compactado


if __name__ == "__main__":
    import sys
    sys.path.append(".")
    import osmnx as ox
    from src.config import CONFIG
    from src.pipeline_demanda import calcular_demanda

    G, dict_demandas, stats = calcular_demanda(
        grafo_zona_path=CONFIG['GRAFO_ZONA_PATH'],
        polygon_path=CONFIG['POLIGONO_ZONA_PATH'],
        total_basura_ton=CONFIG['MAX_BASURA_SUBGRAFO'],
    )
    clientes_finales, dict_demandas = compactar(G, dict_demandas)
    print(f"\nTotal basura conservada tras compactar: {sum(dict_demandas.values()):.2f} kg")