r"""
tests/test_cw_numba.py
========================
Valida generate_cw_chromosome_numba contra generate_cw_chromosome (original) con
tus datos REALES (los clientes compactados). Criterio de aceptación: con
randomness=0.0 el cromosoma debe ser EXACTAMENTE igual (==), no "parecido".

Detalle importante: se usa una capacidad pequeña a propósito (0.4 t). Con la
capacidad real (12 t) y un subconjunto chico, casi todo cabe en una sola ruta y la
prueba NO ejercitaría la rama de "capacidad excedida" de la fusión.

Uso:
    python tests\test_cw_numba.py                    # subconjuntos 300 y 1000
    python tests\test_cw_numba.py --full-original    # además n completo con el original
                                                       (LENTO: puede tardar mucho)
"""

import sys
import time
import random
import argparse

sys.path.append(".")

from src.config import CONFIG
from src.pipeline_demanda import calcular_demanda
from src.compactacion import compactar
from src.vrp_problem import VRPSystem
from src.clarke_wright import generate_cw_chromosome
from src.clarke_wright_numba import generate_cw_chromosome_numba

parser = argparse.ArgumentParser()
parser.add_argument("--full-original", action="store_true")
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


def cronometrar(fn):
    t = time.perf_counter()
    r = fn()
    return r, time.perf_counter() - t


# Calentamiento JIT (no cuenta en los tiempos)
vrp.customers = todos[:50]
generate_cw_chromosome_numba(vrp, 0.4)

print("\n" + "=" * 78)
print("1) EQUIVALENCIA EXACTA (randomness=0.0)")
print("=" * 78)
todo_ok = True
for N, cap in [(300, 0.4), (1000, 0.4), (1000, CONFIG['MAX_CAPACITY'])]:
    vrp.customers = todos[:N]
    a, t_o = cronometrar(lambda: generate_cw_chromosome(vrp, cap))
    b, t_n = cronometrar(lambda: generate_cw_chromosome_numba(vrp, cap))
    ok = (a == b)
    todo_ok &= ok
    print(f"N={N:5d} cap={cap:5.1f} t | idéntico: {'SI' if ok else 'NO  <-- REVISAR'} "
          f"| original {t_o:7.2f}s | numba {t_n:6.2f}s | x{t_o / max(t_n, 1e-9):.0f}")
    if not ok:
        primero = next(k for k, (x, y) in enumerate(zip(a, b)) if x != y)
        print(f"   primera diferencia en la posición {primero} "
              f"(original={a[primero]}, numba={b[primero]}), largo orig={len(a)} numba={len(b)}")

print("\n" + "=" * 78)
print("2) RANDOMNESS > 0 (no es comparable 1 a 1: otra secuencia aleatoria)")
print("=" * 78)
vrp.customers = todos[:1000]
random.seed(42)
c1 = generate_cw_chromosome_numba(vrp, 0.4, randomness=0.15)
random.seed(42)
c2 = generate_cw_chromosome_numba(vrp, 0.4, randomness=0.15)
random.seed(43)
c3 = generate_cw_chromosome_numba(vrp, 0.4, randomness=0.15)
print(f"permutación válida (sin repetidos ni faltantes): {sorted(c1) == sorted(todos[:1000])}")
print(f"reproducible con la misma semilla:               {c1 == c2}")
print(f"cambia con otra semilla:                         {c1 != c3}")

print("\n" + "=" * 78)
print(f"3) ESCALA COMPLETA ({len(todos)} clientes)")
print("=" * 78)
vrp.customers = todos
b, t_n = cronometrar(lambda: generate_cw_chromosome_numba(vrp, CONFIG['MAX_CAPACITY']))
print(f"numba: {t_n:.1f} s | permutación válida: {sorted(b) == sorted(todos)}")

if args.full_original:
    print("Corriendo el original a escala completa (puede tardar mucho)...")
    a, t_o = cronometrar(lambda: generate_cw_chromosome(vrp, CONFIG['MAX_CAPACITY']))
    print(f"original: {t_o:.1f} s ({t_o / 60:.1f} min) | idéntico a numba: {a == b} "
          f"| aceleración x{t_o / max(t_n, 1e-9):.0f}")
    todo_ok &= (a == b)

print("\n" + "=" * 78)
print("RESULTADO:", "TODO IDÉNTICO -- se puede integrar" if todo_ok
      else "HAY DIFERENCIAS -- NO integrar, avisar con la salida completa")
print("=" * 78)