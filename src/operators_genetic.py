"""
src/operators_genetic.py
==========================
Operadores del algoritmo genético: reparación ("recoger al pasar"), evaluación
(split + costo), población inicial (vecino más cercano y aleatoria), cruce y
mutaciones. Detalle: docs/04_algoritmo.md.
"""

import random

import numpy as np

from src.config import CONFIG
from src.costos import aptitud
from src.simulacion import velocidad, servicio_h, jornada_efectiva_h


def repair_chromosome(chromosome, system):
    """Reparación compilada (src/reparacion_numba.py); mismo resultado que
    repair_chromosome_python, que queda como referencia de validación."""
    from src.reparacion_numba import repair_chromosome_numba
    return repair_chromosome_numba(chromosome, system)


def repair_chromosome_python(chromosome, system):
    """
    Reparación ("recoger al pasar"): si el camino hacia el siguiente cliente pasa por
    clientes todavía no visitados, se los adelanta en el cromosoma. Simula cada
    camión con su propio reloj y su propia carga (H1: el código heredado usaba un
    único reloj para todo el cromosoma).

    Para cada cliente decide, llenando el camión mientras quepa, si el camión actual
    puede atenderlo, si antes debe ir al relleno a descargar, o si hace falta un
    camión nuevo que sale del garaje (la descarga intermedia solo si al camión le
    quedan viajes: MAX_VIAJES_POR_RUTA, decisión D12). Recién entonces recorre el camino desde ese
    punto e inserta los clientes intermedios que caben en la carga y en la jornada
    de ESE camión. Sus cortes no son los definitivos: los decide el split.
    """
    pending = list(chromosome)
    repaired = []
    unvisited_set = set(pending)

    garage, landfill = system.garage, system.landfill
    get_dist_km, get_path = system.get_dist_km, system.get_path
    nodes_data = system.city_graph.nodes
    cap, shift = CONFIG['MAX_CAPACITY'], jornada_efectiva_h()
    h_rec = CONFIG['MAX_COLLECTION_TIME']
    t_lf = CONFIG['LANDFILL_TIME_H']
    max_viajes = CONFIG['MAX_VIAJES_POR_RUTA']
    # Tramos hacia y desde el relleno (src/simulacion.py: lleno al relleno, vacío
    # desde el relleno y regreso al garaje).
    v_full = CONFIG['SPEED_FULL_TO_LANDFILL']
    v_empty = CONFIG['SPEED_EMPTY_TO_ZONE']
    d_rg = get_dist_km(landfill, garage)
    # Descarga final + regreso al garaje.
    t_dump_garage = t_lf + d_rg / velocidad(landfill, garage, d_rg, garage, landfill)

    current_node, current_load, current_time = garage, 0.0, 0.0
    t_first = None          # llegada al primer cliente del camión actual
    viajes = 1              # viaje al relleno en curso del camión actual

    def en_ventana(t_fin_servicio, t_llegada):
        inicio = t_llegada if t_first is None else t_first
        return t_fin_servicio - inicio <= h_rec

    for customer in pending:
        if customer not in unvisited_set:
            continue
        d_c = nodes_data[customer].get('demand', 1.0)

        # 1. ¿Desde dónde sale el camión hacia este cliente?
        dist = get_dist_km(current_node, customer)
        t_to = dist / velocidad(current_node, customer, dist, garage, landfill)
        t_c_dump = get_dist_km(customer, landfill) / v_full
        t_fin = current_time + t_to + servicio_h(d_c)
        cabe = (current_load + d_c <= cap and t_fin + t_c_dump + t_dump_garage <= shift
                and en_ventana(t_fin, current_time + t_to))
        if not cabe:
            t_at_dump = current_time + get_dist_km(current_node, landfill) / v_full + t_lf
            t_dump_c = get_dist_km(landfill, customer) / v_empty
            t_fin = t_at_dump + t_dump_c + servicio_h(d_c)
            descarga_intermedia = (viajes < max_viajes and current_load + d_c > cap and d_c <= cap and
                                   t_fin + t_c_dump + t_dump_garage <= shift
                                   and en_ventana(t_fin, t_at_dump + t_dump_c))
            if descarga_intermedia:
                current_node, current_load, current_time = landfill, 0.0, t_at_dump
                viajes += 1
            else:
                current_node, current_load, current_time = garage, 0.0, 0.0
                t_first = None
                viajes = 1

        # 2. Recoger al pasar los clientes pendientes del camino, si caben en ESTE camión.
        path = get_path(current_node, customer)
        for b in path[1:-1]:
            if b not in unvisited_set:
                continue
            d_b = nodes_data[b].get('demand', 1.0)
            if current_load + d_b > cap:
                continue
            dist_b = get_dist_km(current_node, b)
            t_b = dist_b / velocidad(current_node, b, dist_b, garage, landfill)
            t_fin_b = current_time + t_b + servicio_h(d_b)
            if (t_fin_b + get_dist_km(b, landfill) / v_full + t_dump_garage > shift
                    or not en_ventana(t_fin_b, current_time + t_b)):
                continue
            if t_first is None:
                t_first = current_time + t_b
            repaired.append(b)
            unvisited_set.discard(b)
            current_load += d_b
            current_time += t_b + servicio_h(d_b)
            current_node = b

        # 3. Atender al cliente.
        dist = get_dist_km(current_node, customer)
        repaired.append(customer)
        unvisited_set.discard(customer)
        current_time += dist / velocidad(current_node, customer, dist, garage, landfill)
        if t_first is None:
            t_first = current_time
        current_time += servicio_h(d_c)
        current_load += d_c
        current_node = customer

    return repaired


