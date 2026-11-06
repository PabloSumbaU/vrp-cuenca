"""
tests/comparar_split_sintetico.py
==================================
Compara el algoritmo genético con tres formas de decodificar el cromosoma, sobre el
grafo sintético (sin conexión, unos minutos), todas con la aptitud en costo:

  A. decodificación heredada + reparación   (estado tras D.3)
  B. split + reparación
  C. split sin reparación

Las tres parten de la MISMA población inicial y la misma semilla. Es un
experimento, no una prueba con aserciones (docs/17_split.md, sección de
resultados).

    python -X utf8 tests\\comparar_split_sintetico.py [--population 12] [--generations 40] [--seed 42]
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
from src.split import contar_eventos
from src.operators_genetic import (repair_chromosome, evaluate_chromosome, create_individual,
                                   create_nearest_neighbor_individual, greedy_subtour_crossover,
                                   mutate, smart_inversion_mutation)

ap = argparse.ArgumentParser()
ap.add_argument("--population", type=int, default=12)
ap.add_argument("--generations", type=int, default=40)
ap.add_argument("--seed", type=int, default=42)
args = ap.parse_args()
CONFIG['APTITUD'] = 'costo'

s = construir()
G = s['G']
dem, _ = calcular_demanda_poblacion(G, s['limite'], pois=s['pois'], ubicacion='puntos', no_domiciliaria='heredada', verbose=False)
cf, dc = compactar(G, dem, verbose=False)
cf, dc = dividir_demandas_grandes(G, cf, dc, CONFIG['MAX_CAPACITY'] * 1000, verbose=False)
vrp = VRPSystem(G, cf, dc, s['garaje'], s['relleno'])
print(f"Instancia sintética: {len(cf)} clientes, {sum(dc.values()) / 1000:.1f} t")

random.seed(args.seed)
np.random.seed(args.seed)
n_cw = min(CONFIG['CW_INDIVIDUALS'], max(1, args.population // 4))
n_nn = int(args.population * CONFIG['NN_FRACTION'])
inicial = [generate_cw_chromosome_numba(vrp, CONFIG['MAX_CAPACITY'])]
inicial += [generate_cw_chromosome_numba(vrp, CONFIG['MAX_CAPACITY'], CONFIG['CW_RANDOMNESS'])
            for _ in range(n_cw - 1)]
inicial += [create_nearest_neighbor_individual(vrp, CONFIG['NN_RANDOMNESS']) for _ in range(n_nn)]
inicial += [create_individual(vrp.customers) for _ in range(args.population - len(inicial))]


def correr(decodificacion, reparar):
    CONFIG['DECODIFICACION'] = decodificacion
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
            rep = repair_chromosome(ind, vrp) if reparar else ind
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
        historia.append((gen, mejor[0], mejor[2]['km'], mejor[2]['camiones']))
    seg = time.time() - t
    eventos = contar_eventos(mejor[1], vrp)
    return historia, eventos, seg


variantes = [("A heredada + reparación", 'heredada', True),
             ("B split + reparación", 'split', True),
             ("C split sin reparación", 'split', False)]
res = {}
for nombre, dec, rep in variantes:
    historia, eventos, seg = correr(dec, rep)
    res[nombre] = (historia, eventos, seg)
    print(f"\n--- {nombre} ---")
    for gen, f, km, cam in historia:
        if gen % 10 == 0 or gen == args.generations - 1:
            print(f"  Gen {gen:3d} | {f:9,.2f} USD | {km:8,.1f} km | {cam:3d} camiones")

print(f"\n=== Comparación (semilla {args.seed}, población {args.population}, "
      f"{args.generations} generaciones) ===")
print(f"{'':26s}{'costo ini':>11s}{'costo fin':>11s}{'cambio':>8s}{'km':>9s}{'cam':>5s}"
      f"{'eventos':>9s}{'s/gen':>7s}")
for nombre, (h, ev, seg) in res.items():
    print(f"{nombre:26s}{h[0][1]:>11,.1f}{h[-1][1]:>11,.1f}{(h[-1][1] - h[0][1]) / h[0][1] * 100:>7.1f}%"
          f"{h[-1][2]:>9,.1f}{h[-1][3]:>5d}{ev:>9d}{seg / args.generations:>7.2f}")
