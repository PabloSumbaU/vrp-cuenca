"""
Módulo de Métricas y Auditorías del Sistema VRP
===============================================
Este módulo gestiona la evaluación analítica detallada de las soluciones de rutas de recolección.
Proporciona funciones para calcular métricas de distancia física real, horas operativas de jornada,
consumo de combustible, costos de mano de obra y auditoría de descargas en el vertedero.
"""

import math
import numpy as np
from src.config import CONFIG, safe_hours_mins

def calculate_real_physics(vrp, routes):
    """
    Calcula la distancia física total real y la carga acumulada recolectada para un conjunto de rutas.
    
    Parámetros:
    -----------
    vrp : VRPSystem
        Instancia del sistema VRP que almacena el grafo y las distancias.
    routes : list of lists
        Lista conteniendo las secuencias de nodos recorridas por cada camión.
        
    Retorna:
    --------
    tuple : (float, float)
        (Distancia real en km, Carga total recolectada en toneladas)
    """
    real_distance = 0.0
    real_load = 0.0
    
    for route in routes:
        if not route: continue
        
        real_distance += vrp.get_dist_km(vrp.garage, route[0])
        
        for i in range(len(route) - 1):
            u, v = route[i], route[i+1]
            real_distance += vrp.get_dist_km(u, v)
            real_load += vrp.city_graph.nodes[u]['demand']
            
        real_load += vrp.city_graph.nodes[route[-1]]['demand']
        real_distance += vrp.get_dist_km(route[-1], vrp.landfill)
        real_distance += vrp.get_dist_km(vrp.landfill, vrp.garage)
        
    return real_distance, real_load

