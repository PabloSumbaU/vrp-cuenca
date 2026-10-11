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

    # --- Capacidad y jornada ---
    'MAX_CAPACITY': 12.0,          # toneladas por camión
    'MAX_SHIFT_TIME': 8.0,         # horas de turno

    # --- Velocidades (km/h) ---
    'SPEED_EMPTY_TO_ZONE': 50.0,
    'SPEED_COLLECTING': 10.0,
    'SPEED_FULL_TO_LANDFILL': 40.0,
    'SPEED_RETURN_EMPTY': 50.0,

    # --- Tiempo de parada ---
    'STOP_TIME_SEC': 10.0,

    # --- Combustible ---
    'KM_PER_GALLON': 4.5,
    'FUEL_PRICE_PER_GALLON': 2.99,
    'COST_PER_KM': 2.99 / 4.5,

    # --- Algoritmo Genético (valores chicos para desarrollo; subir al escalar) ---
    'POPULATION_SIZE': 20,
    'GENERATIONS': 50,
    'MUTATION_PROBABILITY': 0.25,

    # --- Nodos especiales (se completan automáticamente en vrp_problem.py) ---
    'GARAGE_NODE': None,
    'LANDFILL_NODE': None,

    # --- Personal ---
    'NUM_COLLECTORS_PER_TRUCK': 3,
    'NUM_DRIVERS_PER_TRUCK': 1,
    'SALARY_COLLECTOR': 665.0,
    'SALARY_DRIVER': 801.0,

    # --- Meta de basura diaria ---
    'MAX_BASURA_SUBGRAFO': 60.0,   # toneladas/día, PROVISIONAL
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