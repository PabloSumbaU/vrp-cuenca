"""
src/costos.py
==============
Modelo de costo de la operación de recolección (corrige H4: la aptitud heredada no
medía el costo). Metodología, fuentes y validación: docs/05_costos.md.

La aptitud deja de medirse en "km + penalizaciones" y pasa a medirse en dólares:

    costo = (combustible + mantenimiento) por km x km recorridos
          + tripulación por jornada x camiones usados
          [+ precio del carbono x kg CO2]          (0 por defecto)
          [+ penalización por evento de deadheading] (0 por defecto)

Cada "camión" de la evaluación es una jornada de MAX_SHIFT_TIME horas con su
tripulación. Las emisiones se derivan del combustible.

Todos los parámetros están en src/config.py; aquí solo se combinan, para que la
evaluación, los reportes y las pruebas usen las mismas fórmulas.
"""

from src.config import CONFIG


def costo_combustible_km():
    """USD de diésel por km recorrido."""
    return CONFIG['FUEL_PRICE_PER_GALLON'] / CONFIG['KM_PER_GALLON']


def costo_variable_km():
    """USD por km: combustible + mantenimiento (+ carbono, si tiene precio)."""
    return (costo_combustible_km() + CONFIG['MAINTENANCE_USD_PER_KM']
            + emisiones_kg_km() * CONFIG['CO2_PRICE_USD_PER_KG'])


def emisiones_kg_km():
    """kg de CO2 por km recorrido."""
    return CONFIG['CO2_KG_PER_GALLON'] / CONFIG['KM_PER_GALLON']


def costo_mensual_trabajador(salario):
    """Costo mensual para el empleador: salario con cargas de ley + décimo cuarto."""
    return salario * (1.0 + CONFIG['EMPLOYER_CHARGES_FRACTION']) + CONFIG['SBU_USD'] / 12.0


def costo_tripulacion_jornada():
    """USD de la tripulación de un camión durante una jornada."""
    mensual = (CONFIG['NUM_COLLECTORS_PER_TRUCK'] * costo_mensual_trabajador(CONFIG['SALARY_COLLECTOR'])
               + CONFIG['NUM_DRIVERS_PER_TRUCK'] * costo_mensual_trabajador(CONFIG['SALARY_DRIVER']))
    return mensual / CONFIG['WORKDAYS_PER_MONTH']


def desglose(km, camiones, eventos=0):
    """Componentes del costo de una solución (USD, galones y kg de CO2)."""
    galones = km / CONFIG['KM_PER_GALLON']
    co2 = km * emisiones_kg_km()
    d = {
        'km': km,
        'camiones': camiones,
        'eventos_deadheading': eventos,
        'galones': galones,
        'co2_kg': co2,
        'combustible_usd': km * costo_combustible_km(),
        'mantenimiento_usd': km * CONFIG['MAINTENANCE_USD_PER_KM'],
        'tripulacion_usd': camiones * costo_tripulacion_jornada(),
        'carbono_usd': co2 * CONFIG['CO2_PRICE_USD_PER_KG'],
        'deadheading_usd': eventos * CONFIG['PENALTY_DEADHEADING_USD'],
    }
    d['costo_usd'] = (d['combustible_usd'] + d['mantenimiento_usd'] + d['tripulacion_usd']
                      + d['carbono_usd'] + d['deadheading_usd'])
    return d


def aptitud(km, camiones, eventos, modo=None):
    """Aptitud de una solución, a minimizar, según CONFIG['APTITUD'] (o `modo`).

    'costo':    USD de la operación (desglose()['costo_usd']).
    'heredada': km + PENALTY_DEADHEADING x eventos + PENALTY_TRUCK x (camiones - 1).
    En ambos modos, cada camión por encima de MAX_TRUCKS suma PENALTY_FLEET_EXCESS.
    """
    modo = modo or CONFIG['APTITUD']
    if modo == 'costo':
        f = desglose(km, camiones, eventos)['costo_usd']
    elif modo == 'heredada':
        f = (km + CONFIG['PENALTY_DEADHEADING'] * eventos
             + CONFIG['PENALTY_TRUCK'] * max(0, camiones - 1))
    else:
        raise ValueError(f"CONFIG['APTITUD'] debe ser 'costo' o 'heredada', no {modo!r}")
    exceso = camiones - CONFIG['MAX_TRUCKS']
    if exceso > 0:
        f += CONFIG['PENALTY_FLEET_EXCESS'] * exceso
    return f


def imprimir_desglose(d, titulo="COSTO DE LA OPERACIÓN"):
    """Reporte en consola de un desglose()."""
    print(f"\n{'=' * 70}\n{titulo}\n{'=' * 70}")
    print(f"  Camiones (jornadas):       {d['camiones']:>12,d}   (máximo {CONFIG['MAX_TRUCKS']})")
    print(f"  Distancia:                 {d['km']:>12,.2f} km")
    print(f"  Diésel:                    {d['galones']:>12,.2f} gal")
    print(f"  Emisiones:                 {d['co2_kg'] / 1000:>12,.3f} t CO2")
    print(f"  Eventos de deadheading:    {d['eventos_deadheading']:>12,d}")
    print(f"  {'-' * 50}")
    print(f"  Combustible:               {d['combustible_usd']:>12,.2f} USD")
    print(f"  Mantenimiento:             {d['mantenimiento_usd']:>12,.2f} USD")
    print(f"  Tripulación:               {d['tripulacion_usd']:>12,.2f} USD "
          f"({costo_tripulacion_jornada():,.2f} por camión)")
    if d['carbono_usd']:
        print(f"  Carbono:                   {d['carbono_usd']:>12,.2f} USD")
    if d['deadheading_usd']:
        print(f"  Penalización deadheading:  {d['deadheading_usd']:>12,.2f} USD")
    print(f"  {'-' * 50}")
    print(f"  COSTO TOTAL:               {d['costo_usd']:>12,.2f} USD")
    if d['camiones'] > CONFIG['MAX_TRUCKS']:
        print(f"  [AVISO] La solución EXCEDE la flota en {d['camiones'] - CONFIG['MAX_TRUCKS']} camiones.")