def detailed_audit(vrp, best_routes):
    """
    Realiza una auditoría visual e imprime un desglose tabular de kilometraje productivo de servicio
    (recolección) versus kilometraje improductivo de traslados (hacia vertedero, garage, etc.) 
    por cada camión en la flota óptima.
    
    Parámetros:
    -----------
    vrp : VRPSystem
        Instancia del sistema VRP.
    best_routes : list of lists
        Las rutas optimizadas finales encontradas.
    """
    print(f"\n{'='*70}")
    print("DETALLE AUDITORÍA DE RUTAS (Desglose de Kilómetros)")
    print(f"{'='*70}")
    
    total_fleet_service = 0
    total_fleet_commute = 0
    
    audit_table_rows = []

    for i, route in enumerate(best_routes):
        print(f"\n[CAMIÓN {i+1}]")
        dumps = 0
        
        d_start = vrp.get_dist_km(vrp.garage, route[0])
        commute_dist = d_start
        service_dist = 0
        
        print(f"   -> Salida Garaje a 1er cliente: {d_start:.2f} km (Traslado)")

        current_node = route[0]
        
        for idx in range(len(route)-1):
            u = route[idx]
            v = route[idx+1]
            dist = vrp.get_dist_km(u, v)
            
            if u == vrp.landfill or v == vrp.landfill:
                commute_dist += dist
            else:
                service_dist += dist
                
            if u == vrp.landfill:
                dumps += 1
                print(f"   >> DESCARGA #{dumps} (Tramo traslado: {dist:.2f} km)")
        
        last_node = route[-1]
        if last_node != vrp.landfill:
             d_end = vrp.get_dist_km(last_node, vrp.landfill)
             commute_dist += d_end
        
        d_return = vrp.get_dist_km(vrp.landfill, vrp.garage)
        commute_dist += d_return
        
        total_dist = commute_dist + service_dist
        print(f"   Resultados Camión {i+1}:")
        print(f"     - Recolección: {service_dist:.2f} km")
        print(f"     - Traslados:   {commute_dist:.2f} km")
        print(f"     - TOTAL:       {total_dist:.2f} km")
        
        audit_table_rows.append([i+1, service_dist, commute_dist, total_dist])
        
        total_fleet_service += service_dist
        total_fleet_commute += commute_dist

    print(f"\n{'='*70}")
    print("RESUMEN TABULAR DE KILOMETRAJE (Recolección vs Traslados)")
    print(f"{'-'*70}")
    print(f"{'Camión':<8} | {'Recolección (km)':<18} | {'Traslado (km)':<15} | {'Total (km)':<12} | {'% Improd.':<10}")
    print(f"{'-'*70}")
    
    for row in audit_table_rows:
        truck_id, s_dist, c_dist, t_dist = row
        perc = (c_dist/t_dist)*100 if t_dist > 0 else 0
        print(f"{truck_id:<8} | {s_dist:<18.2f} | {c_dist:<15.2f} | {t_dist:<12.2f} | {perc:<9.1f}%")
        
    print(f"{'-'*70}")
    
    total_km = total_fleet_service + total_fleet_commute
    total_perc = (total_fleet_commute/total_km)*100 if total_km > 0 else 0
    
    print(f"{'TOTAL':<8} | {total_fleet_service:<18.2f} | {total_fleet_commute:<15.2f} | {total_km:<12.2f} | {total_perc:<9.1f}%")
    print(f"{'='*70}")
    
    if total_fleet_commute > total_fleet_service:
        print("\n[ANÁLISIS] El kilometraje de traslado supera al de servicio.")
        print("           Esto se debe a la ida y vuelta al Relleno Sanitario (Pichacay) y Garage.")

    print(f"\n{'='*60}")
    print("AUDITORÍA DE FUNCIONAMIENTO Y COBERTURA")
    print("="*60)
    
    serviced_set = set()
    transited_counter = {n: 0 for n in vrp.customers}
    
    for route in best_routes:
        for stop in route:
            if stop == vrp.landfill:
                continue
                
            if stop in serviced_set:
                 print(f"[ERROR] Cliente {stop} visitado MULTIPLES veces!")
            serviced_set.add(stop)
            
        full_path_nodes = [vrp.garage]
        curr = vrp.garage
        for stop in route:
            path = vrp.get_path(curr, stop)
            full_path_nodes.extend(path[1:])
            curr = stop
        full_path_nodes.extend(vrp.get_path(curr, vrp.landfill)[1:])
        
        for n in full_path_nodes:
            if n in transited_counter:
                transited_counter[n] += 1

    print(f"Total Clientes Esperados: {len(vrp.customers)}")
    print(f"Total Clientes Servidos:  {len(serviced_set)}")
    
    coverage_check = len(serviced_set) == len(vrp.customers)
    print(f"¿Cobertura Completa?      {'[SÍ]' if coverage_check else '[NO]'}")
    
    if not coverage_check:
        missing = set(vrp.customers) - serviced_set
        print(f"Faltan: {missing}")
    
    print("\n[DETALLE DE VISITAS]")
    print(f"{'Nodo ID':<15} | {'Estado':<10} | {'Veces Servido':<15} | {'Veces Transitado':<15}")
    print("-" * 65)
    
    for cust in vrp.customers:
        is_serviced = cust in serviced_set
        transit_count = transited_counter[cust]
        status = "OK" if is_serviced else "MISSING"
        serviced_count = 1 if is_serviced else 0
        
        print(f"{cust:<15} | {status:<10} | {serviced_count:<15} | {transit_count:<15}")
        
    print("-" * 65)
    print("NOTA: 'Veces Transitado' > 1 es NORMAL y ÓPTIMO. "
          "Significa que el camión pasó por esa esquina para llegar a otra calle, "
          "pero solo recolectó basura 1 vez.")
    print("="*60)

