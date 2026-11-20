"""
src/compactacion.py  (v3)
==========================
Compactación de puntos de recolección: varios puntos que el camión atiende en una
misma parada se agrupan en un solo cliente, cuya demanda es la suma del grupo.

Reglas (heredadas del proyecto anterior):
  1. Callejones sin salida: un punto al que se entra y del que se sale por el mismo
     vecino (o un nodo fuente/sumidero) se atiende desde la primera intersección
     real; los recolectores caminan el tramo.
  2. Misma calle: dos puntos con el mismo nombre de calle (atributo 'name' de OSM)
     y a <= 80 m por la red EN AMBOS SENTIDOS se atienden en una sola parada.

Cambios respecto a la v2 (migración fiel del código heredado). Detalle y
justificación: docs/03_compactacion.md.
  a. Velocidad (hallazgo H10): la v2 calculaba un Dijkstra completo por cada par de
     puntos de la misma calle para preguntar solo si la distancia era <= 80 m. La v3
     hace UNA búsqueda por punto acotada a 80 m. El resultado es idéntico.
  b. Destino válido: en la v2, el destino de un callejón podía ser un nodo que no es
     punto de recolección (tránsito, garaje, relleno), y su demanda se trasladaba a
     ese nodo. La v3 deja ese callejón como su propio punto
     (exigir_destino_cliente=True; con False se reproduce la v2).
  c. La regla 2 se puede restringir a calles de un solo sentido
     (solo_un_sentido=True). Por defecto se conserva el comportamiento de la v2:
     calles de cualquier sentido.
  d. Demandas mayores a la capacidad del camión: dividir_demandas_grandes() parte
     un punto en varios clientes virtuales en el mismo lugar (entrega dividida).
  e. validar_cobertura(): comprueba que cada punto original esté cubierto.
"""

import math
from collections import defaultdict

import networkx as nx


# -----------------------------------------------------------------------
# Regla 1: callejones sin salida
# -----------------------------------------------------------------------
def identificar_callejones(G, clientes, depositos, vertederos,
                           exigir_destino_cliente=True):
    """{punto: destino} para los puntos que se atienden desde otro nodo.

    Un punto es candidato si tiene exactamente 1 predecesor y 1 sucesor y son el
    mismo nodo, o si es fuente (0 predecesores, 1 sucesor) o sumidero (1
    predecesor, 0 sucesores). Las cadenas se siguen hasta la primera intersección
    real.
    """
    no_fijos = set(depositos) | set(vertederos)
    set_clientes = set(clientes)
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
    descartados = 0
    for hoja in padre_directo:
        actual = padre_directo[hoja]
        visitados = {hoja}
        while actual in padre_directo and actual not in visitados:
            visitados.add(actual)
            actual = padre_directo[actual]
        if exigir_destino_cliente and actual not in set_clientes:
            descartados += 1
            continue
        mapa_final[hoja] = actual
    return mapa_final, descartados


# -----------------------------------------------------------------------
# Regla 2: misma calle, <= umbral en ambos sentidos
# -----------------------------------------------------------------------
def _es_un_sentido(data):
    oneway = data.get("oneway", False)
    if isinstance(oneway, str):
        return oneway.lower() in ("true", "yes", "1")
    return bool(oneway)


def nombres_calles(G, nodo, solo_un_sentido=False):
    """Nombres de las calles (aristas entrantes y salientes) que llegan al nodo."""
    nombres = set()
    for _, _, data in list(G.out_edges(nodo, data=True)) + list(G.in_edges(nodo, data=True)):
        if solo_un_sentido and not _es_un_sentido(data):
            continue
        name = data.get("name")
        if name is None:
            continue
        nombres.update(str(x) for x in name) if isinstance(name, list) else nombres.add(str(name))
    return nombres


