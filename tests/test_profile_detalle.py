r"""
tests/test_profile_detalle.py
===============================
Tres mediciones que deciden CÓMO acelerar repair_chromosome y evaluate_chromosome
(91% / 86% del tiempo de cada generación, según tests/test_profile_generacion.py):

  1) ¿Dónde se va el tiempo dentro de repair/evaluate?
     Se cuentan las llamadas a get_dist_km y get_path por invocación y se mide el
     costo unitario de cada una SIN profiler (cProfile distorsiona funciones tan
     pequeñas). Hipótesis a confirmar o descartar: que get_path (reconstrucción bajo
     demanda con la matriz de predecesores de scipy) sea una parte grande.

  2) ¿repair_chromosome es idempotente? Es decir: repair(repair(x)) == repair(x).
     Si lo es (de forma empírica), las 10 élites que main.py repara y evalúa de nuevo en
     cada generación se pueden cachear sin cambiar el resultado del algoritmo.

  3) Techo de aceleración (Amdahl) y ahorro del caché de élites.

Uso:   python tests\test_profile_detalle.py
"""

import sys
import time
import random
import statistics

sys.path.append(".")

from src.config import CONFIG
from src.clarke_wright_numba import generate_cw_chromosome_numba
from src.operators_genetic import (
    repair_chromosome, evaluate_chromosome, create_individual,
    greedy_subtour_crossover, mutate, smart_inversion_mutation,
)


def construir_vrp():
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


def tiempo(fn, reps=1):
    ts = []
    r = None
    for _ in range(reps):
        t = time.perf_counter()
        r = fn()
        ts.append(time.perf_counter() - t)
    return r, statistics.mean(ts)


def contar_llamadas(vrp, fn):
    """Ejecuta fn() contando get_dist_km / get_path (las funciones leen estos
    atributos de la instancia al empezar, así que el envoltorio las intercepta)."""
    cnt = {'dist': 0, 'path': 0, 'nodos_en_caminos': 0}
    orig_d, orig_p = vrp.get_dist_km, vrp.get_path

    def d(u, v):
        cnt['dist'] += 1
        return orig_d(u, v)

    def p(u, v):
        r = orig_p(u, v)
        cnt['path'] += 1
        cnt['nodos_en_caminos'] += len(r)
        return r

    vrp.get_dist_km, vrp.get_path = d, p
    try:
        fn()
    finally:
        del vrp.get_dist_km, vrp.get_path      # vuelve a los métodos de la clase
    return cnt


