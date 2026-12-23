"""
src/escenario.py
=================
Escenarios: correr el modelo con otros valores de los parámetros (Hito 11).

Un escenario es un archivo JSON con los parámetros de src/config.py que cambian:

    {"parametros": {"MAX_CAPACITY": 10.0, "FUEL_PRICE_PER_GALLON": 3.2}}

Los demás conservan su valor por defecto (el de config.py). Solo se pueden cambiar
los parámetros de EDITABLES: la basura (población, GPC, reparto entre zonas y
esquinas, días acumulados) no es un parámetro, se calcula con los datos.

Cómo llega a cada proceso:
  - semana.py --parametros ARCHIVO lo aplica a su CONFIG y pone la ruta en la
    variable de entorno VRP_PARAMETROS;
  - src/config.py, al importarse, aplica el archivo de VRP_PARAMETROS. Así cada
    main.py y cada reporte_rutas.py que lanza semana.py usan los mismos valores;
  - main.py --parametros ARCHIVO hace lo mismo para una corrida suelta.

La pestaña Escenario de la portada (src/pagina_semana.py) arma el archivo, y el
servidor local (src/servidor.py, semana.py --servir) lanza semana.py con él.

Este módulo no importa src.config al cargarse, porque config.py lo importa.
"""

import json
import math
import os

ENTORNO = "VRP_PARAMETROS"
ARCHIVO = "parametros.json"      # nombre del escenario dentro de su carpeta de resultados


def _p(clave, nombre, unidad, minimo, maximo, entero=False, escala=1.0, ayuda=""):
    """Un parámetro editable. escala: unidad mostrada = valor de CONFIG × escala."""
    return {'clave': clave, 'nombre': nombre, 'unidad': unidad, 'min': minimo, 'max': maximo,
            'entero': entero, 'escala': escala, 'ayuda': ayuda}


