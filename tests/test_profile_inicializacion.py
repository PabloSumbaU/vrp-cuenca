r"""
tests/test_profile_inicializacion.py
======================================
Paso B.0 del TODO: MEDIR dónde se va el tiempo de la construcción de la población
inicial, en vez de suponerlo. En la corrida de main.py (pob. 20, 30 gens) pasaron
~64 min antes de imprimir la generación 0, pero ese tramo mezcla:
  - 5 x Clarke & Wright (ahorros O(n^2) + bucle de fusión)
  - nn_count x Vecino Más Cercano (O(n^2) con un sort por paso)
  - la evaluación (reparar + fitness) de la generación 0

Cómo funciona: mide cada pieza con un SUBCONJUNTO de N clientes (por defecto 1000)
y extrapola a la escala real (el costo de las piezas O(n^2) crece con el cuadrado).
Es una ESTIMACIÓN, no una medición a escala completa; sirve para saber qué pieza
domina y si vale la pena optimizarla.

Uso:   python tests\test_profile_inicializacion.py --n 1000
"""

import sys
import time
import argparse

sys.path.append(".")

from src.config import CONFIG
from src.pipeline_demanda import calcular_demanda
from src.compactacion import compactar
from src.vrp_problem import VRPSystem
from src.clarke_wright import calculate_savings, generate_cw_chromosome
from src.clarke_wright_numba import generate_cw_chromosome_numba
from src.operators_genetic import (
    create_nearest_neighbor_individual, repair_chromosome, evaluate_chromosome,
)

parser = argparse.ArgumentParser()
parser.add_argument("--n", type=int, default=1000, help="clientes del subconjunto a medir")
args = parser.parse_args()

G, dict_demandas, _ = calcular_demanda(
    grafo_zona_path=CONFIG['GRAFO_ZONA_PATH'],
    polygon_path=CONFIG['POLIGONO_ZONA_PATH'],
    total_basura_ton=CONFIG['MAX_BASURA_SUBGRAFO'],
)
clientes_finales, dict_demandas = compactar(G, dict_demandas)
garage = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
vrp = VRPSystem(G, clientes_finales, dict_demandas, garage, relleno)

todos = list(vrp.customers)
N_REAL = len(todos)
N = min(args.n, N_REAL)
cap = CONFIG['MAX_CAPACITY']


def medir(fn):
    t = time.perf_counter()
    r = fn()
    return r, time.perf_counter() - t


# Calentamiento de numba (compilación JIT) con un subconjunto mínimo, para que el
# tiempo de compilación NO contamine la medición.
vrp.customers = todos[:50]
generate_cw_chromosome_numba(vrp, cap)

vrp.customers = todos[:N]
print(f"\nMidiendo con N={N} clientes (escala real: {N_REAL})...\n")

_, t_sav = medir(lambda: calculate_savings(vrp))
cromosoma, t_cw = medir(lambda: generate_cw_chromosome(vrp, cap))
t_merge = max(t_cw - t_sav, 0.0)
_, t_cw_nb = medir(lambda: generate_cw_chromosome_numba(vrp, cap))
_, t_nn = medir(lambda: create_nearest_neighbor_individual(vrp, randomness=0.2))
reparado, t_rep = medir(lambda: repair_chromosome(cromosoma, vrp))
_, t_eval = medir(lambda: evaluate_chromosome(reparado, vrp))

q = (N_REAL / N) ** 2      # piezas O(n^2)
f = (N_REAL / N)           # piezas ~O(n)

print(f"{'Pieza':<42} | {'N=' + str(N):>10} | {'Estimado n=' + str(N_REAL):>16}")
print("-" * 75)
filas = [
    ("calculate_savings (original)", t_sav, q),
    ("bucle de fusión C&W (original)", t_merge, q),
    ("generate_cw_chromosome total (original)", t_cw, q),
    ("generate_cw_chromosome_numba", t_cw_nb, q),
    ("create_nearest_neighbor_individual", t_nn, q),
    ("repair_chromosome (1 individuo)", t_rep, f),
    ("evaluate_chromosome (1 individuo)", t_eval, f),
]
for nombre, t, factor in filas:
    print(f"{nombre:<42} | {t:>9.2f}s | {t * factor / 60:>13.1f} min")

print("\nProyección del costo de INICIALIZACIÓN + generación 0 (orden de magnitud):")
for P in (20, 60):
    nn_count = int(P * 0.4)
    ini_orig = 5 * t_cw * q + nn_count * t_nn * q
    ini_nb = 5 * t_cw_nb * q + nn_count * t_nn * q
    gen0 = P * (t_rep + t_eval) * f
    print(f"  población {P:>2}: C&W original {5 * t_cw * q / 60:6.1f} min | "
          f"C&W numba {5 * t_cw_nb * q / 60:6.1f} min | "
          f"NN x{nn_count} {nn_count * t_nn * q / 60:6.1f} min | gen 0 {gen0 / 60:5.1f} min")
    print(f"             total inicialización: original {(ini_orig + gen0) / 60:6.1f} min "
          f"-> con C&W numba {(ini_nb + gen0) / 60:6.1f} min")

print("\nOJO: los ~64 min que mediste con main.py hasta la gen 0 incluyen TAMBIÉN el")
print("preprocesamiento (accesibilidad, demanda, compactación, matriz). Para compararlos,")
print("usa los cronómetros por etapa de main.py, no solo este total de inicialización.")