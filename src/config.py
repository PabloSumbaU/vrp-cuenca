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

    # --- Penalizaciones de la aptitud (heredadas; fase 2: aptitud en costo) ---
    'PENALTY_DEADHEADING': 5000.0,     # por cada cliente no visitado en el camino
    'PENALTY_TRUCK': 2000.0,           # por cada camión adicional
    'PENALTY_FLEET_EXCESS': 1.0e7,     # por cada camión por encima de MAX_TRUCKS

    # --- Combustible ---
    'KM_PER_GALLON': 4.5,
    'FUEL_PRICE_PER_GALLON': 2.99,
    'COST_PER_KM': 2.99 / 4.5,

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

    # --- Personal ---
    'NUM_COLLECTORS_PER_TRUCK': 3,
    'NUM_DRIVERS_PER_TRUCK': 1,
    'SALARY_COLLECTOR': 665.0,
    'SALARY_DRIVER': 801.0,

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