def detailed_trip_audit(vrp, routes):
    """
    Genera un informe impreso detallando los viajes intermedios de cada camión hacia el relleno 
    sanitario (vertedero), reportando la cantidad de basura en toneladas y el tiempo acumulado de jornada.
    
    Parámetros:
    -----------
    vrp : VRPSystem
        Instancia del sistema VRP.
    routes : list of lists
        Rutas del sistema.
    """
    print(f"\n{'='*80}")
    print("AUDITORÍA DE VIAJES AL VERTEDERO (Carga por Descarga)")
    print(f"{'='*80}\n")
    
    fleet_total_load = 0.0
    fleet_total_time = 0.0
    stop_time_sec = CONFIG['STOP_TIME_SEC']
    
    for truck_idx, route in enumerate(routes, 1):
        print(f"{'─'*80}")
        print(f"CAMIÓN {truck_idx}")
        print(f"{'─'*80}")
        
        trip_number = 0
        current_trip_load = 0.0
        truck_total_load = 0.0
        truck_total_time = 0.0
        
        current_node = vrp.garage
        current_time = 0.0
        
        for i, node in enumerate(route):
            dist = vrp.get_dist_km(current_node, node)
            
            if current_node == vrp.garage:
                speed = CONFIG['SPEED_EMPTY_TO_ZONE']
            elif current_node == vrp.landfill:
                speed = CONFIG['SPEED_EMPTY_TO_ZONE']
            elif node == vrp.landfill:
                speed = CONFIG['SPEED_FULL_TO_LANDFILL']
            else:
                if dist <= 0.25:
                    speed = CONFIG['SPEED_COLLECTING']
                else:
                    speed = CONFIG['SPEED_FULL_TO_LANDFILL']
            
            travel_time = dist / speed
            current_time += travel_time
            
            if node == vrp.landfill:
                trip_number += 1
                hours, minutes, time_str = safe_hours_mins(current_time)
                
                print(f"  Viaje #{trip_number} al Vertedero:")
                print(f"    Carga descargada: {current_trip_load:.2f} ton")
                print(f"    Tiempo acumulado: {time_str}")
                print()
                
                truck_total_load += current_trip_load
                current_trip_load = 0.0
            else:
                demand = vrp.city_graph.nodes[node].get('demand', 0)
                current_trip_load += demand
                
                demand_kg = demand * 1000.0
                collection_time_sec = stop_time_sec + 0.122 * demand_kg
                current_time += collection_time_sec / 3600.0
            
            current_node = node
        
        if current_trip_load > 0 or route[-1] != vrp.landfill:
            if route[-1] != vrp.landfill:
                dist = vrp.get_dist_km(route[-1], vrp.landfill)
                current_time += dist / CONFIG['SPEED_FULL_TO_LANDFILL']
            
            trip_number += 1
            hours, minutes, time_str = safe_hours_mins(current_time)
            
            print(f"  Viaje #{trip_number} al Vertedero (FINAL):")
            print(f"    Carga descargada: {current_trip_load:.2f} ton")
            print(f"    Tiempo acumulado: {time_str}")
            print()
            
            truck_total_load += current_trip_load
         
        dist_return = vrp.get_dist_km(vrp.landfill, vrp.garage)
        current_time += dist_return / CONFIG['SPEED_RETURN_EMPTY']
        truck_total_time = current_time
        
        hours, minutes, time_str = safe_hours_mins(truck_total_time)
        
        print(f"  RESUMEN CAMIÓN {truck_idx}:")
        print(f"    Total viajes al vertedero: {trip_number}")
        print(f"    Total basura recolectada:  {truck_total_load:.2f} ton")
        print(f"    Tiempo total de turno:     {time_str}")
        print()
        
        fleet_total_load += truck_total_load
        fleet_total_time += truck_total_time
     
    print(f"{'='*80}")
    print(f"RESUMEN TOTAL DE LA FLOTA")
    print(f"{'='*80}")
    print(f"  Total camiones:           {len(routes)}")
    print(f"  Total basura recolectada: {fleet_total_load:.2f} ton")
    
    avg_time = fleet_total_time / len(routes) if routes else 0
    hours, minutes, time_str = safe_hours_mins(avg_time)
    print(f"  Tiempo promedio/camión:   {time_str}")
    print(f"{'='*80}\n")

