"""
src/vrp_problem.py
====================
Construye la matriz de distancias/caminos del problema VRP, a partir de los
clientes ya compactados y el grafo de zona.

Diferencias respecto al original:
  1. Recibe G, clientes, demandas, garage y relleno como PARÁMETROS, en vez de
     calcularlos como efecto colateral de `import pipeline_compactación` dentro de
     __init__.
  2. Usa scipy (matrices numpy) en vez de diccionarios Python para la matriz de
     distancias/caminos (hallazgo H7: el original podía requerir decenas de GB de
     RAM con miles de clientes).
"""

import numpy as np
import networkx as nx
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra


class VRPSystem:
    def __init__(self, G, clientes, dict_demandas, garage, landfill):
        self.city_graph = G
        self.customers = list(clientes)
        self.garage = garage
        self.landfill = landfill

        for n in self.customers:
            kg = dict_demandas.get(n, 0.0)
            G.nodes[n]['demanda'] = kg / 1000.0
            G.nodes[n]['demand'] = kg / 1000.0

        print("Verificando conectividad Garage <-> Relleno...")
        try:
            d = nx.shortest_path_length(G, garage, landfill, weight='length')
            print(f"  [OK] {d/1000:.2f} km")
        except nx.NetworkXNoPath:
            raise RuntimeError(
                "Garage y Relleno no están conectados en el grafo recibido "
                "(hallazgo H8 del informe: se aborta en vez de continuar en silencio)."
            )

        self.nodes_of_interest = self.customers + [garage, landfill]

        print("Calculando matriz de distancias (scipy)...")
        all_nodes = list(G.nodes())
        self._node_to_idx = {n: i for i, n in enumerate(all_nodes)}
        self._idx_to_node = all_nodes

        n = len(all_nodes)
        # Aristas paralelas (u->v más de una vez, frecuente en grafos de OSM): se
        # conserva la MÁS CORTA. csr_matrix SUMA las entradas duplicadas, así que
        # pasarlas tal cual daría una longitud igual a la suma de las paralelas.
        mas_corta = {}
        for u, v, data in G.edges(data=True):
            k = (self._node_to_idx[u], self._node_to_idx[v])
            L = data.get('length', 1.0)
            if k not in mas_corta or L < mas_corta[k]:
                mas_corta[k] = L
        self.n_aristas_paralelas = G.number_of_edges() - len(mas_corta)
        if self.n_aristas_paralelas:
            print(f"  Aristas paralelas reducidas a la más corta: {self.n_aristas_paralelas}")
        rows = [k[0] for k in mas_corta]
        cols = [k[1] for k in mas_corta]
        weights = list(mas_corta.values())
        adj = csr_matrix((weights, (rows, cols)), shape=(n, n))

        interest_idx = [self._node_to_idx[nd] for nd in self.nodes_of_interest]
        dist_matrix, predecessors = dijkstra(
            adj, directed=True, indices=interest_idx, return_predecessors=True
        )
        self._dist_matrix = dist_matrix
        self._predecessors = predecessors
        self._interest_pos = {nd: i for i, nd in enumerate(self.nodes_of_interest)}
        print(f"  [OK] Matriz: {dist_matrix.shape[0]} x {dist_matrix.shape[1]}")

    def get_dist_km(self, u, v):
        i = self._interest_pos.get(u)
        j = self._node_to_idx.get(v)
        if i is None or j is None:
            return float('inf')
        d = self._dist_matrix[i, j]
        return (d / 1000.0) if np.isfinite(d) else float('inf')

    def get_path(self, u, v):
        i = self._interest_pos.get(u)
        j = self._node_to_idx.get(v)
        if i is None or j is None or not np.isfinite(self._dist_matrix[i, j]):
            return []
        u_idx = self._node_to_idx[u]
        path_idx = [j]
        cur = j
        while cur != u_idx:
            cur = self._predecessors[i, cur]
            if cur == -9999:
                return []
            path_idx.append(cur)
        path_idx.reverse()
        return [self._idx_to_node[k] for k in path_idx]


if __name__ == "__main__":
    import sys
    sys.path.append(".")
    from src.config import CONFIG
    from src.pipeline_demanda import calcular_demanda
    from src.compactacion import compactar

    G, dict_demandas, stats = calcular_demanda(
        grafo_zona_path=CONFIG['GRAFO_ZONA_PATH'],
        polygon_path=CONFIG['POLIGONO_ZONA_PATH'],
        total_basura_ton=CONFIG['MAX_BASURA_SUBGRAFO'],
    )
    clientes_finales, dict_demandas = compactar(G, dict_demandas)

    garage = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
    relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')

    vrp = VRPSystem(G, clientes_finales, dict_demandas, garage, relleno)
    print("\nPrueba rápida:", vrp.get_dist_km(garage, clientes_finales[0]), "km")