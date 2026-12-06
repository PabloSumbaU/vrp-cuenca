"""
src/camiones.py
================
Camiones necesarios en un día, con las horas de salida y de regreso al garaje de
cada ruta (Hito 10).

Cada ruta ocupa un camión de la salida al regreso. Un camión hace como mucho
MAX_RUTAS_POR_CAMION rutas al día (decisión D5: dos, cada una con su tripulación) y
entre una y otra necesita HOLGURA_CAMION_H (entregar el camión, revisarlo, cargar
combustible). Dos rutas pueden compartir camión si una regresa, más la holgura,
antes de que salga la otra.

Con dos rutas por camión, el mínimo exacto es

    camiones = rutas − máximo emparejamiento de rutas compatibles

(cada par emparejado ahorra un camión). Se resuelve con networkx; un día tiene
menos de 40 rutas. Nunca es menor que el máximo de rutas fuera del garaje a la vez.

Las horas son las de la simulación con el supuesto de presentación: cada ruta llega
a su primera parada al inicio del horario de su zona (simulacion.resumen_horas).
Es el mínimo con esas horas, no una corrección de la fórmula por turnos de
src/semana.camiones_del_dia, que cuenta con los turnos del personal de la EMAC.
"""

import networkx as nx

from src.config import CONFIG


def compatibles(a, b, holgura_h):
    """True si las rutas a = (salida, regreso) y b pueden ir en el mismo camión."""
    return a[1] + holgura_h <= b[0] + 1e-9 or b[1] + holgura_h <= a[0] + 1e-9


def max_a_la_vez(intervalos, holgura_h=0.0):
    """Máximo de rutas fuera del garaje a la vez (contando la holgura tras el
    regreso): cota inferior de los camiones."""
    eventos = sorted([(s, 1) for s, _ in intervalos] + [(e + holgura_h, -1) for _, e in intervalos],
                     key=lambda x: (x[0] - (1e-9 if x[1] < 0 else 0), x[1]))
    n = m = 0
    for _, d in eventos:
        n += d
        m = max(m, n)
    return m


def camiones_minimos(intervalos, holgura_h=None, max_rutas=None):
    """Mínimo de camiones para las rutas [(salida, regreso)] en horas del día.

    max_rutas: 1 (un camión por ruta) o 2 (D5). Devuelve (camiones, pares), con
    pares la lista de índices (i, j) que comparten camión, i saliendo antes.
    """
    h = CONFIG['HOLGURA_CAMION_H'] if holgura_h is None else holgura_h
    k = CONFIG['MAX_RUTAS_POR_CAMION'] if max_rutas is None else max_rutas
    if k not in (1, 2):
        raise ValueError("camiones_minimos admite 1 o 2 rutas por camión")
    n = len(intervalos)
    if k == 1 or n < 2:
        return n, []
    G = nx.Graph()
    G.add_nodes_from(range(n))
    G.add_edges_from((i, j) for i in range(n) for j in range(i + 1, n)
                     if compatibles(intervalos[i], intervalos[j], h))
    M = nx.max_weight_matching(G, maxcardinality=True)
    pares = sorted(tuple(sorted((i, j), key=lambda x: intervalos[x][0])) for i, j in M)
    return n - len(pares), pares