def detailed_audit_initial(vrp, routes, title="SOLUCIÓN INICIAL"):
    """
    Imprime un desglose de kilometraje consolidado (Recolección vs Traslados) rápido para 
    la solución inicial/base.
    
    Parámetros:
    -----------
    vrp : VRPSystem
        Instancia del sistema VRP.
    routes : list of lists
        Rutas a auditar.
    title : str, opcional
        Título impreso (defecto 'SOLUCIÓN INICIAL').
    """
    print(f"\n{'='*70}")
    print(f"DETALLE AUDITORÍA DE RUTAS - {title}")
    print(f"{'='*70}")
    
    total_fleet_service = 0
    total_fleet_commute = 0
    
    audit_table_rows = []

    for i, route in enumerate(routes):
        dumps = 0
        
        d_start = vrp.get_dist_km(vrp.garage, route[0])
        commute_dist = d_start
        service_dist = 0
        
        current_node = route[0]
        
        for idx in range(len(route)-1):
            u = route[idx]
            v = route[idx+1]
            dist = vrp.get_dist_km(u, v)
            
            if u == vrp.landfill or v == vrp.landfill:
                commute_dist += dist
            else:
                service_dist += dist
                
            if u == vrp.landfill:
                dumps += 1
        
        last_node = route[-1]
        if last_node != vrp.landfill:
             d_end = vrp.get_dist_km(last_node, vrp.landfill)
             commute_dist += d_end
        
        d_return = vrp.get_dist_km(vrp.landfill, vrp.garage)
        commute_dist += d_return
        
        total_dist = commute_dist + service_dist
        
        audit_table_rows.append([i+1, service_dist, commute_dist, total_dist])
        
        total_fleet_service += service_dist
        total_fleet_commute += commute_dist

    print(f"\n{'='*70}")
    print("RESUMEN TABULAR DE KILOMETRAJE (Recolección vs Traslados)")
    print(f"{'-'*70}")
    print(f"{'Camión':<8} | {'Recolección (km)':<18} | {'Traslado (km)':<15} | {'Total (km)':<12} | {'% Improd.':<10}")
    print(f"{'-'*70}")
    
    for row in audit_table_rows:
        truck_id, s_dist, c_dist, t_dist = row
        perc = (c_dist/t_dist)*100 if t_dist > 0 else 0
        print(f"{truck_id:<8} | {s_dist:<18.2f} | {c_dist:<15.2f} | {t_dist:<12.2f} | {perc:<9.1f}%")
        
    print(f"{'-'*70}")
    
    total_km = total_fleet_service + total_fleet_commute
    total_perc = (total_fleet_commute/total_km)*100 if total_km > 0 else 0
    
    print(f"{'TOTAL':<8} | {total_fleet_service:<18.2f} | {total_fleet_commute:<15.2f} | {total_km:<12.2f} | {total_perc:<9.1f}%")
    print(f"{'='*70}\n")

def calculate_route_metrics(vrp, route):
    """
    Función rápida que retorna la distancia, la carga acumulada y la duración total de una ruta.
    
    Parámetros:
    -----------
    vrp : VRPSystem
        Instancia del resolvedor.
    route : list
        Ruta individual.
        
    Retorna:
    --------
    tuple : (float, float, float)
        (Distancia total km, Carga total t, Tiempo de jornada horas)
    """
    metrics = calculate_detailed_route_metrics(vrp, route)
    return metrics['total_distance'], metrics['total_load'], metrics['total_time']

