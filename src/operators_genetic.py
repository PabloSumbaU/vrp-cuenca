"""
src/operators_genetic.py
==========================
Operadores del algoritmo genético: reparación ("recoger al pasar"), evaluación con
la decodificación heredada (con split, delega en src/split.py), población inicial
(vecino más cercano y aleatoria), cruce y mutaciones. Detalle: docs/04_algoritmo.md.
"""

import random
from src.config import CONFIG
from src.costos import aptitud


def repair_chromosome_heredado(chromosome, system):
    """
    Reparación del código heredado, SIN CAMBIOS. Se conserva solo para comparar
    (tests). Tiene el defecto H1: el reloj no se reinicia por camión, así que deja
    de insertar clientes en cuanto el reloj acumulado supera una jornada.
    """
    pending = list(chromosome)
    repaired = []
    unvisited_set = set(pending)

    garage = system.garage
    landfill = system.landfill
    get_dist_km = system.get_dist_km
    get_path = system.get_path
    nodes_data = system.city_graph.nodes

    current_node = garage
    current_load = 0.0
    current_time = 0.0

    dist_dump_to_garage = get_dist_km(landfill, garage)
    time_dump_to_garage = dist_dump_to_garage / CONFIG['SPEED_RETURN_EMPTY']

    max_capacity = CONFIG['MAX_CAPACITY']
    max_shift_time = CONFIG['MAX_SHIFT_TIME']
    speed_empty_to_zone = CONFIG['SPEED_EMPTY_TO_ZONE']
    speed_collecting = CONFIG['SPEED_COLLECTING']
    speed_full_to_landfill = CONFIG['SPEED_FULL_TO_LANDFILL']
    stop_time_sec = CONFIG['STOP_TIME_SEC']

    i = 0
    while i < len(pending):
        customer = pending[i]

        if customer not in unvisited_set:
            i += 1
            continue

        path = get_path(current_node, customer)

        if path:
            for intermediate_node in path[1:-1]:
                if intermediate_node not in unvisited_set:
                    continue

                demand_b = nodes_data[intermediate_node].get('demand', 1.0)
                if current_load + demand_b > max_capacity:
                    continue

                dist_to_b = get_dist_km(current_node, intermediate_node)
                if current_node == garage or current_node == landfill:
                    speed = speed_empty_to_zone
                else:
                    speed = speed_collecting if dist_to_b <= 0.25 else speed_full_to_landfill
                time_to_b = dist_to_b / speed
                dist_b_dump = get_dist_km(intermediate_node, landfill)
                time_b_dump = dist_b_dump / speed_full_to_landfill

                demand_b_kg = demand_b * 1000.0
                service_time_b = (stop_time_sec + 0.122 * demand_b_kg) / 3600.0

                time_if_insert = (current_time + time_to_b + service_time_b +
                                   time_b_dump + time_dump_to_garage)
                if time_if_insert > max_shift_time:
                    continue

                repaired.append(intermediate_node)
                unvisited_set.discard(intermediate_node)
                current_load += demand_b
                current_time += time_to_b + service_time_b
                current_node = intermediate_node

        repaired.append(customer)
        unvisited_set.discard(customer)

        dist_to_c = get_dist_km(current_node, customer)
        if current_node == garage or current_node == landfill:
            speed = speed_empty_to_zone
        else:
            speed = speed_collecting if dist_to_c <= 0.25 else speed_full_to_landfill
        demand_c = nodes_data[customer].get('demand', 1.0)
        current_load += demand_c

        demand_c_kg = demand_c * 1000.0
        service_time_c = (stop_time_sec + 0.122 * demand_c_kg) / 3600.0
        current_time += dist_to_c / speed + service_time_c

        if current_load >= max_capacity:
            current_load = 0.0
            current_time += (get_dist_km(customer, landfill) / speed_full_to_landfill)
        current_node = customer
        i += 1

    return repaired