def identificar_lados_calle(G, clientes, umbral_metros=80, excluir=None,
                            solo_un_sentido=False):
    """{miembro: representante} por unión de conjuntos (union-find)."""
    excluir = set(excluir or [])
    cli_set = [c for c in clientes if c not in excluir]

    calle_a_cli = defaultdict(list)
    for c in cli_set:
        for n in nombres_calles(G, c, solo_un_sentido):
            calle_a_cli[n].append(c)

    # Una búsqueda por punto, acotada al umbral: {punto: nodos a <= umbral}.
    candidatos = {c for m in calle_a_cli.values() if len(m) >= 2 for c in m}
    alcance = {c: nx.single_source_dijkstra_path_length(
                   G, c, cutoff=umbral_metros, weight='length')
               for c in candidatos}

    parent = {c: c for c in cli_set}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            # Mismo criterio de representante que la v2 (el de mayor ID).
            parent[(ra if ra < rb else rb)] = (rb if ra < rb else ra)

    for _, miembros in calle_a_cli.items():
        if len(miembros) < 2:
            continue
        for i, a in enumerate(miembros):
            for b in miembros[i + 1:]:
                if b in alcance[a] and a in alcance[b]:
                    union(a, b)

    return {c: find(c) for c in cli_set if find(c) != c}


# -----------------------------------------------------------------------
# Orquestador
# -----------------------------------------------------------------------
def compactar(G, dict_demandas, umbral_lateral_m=80.0, exigir_destino_cliente=True,
              solo_un_sentido=False, devolver_mapa=False, verbose=True):
    """Devuelve (clientes_finales, dict_demandas_compactado[, mapa_original_a_punto])."""
    garage = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
    relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
    clientes_orig = [n for n, d in G.nodes(data=True)
                     if d.get('tipo_nodo') == 'cliente' and n in dict_demandas]

    callejones, descartados = identificar_callejones(
        G, clientes_orig, [garage], [relleno], exigir_destino_cliente)
    if verbose:
        print(f"  Callejones detectados: {len(callejones)}"
              + (f" (descartados por destino no-cliente: {descartados})"
                 if exigir_destino_cliente else ""))

    lados = identificar_lados_calle(G, clientes_orig, umbral_metros=umbral_lateral_m,
                                    excluir=set(callejones.keys()),
                                    solo_un_sentido=solo_un_sentido)
    if verbose:
        print(f"  Compactaciones laterales: {len(lados)}"
              + (" (solo calles de un sentido)" if solo_un_sentido else ""))

    mapa_c2p = {}
    for c in clientes_orig:
        dest = c
        visto = set()
        while (dest in callejones or dest in lados) and dest not in visto:
            visto.add(dest)
            dest = callejones[dest] if dest in callejones else lados[dest]
        mapa_c2p[c] = dest

    mapa_p2c = defaultdict(list)
    for c, p in mapa_c2p.items():
        mapa_p2c[p].append(c)

    dict_compactado = {p: round(sum(dict_demandas.get(c, 0) for c in miembros), 3)
                       for p, miembros in mapa_p2c.items()}

    if verbose:
        n_o, n_c = len(clientes_orig), len(dict_compactado)
        print(f"  Compactación: {n_o} -> {n_c} (-{n_o - n_c}, {(n_o - n_c) / n_o * 100:.1f}%)")

    clientes_finales = list(dict_compactado.keys())
    if devolver_mapa:
        return clientes_finales, dict_compactado, mapa_c2p
    return clientes_finales, dict_compactado


# -----------------------------------------------------------------------
# Compactación sobre las esquinas (docs/03_compactacion.md, sección 1)
# -----------------------------------------------------------------------
def compactar_esquinas(G, dict_demandas_esquinas, mapa_punto_a_esquina,
                       umbral_lateral_m=80.0, solo_un_sentido=False, verbose=True):
    """Compactación cuando la basura ya está en las esquinas (src/esquinas.py).

    La regla 1 (callejones) ya no hace falta: al ubicar la basura en las esquinas,
    la de un callejón quedó en su esquina de entrada. Se aplica solo la regla 2
    (misma calle, <= umbral en ambos sentidos) entre esquinas: dos esquinas muy
    cercanas de la misma calle se atienden en una sola parada.

    Devuelve (clientes_finales, dict_demandas_compactado, mapa_original_a_punto),
    donde el mapa va de cada punto ORIGINAL del grafo a su cliente final (pasando
    por su esquina), para validar_cobertura y los mapas.
    """
    esquinas = list(dict_demandas_esquinas)
    lados = (identificar_lados_calle(G, esquinas, umbral_metros=umbral_lateral_m,
                                     solo_un_sentido=solo_un_sentido)
             if umbral_lateral_m > 0 else {})       # 0: cada esquina es su propio cliente

    def rep(n):
        visto = set()
        while n in lados and n not in visto:
            visto.add(n)
            n = lados[n]
        return n

    dict_compactado = defaultdict(float)
    for e, kg in dict_demandas_esquinas.items():
        dict_compactado[rep(e)] += kg
    dict_compactado = {p: round(kg, 3) for p, kg in dict_compactado.items()}
    mapa_c2p = {c: rep(e) for c, e in mapa_punto_a_esquina.items()}
    if verbose:
        n_e, n_c = len(esquinas), len(dict_compactado)
        print(f"  Fusión de esquinas cercanas (misma calle, <= {umbral_lateral_m:.0f} m): "
              f"{len(lados)} | {n_e} esquinas -> {n_c} clientes "
              f"(-{(n_e - n_c) / n_e * 100:.1f}%) | {len(mapa_c2p)} puntos originales")
    return list(dict_compactado), dict_compactado, mapa_c2p


