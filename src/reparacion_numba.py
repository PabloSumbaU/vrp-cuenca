"""
src/reparacion_numba.py
========================
Reparación ("recoger al pasar") compilada con numba. Hace exactamente lo mismo que
operators_genetic.repair_chromosome_python (la referencia, en Python puro), sobre
arreglos en lugar de diccionarios: tests/test_reparacion.py comprueba que las dos
dan el mismo cromosoma.

En una corrida de una zona, la reparación en Python se llevaba alrededor del 70 %
del tiempo de cada generación (perfil con cProfile: 20 millones de llamadas a
get_dist_km). Las reglas de tiempo son las de src/simulacion.py.
"""

import numpy as np
from numba import njit

from src.config import CONFIG
from src.simulacion import servicio_h, jornada_efectiva_h
from src.split import preparar


@njit(cache=True)
def _vel(cur, dist, g, r, v_empty, v_rec, v_dead, thr):
    """Velocidad hacia un cliente (simulacion.velocidad con destino cliente)."""
    if cur == g or cur == r:
        return v_empty
    if dist <= thr:
        return v_rec
    return v_dead


@njit(cache=True)
def _repair_kernel(perm, D, q, s, pred, full_idx, full2pos, g, r,
                   cap, shift, h_rec, t_lf, v_full, v_empty, v_rec, v_dead, v_ret, thr, mv):
    n_all = perm.shape[0]
    pendiente = np.zeros(D.shape[0], np.bool_)
    for k in range(n_all):
        pendiente[perm[k]] = True
    out = np.empty(n_all, np.int64)
    n_out = 0
    buf = np.empty(pred.shape[1], np.int64)

    d_rg = D[r, g]
    t_dump_garage = t_lf + d_rg / v_ret

    cur = g
    load = 0.0
    t = 0.0
    t_first = -1.0                      # < 0: el camión todavía no atendió a nadie
    viajes = 1                          # viaje al relleno en curso (D12: hasta mv)

    for k in range(n_all):
        c = perm[k]
        if not pendiente[c]:
            continue
        d_c = q[c]

        # 1. ¿Desde dónde sale el camión hacia este cliente?
        dist = D[cur, c]
        t_to = dist / _vel(cur, dist, g, r, v_empty, v_rec, v_dead, thr)
        t_c_dump = D[c, r] / v_full
        t_fin = t + t_to + s[c]
        ini = (t + t_to) if t_first < 0 else t_first
        cabe = (load + d_c <= cap and t_fin + t_c_dump + t_dump_garage <= shift
                and t_fin - ini <= h_rec)
        if not cabe:
            t_at_dump = t + D[cur, r] / v_full + t_lf
            t_dump_c = D[r, c] / v_empty
            t_fin = t_at_dump + t_dump_c + s[c]
            ini = (t_at_dump + t_dump_c) if t_first < 0 else t_first
            descarga = (viajes < mv and load + d_c > cap and d_c <= cap
                        and t_fin + t_c_dump + t_dump_garage <= shift
                        and t_fin - ini <= h_rec)
            if descarga:
                cur = r
                load = 0.0
                t = t_at_dump
                viajes += 1
            else:
                cur = g
                load = 0.0
                t = 0.0
                t_first = -1.0
                viajes = 1

        # 2. Camino de cur a c en el grafo completo (de atrás hacia adelante).
        u_full = full_idx[cur]
        j = full_idx[c]
        m = 0
        x = j
        ok = True
        while x != u_full:
            x = pred[cur, x]
            if x < 0:
                ok = False
                break
            buf[m] = x
            m += 1
        # buf[0..m-1] = predecesores de c, desde el más cercano a c hasta u (incluido).
        if ok:
            for p in range(m - 2, -1, -1):       # intermedios, de u hacia c
                b = full2pos[buf[p]]
                if b < 0 or not pendiente[b]:
                    continue
                d_b = q[b]
                if load + d_b > cap:
                    continue
                dist_b = D[cur, b]
                t_b = dist_b / _vel(cur, dist_b, g, r, v_empty, v_rec, v_dead, thr)
                t_fin_b = t + t_b + s[b]
                ini = (t + t_b) if t_first < 0 else t_first
                if t_fin_b + D[b, r] / v_full + t_dump_garage > shift or not (t_fin_b - ini <= h_rec):
                    continue
                if t_first < 0:
                    t_first = t + t_b
                out[n_out] = b
                n_out += 1
                pendiente[b] = False
                load += d_b
                t += t_b + s[b]
                cur = b

        # 3. Atender al cliente.
        dist = D[cur, c]
        out[n_out] = c
        n_out += 1
        pendiente[c] = False
        t += dist / _vel(cur, dist, g, r, v_empty, v_rec, v_dead, thr)
        if t_first < 0:
            t_first = t
        t += s[c]
        load += d_c
        cur = c
    return out[:n_out]


def _datos(vrp):
    """Arreglos de la reparación; se calculan una vez y se guardan en vrp."""
    datos = getattr(vrp, '_reparacion_datos', None)
    if datos is not None:
        return datos
    d = preparar(vrp)
    nodos = d['nodos']
    full_idx = np.array([vrp._node_to_idx[n] for n in nodos], np.int64)
    full2pos = np.full(len(vrp._idx_to_node), -1, np.int64)
    for i, n in enumerate(vrp.customers):        # solo los clientes pueden recogerse al pasar
        full2pos[vrp._node_to_idx[n]] = i
    datos = {'d': d, 'pred': np.ascontiguousarray(vrp._predecessors.astype(np.int64)),
             'full_idx': full_idx, 'full2pos': full2pos}
    vrp._reparacion_datos = datos
    return datos


def repair_posiciones(perm, vrp):
    """Reparación sobre un cromosoma dado como posiciones (split.preparar(vrp)['pos']);
    devuelve las posiciones del cromosoma reparado. La usa src/evaluador.py."""
    dt = _datos(vrp)
    d = dt['d']
    return _repair_kernel(
        perm, d['D'], d['q'], servicio_h(d['q']), dt['pred'], dt['full_idx'], dt['full2pos'],
        d['g'], d['r'], float(CONFIG['MAX_CAPACITY']), float(jornada_efectiva_h()),
        float(CONFIG['MAX_COLLECTION_TIME']), float(CONFIG['LANDFILL_TIME_H']),
        float(CONFIG['SPEED_FULL_TO_LANDFILL']), float(CONFIG['SPEED_EMPTY_TO_ZONE']),
        float(CONFIG['SPEED_COLLECTING']), float(CONFIG['SPEED_DEADHEAD']),
        float(CONFIG['SPEED_RETURN_EMPTY']), float(CONFIG['COLLECTING_THRESHOLD_KM']),
        int(CONFIG['MAX_VIAJES_POR_RUTA']))


def repair_chromosome_numba(chromosome, vrp):
    d = _datos(vrp)['d']
    pos, nodos = d['pos'], d['nodos']
    perm = np.fromiter((pos[c] for c in chromosome), np.int64, len(chromosome))
    return [nodos[i] for i in repair_posiciones(perm, vrp)]