def _velocidad(origen, dist_km, garage, landfill):
    """Velocidad del tramo hacia un cliente, con la misma regla que la evaluación."""
    if origen == garage or origen == landfill:
        return CONFIG['SPEED_EMPTY_TO_ZONE']
    return (CONFIG['SPEED_COLLECTING'] if dist_km <= CONFIG['COLLECTING_THRESHOLD_KM']
            else CONFIG['SPEED_FULL_TO_LANDFILL'])


def _servicio_h(demanda_t):
    return (CONFIG['STOP_TIME_SEC'] + CONFIG['SERVICE_SEC_PER_KG'] * demanda_t * 1000.0) / 3600.0


def repair_chromosome(chromosome, system):
    """
    Reparación corregida (hallazgo H1): misma idea que la heredada -- si el camino
    hacia el siguiente cliente pasa por clientes todavía no visitados, se los recoge
    al pasar --, pero simulando CADA CAMIÓN con su propio reloj y su propia carga.

    Para cada cliente del cromosoma decide, con las MISMAS reglas que
    evaluate_chromosome, si el camión actual puede atenderlo, si antes debe ir al
    relleno a descargar, o si hace falta un camión nuevo que sale del garaje. Recién
    entonces recorre el camino desde ese punto de partida e inserta los clientes
    intermedios que caben en la carga y en la jornada de ESE camión.
    """
    pending = list(chromosome)
    repaired = []
    unvisited_set = set(pending)

    garage, landfill = system.garage, system.landfill
    get_dist_km, get_path = system.get_dist_km, system.get_path
    nodes_data = system.city_graph.nodes
    cap, shift = CONFIG['MAX_CAPACITY'], CONFIG['MAX_SHIFT_TIME']
    v_full = CONFIG['SPEED_FULL_TO_LANDFILL']
    v_empty = CONFIG['SPEED_EMPTY_TO_ZONE']
    t_dump_garage = get_dist_km(landfill, garage) / CONFIG['SPEED_RETURN_EMPTY']

    current_node, current_load, current_time = garage, 0.0, 0.0

    for customer in pending:
        if customer not in unvisited_set:
            continue
        d_c = nodes_data[customer].get('demand', 1.0)

        # 1. ¿Desde dónde sale el camión hacia este cliente? (reglas de la evaluación)
        dist = get_dist_km(current_node, customer)
        t_to = dist / _velocidad(current_node, dist, garage, landfill)
        t_c_dump = get_dist_km(customer, landfill) / v_full
        cabe = (current_load + d_c <= cap and
                current_time + t_to + _servicio_h(d_c) + t_c_dump + t_dump_garage <= shift)
        if not cabe:
            t_at_dump = current_time + get_dist_km(current_node, landfill) / v_full
            t_dump_c = get_dist_km(landfill, customer) / v_empty
            descarga_intermedia = (current_load + d_c > cap and d_c <= cap and
                                   t_at_dump + t_dump_c + _servicio_h(d_c) + t_c_dump
                                   + t_dump_garage <= shift)
            if descarga_intermedia:
                current_node, current_load, current_time = landfill, 0.0, t_at_dump
            else:
                current_node, current_load, current_time = garage, 0.0, 0.0

        # 2. Recoger al pasar los clientes pendientes del camino, si caben en ESTE camión.
        path = get_path(current_node, customer)
        for b in path[1:-1]:
            if b not in unvisited_set:
                continue
            d_b = nodes_data[b].get('demand', 1.0)
            if current_load + d_b > cap:
                continue
            dist_b = get_dist_km(current_node, b)
            t_b = dist_b / _velocidad(current_node, dist_b, garage, landfill)
            if (current_time + t_b + _servicio_h(d_b) + get_dist_km(b, landfill) / v_full
                    + t_dump_garage) > shift:
                continue
            repaired.append(b)
            unvisited_set.discard(b)
            current_load += d_b
            current_time += t_b + _servicio_h(d_b)
            current_node = b

        # 3. Atender al cliente.
        dist = get_dist_km(current_node, customer)
        repaired.append(customer)
        unvisited_set.discard(customer)
        current_time += dist / _velocidad(current_node, dist, garage, landfill) + _servicio_h(d_c)
        current_load += d_c
        current_node = customer

    return repaired


