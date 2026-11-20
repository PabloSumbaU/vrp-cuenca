"""
Módulo de Métricas y Auditorías del Sistema VRP
===============================================
Este módulo gestiona la evaluación analítica detallada de las soluciones de rutas de recolección.
Proporciona funciones para calcular métricas de distancia física real, horas operativas de jornada,
consumo de combustible, costos de mano de obra y auditoría de descargas en el vertedero. Todas
salen de la simulación única del camión (src/simulacion.py).
"""

import math
from src.config import CONFIG, safe_hours_mins
from src.simulacion import simular_camion, velocidad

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
    Métricas físicas de una ruta, a partir de la simulación única del camión
    (src/simulacion.py): km por sección, carga, horas, clientes y combustible.

    Retorna:
    --------
    dict
        dist_empty_to_zone, dist_collecting, dist_full_to_landfill, dist_return_empty,
        total_distance, total_load, max_peak_load, total_time, customers_served,
        fuel_gallons, fuel_cost.
    """
    sim = simular_camion(vrp, route)
    fuel_gallons = sim['km'] / CONFIG['KM_PER_GALLON']
    return {
        'dist_empty_to_zone': sim['km_vacio'],
        'dist_collecting': sim['km_recoleccion'],
        'dist_full_to_landfill': sim['km_al_relleno'],
        'dist_return_empty': sim['km_regreso'],
        'total_distance': sim['km'],
        'total_load': sim['carga_t'],
        'max_peak_load': sim['carga_max_t'],
        'total_time': sim['horas'],
        'customers_served': sim['clientes'],
        'fuel_gallons': fuel_gallons,
        'fuel_cost': fuel_gallons * CONFIG['FUEL_PRICE_PER_GALLON'],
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
        print(f"    1. Garage → Zona (vacío):        {metrics['dist_empty_to_zone']:>8.2f} km  @ {CONFIG['SPEED_EMPTY_TO_ZONE']:g} km/h")
        print(f"    2. Entre paradas de la zona:     {metrics['dist_collecting']:>8.2f} km  @ {CONFIG['SPEED_COLLECTING']:g} km/h (≤ {CONFIG['COLLECTING_THRESHOLD_KM'] * 1000:g} m) o {CONFIG['SPEED_DEADHEAD']:g} km/h")
        print(f"    3. Zona → Relleno (lleno):       {metrics['dist_full_to_landfill']:>8.2f} km  @ {CONFIG['SPEED_FULL_TO_LANDFILL']:g} km/h")
        print(f"    4. Relleno → Garage (vacío):     {metrics['dist_return_empty']:>8.2f} km  @ {CONFIG['SPEED_RETURN_EMPTY']:g} km/h")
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

        sim = simular_camion(vrp, route)
        truck_total_load = 0.0
        hay_final = bool(route) and route[-1] != vrp.landfill
        for trip_number, viaje in enumerate(sim['viajes'], 1):
            final = hay_final and trip_number == len(sim['viajes'])
            _, _, time_str = safe_hours_mins(viaje['fin_h'])
            print(f"  Viaje #{trip_number} al Vertedero{' (FINAL)' if final else ''}:")
            print(f"    Carga descargada: {viaje['carga_t']:.2f} ton")
            print(f"    Tiempo acumulado: {time_str}")
            print()
            truck_total_load += viaje['carga_t']

        _, _, time_str = safe_hours_mins(sim['horas'])
        print(f"  RESUMEN CAMIÓN {truck_idx}:")
        print(f"    Total viajes al vertedero: {len(sim['viajes'])}")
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
    # El escenario es la basura que realmente recolecta la solución.
    nodos = vrp.city_graph.nodes
    total_kg = sum(nodos[n].get('demand', 0.0) for r in routes for n in r
                   if n != vrp.landfill) * 1000
    print(f"\n{'='*125}")
    print(f"Cuadro 5: Detalle de viajes por camión — Escenario {total_kg:,.0f} kg.")
    print(f"{'='*125}")
    print(f"{'Camión':<7} | {'Viaje':<6} | {'Tipo':<16} | {'Origen':<10} | {'Destino':<10} | {'Clientes':<9} | {'Carga (kg)':<12} | {'Dist. (km)':<11} | {'Galones':<9} | {'Costo ($)':<10} | {'Duración':<10}")
    print(f"{'-'*125}")
    
    km_per_gallon = CONFIG['KM_PER_GALLON']
    fuel_price = CONFIG['FUEL_PRICE_PER_GALLON']

    for truck_idx, route in enumerate(routes, 1):
        if not route: continue
        sim = simular_camion(vrp, route)
        for trip_idx, viaje in enumerate(sim['viajes'], 1):
            origin = "Estación" if trip_idx == 1 else "Relleno"
            gal = viaje['km'] / km_per_gallon
            cost = gal * fuel_price
            _, _, dur_str = safe_hours_mins(viaje['horas'])
            print(f"{truck_idx:<7} | {trip_idx:<6} | {'Recolección':<16} | {origin:<10} | {'Relleno':<10} | {viaje['clientes']:<9} | {viaje['kg']:<12.2f} | {viaje['km']:<11.2f} | {gal:<9.2f} | {cost:<10.2f} | {dur_str}")

        # Al final de los viajes de recolección, el regreso directo del relleno al garaje.
        regreso = sim['tramos'][-1]
        dist_return = regreso[4]
        time_return = dist_return / velocidad(vrp.landfill, vrp.garage, dist_return,
                                              vrp.garage, vrp.landfill)
        gal_return = dist_return / km_per_gallon
        cost_return = gal_return * fuel_price
        _, _, dur_return_str = safe_hours_mins(time_return)

        print(f"{truck_idx:<7} | {'FIN':<6} | {'Retorno Directo':<16} | {'Relleno':<10} | {'Estación':<10} | {'—':<9} | {'—':<12} | {dist_return:<11.2f} | {gal_return:<9.2f} | {cost_return:<10.2f} | {dur_return_str}")
        print(f"{'-'*125}")
    print("="*125 + "\n")