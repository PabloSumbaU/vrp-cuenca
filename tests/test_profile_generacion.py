r"""
tests/test_profile_generacion.py
==================================
Paso B.0b: perfilar el BUCLE del GA a escala completa (todos los clientes
compactados), operador por operador. El bucle es lo que pesa horas; la inicialización
solo decenas de minutos (ver tests/test_profile_inicializacion.py).

Mide el costo medio de UNA llamada a cada operador y arma el costo de una generación
con la misma estructura que main.py:
    por individuo de la población : repair_chromosome + evaluate_chromosome
    por hijo (población - 10 élite): greedy_subtour_crossover + (mutate o smart_inversion, 50/50)

Luego compara la estimación con lo que mediste en main.py (~6.7 seg/generación con
población 20) para saber si el desglose es confiable. El resultado dice QUÉ operador
conviene pasar a C++/numba, con evidencia.

Uso:   python tests\test_profile_generacion.py
"""

import sys
import time
import random
import statistics

sys.path.append(".")

from src.config import CONFIG
from src.clarke_wright_numba import generate_cw_chromosome_numba
from src.operators_genetic import (
    repair_chromosome, evaluate_chromosome,
    greedy_subtour_crossover, mutate, smart_inversion_mutation,
)


def construir_vrp():
    """Pasos 3-5 del pipeline (los mismos que main.py)."""
    from src.pipeline_demanda import calcular_demanda
    from src.compactacion import compactar
    from src.vrp_problem import VRPSystem

    G, dict_demandas, _ = calcular_demanda(
        grafo_zona_path=CONFIG['GRAFO_ZONA_PATH'],
        polygon_path=CONFIG['POLIGONO_ZONA_PATH'],
        total_basura_ton=CONFIG['MAX_BASURA_SUBGRAFO'],
    )
    clientes_finales, dict_demandas = compactar(G, dict_demandas)
    garage = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
    relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
    return VRPSystem(G, clientes_finales, dict_demandas, garage, relleno)


def medir(fn, repeticiones):
    """Devuelve (último resultado, lista de tiempos en segundos)."""
    tiempos, r = [], None
    for _ in range(repeticiones):
        t = time.perf_counter()
        r = fn()
        tiempos.append(time.perf_counter() - t)
    return r, tiempos


def perfilar(vrp, pop_list=(20, 60), seg_gen_medido_pob20=6.7):
    random.seed(42)
    cap = CONFIG['MAX_CAPACITY']
    n = len(vrp.customers)
    print(f"\nPerfilando el bucle con n={n} clientes...\n")

    # Padres con la misma forma que en main.py: cromosomas ya reparados
    p1 = generate_cw_chromosome_numba(vrp, cap, randomness=0.0)
    p2 = generate_cw_chromosome_numba(vrp, cap, randomness=0.15)

    p1r, t_rep = medir(lambda: repair_chromosome(p1, vrp), 5)
    p2r = repair_chromosome(p2, vrp)
    _, t_eval = medir(lambda: evaluate_chromosome(p1r, vrp), 5)
    _, t_cx = medir(lambda: greedy_subtour_crossover(vrp, p1r, p2r, k_neighbors=30), 10)
    # mutate y smart_inversion modifican la lista EN SITIO -> se pasa una copia cada vez
    _, t_mut = medir(lambda: mutate(vrp, list(p1r)), 30)
    _, t_inv = medir(lambda: smart_inversion_mutation(vrp, list(p1r)), 60)

    def media(t):
        return statistics.mean(t)

    print(f"{'Operador':<34} | {'media (s)':>10} | {'máx (s)':>9} | llamadas")
    print("-" * 70)
    for nombre, t in [
        ("repair_chromosome", t_rep),
        ("evaluate_chromosome", t_eval),
        ("greedy_subtour_crossover (k=30)", t_cx),
        ("mutate (swap cercano)", t_mut),
        ("smart_inversion_mutation (2-opt)", t_inv),
    ]:
        print(f"{nombre:<34} | {media(t):>10.4f} | {max(t):>9.4f} | {len(t)}")

    mut_media = 0.5 * media(t_mut) + 0.5 * media(t_inv)   # main.py elige 50/50

    print("\nCosto estimado de UNA generación (misma estructura que main.py):")
    for P in pop_list:
        hijos = max(P - 10, 0)
        c_rep = P * media(t_rep)
        c_eval = P * media(t_eval)
        c_cx = hijos * media(t_cx)
        c_mut = hijos * mut_media
        total = c_rep + c_eval + c_cx + c_mut
        print(f"\n  Población {P} ({hijos} hijos): {total:.2f} s/generación")
        for nombre, c in [("repair", c_rep), ("evaluate", c_eval),
                          ("cruce", c_cx), ("mutación", c_mut)]:
            print(f"     {nombre:<9} {c:7.2f} s  ({c / total * 100:4.1f}%)")
        print(f"     -> 2,500 generaciones: {total * 2500 / 3600:.1f} horas")
        if P == 20:
            print(f"     (medido en main.py con pob. 20: ~{seg_gen_medido_pob20} s/gen; "
                  f"estimado/medido = {total / seg_gen_medido_pob20:.2f})")

    print("\nCómo leerlo: el operador con mayor % es el candidato a C++/numba. Si el cociente")
    print("estimado/medido está lejos de 1, el desglose no es confiable (hay otro costo")
    print("oculto, por ejemplo el sort de la población o el garbage collector).")


if __name__ == "__main__":
    perfilar(construir_vrp())