def evaluate_chromosome(chromosome, system, con_desglose=False):
    """
    Evaluación del cromosoma: lo decodifica en camiones y calcula su aptitud.

    La decodificación es la heredada, con la corrección H3 (cada camión que se
    cierra suma su regreso al garaje). La simulación mide por separado los km, los
    eventos de deadheading y los camiones, y la aptitud se calcula con
    src/costos.py según CONFIG['APTITUD']: 'costo' (USD, por defecto) o 'heredada'
    (km + penalizaciones). Ver docs/05_costos.md.

    Devuelve (aptitud, rutas), o (aptitud, rutas, {'km', 'eventos', 'camiones'})
    con con_desglose=True.

    Con CONFIG['DECODIFICACION'] = 'split' (por defecto) el corte en camiones lo
    hace src/split.py (D.5, docs/04_algoritmo.md); lo que sigue en esta función
    es la decodificación heredada.
    """
    if CONFIG['DECODIFICACION'] == 'split':
        return _evaluar_split(chromosome, system, con_desglose)
    if CONFIG['DECODIFICACION'] != 'heredada':
        raise ValueError("CONFIG['DECODIFICACION'] debe ser 'split' o 'heredada', "
                         f"no {CONFIG['DECODIFICACION']!r}")

    routes = []
    current_route = []

    current_load = 0.0
    current_time = 0.0
    total_distance = 0.0     # km recorridos (sin penalizaciones)
    n_eventos = 0            # clientes pendientes por los que se pasa sin recoger

    garage = system.garage
    landfill = system.landfill
    get_dist_km = system.get_dist_km
    get_path = system.get_path
    nodes_data = system.city_graph.nodes

    current_node = garage
    unvisited = set(chromosome)

    umbral_rec = CONFIG['COLLECTING_THRESHOLD_KM']
    seg_por_kg = CONFIG['SERVICE_SEC_PER_KG']

    max_capacity = CONFIG['MAX_CAPACITY']
    max_shift_time = CONFIG['MAX_SHIFT_TIME']
    speed_empty_to_zone = CONFIG['SPEED_EMPTY_TO_ZONE']
    speed_collecting = CONFIG['SPEED_COLLECTING']
    speed_full_to_landfill = CONFIG['SPEED_FULL_TO_LANDFILL']
    speed_return_empty = CONFIG['SPEED_RETURN_EMPTY']
    stop_time_sec = CONFIG['STOP_TIME_SEC']

    for customer in chromosome:
        unvisited.discard(customer)
        node_demand = nodes_data[customer].get('demand', 1.0)

        path = get_path(current_node, customer)
        if path:
            for intermediate_node in path[1:-1]:
                if intermediate_node in unvisited:
                    n_eventos += 1

        dist_to_cust = get_dist_km(current_node, customer)

        if current_node == garage or current_node == landfill:
            speed_to_customer = speed_empty_to_zone
        else:
            speed_to_customer = speed_collecting if dist_to_cust <= umbral_rec else speed_full_to_landfill

        time_to_cust = dist_to_cust / speed_to_customer

        node_demand_kg = node_demand * 1000.0
        service_time = (stop_time_sec + seg_por_kg * node_demand_kg) / 3600.0

        dist_cust_to_dump = get_dist_km(customer, landfill)
        time_cust_to_dump = dist_cust_to_dump / speed_full_to_landfill

        dist_dump_to_garage = get_dist_km(landfill, garage)
        time_dump_to_garage = dist_dump_to_garage / speed_return_empty

        time_if_add = (current_time + time_to_cust + service_time +
                       time_cust_to_dump + time_dump_to_garage)

        if (current_load + node_demand <= max_capacity) and (time_if_add <= max_shift_time):
            current_route.append(customer)
            current_load += node_demand
            current_time += (time_to_cust + service_time)
            total_distance += dist_to_cust
            current_node = customer

        else:
            dist_to_dump = get_dist_km(current_node, landfill)
            time_to_dump = dist_to_dump / speed_full_to_landfill
            time_at_dump = current_time + time_to_dump

            dist_dump_to_cust = get_dist_km(landfill, customer)
            time_dump_to_cust = dist_dump_to_cust / speed_empty_to_zone

            projected_total_time = (time_at_dump + time_dump_to_cust +
                                     service_time + time_cust_to_dump +
                                     time_dump_to_garage)

            can_do_intermediate_dump = (
                (current_load + node_demand > max_capacity) and
                (projected_total_time <= max_shift_time) and
                (node_demand <= max_capacity)
            )

            if can_do_intermediate_dump:
                current_route.append(landfill)
                total_distance += dist_to_dump
                total_distance += dist_dump_to_cust

                current_load = 0.0
                current_time = time_at_dump + time_dump_to_cust + service_time

                current_route.append(customer)
                current_load += node_demand
                current_node = customer

            else:
                dist_to_dump = get_dist_km(current_node, landfill)
                total_distance += dist_to_dump
                # Corrección H3: el camión que se cierra también vuelve al garaje
                # (antes solo lo contaba el último camión).
                total_distance += get_dist_km(landfill, garage)

                routes.append(current_route)

                current_route = [customer]
                current_load = node_demand

                dist_start = get_dist_km(garage, customer)
                total_distance += dist_start

                node_demand_kg = node_demand * 1000.0
                service_time_new = (stop_time_sec + seg_por_kg * node_demand_kg) / 3600.0
                current_time = (dist_start / speed_empty_to_zone + service_time_new)

                current_node = customer

    if current_route:
        dist_to_dump = get_dist_km(current_node, landfill)
        total_distance += dist_to_dump
        dist_return = get_dist_km(landfill, garage)
        total_distance += dist_return
        routes.append(current_route)

    # Aptitud: costo en USD o fórmula heredada, según CONFIG['APTITUD'].
    # Incluye la corrección H3: cada camión sobre MAX_TRUCKS suma PENALTY_FLEET_EXCESS.
    fitness = aptitud(total_distance, len(routes), n_eventos)

    visited = set()
    for route in routes:
        for node in route:
            if node != landfill:
                visited.add(node)

    if len(visited) != len(chromosome):
        print(f"[WARNING] Solo visitamos {len(visited)}/{len(chromosome)} clientes")
        missing = set(chromosome) - visited
        print(f"Faltantes: {list(missing)[:5]}...")

    if con_desglose:
        return fitness, routes, {'km': total_distance, 'eventos': n_eventos,
                                 'camiones': len(routes)}
    return fitness, routes


def _evaluar_split(chromosome, system, con_desglose):
    """Evaluación con la partición óptima (src/split.py).

    Los eventos de deadheading solo se cuentan cuando la aptitud los usa (modo
    heredado o PENALTY_DEADHEADING_USD > 0): contarlos exige recorrer los caminos
    con get_path, que era la mayor parte del costo de la evaluación. Si no se
    cuentan, el desglose trae eventos = None (main.py los cuenta para la mejor
    solución).
    """
    from src.split import decodificar, contar_eventos
    km, routes = decodificar(chromosome, system)
    usa_eventos = (CONFIG['APTITUD'] == 'heredada'
                   or CONFIG['PENALTY_DEADHEADING_USD'] > 0)
    eventos = contar_eventos(routes, system) if usa_eventos else None
    fitness = aptitud(km, len(routes), eventos or 0)
    if con_desglose:
        return fitness, routes, {'km': km, 'eventos': eventos, 'camiones': len(routes)}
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