def calculate_detailed_route_metrics(vrp, route):
    """
    Realiza los cálculos físicos detallados de una ruta: distancias vacías, cargadas, velocidades
    de recolección, consumo de combustible, costos y número de clientes servidos.
    
    Parámetros:
    -----------
    vrp : VRPSystem
        Instancia de resolvedor.
    route : list
        Ruta individual.
        
    Retorna:
    --------
    dict
        Diccionario conteniendo todas las métricas físicas desagregadas de la ruta.
    """
    if not route:
        return {
            'dist_empty_to_zone': 0.0,
            'dist_collecting': 0.0,
            'dist_full_to_landfill': 0.0,
            'dist_return_empty': 0.0,
            'total_distance': 0.0,
            'total_load': 0.0,
            'total_time': 0.0,
            'customers_served': 0,
            'fuel_gallons': 0.0,
            'fuel_cost': 0.0
        }
    
    total_distance = 0.0
    total_time = 0.0
    customers_served = 0
    current_load = 0.0
    max_load = 0.0
    
    dist_empty_to_zone = 0.0
    dist_collecting = 0.0
    dist_full_to_landfill = 0.0
    dist_return_empty = 0.0
    stop_time_sec = CONFIG['STOP_TIME_SEC']
    
    current_node = vrp.garage
    customers_served = 0
    current_load = 0.0
    max_load = 0.0
    accumulated_load = 0.0
    
    for i, node in enumerate(route):
        dist = vrp.get_dist_km(current_node, node)
        total_distance += dist
        
        if current_node == vrp.garage:
            speed = CONFIG['SPEED_EMPTY_TO_ZONE']
            dist_empty_to_zone += dist
            
        elif current_node == vrp.landfill:
            speed = CONFIG['SPEED_EMPTY_TO_ZONE']
            dist_empty_to_zone += dist
            current_load = 0.0
            
        elif node == vrp.landfill:
            speed = CONFIG['SPEED_FULL_TO_LANDFILL']
            dist_full_to_landfill += dist
            
        else:
            if dist <= 0.25:
                speed = CONFIG['SPEED_COLLECTING']
            else:
                speed = CONFIG['SPEED_FULL_TO_LANDFILL']
            dist_collecting += dist
        
        total_time += dist / speed
        
        if node == vrp.landfill:
            pass
        else:
            demand = vrp.city_graph.nodes[node].get('demand', 0.0)
            current_load += demand
            accumulated_load += demand
            max_load = max(max_load, current_load)
            customers_served += 1
            
            demand_kg = demand * 1000.0
            collection_time_sec = stop_time_sec + 0.122 * demand_kg
            collection_time_hours = collection_time_sec / 3600.0
            total_time += collection_time_hours
        
        current_node = node
    
    if route[-1] != vrp.landfill:
        dist = vrp.get_dist_km(route[-1], vrp.landfill)
        dist_full_to_landfill += dist
        total_distance += dist
        total_time += dist / CONFIG['SPEED_FULL_TO_LANDFILL']
    
    dist = vrp.get_dist_km(vrp.landfill, vrp.garage)
    dist_return_empty += dist
    total_distance += dist
    total_time += dist / CONFIG['SPEED_RETURN_EMPTY']
    
    fuel_gallons = total_distance / CONFIG['KM_PER_GALLON']
    fuel_cost = fuel_gallons * CONFIG['FUEL_PRICE_PER_GALLON']
    
    return {
        'dist_empty_to_zone': dist_empty_to_zone,
        'dist_collecting': dist_collecting,
        'dist_full_to_landfill': dist_full_to_landfill,
        'dist_return_empty': dist_return_empty,
        'total_distance': total_distance,
        'total_load': accumulated_load,
        'max_peak_load': max_load,
        'total_time': total_time,
        'customers_served': customers_served,
        'fuel_gallons': fuel_gallons,
        'fuel_cost': fuel_cost
    }

