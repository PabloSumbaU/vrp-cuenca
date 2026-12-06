"""
src/split.py
=============
Partición óptima del cromosoma en camiones ("tour gigante + split", Prins 2004),
adaptada a camiones con varios viajes al relleno por jornada (D.5; corrige H1 y
H5, ver docs/04_algoritmo.md, sección 10). Metodología y validación:
docs/04_algoritmo.md, sección 6.

El cromosoma es una permutación de todos los clientes. El split decide dónde
cortarla en camiones con programación dinámica: una jornada es un tramo
consecutivo de clientes [i, j); su costo es el de la aptitud (src/costos.py: USD
por km + tripulación por camión) y es factible si cabe en la jornada efectiva y su
recolección en MAX_COLLECTION_TIME (simulacion.factible). Entonces
    V[j] = min_i  V[i] + costo(jornada i..j-1),
y V[n] es el costo mínimo de cortar esa permutación en jornadas.

Dentro de una jornada, el camión va al relleno cuando el siguiente cliente no cabe
en la carga, si le quedan viajes (MAX_VIAJES_POR_RUTA, decisión D12: 1 por defecto,
así que la jornada se cierra al llenarse). Las reglas de tiempo y distancia (velocidades por umbral, tiempo de
servicio, tiempo en el relleno, viaje final al relleno y regreso al garaje) son las
de src/simulacion.py.
El kernel está compilado y no puede llamarla: tests/test_split.py comprueba que
los km y las horas de cada jornada coinciden con simulacion.simular_camion.

Lo que el split NO optimiza: el lugar de las descargas dentro de la jornada (se
descarga al llenarse). Optimizarlo también exige una programación dinámica anidada
cuyo costo, a escala real, es del orden de 10^8 operaciones por evaluación (ver
docs/04_algoritmo.md, sección 6.1).
"""

import numpy as np
from numba import njit

from src.config import CONFIG
from src.simulacion import servicio_h, jornada_efectiva_h

_INF = 1e300


# ----------------------------------------------------------------------------
# Kernel compilado
# ----------------------------------------------------------------------------
@njit(cache=True)
def _split_kernel(perm, D, q, s, g, r, Q, H, Hc, v_empty, v_rec, v_full, v_ret, v_dead,
                  thr, t_lf, w_km, w_truck, mv):
    """
    perm: índices (en D, q, s) de los clientes en el orden del cromosoma.
    D: km entre puntos de interés; q: demanda (t); s: servicio (h); g, r: índices
    del garaje y del relleno. H: jornada efectiva (h); Hc: recolección máxima (h);
    t_lf: horas en el relleno por viaje. mv: viajes al relleno por jornada (D12).
    Devuelve (jornada_ini, descarga_antes, km_total, costo):
      jornada_ini[k] .. jornada_ini[k+1]-1 son las posiciones de la jornada k;
      descarga_antes[m] = 1 si el camión va al relleno justo antes del cliente m.
    Si no hay partición factible, jornada_ini sale vacío.
    """
    n = perm.shape[0]

    # Distancia y tiempo entre clientes consecutivos de la permutación.
    dc = np.zeros(max(n - 1, 1))
    tc = np.zeros(max(n - 1, 1))
    for k in range(n - 1):
        d = D[perm[k], perm[k + 1]]
        dc[k] = d
        tc[k] = d / (v_rec if d <= thr else v_dead)

    d_rg = D[r, g]
    t_rg = t_lf + d_rg / v_ret          # descarga final + regreso al garaje

    V = np.full(n + 1, _INF)
    K = np.zeros(n + 1)              # km de la mejor partición hasta cada posición
    P = np.zeros(n + 1, dtype=np.int64)
    V[0] = 0.0
    for i in range(n):
        if V[i] >= _INF:
            continue
        # Jornada que empieza en el cliente i: sale del garaje.
        f = perm[i]
        km = D[g, f]
        t0 = D[g, f] / v_empty           # llegada al primer cliente
        t = t0 + s[f]
        carga = q[f]
        viajes = 1
        j = i
        while True:
            c = perm[j]
            if t + t_rg > H or t - t0 > Hc:
                break                 # el tiempo solo crece: ninguna jornada más larga cabe
            # Cerrar la jornada después del cliente j: relleno y garaje.
            if t + D[c, r] / v_full + t_rg <= H:
                km_j = km + D[c, r] + d_rg
                costo = V[i] + w_km * km_j + w_truck
                if costo < V[j + 1]:
                    V[j + 1] = costo
                    K[j + 1] = K[i] + km_j
                    P[j + 1] = i
            if j + 1 >= n:
                break
            # Extender la jornada al cliente j+1 (regla heredada de descarga).
            nx = perm[j + 1]
            if carga + q[nx] <= Q:
                km += dc[j]
                t += tc[j] + s[nx]
                carga += q[nx]
            else:
                if viajes >= mv:
                    break             # sin viajes: ninguna jornada más larga cabe
                viajes += 1
                km += D[c, r] + D[r, nx]
                t += D[c, r] / v_full + t_lf + D[r, nx] / v_empty + s[nx]
                carga = q[nx]
            j += 1

    jornada_ini = np.zeros(0, np.int64)
    descarga = np.zeros(n, np.int64)
    if V[n] >= _INF:
        return jornada_ini, descarga, _INF, _INF

    n_jor = 0
    j = n
    while j > 0:
        n_jor += 1
        j = P[j]
    jornada_ini = np.zeros(n_jor + 1, np.int64)
    jornada_ini[n_jor] = n
    j = n
    k = n_jor - 1
    while j > 0:
        jornada_ini[k] = P[j]
        j = P[j]
        k -= 1

    # Descargas dentro de cada jornada (misma regla que arriba).
    for k in range(n_jor):
        carga = q[perm[jornada_ini[k]]]
        for m in range(jornada_ini[k] + 1, jornada_ini[k + 1]):
            if carga + q[perm[m]] <= Q:
                carga += q[perm[m]]
            else:
                descarga[m] = 1
                carga = q[perm[m]]
    return jornada_ini, descarga, K[n], V[n]