def analizar(vrp):
    random.seed(42)
    cap = CONFIG['MAX_CAPACITY']
    clientes = list(vrp.customers)
    n = len(clientes)

    p1 = generate_cw_chromosome_numba(vrp, cap, randomness=0.0)
    p1r = repair_chromosome(p1, vrp)

    # ------------------------------------------------------------------ 1)
    print("=" * 78)
    print("1) ¿DÓNDE SE VA EL TIEMPO DENTRO DE repair / evaluate?")
    print("=" * 78)

    _, t_rep = tiempo(lambda: repair_chromosome(p1, vrp), 3)
    _, t_eval = tiempo(lambda: evaluate_chromosome(p1r, vrp), 3)

    # costo unitario de get_dist_km (pares aleatorios) y de get_path (pares consecutivos reales)
    pares = [(random.choice(clientes), random.choice(clientes)) for _ in range(200_000)]
    _, t = tiempo(lambda: [vrp.get_dist_km(a, b) for a, b in pares])
    c_dist = t / len(pares)

    consecutivos = list(zip(p1r[:-1], p1r[1:])) * 3
    _, t = tiempo(lambda: [vrp.get_path(a, b) for a, b in consecutivos])
    c_path = t / len(consecutivos)

    print(f"  costo unitario get_dist_km: {c_dist * 1e6:7.2f} µs")
    print(f"  costo unitario get_path   : {c_path * 1e6:7.2f} µs")

    for nombre, fn, t_total in [
        ("repair_chromosome", lambda: repair_chromosome(p1, vrp), t_rep),
        ("evaluate_chromosome", lambda: evaluate_chromosome(p1r, vrp), t_eval),
    ]:
        c = contar_llamadas(vrp, fn)
        est_d = c['dist'] * c_dist
        est_p = c['path'] * c_path
        resto = max(t_total - est_d - est_p, 0.0)
        largo = c['nodos_en_caminos'] / max(c['path'], 1)
        print(f"\n  {nombre}: {t_total:.3f} s por llamada")
        print(f"     llamadas: get_dist_km={c['dist']:,}  get_path={c['path']:,} "
              f"(largo medio del camino: {largo:.1f} nodos)")
        print(f"     estimado en get_dist_km : {est_d:6.3f} s ({est_d / t_total * 100:4.1f}%)")
        print(f"     estimado en get_path    : {est_p:6.3f} s ({est_p / t_total * 100:4.1f}%)")
        print(f"     resto (bucle Python, sets, aritmética): {resto:6.3f} s ({resto / t_total * 100:4.1f}%)")

    print("\n  Lectura: si 'get_path' pesa mucho, parte de la lentitud la introdujo la migración a")
    print("  scipy (el original tenía un dict con los caminos ya calculados). Si pesa poco, el")
    print("  costo es el bucle Python en sí y la solución es compilarlo (numba o C++).")

    # ------------------------------------------------------------------ 2)
    print("\n" + "=" * 78)
    print("2) ¿repair_chromosome ES IDEMPOTENTE?  repair(repair(x)) == repair(x)")
    print("=" * 78)

    muestras = []
    muestras.append(("C&W (rand=0)", p1))
    for k in range(4):
        muestras.append((f"C&W (rand=0.15) #{k + 1}", generate_cw_chromosome_numba(vrp, cap, 0.15)))
    for k in range(4):
        muestras.append((f"aleatorio #{k + 1}", create_individual(clientes)))
    # hijos como los que genera main.py: cruce + mutación sobre padres reparados
    p2r = repair_chromosome(generate_cw_chromosome_numba(vrp, cap, 0.15), vrp)
    for k in range(4):
        hijo = greedy_subtour_crossover(vrp, p1r, p2r, k_neighbors=30)
        hijo = mutate(vrp, hijo) if k % 2 == 0 else smart_inversion_mutation(vrp, hijo)
        muestras.append((f"hijo (cruce+mutación) #{k + 1}", hijo))

    iguales = 0
    print(f"  {'Individuo':<28} | {'repair 2ª pasada == 1ª':<24} | fitness igual")
    print("  " + "-" * 70)
    for nombre, x in muestras:
        r1 = repair_chromosome(x, vrp)
        r2 = repair_chromosome(r1, vrp)
        f1, _ = evaluate_chromosome(r1, vrp)
        f2, _ = evaluate_chromosome(r2, vrp)
        mismo = (r1 == r2)
        iguales += mismo
        print(f"  {nombre:<28} | {'SI' if mismo else 'NO':<24} | {'SI' if f1 == f2 else f'NO ({f1:,.0f} vs {f2:,.0f})'}")
    total = len(muestras)
    print(f"\n  Idempotente en {iguales}/{total} muestras.")
    if iguales == total:
        print("  -> Evidencia empírica (no demostración) de que cachear las élites no cambia el resultado.")
    else:
        print("  -> NO es idempotente en todos los casos: cachear las élites SÍ cambiaría el comportamiento")
        print("     del algoritmo (las élites hoy podrían mejorar un poco en cada re-reparación).")
        print("     Decidir con el equipo si ese comportamiento es deseado antes de cachear.")

    # ------------------------------------------------------------------ 3)
    print("\n" + "=" * 78)
    print("3) TECHO DE ACELERACIÓN (Amdahl) Y AHORRO DEL CACHÉ DE ÉLITES")
    print("=" * 78)
    _, t_cx = tiempo(lambda: greedy_subtour_crossover(vrp, p1r, p2r, k_neighbors=30), 5)
    _, t_mu = tiempo(lambda: mutate(vrp, list(p1r)), 15)
    _, t_in = tiempo(lambda: smart_inversion_mutation(vrp, list(p1r)), 30)
    t_mut = 0.5 * t_mu + 0.5 * t_in

    ELITE = 10
    for P in (20, 60):
        hijos = P - ELITE
        c_re = P * (t_rep + t_eval)
        c_ot = hijos * (t_cx + t_mut)
        total_gen = c_re + c_ot
        techo = total_gen / c_ot
        ahorro_cache = ELITE * (t_rep + t_eval)
        print(f"\n  Población {P}: {total_gen:.2f} s/gen")
        print(f"     repair+evaluate: {c_re:.2f} s ({c_re / total_gen * 100:.0f}%) | cruce+mutación: {c_ot:.2f} s "
              f"({c_ot / total_gen * 100:.0f}%)")
        print(f"     TECHO: aunque repair+evaluate costaran 0, la generación solo se aceleraría x{techo:.1f}")
        print(f"     Caché de élites: ahorra {ahorro_cache:.2f} s/gen ({ahorro_cache / total_gen * 100:.0f}% de la "
              f"generación) -> x{total_gen / (total_gen - ahorro_cache):.2f}")

    print("\n  Para pasar el techo hay que acelerar TAMBIÉN el cruce y las mutaciones.")
    print("  (Cálculo con tiempos medidos; los factores son cotas, no promesas.)")


if __name__ == "__main__":
    analizar(construir_vrp())