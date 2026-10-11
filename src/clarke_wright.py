"""
src/clarke_wright.py
======================
 calculate_savings es
O(n^2) en pares de clientes. Con los ~4,799 clientes compactados de la zona urbana
completa, son ~11.5 millones de pares, cada uno con varias llamadas a get_dist_km.
Como se llama una vez por cada individuo Clarke & Wright de la población inicial
(5 veces en el original), esto puede tardar notoriamente al construir la población
inicial. No se optimizó en esta migración -- queda como candidato a mejora si el
tiempo de arranque del GA resulta molesto en la práctica.
"""

import random


def calculate_savings(vrp):
    """
    Calcula los ahorros (savings) para todos los pares de clientes usando
    el Garaje como el depósito base.
    Fórmula: S(i,j) = d(Garaje, i) + d(j, Garaje) - d(i, j)
    """
    savings = []
    depot = vrp.garage
    customers = vrp.customers

    for i in range(len(customers)):
        for j in range(i + 1, len(customers)):
            c1 = customers[i]
            c2 = customers[j]

            d_depot_c1 = vrp.get_dist_km(depot, c1)
            d_c2_depot = vrp.get_dist_km(c2, depot)
            d_c1_c2 = vrp.get_dist_km(c1, c2)
            s1 = d_depot_c1 + d_c2_depot - d_c1_c2

            d_depot_c2 = vrp.get_dist_km(depot, c2)
            d_c1_depot = vrp.get_dist_km(c1, depot)
            d_c2_c1 = vrp.get_dist_km(c2, c1)
            s2 = d_depot_c2 + d_c1_depot - d_c2_c1

            if s1 >= s2:
                savings.append((s1, c1, c2))
            else:
                savings.append((s2, c2, c1))

    savings.sort(key=lambda x: x[0], reverse=True)
    return savings


def generate_cw_chromosome(vrp, max_capacity, randomness=0.0):
    """
    Genera un cromosoma basado en el algoritmo de Clarke & Wright.
    randomness: probabilidad de ignorar un ahorro (para generar mutaciones de C&W)
    """
    savings = calculate_savings(vrp)

    routes = [[c] for c in vrp.customers]
    client_to_route_idx = {c: i for i, c in enumerate(vrp.customers)}

    for s, i, j in savings:
        if randomness > 0.0 and random.random() < randomness:
            continue

        r_i_idx = client_to_route_idx[i]
        r_j_idx = client_to_route_idx[j]

        if r_i_idx == r_j_idx:
            continue

        route_i = routes[r_i_idx]
        route_j = routes[r_j_idx]

        if route_i[-1] == i and route_j[0] == j:
            demand_i = sum(vrp.city_graph.nodes[n].get('demand', 0) for n in route_i)
            demand_j = sum(vrp.city_graph.nodes[n].get('demand', 0) for n in route_j)

            if demand_i + demand_j <= max_capacity:
                merged_route = route_i + route_j
                routes[r_i_idx] = merged_route
                routes[r_j_idx] = []
                for node in route_j:
                    client_to_route_idx[node] = r_i_idx

    chromosome = []
    for r in routes:
        if r:
            chromosome.extend(r)

    missing = set(vrp.customers) - set(chromosome)
    if missing:
        chromosome.extend(list(missing))

    return chromosome