# ----------------------------------------------------------------------------
# Puente con VRPSystem
# ----------------------------------------------------------------------------
def preparar(vrp):
    """Arreglos que necesita el kernel; se calculan una vez y se guardan en vrp.

    D[a, b]: km entre puntos de interés (clientes, garaje, relleno), con la misma
    conversión (m / 1000) que get_dist_km. Lee atributos internos de VRPSystem,
    como clarke_wright_numba._distance_arrays.
    """
    datos = getattr(vrp, '_split_datos', None)
    if datos is not None:
        return datos
    nodos = vrp.nodes_of_interest            # clientes + [garaje, relleno]
    filas = np.fromiter((vrp._interest_pos[n] for n in nodos), np.int64, len(nodos))
    cols = np.fromiter((vrp._node_to_idx[n] for n in nodos), np.int64, len(nodos))
    D = vrp._dist_matrix[np.ix_(filas, cols)] / 1000.0
    if not np.all(np.isfinite(D)):
        raise RuntimeError("Hay pares de puntos de interés sin ruta: el split no puede cortar.")
    pos = {n: i for i, n in enumerate(nodos)}
    nd = vrp.city_graph.nodes
    q = np.array([nd[n].get('demand', 0.0) if i < len(vrp.customers) else 0.0
                  for i, n in enumerate(nodos)])
    datos = {'D': np.ascontiguousarray(D), 'pos': pos, 'q': q,
             'g': pos[vrp.garage], 'r': pos[vrp.landfill], 'nodos': nodos}
    vrp._split_datos = datos
    return datos


def pesos_aptitud():
    """(USD por km, USD por camión) de la aptitud, para que el split minimice lo
    mismo que se evalúa."""
    from src.costos import costo_variable_km, costo_tripulacion_jornada
    return costo_variable_km(), costo_tripulacion_jornada()


def decodificar_pos(perm, vrp):
    """Split sobre un cromosoma dado como posiciones en la matriz (preparar(vrp)['pos']).

    Devuelve (km, ji, descarga): ji[k]..ji[k+1] son las posiciones del cromosoma que
    atiende el camión k; descarga[m] dice si antes del cliente m se va al relleno.
    Es lo que usa el algoritmo genético (src/evaluador.py): las rutas solo se arman
    para la mejor solución (rutas_pos).
    """
    d = preparar(vrp)
    w_km, w_truck = pesos_aptitud()
    ji, descarga, km, _ = _split_kernel(
        perm, d['D'], d['q'], servicio_h(d['q']), d['g'], d['r'],
        float(CONFIG['MAX_CAPACITY']), float(jornada_efectiva_h()),
        float(CONFIG['MAX_COLLECTION_TIME']),
        float(CONFIG['SPEED_EMPTY_TO_ZONE']), float(CONFIG['SPEED_COLLECTING']),
        float(CONFIG['SPEED_FULL_TO_LANDFILL']), float(CONFIG['SPEED_RETURN_EMPTY']),
        float(CONFIG['SPEED_DEADHEAD']), float(CONFIG['COLLECTING_THRESHOLD_KM']),
        float(CONFIG['LANDFILL_TIME_H']), float(w_km), float(w_truck),
        int(CONFIG['MAX_VIAJES_POR_RUTA']))
    if len(ji) == 0:
        raise RuntimeError("El split no encontró una partición factible: algún cliente "
                           "no cabe ni solo en una jornada (revisar capacidad y tiempo).")
    return float(km), ji, descarga


def rutas_pos(perm, ji, descarga, vrp):
    """Rutas (nodos del grafo) a partir del resultado de decodificar_pos."""
    nodos = preparar(vrp)['nodos']
    rutas = []
    for k in range(len(ji) - 1):
        ruta = []
        for m in range(ji[k], ji[k + 1]):
            if descarga[m]:
                ruta.append(vrp.landfill)
            ruta.append(nodos[perm[m]])
        rutas.append(ruta)
    return rutas


def decodificar(chromosome, vrp):
    """Corta el cromosoma en camiones con el split.

    Devuelve (km, rutas): una lista por camión con sus clientes en orden y el nodo
    del relleno intercalado en cada descarga intermedia (el viaje final al relleno
    y el regreso al garaje no se escriben).
    """
    d = preparar(vrp)
    perm = np.fromiter((d['pos'][c] for c in chromosome), np.int64, len(chromosome))
    km, ji, descarga = decodificar_pos(perm, vrp)
    return km, rutas_pos(perm, ji, descarga, vrp)


def contar_eventos(rutas, vrp):
    """Eventos de deadheading de una solución: clientes todavía no visitados por
    los que pasa el camino realmente recorrido (garaje o relleno -> primer cliente
    de cada viaje, y entre clientes consecutivos)."""
    pendientes = {n for r in rutas for n in r if n != vrp.landfill}
    eventos = 0
    for ruta in rutas:
        actual = vrp.garage
        for n in ruta:
            if n == vrp.landfill:
                actual = vrp.landfill
                continue
            pendientes.discard(n)
            for x in vrp.get_path(actual, n)[1:-1]:
                if x in pendientes:
                    eventos += 1
            actual = n
    return eventos
