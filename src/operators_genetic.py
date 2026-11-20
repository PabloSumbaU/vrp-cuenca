"""
src/operators_genetic.py
==========================
Operadores del algoritmo genético: reparación ("recoger al pasar"), evaluación
(split + costo), población inicial (vecino más cercano y aleatoria), cruce y
mutaciones. Detalle: docs/04_algoritmo.md.
"""

import random
from src.config import CONFIG
from src.costos import aptitud
from src.simulacion import velocidad, servicio_h, jornada_efectiva_h


def repair_chromosome(chromosome, system):
    """
    Reparación ("recoger al pasar"): si el camino hacia el siguiente cliente pasa por
    clientes todavía no visitados, se los adelanta en el cromosoma. Simula cada
    camión con su propio reloj y su propia carga (H1: el código heredado usaba un
    único reloj para todo el cromosoma).

    Para cada cliente decide, llenando el camión mientras quepa, si el camión actual
    puede atenderlo, si antes debe ir al relleno a descargar, o si hace falta un
    camión nuevo que sale del garaje. Recién entonces recorre el camino desde ese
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
    # Tramos hacia y desde el relleno (src/simulacion.py: lleno al relleno, vacío
    # desde el relleno y regreso al garaje).
    v_full = CONFIG['SPEED_FULL_TO_LANDFILL']
    v_empty = CONFIG['SPEED_EMPTY_TO_ZONE']
    d_rg = get_dist_km(landfill, garage)
    # Descarga final + regreso al garaje.
    t_dump_garage = t_lf + d_rg / velocidad(landfill, garage, d_rg, garage, landfill)

    current_node, current_load, current_time = garage, 0.0, 0.0
    t_first = None          # llegada al primer cliente del camión actual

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
            descarga_intermedia = (current_load + d_c > cap and d_c <= cap and
                                   t_fin + t_c_dump + t_dump_garage <= shift
                                   and en_ventana(t_fin, t_at_dump + t_dump_c))
            if descarga_intermedia:
                current_node, current_load, current_time = landfill, 0.0, t_at_dump
            else:
                current_node, current_load, current_time = garage, 0.0, 0.0
                t_first = None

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
    de los clientes no visitados más cercanos. Igual que en el código heredado."""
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


def greedy_subtour_crossover(vrp, parent1, parent2, k_neighbors=20):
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


def mutate(vrp, ind, n_closest=15):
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


def smart_inversion_mutation(vrp, ind):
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