def evaluate_chromosome(chromosome, system, con_desglose=False):
    """
    Corta el cromosoma en camiones con la partición óptima (src/split.py) y calcula
    su aptitud: costo en USD (src/costos.py, docs/05_costos.md).

    Devuelve (aptitud, rutas), o (aptitud, rutas, {'km', 'eventos', 'camiones'})
    con con_desglose=True. Los eventos de deadheading no se cuentan aquí (exigen
    recorrer los caminos, que es lo más caro): vienen como None, y main.py los
    cuenta para la mejor solución con split.contar_eventos.
    """
    from src.split import decodificar
    km, routes = decodificar(chromosome, system)
    fitness = aptitud(km, len(routes))
    if con_desglose:
        return fitness, routes, {'km': km, 'eventos': None, 'camiones': len(routes)}
    return fitness, routes


def create_individual(node_list):
    """Individuo completamente aleatorio (igual que en el código heredado)."""
    ind = node_list.copy()
    random.shuffle(ind)
    return ind


def create_nearest_neighbor_individual(system, randomness=0.3):
    """Vecino más cercano: desde el garaje, elige al azar entre el `randomness` (fracción)
    de los clientes no visitados más cercanos. Igual que en el código heredado.

    Versión con numpy sobre la matriz de distancias del split: consume el generador
    aleatorio igual que create_nearest_neighbor_individual_python (random.choice
    sobre los k más cercanos) y, como ella, desempata por el identificador del nodo:
    elige el mismo cliente."""
    import numpy as np
    from src.split import preparar
    d = preparar(system)
    D, pos = d['D'], d['pos']
    nodos = d['nodos']
    orden = sorted(system.customers, key=lambda n: (isinstance(n, str), n))
    rango = np.zeros(len(nodos), np.int64)
    for k_, n in enumerate(orden):
        rango[pos[n]] = k_
    restantes = np.array([pos[c] for c in system.customers], np.int64)
    actual = d['g']
    ruta = []
    while restantes.size:
        dist = D[actual, restantes]
        k = min(max(1, int(restantes.size * randomness)), restantes.size)
        i = random.choice(range(k))                 # mismo consumo que random.choice(lista[:k])
        elegido = np.lexsort((rango[restantes], dist))[i]
        actual = int(restantes[elegido])
        ruta.append(nodos[actual])
        restantes = np.delete(restantes, elegido)
    return ruta


def create_nearest_neighbor_individual_python(system, randomness=0.3):
    """Referencia de validación de create_nearest_neighbor_individual."""
    unvisited = set(system.customers)
    route = []

    garage = system.garage
    get_dist_km = system.get_dist_km
    current = garage

    while unvisited:
        distances = [(get_dist_km(current, node), node) for node in unvisited]
        distances.sort()

        k = max(1, int(len(distances) * randomness))
        k = min(k, len(distances))

        chosen_dist, chosen_node = random.choice(distances[:k])

        route.append(chosen_node)
        unvisited.remove(chosen_node)
        current = chosen_node

    return route


def _matriz(vrp):
    """(D, pos): km entre puntos de interés (la misma matriz del split) y posición de
    cada nodo en ella."""
    from src.split import preparar
    d = preparar(vrp)
    return d['D'], d['pos']


def _posiciones(ind, pos):
    return np.fromiter((pos[n] for n in ind), np.int64, len(ind))


# Operadores con numpy sobre la matriz de distancias. Dan el mismo resultado que las
# versiones *_python (referencia, al final del archivo): mismos empates (orden
# estable), mismas sumas (de izquierda a derecha) y el mismo consumo del generador
# aleatorio. Lo comprueba tests/test_reparacion.py.

