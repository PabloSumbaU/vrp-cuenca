"""
src/clarke_wright_numba.py
============================
Versión acelerada de generate_cw_chromosome (clarke_wright.py) usando numba.
NO reemplaza al original: vive al lado para poder validar que ambos producen
exactamente el mismo cromosoma (ver tests/test_cw_numba.py) antes de integrarlo.

Qué cambia respecto al original (misma lógica, distinta implementación):
  1. calculate_savings: en vez de 11.5 M iteraciones Python con 6 llamadas a
     get_dist_km cada una, se extraen UNA vez las matrices de distancia
     cliente-cliente / garaje-cliente como arrays numpy y un kernel compilado
     calcula todos los ahorros (en paralelo). Los pares se ordenan con numpy
     (orden estable: mismo desempate que list.sort(reverse=True) del original).
  2. Fusión de rutas: el original reconstruye listas Python y recalcula
     sum(demanda) de ambas rutas en cada candidato. Aquí cada ruta es una lista
     enlazada (head/tail/next) con su demanda acumulada, así que cada candidato
     cuesta O(1) (el re-etiquetado de la ruta absorbida sigue siendo O(largo),
     igual que en el original).
  3. randomness: el original llama random.random() una vez por ahorro dentro del
     bucle. Aquí se genera una máscara numpy con una semilla tomada del RNG de
     Python (random.getrandbits), así que sigue siendo reproducible con
     random.seed(...) de main.py, pero la secuencia de números NO es la misma que
     la del original. Con randomness=0.0 el resultado es idéntico bit a bit.

Acoplamiento a tener presente: _distance_arrays() lee atributos "privados" de
VRPSystem (_dist_matrix, _interest_pos, _node_to_idx). Si algún día se cambia la
estructura interna de VRPSystem, hay que actualizar esa función (lo ideal sería
exponer un método público en VRPSystem; se deja así para no tocar el paso 5
mientras se valida).
"""

import random

import numpy as np
from numba import njit, prange


# ----------------------------------------------------------------------------
# Kernels compilados
# ----------------------------------------------------------------------------
@njit(parallel=True, cache=True)
def _savings_kernel(dg, gd, D, best, first, second):
    """
    Rellena, para cada par i<j (en orden fila-mayor, igual que los dos bucles
    for del original), el mejor ahorro y su orientación (first -> second).
      s1 = d(garaje,i) + d(j,garaje) - d(i,j)      (ida i -> j)
      s2 = d(garaje,j) + d(i,garaje) - d(j,i)      (ida j -> i)
    """
    n = D.shape[0]
    for i in prange(n - 1):
        off = i * n - (i * (i + 1)) // 2      # inicio de la fila i en el triángulo superior
        for j in range(i + 1, n):
            s1 = dg[i] + gd[j] - D[i, j]
            s2 = dg[j] + gd[i] - D[j, i]
            k = off + (j - i - 1)
            if s1 >= s2:
                best[k] = s1
                first[k] = i
                second[k] = j
            else:
                best[k] = s2
                first[k] = j
                second[k] = i


@njit(cache=True)
def _merge_kernel(order_first, order_second, demand, max_capacity):
    """
    Fusión de Clarke & Wright con rutas como listas enlazadas.
    Devuelve el cromosoma como arreglo de índices de cliente.
    """
    n = demand.shape[0]
    route_of = np.arange(n)           # cliente -> id de ruta (= índice del cliente inicial)
    head = np.arange(n)               # id de ruta -> primer cliente (-1 si vacía)
    tail = np.arange(n)               # id de ruta -> último cliente
    nxt = np.full(n, -1, dtype=np.int64)
    rdem = demand.copy()              # id de ruta -> demanda acumulada

    for k in range(order_first.shape[0]):
        i = order_first[k]
        j = order_second[k]
        ri = route_of[i]
        rj = route_of[j]
        if ri == rj:
            continue
        # Solo se puede unir si i es el último de su ruta y j el primero de la suya
        if tail[ri] == i and head[rj] == j:
            if rdem[ri] + rdem[rj] <= max_capacity:
                nxt[i] = j
                c = j
                while c != -1:
                    route_of[c] = ri
                    c = nxt[c]
                tail[ri] = tail[rj]
                rdem[ri] += rdem[rj]
                head[rj] = -1

    # Aplanar: rutas en orden de id, cada una de cabeza a cola
    out = np.empty(n, dtype=np.int64)
    p = 0
    for r in range(n):
        c = head[r]
        while c != -1:
            out[p] = c
            p += 1
            c = nxt[c]
    return out


# ----------------------------------------------------------------------------
# Puente con VRPSystem
# ----------------------------------------------------------------------------
def _distance_arrays(vrp):
    """
    Extrae de VRPSystem (matriz scipy del paso 5) los arrays que necesita el kernel:
      D[i, j] = km cliente_i -> cliente_j ; dg[i] = km garaje -> i ; gd[i] = km i -> garaje
    Misma conversión (m / 1000.0) que get_dist_km, así los floats son idénticos.
    """
    customers = vrp.customers
    n = len(customers)
    pos = vrp._interest_pos
    n2i = vrp._node_to_idx
    M = vrp._dist_matrix

    rows = np.fromiter((pos[c] for c in customers), dtype=np.int64, count=n)
    cols = np.fromiter((n2i[c] for c in customers), dtype=np.int64, count=n)

    D = M[np.ix_(rows, cols)]
    D /= 1000.0
    dg = M[pos[vrp.garage], cols] / 1000.0
    gd = M[rows, n2i[vrp.garage]] / 1000.0
    return D, dg, gd


def calculate_savings_arrays(vrp):
    """
    Ahorros de Clarke & Wright ya ordenados de mayor a menor (desempate estable).
    Retorna (first_idx, second_idx, best) como arrays numpy; los índices son
    posiciones dentro de vrp.customers.
    """
    n = len(vrp.customers)
    D, dg, gd = _distance_arrays(vrp)

    n_bad = int(np.count_nonzero(~np.isfinite(D)) + np.count_nonzero(~np.isfinite(dg))
                + np.count_nonzero(~np.isfinite(gd)))
    if n_bad:
        print(f"  [AVISO] {n_bad} distancias no finitas (pares sin ruta). "
              "El original las trata igual (inf/nan), pero conviene revisarlas.")

    m = n * (n - 1) // 2
    best = np.empty(m, dtype=np.float64)
    first = np.empty(m, dtype=np.int32)
    second = np.empty(m, dtype=np.int32)
    _savings_kernel(dg, gd, D, best, first, second)

    # Orden estable por -ahorro == list.sort(key=ahorro, reverse=True) del original
    order = np.argsort(-best, kind="stable")
    return first[order], second[order], best[order]


def generate_cw_chromosome_numba(vrp, max_capacity, randomness=0.0):
    """
    Misma firma y mismo resultado que clarke_wright.generate_cw_chromosome
    (idéntico con randomness=0.0; con randomness>0 la secuencia aleatoria difiere).
    """
    customers = vrp.customers
    n = len(customers)
    first, second, _ = calculate_savings_arrays(vrp)

    if randomness > 0.0:
        rng = np.random.default_rng(random.getrandbits(64))
        keep = rng.random(first.shape[0]) >= randomness   # original: salta si random() < randomness
        first = first[keep]
        second = second[keep]

    nodes = vrp.city_graph.nodes
    demand = np.fromiter((nodes[c].get('demand', 0) for c in customers),
                         dtype=np.float64, count=n)

    order_idx = _merge_kernel(first, second, demand, float(max_capacity))
    return [customers[c] for c in order_idx.tolist()]