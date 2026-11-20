"""
tests/test_cw_numba.py
=======================
Valida, sin conexión, que Clarke & Wright compilado (src/clarke_wright_numba.py, el
que usa main.py) da EXACTAMENTE el mismo cromosoma que la versión en Python
(src/clarke_wright.py) con randomness=0, sobre el grafo sintético.

Se usa también una capacidad pequeña (0.4 t): con la real (12 t) y pocos clientes,
casi todo cabe en una sola ruta y no se ejercitaría la rama de "capacidad excedida"
de la fusión.

    python -X utf8 tests\\test_cw_numba.py
"""
import random
import sys
import time
sys.path.append(".")

from tests.grafo_sintetico import construir
from src.config import CONFIG
from src.demanda import calcular_demanda
from src.compactacion import compactar_esquinas
from src.vrp_problem import VRPSystem
from src.clarke_wright import generate_cw_chromosome
from src.clarke_wright_numba import generate_cw_chromosome_numba

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


s = construir()
G = s['G']
dem, st = calcular_demanda(G, s['limite'], verbose=False)
cf, dc, _ = compactar_esquinas(G, dem, st['mapa_punto'], verbose=False)
vrp = VRPSystem(G, cf, dc, s['garaje'], s['relleno'])
todos = list(vrp.customers)

vrp.customers = todos[:50]
generate_cw_chromosome_numba(vrp, 0.4)            # compilación (no cuenta en los tiempos)

print("\n1. Equivalencia exacta (randomness = 0)")
for N, cap in [(300, 0.4), (1000, 0.4), (1000, CONFIG['MAX_CAPACITY'])]:
    vrp.customers = todos[:N]
    t = time.perf_counter()
    a = generate_cw_chromosome(vrp, cap)
    t_o = time.perf_counter() - t
    t = time.perf_counter()
    b = generate_cw_chromosome_numba(vrp, cap)
    t_n = time.perf_counter() - t
    check(f"N={N}, capacidad {cap:g} t: mismo cromosoma", a == b,
          f"Python {t_o:.2f} s, numba {t_n:.3f} s")

print("\n2. Con randomness > 0")
vrp.customers = todos[:1000]
random.seed(42)
c1 = generate_cw_chromosome_numba(vrp, 0.4, randomness=0.15)
random.seed(42)
c2 = generate_cw_chromosome_numba(vrp, 0.4, randomness=0.15)
random.seed(43)
c3 = generate_cw_chromosome_numba(vrp, 0.4, randomness=0.15)
check("devuelve una permutación de los clientes", sorted(map(str, c1)) == sorted(map(str, todos[:1000])))
check("es reproducible con la misma semilla", c1 == c2)
check("cambia con otra semilla", c1 != c3)

print("\n3. Escala completa")
vrp.customers = todos
t = time.perf_counter()
b = generate_cw_chromosome_numba(vrp, CONFIG['MAX_CAPACITY'])
check(f"{len(todos)} clientes: permutación válida", sorted(map(str, b)) == sorted(map(str, todos)),
      f"{time.perf_counter() - t:.2f} s")

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
