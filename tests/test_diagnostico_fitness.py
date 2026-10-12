r"""
tests/test_diagnostico_fitness.py
====================================
Copia diagnóstica de evaluate_chromosome que separa el fitness total en sus
componentes (distancia real, penalización por deadheading, penalización por
camión, y cuántas veces ocurre cada una). NO reemplaza evaluate_chromosome en
producción -- es solo para entender qué está dominando el número grande que
estamos viendo, antes de decidir qué hacer al respecto.
"""

import sys
sys.path.append(".")

from src.config import CONFIG
from src.pipeline_demanda import calcular_demanda
from src.compactacion import compactar
from src.vrp_problem import VRPSystem
# Versión numba: idéntica al original con randomness=0.0 (tests/test_cw_numba.py),
# pero segundos en vez de ~5 min con miles de clientes.
from src.clarke_wright_numba import generate_cw_chromosome_numba as generate_cw_chromosome
from src.operators_genetic import repair_chromosome


def evaluate_diagnostico(chromosome, system):
    """Misma lógica que evaluate_chromosome, pero separando los componentes."""
    routes = []
    current_route = []
    current_load = 0.0
    current_time = 0.0

    distancia_real = 0.0
    penalizacion_deadheading = 0.0
    penalizacion_camion = 0.0
    n_eventos_deadheading = 0

    garage = system.garage
    landfill = system.landfill
    get_dist_km = system.get_dist_km
    get_path = system.get_path
    nodes_data = system.city_graph.nodes

    current_node = garage
    unvisited = set(chromosome)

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
                    penalizacion_deadheading += 5000.0
                    n_eventos_deadheading += 1

        dist_to_cust = get_dist_km(current_node, customer)

        if current_node == garage or current_node == landfill:
            speed_to_customer = speed_empty_to_zone
        else:
            speed_to_customer = speed_collecting if dist_to_cust <= 0.25 else speed_full_to_landfill

        time_to_cust = dist_to_cust / speed_to_customer
        node_demand_kg = node_demand * 1000.0
        service_time = (stop_time_sec + 0.122 * node_demand_kg) / 3600.0

        dist_cust_to_dump = get_dist_km(customer, landfill)
        time_cust_to_dump = dist_cust_to_dump / speed_full_to_landfill
        dist_dump_to_garage = get_dist_km(landfill, garage)
        time_dump_to_garage = dist_dump_to_garage / speed_return_empty

        time_if_add = current_time + time_to_cust + service_time + time_cust_to_dump + time_dump_to_garage

        if (current_load + node_demand <= max_capacity) and (time_if_add <= max_shift_time):
            current_route.append(customer)
            current_load += node_demand
            current_time += (time_to_cust + service_time)
            distancia_real += dist_to_cust
            current_node = customer
        else:
            dist_to_dump = get_dist_km(current_node, landfill)
            time_to_dump = dist_to_dump / speed_full_to_landfill
            time_at_dump = current_time + time_to_dump
            dist_dump_to_cust = get_dist_km(landfill, customer)
            time_dump_to_cust = dist_dump_to_cust / speed_empty_to_zone
            projected_total_time = (time_at_dump + time_dump_to_cust + service_time +
                                     time_cust_to_dump + time_dump_to_garage)
            can_do_intermediate_dump = (
                (current_load + node_demand > max_capacity) and
                (projected_total_time <= max_shift_time) and
                (node_demand <= max_capacity)
            )
            if can_do_intermediate_dump:
                current_route.append(landfill)
                distancia_real += dist_to_dump + dist_dump_to_cust
                current_load = 0.0
                current_time = time_at_dump + time_dump_to_cust + service_time
                current_route.append(customer)
                current_load += node_demand
                current_node = customer
            else:
                dist_to_dump = get_dist_km(current_node, landfill)
                distancia_real += dist_to_dump
                routes.append(current_route)
                penalizacion_camion += 2000.0
                current_route = [customer]
                current_load = node_demand
                dist_start = get_dist_km(garage, customer)
                distancia_real += dist_start
                node_demand_kg = node_demand * 1000.0
                service_time_new = (stop_time_sec + 0.122 * node_demand_kg) / 3600.0
                current_time = (dist_start / speed_empty_to_zone + service_time_new)
                current_node = customer

    if current_route:
        distancia_real += get_dist_km(current_node, landfill)
        distancia_real += get_dist_km(landfill, garage)
        routes.append(current_route)

    total = distancia_real + penalizacion_deadheading + penalizacion_camion
    return {
        'fitness_total': total,
        'distancia_real_km': distancia_real,
        'penalizacion_deadheading': penalizacion_deadheading,
        'eventos_deadheading': n_eventos_deadheading,
        'penalizacion_camion': penalizacion_camion,
        'n_camiones': len(routes),
    }


G, dict_demandas, stats = calcular_demanda(
    grafo_zona_path=CONFIG['GRAFO_ZONA_PATH'],
    polygon_path=CONFIG['POLIGONO_ZONA_PATH'],
    total_basura_ton=CONFIG['MAX_BASURA_SUBGRAFO'],
)
clientes_finales, dict_demandas = compactar(G, dict_demandas)
garage = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
vrp = VRPSystem(G, clientes_finales, dict_demandas, garage, relleno)

ind = generate_cw_chromosome(vrp, CONFIG['MAX_CAPACITY'])
ind_reparado = repair_chromosome(ind, vrp)

print("\n--- DIAGNÓSTICO (Clarke & Wright, reparado) ---")
resultado = evaluate_diagnostico(ind_reparado, vrp)
for k, v in resultado.items():
    print(f"  {k}: {v:,.2f}" if isinstance(v, float) else f"  {k}: {v:,}")

print(f"\n  Clientes en el cromosoma: {len(ind_reparado)}")
print(f"  % del fitness que es deadheading: "
      f"{resultado['penalizacion_deadheading'] / resultado['fitness_total'] * 100:.1f}%")
print(f"  % del fitness que es distancia real: "
      f"{resultado['distancia_real_km'] / resultado['fitness_total'] * 100:.1f}%")