def print_detailed_solution_analysis(vrp, routes, title="ANÁLISIS DETALLADO"):
    """
    Imprime por pantalla el reporte final consolidado de la flota VRP, detallando kilómetros por
    sección de transporte, consumo de combustible total y costos operativos.
    
    Parámetros:
    -----------
    vrp : VRPSystem
        Instancia de resolvedor VRP.
    routes : list of lists
        Rutas óptimas de la flota.
    title : str, opcional
        Título del reporte.
    """
    print(f"\n{'='*80}")
    print(f"{title.center(80)}")
    print(f"{'='*80}\n")
    
    total_dist_empty_zone = 0.0
    total_dist_collecting = 0.0
    total_dist_full = 0.0
    total_dist_return = 0.0
    total_km = 0.0
    total_fuel = 0.0
    total_fuel_cost = 0.0
    total_customers = 0
    total_time = 0.0
    total_load_collected = 0.0
    stop_time_sec = CONFIG['STOP_TIME_SEC']
    
    for i, route in enumerate(routes, 1):
        metrics = calculate_detailed_route_metrics(vrp, route)
        
        print(f"{'─'*80}")
        print(f"CAMIÓN {i}")
        print(f"{'─'*80}")
        print(f"  Clientes servidos: {metrics['customers_served']}")
        
        route_total_load = sum(vrp.city_graph.nodes[node].get('demand', 0) 
                               for node in route if node != vrp.landfill)
        print(f"  Carga recolectada: {route_total_load:.2f} ton")
        print(f"\n  DESGLOSE DE KILOMETRAJE:")
        print(f"    1. Garage → Zona (vacío):        {metrics['dist_empty_to_zone']:>8.2f} km  @ {CONFIG['SPEED_EMPTY_TO_ZONE']:.0f} km/h")
        print(f"    2. Recolección en zona:          {metrics['dist_collecting']:>8.2f} km  @ {CONFIG['SPEED_COLLECTING']:.0f} km/h")
        print(f"    3. Zona → Relleno (lleno):       {metrics['dist_full_to_landfill']:>8.2f} km  @ {CONFIG['SPEED_FULL_TO_LANDFILL']:.0f} km/h")
        print(f"    4. Relleno → Garage (vacío):     {metrics['dist_return_empty']:>8.2f} km  @ {CONFIG['SPEED_RETURN_EMPTY']:.0f} km/h")
        print(f"    {'─'*60}")
        print(f"    TOTAL DISTANCIA:                 {metrics['total_distance']:>8.2f} km")
        
        _, _, time_str = safe_hours_mins(metrics['total_time'])
        print(f"\n  Tiempo total de ruta: {time_str}")
        
        print(f"\n  COMBUSTIBLE:")
        print(f"    Consumo: {metrics['fuel_gallons']:.2f} galones ({CONFIG['KM_PER_GALLON']:.1f} km/gal)")
        print(f"    Costo:   ${metrics['fuel_cost']:.2f} (@ ${CONFIG['FUEL_PRICE_PER_GALLON']:.2f}/gal)")
        print()
        
        total_dist_empty_zone += metrics['dist_empty_to_zone']
        total_dist_collecting += metrics['dist_collecting']
        total_dist_full += metrics['dist_full_to_landfill']
        total_dist_return += metrics['dist_return_empty']
        total_km += metrics['total_distance']
        total_fuel += metrics['fuel_gallons']
        total_fuel_cost += metrics['fuel_cost']
        total_customers += metrics['customers_served']
        total_time += metrics['total_time']
        total_load_collected += route_total_load
    
    print(f"{'='*80}")
    print(f"RESUMEN TOTAL DE LA FLOTA ({len(routes)} camiones)")
    print(f"{'='*80}")
    print(f"\n  KILOMETRAJE POR SECCIÓN:")
    print(f"    Garage → Zona (vacío):        {total_dist_empty_zone:>8.2f} km")
    print(f"    Recolección en zona:          {total_dist_collecting:>8.2f} km")
    print(f"    Zona → Relleno (lleno):       {total_dist_full:>8.2f} km")
    print(f"    Relleno → Garage (vacío):     {total_dist_return:>8.2f} km")
    print(f"    {'─'*60}")
    print(f"    TOTAL FLOTA:                  {total_km:>8.2f} km")
    
    print(f"\n  OPERACIÓN:")
    print(f"    Total clientes servidos:      {total_customers}")
    print(f"    Total basura recolectada:     {total_load_collected:.2f} ton")
    _, _, total_time_str = safe_hours_mins(total_time)
    print(f"    Tiempo acumulado:             {total_time_str}")
    
    print(f"\n  COMBUSTIBLE TOTAL:")
    print(f"    Consumo total:                {total_fuel:.2f} galones")
    print(f"    Costo total:                  ${total_fuel_cost:.2f}")
    avg_fuel_cost = total_fuel_cost / len(routes) if routes else 0.0
    print(f"    Costo promedio/camión:        ${avg_fuel_cost:.2f}")
    
    print(f"\n  EFICIENCIA:")
    if math.isinf(total_km) or total_km == 0:
        eff_rec = 0.0
        eff_imp = 100.0
    else:
        eff_rec = (total_dist_collecting / total_km) * 100
        eff_imp = ((total_km - total_dist_collecting) / total_km) * 100
    print(f"    km de recolección / km total: {eff_rec:.1f}%")
    print(f"    km improductivos:             {eff_imp:.1f}%")
    
    print(f"{'='*80}\n")
    
    print(f"{'='*80}")
    print("AUDITORÍA DE VIAJES AL VERTEDERO (Carga por Descarga)")
    print(f"{'='*80}\n")
    
    fleet_total_load_audit = 0.0
    
    for truck_idx, route in enumerate(routes, 1):
        print(f"{'─'*80}")
        print(f"CAMIÓN {truck_idx}")
        print(f"{'─'*80}")
        
        trip_number = 0
        current_trip_load = 0.0
        truck_total_load = 0.0
        
        current_node = vrp.garage
        current_time = 0.0
        
        for i, node in enumerate(route):
            dist = vrp.get_dist_km(current_node, node)
            
            if current_node == vrp.garage:
                speed = CONFIG['SPEED_EMPTY_TO_ZONE']
            elif current_node == vrp.landfill:
                speed = CONFIG['SPEED_EMPTY_TO_ZONE']
            elif node == vrp.landfill:
                speed = CONFIG['SPEED_FULL_TO_LANDFILL']
            else:
                if dist <= 0.25:
                    speed = CONFIG['SPEED_COLLECTING']
                else:
                    speed = CONFIG['SPEED_FULL_TO_LANDFILL']
            
            travel_time = dist / speed
            current_time += travel_time
            
            if node == vrp.landfill:
                trip_number += 1
                hours, minutes, time_str = safe_hours_mins(current_time)
                
                print(f"  Viaje #{trip_number} al Vertedero:")
                print(f"    Carga descargada: {current_trip_load:.2f} ton")
                print(f"    Tiempo acumulado: {time_str}")
                print()
                
                truck_total_load += current_trip_load
                current_trip_load = 0.0
            else:
                demand = vrp.city_graph.nodes[node].get('demand', 0)
                current_trip_load += demand
                
                demand_kg = demand * 1000.0
                collection_time_sec = stop_time_sec + 0.122 * demand_kg
                current_time += collection_time_sec / 3600.0
            
            current_node = node
        
        if current_trip_load > 0 or route[-1] != vrp.landfill:
            if route[-1] != vrp.landfill:
                dist = vrp.get_dist_km(route[-1], vrp.landfill)
                current_time += dist / CONFIG['SPEED_FULL_TO_LANDFILL']
            
            trip_number += 1
            hours, minutes, time_str = safe_hours_mins(current_time)
            
            print(f"  Viaje #{trip_number} al Vertedero (FINAL):")
            print(f"    Carga descargada: {current_trip_load:.2f} ton")
            print(f"    Tiempo acumulado: {time_str}")
            print()
            
            truck_total_load += current_trip_load
        
        dist_return = vrp.get_dist_km(vrp.landfill, vrp.garage)
        current_time += dist_return / CONFIG['SPEED_RETURN_EMPTY']
        
        hours, minutes, time_str = safe_hours_mins(current_time)
        
        print(f"  RESUMEN CAMIÓN {truck_idx}:")
        print(f"    Total viajes al vertedero: {trip_number}")
        print(f"    Total basura recolectada:  {truck_total_load:.2f} ton")
        print(f"    Tiempo total de turno:     {time_str}")
        print()
        
        fleet_total_load_audit += truck_total_load
    
    print(f"{'='*80}")
    print(f"RESUMEN TOTAL DE LA FLOTA")
    print(f"{'='*80}")
    print(f"  Total camiones:           {len(routes)}")
    print(f"  Total basura recolectada: {fleet_total_load_audit:.2f} ton")
    
    avg_time = total_time / len(routes) if routes else 0
    _, _, avg_time_str = safe_hours_mins(avg_time)
    print(f"  Tiempo promedio/camión:   {avg_time_str}")
    print(f"{'='*80}\n")