# -----------------------------------------------------------------------
# Entrega dividida para demandas mayores a la capacidad
# -----------------------------------------------------------------------
def dividir_demandas_grandes(G, clientes, dict_demandas, capacidad_kg,
                             fraccion_max=1.0, verbose=True):
    """Parte cada punto con demanda > fraccion_max * capacidad en k clientes virtuales.

    Cada cliente virtual es un nodo nuevo en el MISMO lugar, unido al nodo real por
    dos aristas de longitud 0. El resto del sistema (matriz de distancias, caminos,
    evaluación) lo trata como cualquier otro cliente, sin cambios. Un nodo virtual
    nunca aparece como nodo intermedio de un camino mínimo: su único vecino es el
    nodo real, y un camino mínimo no repite nodos.

    Debe llamarse DESPUÉS de compactar: un nodo virtual cumple la regla de callejón
    y la compactación lo volvería a fusionar.
    """
    limite = capacidad_kg * fraccion_max
    clientes_out, demandas_out = [], {}
    n_div = 0
    for n in clientes:
        d = dict_demandas[n]
        k = max(1, math.ceil(d / limite - 1e-9))
        if k == 1:
            clientes_out.append(n)
            demandas_out[n] = d
            continue
        n_div += 1
        parte = d / k
        clientes_out.append(n)
        demandas_out[n] = parte
        datos = G.nodes[n]
        for i in range(1, k):
            v = f"{n}_v{i}"
            G.add_node(v, x=datos['x'], y=datos['y'], tipo_nodo='cliente',
                       parroquia=datos.get('parroquia', ''), virtual_de=n)
            G.add_edge(n, v, length=0.0)
            G.add_edge(v, n, length=0.0)
            clientes_out.append(v)
            demandas_out[v] = parte
    if verbose and n_div:
        print(f"  Entrega dividida: {n_div} puntos superan {limite / 1000:.1f} t "
              f"-> {len(clientes_out) - len(clientes)} clientes virtuales agregados")
    return clientes_out, demandas_out


def validar_cobertura(rutas, mapa_original_a_punto, G=None):
    """True si todo punto original queda cubierto por algún cliente visitado.

    Un cliente virtual cuenta como visita a su nodo real (atributo 'virtual_de').
    Devuelve (completa, faltantes).
    """
    visitados = set()
    for r in rutas:
        for n in r:
            visitados.add(n)
            if G is not None and n in G.nodes and G.nodes[n].get('virtual_de') is not None:
                visitados.add(G.nodes[n]['virtual_de'])
    faltantes = [c for c, p in mapa_original_a_punto.items() if p not in visitados]
    return len(faltantes) == 0, faltantes


if __name__ == "__main__":
    import sys
    import time
    sys.path.append(".")
    import osmnx as ox
    from src.config import CONFIG

    G = ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])
    clientes = [n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'cliente']
    demanda_unitaria = {c: 1.0 for c in clientes}
    for etiqueta, kw in [("v2 (heredada)", dict(exigir_destino_cliente=False)),
                         ("v3 (por defecto)", dict()),
                         ("v3, solo calles de un sentido", dict(solo_un_sentido=True))]:
        print(f"\n--- {etiqueta} ---")
        t = time.time()
        cf, _ = compactar(G, demanda_unitaria, **kw)
        print(f"  Tiempo: {time.time() - t:.1f} s")
