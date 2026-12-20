"""
src/config.py
==============
Parámetros centralizados del proyecto. Los valores de este archivo son los valores
por defecto. Para correr con otros sin editarlo, se usa un escenario
(src/escenario.py): la pestaña Escenario de la portada (semana.py --servir),
semana.py --parametros o main.py --parametros.
"""

CONFIG = {
    # --- Rutas de archivos ---
    'GRAFO_ZONA_PATH': "data/grafo_urbano_cuenca.graphml",
    'POLIGONO_ZONA_PATH': "data/limite_urbano_oficial.json",
    # Zonas de recolección de la EMAC (mapa público; docs/propuesta_zonas.md).
    'ZONAS_PATH': "data/zonas_emac.geojson",
    # Reparto de la basura entre esquinas (docs/02_demanda.md, decisión D11):
    # 'zona' = habitantes de cada zona por área de las parroquias (pedido del
    # ingeniero; coincide con la tabla común de docs/propuesta_zonas.md);
    # 'parroquia' = el reparto anterior, para comparar.
    'REPARTO': 'zona',

    # --- Capacidad, jornada y flota (docs/parametros.md) ---
    # Una "ruta" (un camión de la evaluación) es una tripulación en un turno.
    # Carga máxima reportada por un chofer de la EMAC: 12-12.5 t (nominal 14 t).
    'MAX_CAPACITY': 12.0,          # t
    # Turno del trabajador: 8 h (gerencia de la EMAC; entrevista a un chofer).
    'MAX_SHIFT_TIME': 8.0,         # h
    # Tiempo improductivo (inspección, salida, pausas, lavado diario): factor fuera
    # de ruta típico de 15 % (Tchobanoglous et al., 1993). Jornada efectiva = 8 x 0.85.
    'OFF_ROUTE_FRACTION': 0.15,
    # Recolección de una ruta: dentro de una ventana de 4 h de la EMAC (desde la
    # llegada al primer cliente hasta el fin del último).
    'MAX_COLLECTION_TIME': 4.0,    # h
    'MAX_TRUCKS': 28,              # rutas por horario (28 recolectores de carga posterior)
    # Viajes al relleno por ruta (decisión D12): uno por turno, como dice la propuesta
    # común (3.6) y D5; el chofer de la EMAC va al relleno una vez por turno. Con un
    # valor mayor, la ruta descarga en el relleno y sigue recogiendo si cabe en la
    # ventana (el modelo anterior; queda para la sensibilidad).
    'MAX_VIAJES_POR_RUTA': 1,
    # Camiones por día con las horas de cada ruta (src/camiones.py; Hito 10). No son
    # parámetros de la optimización: solo cambian el conteo del resumen.
    'MAX_RUTAS_POR_CAMION': 2,     # D5: un camión hace hasta dos rutas al día
    'HOLGURA_CAMION_H': 0.5,       # entre regresar al garaje y volver a salir (supuesto)

    # --- Velocidades (km/h) ---
    # GPS de la EMAC (Orellana Capelo, 2022): planta -> sector 13.9; sector -> planta 20.4.
    'SPEED_EMPTY_TO_ZONE': 13.9,       # garaje o relleno -> primer cliente del viaje
    'SPEED_FULL_TO_LANDFILL': 20.4,    # último cliente del viaje -> relleno
    'SPEED_RETURN_EMPTY': 20.4,        # relleno -> garaje (sin dato propio: mismo corredor)
    # Recolección: 3.8 km/h (requisito del curso; estudio de 2016: 2.93-5.13,
    # promedio 3.88; chofer de la EMAC: 3-4 km/h). Incluye las paradas.
    'SPEED_COLLECTING': 3.8,
    # Traslado dentro de la zona entre clientes lejanos (> umbral): tráfico urbano, como f1.
    'SPEED_DEADHEAD': 13.9,
    # Si el siguiente cliente está a <= este umbral, el camión va a velocidad de
    # recolección; si no, a velocidad de traslado.
    'COLLECTING_THRESHOLD_KM': 0.25,

    # --- Tiempo de parada: STOP_TIME_SEC + SERVICE_SEC_PER_KG x demanda_kg ---
    # 0: la velocidad de recolección ya incluye las paradas (decisión D6). Valores
    # anteriores, para la sensibilidad: 10 s y 0.122 s/kg.
    'STOP_TIME_SEC': 0.0,
    'SERVICE_SEC_PER_KG': 0.0,
    # Tiempo en el relleno por viaje (pesaje al entrar y salir, cola y descarga):
    # medido en rellenos de EE. UU., 14-22 min (Jaunich et al., 2016).
    'LANDFILL_TIME_H': 20 / 60,

    # --- Aptitud (docs/05_costos.md) ---
    # USD de la operación = (combustible + mantenimiento) por km + tripulación por
    # camión usado. Cada camión sobre MAX_TRUCKS suma PENALTY_FLEET_EXCESS, que
    # domina cualquier costo real. El cromosoma se corta en camiones con el split
    # (docs/04_algoritmo.md, sección 6).
    'PENALTY_FLEET_EXCESS': 1.0e7,
    # Reparación ("recoger al pasar") antes de evaluar cada individuo.
    'REPARAR': True,

    # --- Combustible y emisiones ---
    # Chofer de la EMAC: 35-60 gal/día para 95-120 km/día = 1.6-3.4 km/gal.
    # Medidos en EE. UU.: 3.1-3.9 km/gal; Cuenca está a 2,500 m y tiene pendientes de hasta 30 %.
    'KM_PER_GALLON': 2.5,
    # Diésel premium, precio de la ARCH vigente del 12 de diciembre de 2026 al 11 de
    # enero de 2027 (Primicias, 12 de diciembre de 2026). Cambia cada mes: revisarlo
    # antes de cada corrida que se vaya a presentar. Antes: 3.063 (Decreto 531,
    # 12 de noviembre al 11 de diciembre de 2026).
    'FUEL_PRICE_PER_GALLON': 3.019,
    # EPA, "Emission Factors for Greenhouse Gas Inventories" (2022), Tabla 2:
    # diésel, 10.21 kg CO2 por galón.
    'CO2_KG_PER_GALLON': 10.21,
    # Monóxido de carbono (solo se reporta). EMEP/EEA, "Air pollutant emission
    # inventory guidebook 2023" (act. 2024), 1.A.3.b, Tier 1, tabla 3-5: camiones
    # pesados diésel, 6.10 g CO por kg de diésel (rango 2.79-13.80). Por galón:
    # 10.21 kg CO2/gal / 3.180 kg CO2/kg diésel (tabla 3-12) = 3.21 kg de diésel/gal;
    # 6.10 g/kg x 3.21 kg/gal = 19.6 g/gal.
    'CO_KG_PER_GALLON': 0.0196,
    # Precio del carbono (USD por kg CO2) sumado a la aptitud. 0: las emisiones se
    # reportan pero no se ponderan aparte (son proporcionales al combustible).
    'CO2_PRICE_USD_PER_KG': 0.0,

    # --- Mantenimiento ---
    # Presupuesto de mantenimiento de la EMAC ÷ km de recolección al año (Hito 11,
    # docs/propuesta_mantenimiento.md): proforma 2024, partidas 53/73.04.05
    # (mantenimiento y reparación de vehículos, 802,554.54 USD) + 53/73.08.13
    # (repuestos y accesorios, 517,859.65 USD) = 1,320,414.19 USD/año; rendición de
    # cuentas 2024: 2,946 km diarios urbanos + 1,431 rurales, × 312 días = 0.967 USD/km.
    # Antes: 0.282 USD/km.
    'MAINTENANCE_USD_PER_KM': 1_320_414.19 / ((2946 + 1431) * 312),

    # --- Algoritmo Genético (valores chicos para desarrollo; subir al escalar) ---
    'POPULATION_SIZE': 20,
    'GENERATIONS': 50,
    # Probabilidad de mutar a cada hijo. El código heredado declaraba 0.25 pero
    # no la usaba: mutaba siempre (equivale a 1.0). Se conserva 1.0; falta calibrarla.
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

    # --- Personal (costo de tripulación por ruta) ---
    'NUM_COLLECTORS_PER_TRUCK': 4,     # chofer de la EMAC: 4 recolectores + el chofer
    'NUM_DRIVERS_PER_TRUCK': 1,
    'SALARY_COLLECTOR': 482.0,         # USD/mes: salario básico unificado 2026 (piso legal)
    'SALARY_DRIVER': 722.44,           # USD/mes: mínimo sectorial, chofer de camión pesado C1
    # Cargas de ley del empleador sobre el salario (Código del Trabajo, IESS):
    # aporte patronal 12.15 % (IESS 11.15 + IECE 0.5 + SECAP 0.5), fondos de
    # reserva 1/12, décimo tercero 1/12, vacaciones 15 días al año = 1/24.
    'EMPLOYER_CHARGES_FRACTION': 0.1215 + 1 / 12 + 1 / 12 + 1 / 24,
    # Décimo cuarto: un salario básico unificado al año por trabajador (SBU 2026: 482).
    'SBU_USD': 482.0,
    # Jornadas de 8 h que trabaja una persona al mes (5 por semana x 52 / 12).
    'WORKDAYS_PER_MONTH': 5 * 52 / 12,
}

# Valores por defecto, antes de aplicar un escenario (src/escenario.py, Hito 11).
POR_DEFECTO = dict(CONFIG)

# Escenario: si la variable de entorno VRP_PARAMETROS apunta a un archivo de
# parámetros (semana.py --parametros la pone para sus procesos), se aplica aquí,
# antes de que otro módulo lea CONFIG.
from src.escenario import aplicar_entorno  # noqa: E402

aplicar_entorno(CONFIG)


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