def print_detailed_trips_table(vrp, routes):
    """
    Imprime por consola la tabla detallada de viajes por camión formateada exactamente
    como el 'Cuadro 5: Detalle de viajes por camión — Escenario X kg' solicitado.
    
    Parámetros:
    -----------
    vrp : VRPSystem
        Instancia del sistema VRP.
    routes : list of lists
        Rutas optimizadas.
    """
    # El escenario es la basura que realmente recolecta la solución. Antes se leía
    # MAX_BASURA_SUBGRAFO (60 t, meta del reparto heredado), que con la demanda por
    # población ya no corresponde a lo recolectado.
    nodos = vrp.city_graph.nodes
    total_kg = sum(nodos[n].get('demand', 0.0) for r in routes for n in r
                   if n != vrp.landfill) * 1000
    print(f"\n{'='*125}")
    print(f"Cuadro 5: Detalle de viajes por camión — Escenario {total_kg:,.0f} kg.")
    print(f"{'='*125}")
    print(f"{'Camión':<7} | {'Viaje':<6} | {'Tipo':<16} | {'Origen':<10} | {'Destino':<10} | {'Clientes':<9} | {'Carga (kg)':<12} | {'Dist. (km)':<11} | {'Galones':<9} | {'Costo ($)':<10} | {'Duración':<10}")
    print(f"{'-'*125}")
    
    stop_time_sec = CONFIG['STOP_TIME_SEC']
    km_per_gallon = CONFIG['KM_PER_GALLON']
    fuel_price = CONFIG['FUEL_PRICE_PER_GALLON']
    speed_return_empty = CONFIG['SPEED_RETURN_EMPTY']
    speed_empty_to_zone = CONFIG['SPEED_EMPTY_TO_ZONE']
    speed_collecting = CONFIG['SPEED_COLLECTING']
    speed_full_to_landfill = CONFIG['SPEED_FULL_TO_LANDFILL']
    
    for truck_idx, route in enumerate(routes, 1):
        if not route: continue
        
        # Agrupar la ruta en viajes individuales
        # Un viaje va desde el nodo inicial (Garage o Landfill) hasta el Landfill
        trips = []
        current_trip_nodes = []
        
        for node in route:
            current_trip_nodes.append(node)
            if node == vrp.landfill:
                trips.append(current_trip_nodes)
                current_trip_nodes = []
        if current_trip_nodes:
            trips.append(current_trip_nodes)
            
        # Simular cada viaje
        current_node = vrp.garage
        
        for trip_idx, trip_nodes in enumerate(trips, 1):
            trip_dist = 0.0
            trip_time = 0.0
            trip_clients = 0
            trip_load_kg = 0.0
            
            # Origen del viaje
            origin = "Estación" if current_node == vrp.garage else "Relleno"
            
            for node in trip_nodes:
                dist = vrp.get_dist_km(current_node, node)
                trip_dist += dist
                
                # Velocidad
                if current_node == vrp.garage:
                    speed = speed_empty_to_zone
                elif current_node == vrp.landfill:
                    speed = speed_empty_to_zone
                elif node == vrp.landfill:
                    speed = speed_full_to_landfill
                else:
                    if dist <= 0.25:
                        speed = speed_collecting
                    else:
                        speed = speed_full_to_landfill
                        
                trip_time += dist / speed
                
                if node == vrp.landfill:
                    pass
                else:
                    demand = vrp.city_graph.nodes[node].get('demand', 0.0)
                    trip_load_kg += demand * 1000.0
                    trip_clients += 1
                    
                    # Tiempo de servicio
                    service_time = (stop_time_sec + 0.122 * (demand * 1000.0)) / 3600.0
                    trip_time += service_time
                    
                current_node = node
                
            # Si el viaje no terminó explícitamente en Relleno, forzar tramo final al Relleno
            if current_node != vrp.landfill:
                dist_to_dump = vrp.get_dist_km(current_node, vrp.landfill)
                trip_dist += dist_to_dump
                trip_time += dist_to_dump / speed_full_to_landfill
                current_node = vrp.landfill
                
            # Cálculos de combustible
            gal = trip_dist / km_per_gallon
            cost = gal * fuel_price
            _, _, dur_str = safe_hours_mins(trip_time)
            
            print(f"{truck_idx:<7} | {trip_idx:<6} | {'Recolección':<16} | {origin:<10} | {'Relleno':<10} | {trip_clients:<9} | {trip_load_kg:<12.2f} | {trip_dist:<11.2f} | {gal:<9.2f} | {cost:<10.2f} | {dur_str}")
            
        # Al final de los viajes de recolección, hay el viaje de retorno directo del Relleno al Garage
        dist_return = vrp.get_dist_km(vrp.landfill, vrp.garage)
        time_return = dist_return / speed_return_empty
        gal_return = dist_return / km_per_gallon
        cost_return = gal_return * fuel_price
        _, _, dur_return_str = safe_hours_mins(time_return)
        
        print(f"{truck_idx:<7} | {'FIN':<6} | {'Retorno Directo':<16} | {'Relleno':<10} | {'Estación':<10} | {'—':<9} | {'—':<12} | {dist_return:<11.2f} | {gal_return:<9.2f} | {cost_return:<10.2f} | {dur_return_str}")
        print(f"{'-'*125}")
    print("="*125 + "\n")