def greedy_subtour_crossover(vrp, parent1, parent2, k_neighbors=20):
    """Cruce por subtours cercanos: copia del padre 1 un barrio de k_neighbors clientes
    alrededor de un centro al azar y completa con el orden del padre 2. Igual que en el
    código heredado."""
    size = len(parent1)
    if size < 3:
        return parent1.copy()
    center_node = random.choice(parent1)
    D, pos = _matriz(vrp)
    p1 = _posiciones(parent1, pos)
    c = pos[center_node]
    dist = D[c, p1] + D[p1, c]
    k = min(k_neighbors, size)
    cluster_set = {parent1[i] for i in np.argsort(dist, kind='stable')[:k]}

    child = [-1] * size
    for i in range(size):
        if parent1[i] in cluster_set:
            child[i] = parent1[i]
    current_p2_idx = 0
    for i in range(size):
        if child[i] == -1:
            while parent2[current_p2_idx] in cluster_set:
                current_p2_idx += 1
            child[i] = parent2[current_p2_idx]
            current_p2_idx += 1
    return child


def mutate(vrp, ind, n_closest=15):
    """Intercambia un cliente al azar con uno de sus n_closest clientes más cercanos.
    Igual que en el código heredado."""
    if len(ind) < 2:
        return ind
    a_idx = random.randrange(len(ind))
    D, pos = _matriz(vrp)
    otros = np.delete(np.arange(len(ind)), a_idx)
    dist = D[pos[ind[a_idx]], _posiciones(ind, pos)[otros]]
    k = min(n_closest, len(otros))
    i = random.choice(range(k))                     # mismo consumo que random.choice(lista[:k])
    b_idx = int(otros[np.argsort(dist, kind='stable')[i]])
    ind[a_idx], ind[b_idx] = ind[b_idx], ind[a_idx]
    return ind


def smart_inversion_mutation(vrp, ind):
    """Invierte un tramo al azar si eso acorta su distancia en km (un paso de 2-opt).
    Igual que en el código heredado."""
    if len(ind) < 3:
        return ind
    i, j = sorted(random.sample(range(len(ind)), 2))
    D, pos = _matriz(vrp)
    seg = _posiciones(ind[i:j + 1], pos)
    prev = pos[ind[i - 1]] if i > 0 else pos[vrp.garage]
    post = pos[ind[j + 1]] if j < len(ind) - 1 else pos[vrp.landfill]
    # cumsum suma de izquierda a derecha, igual que el bucle de la referencia.
    actual = np.cumsum(np.concatenate(([D[prev, seg[0]] + D[seg[-1], post]], D[seg[:-1], seg[1:]])))[-1]
    nuevo = np.cumsum(np.concatenate(([D[prev, seg[-1]] + D[seg[0], post]],
                                      D[seg[:0:-1], seg[-2::-1]])))[-1]
    if nuevo < actual:
        ind[i:j + 1] = reversed(ind[i:j + 1])
    return ind


# ---------------------------------------------------------------------------
# Operadores sobre posiciones (Hito 9; los usa main.py con src/evaluador.py)
# ---------------------------------------------------------------------------
# El cromosoma es un arreglo de posiciones en la matriz D (split.preparar). Hacen lo
# mismo que los operadores de arriba, con el mismo consumo del generador aleatorio:
# random.choice y random.randrange sobre la misma longitud, mismos empates (orden
# estable) y las mismas sumas.

def _k_menores(dist, k):
    """Los k primeros índices de np.argsort(dist, kind='stable'), sin ordenar todo:
    se toman los candidatos con distancia <= la k-ésima (incluidos los empates) y
    solo esos se ordenan; como están en orden de índice, el orden estable es el
    mismo."""
    if k >= len(dist):
        return np.argsort(dist, kind='stable')[:k]
    kesima = np.partition(dist, k - 1)[k - 1]
    cand = np.flatnonzero(dist <= kesima)
    return cand[np.argsort(dist[cand], kind='stable')[:k]]


def cruce_pos(vrp, p1, p2, k_neighbors=20):
    """greedy_subtour_crossover sobre posiciones."""
    size = len(p1)
    if size < 3:
        return p1.copy()
    c = random.choice(p1)
    D, _ = _matriz(vrp)
    dist = D[c, p1] + D[p1, c]
    k = min(k_neighbors, size)
    en_barrio = np.zeros(D.shape[0], bool)
    en_barrio[p1[_k_menores(dist, k)]] = True
    hijo = p1.copy()
    huecos = ~en_barrio[p1]
    hijo[huecos] = p2[~en_barrio[p2]]
    return hijo