# Grupos y parámetros editables, en el orden de la pestaña. Los límites solo evitan
# valores sin sentido (o que rompen el programa); no son valores recomendados.
GRUPOS = [
    ("Vehículo y jornada", [
        _p('MAX_CAPACITY', "Capacidad del camión", "t", 1, 40),
        _p('MAX_SHIFT_TIME', "Duración del turno", "h", 1, 24),
        _p('OFF_ROUTE_FRACTION', "Tiempo del turno fuera de ruta", "%", 0, 90, escala=100,
           ayuda="Inspección, salida, pausas y lavado. El resto del turno es para la ruta"),
        _p('MAX_COLLECTION_TIME', "Tiempo máximo de recolección por ruta", "h", 0.5, 24,
           ayuda="De la llegada a la primera parada al fin de la última"),
        _p('MAX_VIAJES_POR_RUTA', "Viajes al relleno por ruta", "viajes", 1, 10, entero=True,
           ayuda="Con más de 1, el camión descarga y sigue recogiendo"),
        _p('LANDFILL_TIME_H', "Permanencia en el relleno (pesaje, espera y descarga)", "min por viaje", 0, 240, escala=60),
        _p('STOP_TIME_SEC', "Tiempo fijo por parada", "s", 0, 600,
           ayuda="0: la velocidad de recolección ya incluye las paradas"),
        _p('SERVICE_SEC_PER_KG', "Tiempo de servicio por kg", "s/kg", 0, 10),
    ]),
    ("Flota y camiones por día", [
        _p('MAX_TRUCKS', "Camiones disponibles en cada horario", "camiones", 1, 200, entero=True,
           ayuda="El plan evita usar más rutas que camiones en un mismo horario"),
        _p('MAX_RUTAS_POR_CAMION', "Rutas que puede hacer un camión al día", "rutas", 1, 2, entero=True,
           ayuda="Solo cambia el conteo de camiones del resumen"),
        _p('HOLGURA_CAMION_H', "Tiempo entre dos rutas del mismo camión", "min", 0, 300, escala=60,
           ayuda="Solo cambia el conteo de camiones del resumen"),
    ]),
    ("Velocidades", [
        _p('SPEED_COLLECTING', "Velocidad mientras recoge", "km/h", 0.5, 60),
        _p('SPEED_DEADHEAD', "Velocidad entre paradas lejanas", "km/h", 1, 120),
        _p('COLLECTING_THRESHOLD_KM', "Distancia entre paradas cercanas", "m", 0, 5000, escala=1000,
           ayuda="Hasta esta distancia, el camión va a la velocidad de recolección"),
        _p('SPEED_EMPTY_TO_ZONE', "Velocidad del garaje (o relleno) a la zona", "km/h", 1, 120),
        _p('SPEED_FULL_TO_LANDFILL', "Velocidad de la zona al relleno", "km/h", 1, 120),
        _p('SPEED_RETURN_EMPTY', "Velocidad del relleno al garaje", "km/h", 1, 120),
    ]),
    ("Combustible, mantenimiento y emisiones", [
        _p('FUEL_PRICE_PER_GALLON', "Precio del diésel", "USD/gal", 0, 20),
        _p('KM_PER_GALLON', "Rendimiento del camión", "km/gal", 0.5, 20),
        _p('MAINTENANCE_USD_PER_KM', "Mantenimiento y reparación de los camiones", "USD/km", 0, 10),
        _p('CO2_KG_PER_GALLON', "CO2 por galón", "kg/gal", 0, 50),
        _p('CO_KG_PER_GALLON', "CO por galón", "g/gal", 0, 1000, escala=1000),
        _p('CO2_PRICE_USD_PER_KG', "Precio del carbono", "USD/kg CO2", 0, 10,
           ayuda="0: las emisiones se reportan pero no se suman al costo"),
    ]),
    ("Personal", [
        _p('NUM_DRIVERS_PER_TRUCK', "Choferes por ruta", "personas", 0, 3, entero=True),
        _p('NUM_COLLECTORS_PER_TRUCK', "Recolectores por ruta", "personas", 0, 10, entero=True),
        _p('SALARY_DRIVER', "Salario del chofer", "USD/mes", 0, 10000),
        _p('SALARY_COLLECTOR', "Salario del recolector", "USD/mes", 0, 10000),
        _p('EMPLOYER_CHARGES_FRACTION', "Beneficios de ley que paga el empleador", "%", 0, 200, escala=100),
        _p('SBU_USD', "Salario básico unificado (décimo cuarto)", "USD", 0, 10000),
        _p('WORKDAYS_PER_MONTH', "Turnos al mes por persona", "turnos", 1, 31),
    ]),
    ("Algoritmo genético", [
        _p('MUTATION_PROBABILITY', "Probabilidad de mutación", "%", 0, 100, escala=100),
        _p('ELITE_FRACTION', "Élite", "% de la población", 1, 90, escala=100),
        _p('PARENT_POOL_FRACTION', "Grupo de padres", "% de la población", 5, 100, escala=100),
        _p('CW_INDIVIDUALS', "Individuos de Clarke & Wright", "individuos", 0, 50, entero=True),
        _p('CW_RANDOMNESS', "Aleatoriedad de Clarke & Wright", "%", 0, 100, escala=100),
        _p('NN_FRACTION', "Vecino más cercano", "% de la población", 0, 100, escala=100),
        _p('NN_RANDOMNESS', "Aleatoriedad del vecino más cercano", "%", 0, 100, escala=100),
        _p('CROSSOVER_K_NEIGHBORS', "Paradas del barrio en el cruce", "paradas", 1, 500, entero=True),
    ]),
]

EDITABLES = {p['clave']: p for _, ps in GRUPOS for p in ps}

# Los que ve primero el personal de la EMAC; los demás van en «Opciones avanzadas»
# (Hito 15). Su explicación está en src/diccionario.py.
BASICOS = [
    ("Camiones y turnos", ['MAX_CAPACITY', 'MAX_TRUCKS', 'MAX_SHIFT_TIME', 'SPEED_COLLECTING', 'LANDFILL_TIME_H']),
    ("Personal", ['NUM_DRIVERS_PER_TRUCK', 'NUM_COLLECTORS_PER_TRUCK', 'SALARY_DRIVER', 'SALARY_COLLECTOR']),
    ("Diésel y mantenimiento", ['FUEL_PRICE_PER_GALLON', 'KM_PER_GALLON', 'MAINTENANCE_USD_PER_KM']),
]
# Valen 0 porque la velocidad de recolección ya incluye las paradas: la pestaña no los
# muestra, salvo en la portada de un escenario que los cambió. Se siguen aceptando en
# el archivo de parámetros, para el análisis de sensibilidad.
OCULTOS = ('STOP_TIME_SEC', 'SERVICE_SEC_PER_KG')

