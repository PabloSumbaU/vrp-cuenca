"""
src/config.py
==============
Parámetros centralizados del proyecto. Durante el desarrollo, se editan directamente
aquí (sin consola interactiva) para poder correr el pipeline repetidas veces rápido.
La interfaz de consola del proyecto original se puede volver a agregar al final,
cuando todo el resto ya esté funcionando.
"""

CONFIG = {
    # --- Rutas de archivos ---
    'GRAFO_ZONA_PATH': "data/grafo_urbano_cuenca.graphml",
    'POLIGONO_ZONA_PATH': "data/limite_urbano_oficial.json",
    # Establecimientos de OSM guardados la primera vez que se descargan, para que
    # todas las corridas usen los mismos (main.py --actualizar-pois los renueva).
    'POIS_PATH': "data/pois_osm.geojson",

    # --- Capacidad, jornada y flota ---
    'MAX_CAPACITY': 12.0,          # toneladas por camión (heredado; ver docs/14: 7.6-11.5 t estimado)
    'MAX_SHIFT_TIME': 8.0,         # horas de turno
    'MAX_TRUCKS': 28,              # flota disponible (dato del docente; la EMAC tiene 28 de carga posterior)

    # --- Velocidades (km/h) ---
    'SPEED_EMPTY_TO_ZONE': 50.0,
    'SPEED_COLLECTING': 10.0,
    'SPEED_FULL_TO_LANDFILL': 40.0,
    'SPEED_RETURN_EMPTY': 50.0,

    # --- Tiempo de parada: STOP_TIME_SEC + SERVICE_SEC_PER_KG x demanda_kg ---
    'STOP_TIME_SEC': 10.0,
    'SERVICE_SEC_PER_KG': 0.122,       # antes escrito en operators_genetic.py
    # Si el siguiente cliente está a <= este umbral, el camión va a velocidad de
    # recolección; si no, a velocidad de traslado. Antes escrito en el código.
    'COLLECTING_THRESHOLD_KM': 0.25,

    # --- Aptitud ---
    # 'costo' (por defecto, fase 2, docs/16_aptitud_costo.md): USD de la operación
    #     = (combustible + mantenimiento) por km + tripulación por camión usado.
    # 'heredada': km + PENALTY_DEADHEADING x eventos + PENALTY_TRUCK x (camiones - 1),
    #     para comparar con el programa anterior.
    # En ambos modos, cada camión sobre MAX_TRUCKS suma PENALTY_FLEET_EXCESS.
    'APTITUD': 'costo',

    # Cómo se corta el cromosoma en camiones (fase 2, D.5, docs/17_split.md):
    # 'split': partición óptima por programación dinámica (viajes y jornadas).
    # 'heredada': llenar el camión mientras quepa (programa anterior).
    'DECODIFICACION': 'split',
    # Reparación ("recoger al pasar") antes de evaluar cada individuo.
    'REPARAR': True,

    # Penalizaciones del modo heredado (en "km equivalentes").
    'PENALTY_DEADHEADING': 5000.0,     # por cada cliente no visitado en el camino
    'PENALTY_TRUCK': 2000.0,           # por cada camión adicional
    'PENALTY_FLEET_EXCESS': 1.0e7,     # por cada camión por encima de MAX_TRUCKS (ambos modos)

    # Penalización por evento de deadheading en el modo 'costo' (USD). Es 0: en la
    # operación real el camión recoge al pasar (lo hace la reparación) y pasar por
    # una calle sin recoger no es un costo en sí; el recorrido extra ya se paga en km.
    'PENALTY_DEADHEADING_USD': 0.0,

    # --- Combustible y emisiones ---
    # Rendimiento heredado (= 2.8 mi/gal). Referencias medidas en recolectores de
    # EE. UU.: 1.9-2.4 mi/gal (3.1-3.9 km/gal); por confirmar con la EMAC.
    'KM_PER_GALLON': 4.5,
    # Diésel Premium automotor, precio de la ARCH del 12 oct al 11 nov de 2026
    # (El Comercio, 2026). Antes: 2.99 (heredado).
    'FUEL_PRICE_PER_GALLON': 3.113,
    # EPA, "Emission Factors for Greenhouse Gas Inventories" (2022), Tabla 2:
    # diésel, 10.21 kg CO2 por galón.
    'CO2_KG_PER_GALLON': 10.21,
    # Precio del carbono (USD por kg CO2) sumado a la aptitud. 0: las emisiones se
    # reportan pero no se ponderan aparte (son proporcionales al combustible).
    'CO2_PRICE_USD_PER_KG': 0.0,

    # --- Mantenimiento ---
    # ATRI, "An Analysis of the Operational Costs of Trucking" (2026, datos 2025):
    # reparación y mantenimiento 0.404 USD/mi + llantas 0.050 USD/mi = 0.454 USD/mi
    # = 0.282 USD/km. Referencia de camiones pesados de EE. UU.; por confirmar con la EMAC.
    'MAINTENANCE_USD_PER_KM': 0.454 / 1.609344,

    # --- Algoritmo Genético (valores chicos para desarrollo; subir al escalar) ---
    'POPULATION_SIZE': 20,
    'GENERATIONS': 50,
    # Probabilidad de mutar a cada hijo. El código heredado declaraba 0.25 pero
    # no la usaba: mutaba siempre (equivale a 1.0). Se deja 1.0 para conservar el
    # comportamiento y poder comparar con el programa anterior; ajustarla es fase 2.
    'MUTATION_PROBABILITY': 1.0,
    # Fracciones de la población. Con población 60 reproducen los valores fijos
    # del código heredado (élite 10, padres entre los 30 mejores).
    'ELITE_FRACTION': 10 / 60,
    'PARENT_POOL_FRACTION': 30 / 60,
    'CW_INDIVIDUALS': 5,
    'CW_RANDOMNESS': 0.15,
    'NN_FRACTION': 0.4,
    'NN_RANDOMNESS': 0.2,
    'CROSSOVER_K_NEIGHBORS': 30,
    'CHECKPOINT_EVERY': 50,            # generaciones entre guardados de la mejor solución

    # --- Nodos especiales (se completan automáticamente en vrp_problem.py) ---
    'GARAGE_NODE': None,
    'LANDFILL_NODE': None,

    # --- Personal (costo de tripulación por camión usado) ---
    'NUM_COLLECTORS_PER_TRUCK': 3,
    'NUM_DRIVERS_PER_TRUCK': 1,
    'SALARY_COLLECTOR': 665.0,         # USD/mes, heredado (sin fuente; por confirmar)
    'SALARY_DRIVER': 801.0,            # USD/mes, heredado (sin fuente; por confirmar)
    # Cargas de ley del empleador sobre el salario (Código del Trabajo, IESS):
    # aporte patronal 12.15 % (IESS 11.15 + IECE 0.5 + SECAP 0.5), fondos de
    # reserva 1/12, décimo tercero 1/12, vacaciones 15 días al año = 1/24.
    'EMPLOYER_CHARGES_FRACTION': 0.1215 + 1 / 12 + 1 / 12 + 1 / 24,
    # Décimo cuarto: un salario básico unificado al año por trabajador (SBU 2026: 482).
    'SBU_USD': 482.0,
    # Jornadas de 8 h que trabaja una persona al mes (5 por semana x 52 / 12).
    'WORKDAYS_PER_MONTH': 5 * 52 / 12,

    # --- Meta de basura del reparto heredado ---
    # Solo la usa `main.py --demanda heredada` (pipeline_demanda.py), para comparar
    # con el programa anterior. Por defecto la demanda se calcula por población
    # (src/demanda.py, docs/13_demanda_poblacion.md: 318.4 t/día).
    'MAX_BASURA_SUBGRAFO': 60.0,   # toneladas/día, valor heredado
}


def safe_hours_mins(decimal_hours):
    """Convierte horas decimales a (horas, minutos, texto)."""
    if decimal_hours == float('inf') or decimal_hours is None or decimal_hours > 2400:
        return 0, 0, "N/A"
    try:
        hours = int(decimal_hours)
        minutes = int(round((decimal_hours - hours) * 60))
        if minutes == 60:
            hours += 1
            minutes = 0
        return hours, minutes, f"{hours}h {minutes:02d}m"
    except Exception:
        return 0, 0, "N/A"