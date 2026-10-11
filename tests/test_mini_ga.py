r"""
tests/test_mini_ga.py
=======================
No es el main.py final -- es una prueba chica para confirmar que el fitness
REALMENTE baja al evolucionar, antes de invertir tiempo armando el bucle completo
con población/generaciones grandes.
"""

import sys
import random

sys.path.append(".")

from src.config import CONFIG
from src.pipeline_demanda import calcular_demanda
from src.compactacion import compactar
from src.vrp_problem import VRPSystem
from src.clarke_wright import generate_cw_chromosome
from src.operators_genetic import (
    create_nearest_neighbor_individual, create_individual,
    repair_chromosome, evaluate_chromosome,
    greedy_subtour_crossover, mutate, smart_inversion_mutation,
)

POPULATION_SIZE = 40
GENERATIONS = 100

random.seed(42)

G, dict_demandas, stats = calcular_demanda(
    grafo_zona_path=CONFIG['GRAFO_ZONA_PATH'],
    polygon_path=CONFIG['POLIGONO_ZONA_PATH'],
    total_basura_ton=CONFIG['MAX_BASURA_SUBGRAFO'],
)
clientes_finales, dict_demandas = compactar(G, dict_demandas)
garage = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
vrp = VRPSystem(G, clientes_finales, dict_demandas, garage, relleno)

print("\nConstruyendo población inicial chica...")
pop = [generate_cw_chromosome(vrp, CONFIG['MAX_CAPACITY'])]
pop += [create_nearest_neighbor_individual(vrp, randomness=0.2) for _ in range(4)]
pop += [create_individual(vrp.customers) for _ in range(POPULATION_SIZE - len(pop))]

import time

print(f"\n{'Gen':<5} | {'Mejor fitness':<18} | {'Camiones':<10} | Seg/gen")
print("-" * 55)

best_fitness = float('inf')
best_routes = None
t_inicio_total = time.time()

for gen in range(GENERATIONS):
    t_gen = time.time()
    scored = []
    for ind in pop:
        repaired = repair_chromosome(ind, vrp)
        fitness, routes = evaluate_chromosome(repaired, vrp)
        scored.append((fitness, repaired, routes))
        if fitness < best_fitness:
            best_fitness = fitness
            best_routes = routes

    scored.sort(key=lambda x: x[0])
    seg_gen = time.time() - t_gen
    if gen % 5 == 0 or gen == GENERATIONS - 1:
        print(f"{gen:<5} | {scored[0][0]:<18.2f} | {len(scored[0][2]):<10} | {seg_gen:.2f}")

    elite = [s[1] for s in scored[:3]]
    new_pop = elite[:]
    while len(new_pop) < POPULATION_SIZE:
        p1 = random.choice(scored[:5])[1]
        p2 = random.choice(scored[:5])[1]
        child = greedy_subtour_crossover(vrp, p1, p2, k_neighbors=30)
        child = mutate(vrp, child) if random.random() < 0.5 else smart_inversion_mutation(vrp, child)
        new_pop.append(child)
    pop = new_pop

tiempo_total = time.time() - t_inicio_total
seg_por_gen_promedio = tiempo_total / GENERATIONS

print(f"\nMejor fitness global: {best_fitness:.2f} | camiones: {len(best_routes)}")
print(f"Tiempo total: {tiempo_total:.1f} s ({tiempo_total/60:.1f} min) "
      f"para {GENERATIONS} generaciones, población {POPULATION_SIZE}")
print(f"Promedio: {seg_por_gen_promedio:.2f} seg/generación")

# Proyección aproximada a los parámetros de producción (2500 gens, población 60)
# NO es lineal exacto (población 60 vs 40 cambia el costo por generación), pero da
# una primera idea de orden de magnitud.
factor_poblacion = 60 / POPULATION_SIZE
proyeccion_seg = seg_por_gen_promedio * factor_poblacion * 2500
print(f"\nProyección aproximada a 2500 generaciones / población 60: "
      f"{proyeccion_seg/60:.1f} min ({proyeccion_seg/3600:.2f} horas)")
print("(Esto es una extrapolación simple, no una medición real -- solo para tener")
print(" una primera idea de orden de magnitud antes de correr la versión completa.)")