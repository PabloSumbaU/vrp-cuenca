"""
tests/comparar_aptitud_sintetico.py
====================================
Compara el algoritmo genético con la aptitud heredada y con la aptitud en costo
sobre el grafo sintético (sin conexión, unos minutos). Ambas corridas parten de la
MISMA población inicial y usan la misma semilla; solo cambia la aptitud con la que
se seleccionan los individuos. Al final, las dos mejores soluciones se miden con
el mismo criterio (costo en USD, km, camiones, eventos).

Es un experimento, no una prueba con aserciones: sirve para ver qué cambia en el
comportamiento del algoritmo (docs/16_aptitud_costo.md, sección de resultados).

    python -X utf8 tests\\comparar_aptitud_sintetico.py [--population 12] [--generations 40]
"""
import argparse
import random
import sys
import time
sys.path.append(".")

import numpy as np

from tests.grafo_sintetico import construir
from src.config import CONFIG
from src.costos import desglose
from src.demanda import calcular_demanda_poblacion
from src.compactacion import compactar, dividir_demandas_grandes
from src.vrp_problem import VRPSystem
from src.clarke_wright_numba import generate_cw_chromosome_numba
from src.operators_genetic import (repair_chromosome, evaluate_chromosome, create_individual,
                                   create_nearest_neighbor_individual, greedy_subtour_crossover,
                                   mutate, smart_inversion_mutation)

ap = argparse.ArgumentParser()
ap.add_argument("--population", type=int, default=12)
ap.add_argument("--generations", type=int, default=40)
ap.add_argument("--seed", type=int, default=42)
args = ap.parse_args()

s = construir()
G = s['G']
dem, _ = calcular_demanda_poblacion(G, s['limite'], pois=s['pois'], ubicacion='puntos', no_domiciliaria='heredada', verbose=False)
cf, dc = compactar(G, dem, verbose=False)
cf, dc = dividir_demandas_grandes(G, cf, dc, CONFIG['MAX_CAPACITY'] * 1000, verbose=False)
vrp = VRPSystem(G, cf, dc, s['garaje'], s['relleno'])
print(f"Instancia sintética: {len(cf)} clientes, {sum(dc.values()) / 1000:.1f} t")

# Población inicial común (proporciones de main.py, en escala chica)
random.seed(args.seed)
np.random.seed(args.seed)
n_cw = min(CONFIG['CW_INDIVIDUALS'], max(1, args.population // 4))
n_nn = int(args.population * CONFIG['NN_FRACTION'])
inicial = [generate_cw_chromosome_numba(vrp, CONFIG['MAX_CAPACITY'])]
inicial += [generate_cw_chromosome_numba(vrp, CONFIG['MAX_CAPACITY'], CONFIG['CW_RANDOMNESS'])
            for _ in range(n_cw - 1)]
inicial += [create_nearest_neighbor_individual(vrp, CONFIG['NN_RANDOMNESS']) for _ in range(n_nn)]
inicial += [create_individual(vrp.customers) for _ in range(args.population - len(inicial))]


def correr(modo):
    CONFIG['APTITUD'] = modo
    random.seed(args.seed)
    np.random.seed(args.seed)
    n_elite = max(1, round(CONFIG['ELITE_FRACTION'] * args.population))
    n_padres = max(2, round(CONFIG['PARENT_POOL_FRACTION'] * args.population))
    pop = [list(c) for c in inicial]
    mejor = (float('inf'), None, None)
    historia = []
    t = time.time()
    for gen in range(args.generations):
        scored = []
        for ind in pop:
            rep = repair_chromosome(ind, vrp)
            f, rutas, info = evaluate_chromosome(rep, vrp, con_desglose=True)
            scored.append((f, rep))
            if f < mejor[0]:
                mejor = (f, rutas, info)
        scored.sort(key=lambda x: x[0])
        nuevo = [c for _, c in scored[:n_elite]]
        while len(nuevo) < args.population:
            p1 = random.choice(scored[:n_padres])[1]
            p2 = random.choice(scored[:n_padres])[1]
            h = greedy_subtour_crossover(vrp, p1, p2, k_neighbors=CONFIG['CROSSOVER_K_NEIGHBORS'])
            if random.random() < CONFIG['MUTATION_PROBABILITY']:
                h = mutate(vrp, h) if random.random() < 0.5 else smart_inversion_mutation(vrp, h)
            nuevo.append(h)
        pop = nuevo
        info = mejor[2]
        historia.append((gen, mejor[0], info['km'], info['camiones'], info['eventos'],
                         desglose(info['km'], info['camiones'], info['eventos'])['costo_usd']))
    return mejor, historia, time.time() - t


resultados = {}
for modo in ('heredada', 'costo'):
    print(f"\n--- Aptitud {modo} ---")
    mejor, historia, seg = correr(modo)
    for gen, f, km, cam, ev, usd in historia:
        if gen % 10 == 0 or gen == args.generations - 1:
            print(f"  Gen {gen:3d} | aptitud {f:>14,.2f} | {km:8,.1f} km | {cam:3d} camiones | "
                  f"{ev:5d} eventos | costo {usd:9,.2f} USD")
    print(f"  ({seg / 60:.1f} min)")
    resultados[modo] = historia

print("\n=== Comparación (mismo criterio: costo en USD) ===")
print(f"{'':28s}{'heredada':>14s}{'costo':>14s}")
for i, nombre in [(5, "Costo inicial (USD)"), (5, "Costo final (USD)"), (2, "Km finales"),
                  (3, "Camiones finales"), (4, "Eventos finales")]:
    fila = 0 if "inicial" in nombre else -1
    a, b = resultados['heredada'][fila][i], resultados['costo'][fila][i]
    print(f"{nombre:28s}{a:>14,.1f}{b:>14,.1f}")
h0, hf = resultados['heredada'][0][5], resultados['heredada'][-1][5]
c0, cf_ = resultados['costo'][0][5], resultados['costo'][-1][5]
print(f"{'Cambio del costo':28s}{(hf - h0) / h0 * 100:>13.1f}%{(cf_ - c0) / c0 * 100:>13.1f}%")