# Opciones de la corrida (argumentos de semana.py, no de CONFIG): (mínimo, máximo).
LIMITES_CORRIDA = {'poblacion': (4, 500), 'generaciones': (1, 100000), 'sin_mejora': (0, 100000),
                   'semilla': (0, 10 ** 6), 'paralelo': (1, 16)}
MAX_SEMILLAS = 5


def por_defecto():
    """{clave: valor} de los editables tal como están en src/config.py."""
    from src.config import POR_DEFECTO
    return {k: POR_DEFECTO[k] for k in EDITABLES}


def validar(valores):
    """Revisa {clave: valor} en las unidades de CONFIG. Devuelve (limpios, errores).

    Rechaza claves que no son editables, valores no numéricos o fuera de límites,
    y decimales en los parámetros enteros. Los límites se comparan en la unidad que
    ve la persona (valor × escala).
    """
    if not isinstance(valores, dict):
        return {}, ["Los parámetros deben ser un objeto {clave: valor}."]
    limpios, errores = {}, []
    for k, v in valores.items():
        p = EDITABLES.get(k)
        if p is None:
            errores.append(f"{k}: no es un parámetro editable.")
            continue
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            errores.append(f"{p['nombre']}: el valor debe ser un número.")
            continue
        if p['entero']:
            if float(v) != int(v):
                errores.append(f"{p['nombre']}: debe ser un número entero.")
                continue
            v = int(v)
        else:
            v = float(v)
        visto = v * p['escala']
        if not (p['min'] - 1e-9 <= visto <= p['max'] + 1e-9):
            errores.append(f"{p['nombre']}: {visto:g} {p['unidad']} está fuera de {p['min']:g}–{p['max']:g}.")
            continue
        limpios[k] = v
    return limpios, errores


def aplicar(config, valores):
    """Valida y escribe los valores en config. ValueError con todos los errores."""
    limpios, errores = validar(valores)
    if errores:
        raise ValueError("Parámetros del escenario no válidos:\n  " + "\n  ".join(errores))
    config.update(limpios)
    return limpios


def cambios(config, defectos=None):
    """{clave: valor} de los editables que difieren del valor por defecto."""
    d = defectos if defectos is not None else por_defecto()
    return {k: config[k] for k in EDITABLES if not math.isclose(config[k], d[k], rel_tol=1e-12, abs_tol=0)}


def cargar(ruta):
    """Parámetros de un archivo de escenario: {"parametros": {...}} o el objeto directo."""
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)
    if isinstance(datos, dict) and isinstance(datos.get('parametros'), dict):
        return datos['parametros']
    return datos


def guardar(ruta, valores, extra=None):
    """Escribe el archivo de escenario con los parámetros (validados) y datos de la corrida."""
    limpios, errores = validar(valores)
    if errores:
        raise ValueError("\n".join(errores))
    os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({'parametros': limpios, **(extra or {})}, f, ensure_ascii=False, indent=2)
    return ruta


def usar_archivo(config, ruta, entorno=True):
    """Aplica el escenario de ruta a config y, con entorno=True, lo deja en VRP_PARAMETROS
    para los procesos que se lancen después. Devuelve los parámetros aplicados."""
    ruta = os.path.abspath(ruta)
    aplicados = aplicar(config, cargar(ruta))
    if entorno:
        os.environ[ENTORNO] = ruta
    return aplicados


def aplicar_entorno(config):
    """Lo llama src/config.py al importarse: aplica el escenario de VRP_PARAMETROS, si hay."""
    ruta = os.environ.get(ENTORNO)
    if not ruta:
        return {}
    if not os.path.exists(ruta):
        raise RuntimeError(f"{ENTORNO} apunta a {ruta}, que no existe.")
    return aplicar(config, cargar(ruta))


def texto_cambios(cambiados):
    """'Capacidad por viaje: 10 t · Precio del diésel: 3.2 USD/gal' (en la unidad mostrada)."""
    partes = []
    for k, v in cambiados.items():
        p = EDITABLES[k]
        partes.append(f"{p['nombre']}: {v * p['escala']:g} {p['unidad']}")
    return " · ".join(partes)
