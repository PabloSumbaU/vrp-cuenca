"""
tests/test_reparacion_grafo_real.py
====================================
Compara, con el grafo común y la demanda por población, la reparación heredada y la
corregida (H1) sobre la solución de Clarke & Wright y sobre una aleatoria:
eventos de deadheading, km reales (incluido el regreso al garaje), camiones y tiempo.

    python -X utf8 tests\\test_reparacion_grafo_real.py
"""
import sys
import time
sys.path.append(".")

import osmnx as ox
import geopandas as gpd

from src.config import CONFIG
# Mide km y eventos con la aptitud heredada (penalizaciones en 0 o 1e9).
CONFIG['APTITUD'] = 'heredada'
CONFIG['DECODIFICACION'] = 'heredada'
from src.demanda import calcular_demanda_poblacion
from src.compactacion import compactar, dividir_demandas_grandes
from src.vrp_problem import VRPSystem
from src.clarke_wright_numba import generate_cw_chromosome_numba
from src.operators_genetic import (repair_chromosome, repair_chromosome_heredado,
                                   evaluate_chromosome, create_individual)

G = ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])
limite = gpd.read_file(CONFIG['POLIGONO_ZONA_PATH'])
dem, _ = calcular_demanda_poblacion(G, limite, ubicacion='puntos', no_domiciliaria='heredada', verbose=False)
cf, dc = compactar(G, dem)
cf, dc = dividir_demandas_grandes(G, cf, dc, CONFIG['MAX_CAPACITY'] * 1000)
g = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
r = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
vrp = VRPSystem(G, cf, dc, g, r)


def componentes(crom):
    """(eventos, km, camiones) con las penalizaciones separadas."""
    prev = {k: CONFIG[k] for k in ('PENALTY_DEADHEADING', 'PENALTY_TRUCK', 'PENALTY_FLEET_EXCESS')}
    CONFIG.update(PENALTY_DEADHEADING=0.0, PENALTY_TRUCK=0.0, PENALTY_FLEET_EXCESS=0.0)
    km, rutas = evaluate_chromosome(crom, vrp)
    CONFIG['PENALTY_DEADHEADING'] = 1e9
    f, _ = evaluate_chromosome(crom, vrp)
    CONFIG.update(prev)
    return int(round((f - km) / 1e9)), km, len(rutas)


print(f"\n{'Solución':<18}{'Reparación':<13}{'Eventos':>9}{'km':>11}{'Camiones':>10}{'Tiempo (s)':>12}")
for nombre, crom in [("Clarke & Wright", generate_cw_chromosome_numba(vrp, CONFIG['MAX_CAPACITY'])),
                     ("Aleatoria", create_individual(vrp.customers))]:
    for etiqueta, fn in [("ninguna", None), ("heredada", repair_chromosome_heredado),
                         ("corregida", repair_chromosome)]:
        t = time.time()
        rep = fn(crom, vrp) if fn else crom
        dt = time.time() - t
        e, km, c = componentes(rep)
        print(f"{nombre:<18}{etiqueta:<13}{e:>9,}{km:>11,.1f}{c:>10}{dt:>12.2f}")
