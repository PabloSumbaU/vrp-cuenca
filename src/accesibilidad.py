"""
src/accesibilidad.py
======================
Verifica que cada nodo-cliente sea alcanzable en AMBOS sentidos (Garaje->Cliente y
Cliente->Vertedero) sobre la red DIRIGIDA (respeta sentido único). Un nodo sin ruta
en algún sentido se excluye de la lista de clientes -- no se borra del grafo, solo se
re-etiqueta 'no_accesible', para dejar rastro de qué se excluyó y por qué.

Es opcional (main.py --check-accesibilidad): recorte.py conserva solo la componente
fuertemente conexa, así que todo cliente tiene ida y vuelta por construcción.

El código heredado lo hacía en un bucle serial aunque importaba ThreadPoolExecutor
sin usarlo; aquí se paraleliza.
"""

import networkx as nx
from concurrent.futures import ThreadPoolExecutor, as_completed


def verificar_accesibilidad(G, max_workers=4):
    garage = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
    relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
    clientes = [n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'cliente']

    def es_accesible(c):
        try:
            ok = nx.has_path(G, garage, c) and nx.has_path(G, c, relleno)
            return c, ok
        except nx.NodeNotFound:
            return c, False

    excluidos = []
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futuros = {ex.submit(es_accesible, c): c for c in clientes}
        for fut in as_completed(futuros):
            c, ok = fut.result()
            if not ok:
                G.nodes[c]['tipo_nodo'] = 'no_accesible'
                excluidos.append(c)

    print(f"Clientes verificados: {len(clientes)} | excluidos (sin ruta en ambos sentidos): {len(excluidos)}")
    return G, excluidos


if __name__ == "__main__":
    import sys
    sys.path.append(".")
    import osmnx as ox
    from src.config import CONFIG

    G = ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])
    G, excluidos = verificar_accesibilidad(G)
    # Solo informa: el archivo del grafo no se modifica.
    if excluidos:
        print(f"Primeros excluidos: {excluidos[:10]}")