def mutar_pos(vrp, ind, n_closest=15):
    """mutate sobre posiciones (cambia `ind`)."""
    if len(ind) < 2:
        return ind
    a_idx = random.randrange(len(ind))
    D, _ = _matriz(vrp)
    otros = np.delete(np.arange(len(ind)), a_idx)
    dist = D[ind[a_idx], ind[otros]]
    k = min(n_closest, len(otros))
    i = random.choice(range(k))
    b_idx = int(otros[_k_menores(dist, k)[i]])
    ind[a_idx], ind[b_idx] = ind[b_idx], ind[a_idx]
    return ind


def inversion_pos(vrp, ind):
    """smart_inversion_mutation sobre posiciones (cambia `ind`)."""
    if len(ind) < 3:
        return ind
    i, j = sorted(random.sample(range(len(ind)), 2))
    d = _datos_split(vrp)
    D = d['D']
    seg = ind[i:j + 1]
    prev = ind[i - 1] if i > 0 else d['g']
    post = ind[j + 1] if j < len(ind) - 1 else d['r']
    actual = np.cumsum(np.concatenate(([D[prev, seg[0]] + D[seg[-1], post]], D[seg[:-1], seg[1:]])))[-1]
    nuevo = np.cumsum(np.concatenate(([D[prev, seg[-1]] + D[seg[0], post]],
                                      D[seg[:0:-1], seg[-2::-1]])))[-1]
    if nuevo < actual:
        ind[i:j + 1] = seg[::-1].copy()
    return ind


def _datos_split(vrp):
    from src.split import preparar
    return preparar(vrp)


# ---------------------------------------------------------------------------
# Referencias en Python puro (validación)
# ---------------------------------------------------------------------------
def greedy_subtour_crossover_python(vrp, parent1, parent2, k_neighbors=20):
    """Cruce por subtours cercanos: copia del padre 1 un barrio de k_neighbors clientes
    alrededor de un centro al azar y completa con el orden del padre 2. Igual que en el
    código heredado."""
    size = len(parent1)
    if size < 3:
        return parent1.copy()

    center_node = random.choice(parent1)
    get_dist_km = vrp.get_dist_km

    distances = []
    for node in parent1:
        dist = get_dist_km(center_node, node) + get_dist_km(node, center_node)
        distances.append((dist, node))

    distances.sort(key=lambda x: x[0])

    k = min(k_neighbors, size)
    cluster_set = {n for _, n in distances[:k]}

    child = [-1] * size
    for i in range(size):
        if parent1[i] in cluster_set:
            child[i] = parent1[i]

    current_p2_idx = 0
    for i in range(size):
        if child[i] == -1:
            while parent2[current_p2_idx] in cluster_set:
                current_p2_idx += 1
            child[i] = parent2[current_p2_idx]
            current_p2_idx += 1

    return child


def mutate_python(vrp, ind, n_closest=15):
    """Intercambia un cliente al azar con uno de sus n_closest clientes más cercanos.
    Igual que en el código heredado."""
    if len(ind) < 2:
        return ind

    a_idx = random.randrange(len(ind))
    node_a = ind[a_idx]
    get_dist_km = vrp.get_dist_km

    distances = []
    for idx, node_b in enumerate(ind):
        if idx != a_idx:
            dist = get_dist_km(node_a, node_b)
            distances.append((dist, idx))

    distances.sort(key=lambda x: x[0])
    k = min(n_closest, len(distances))

    b_idx = random.choice(distances[:k])[1]
    ind[a_idx], ind[b_idx] = ind[b_idx], ind[a_idx]

    return ind


def smart_inversion_mutation_python(vrp, ind):
    """Invierte un tramo al azar si eso acorta su distancia en km (un paso de 2-opt).
    Igual que en el código heredado."""
    if len(ind) < 3:
        return ind

    i, j = sorted(random.sample(range(len(ind)), 2))

    garage = vrp.garage
    landfill = vrp.landfill
    get_dist_km = vrp.get_dist_km

    prev = ind[i - 1] if i > 0 else garage
    post = ind[j + 1] if j < len(ind) - 1 else landfill

    costo_actual = get_dist_km(prev, ind[i]) + get_dist_km(ind[j], post)
    for k in range(i, j):
        costo_actual += get_dist_km(ind[k], ind[k + 1])

    costo_nuevo = get_dist_km(prev, ind[j]) + get_dist_km(ind[i], post)
    for k in range(j, i, -1):
        costo_nuevo += get_dist_km(ind[k], ind[k - 1])

    if costo_nuevo < costo_actual:
        ind[i:j + 1] = reversed(ind[i:j + 1])

    return ind