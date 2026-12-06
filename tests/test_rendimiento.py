"""
tests/test_rendimiento.py
==========================
Hito 9: el algoritmo genético más rápido da exactamente las mismas soluciones.

  1. src/evaluador.py (posiciones y caché) da la misma aptitud y las mismas rutas
     que repair_chromosome + evaluate_chromosome, y la caché devuelve lo mismo.
  2. Los operadores sobre posiciones (cruce_pos, mutar_pos, inversion_pos) dan el
     mismo hijo que los anteriores, con el mismo consumo del generador aleatorio.
  3. _k_menores coincide con np.argsort estable, también con empates.
  4. Un bucle genético corto con el código nuevo reproduce, generación por
     generación, el bucle anterior.
  5. semana.correr en paralelo: corre todo, guarda cada salida y avisa los fallos.

Usa el grafo sintético de tests/grafo_sintetico.py.

    python -X utf8 tests\\test_rendimiento.py
"""
import os
import random
import sys
import tempfile
sys.path.append(".")

import numpy as np

from tests.grafo_sintetico import construir
from src.config import CONFIG
from src.demanda import calcular_demanda
from src.compactacion import compactar_esquinas, dividir_demandas_grandes
from src.vrp_problem import VRPSystem
from src.clarke_wright_numba import generate_cw_chromosome_numba
from src.operators_genetic import (repair_chromosome, evaluate_chromosome, create_individual,
                                   create_nearest_neighbor_individual, greedy_subtour_crossover,
                                   mutate, smart_inversion_mutation, cruce_pos, mutar_pos,
                                   inversion_pos, _k_menores)
from src.evaluador import Evaluador

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


s = construir()
G = s['G']
dem, st = calcular_demanda(G, s['limite'], verbose=False)
cf, dc, _ = compactar_esquinas(G, dem, st['mapa_punto'], verbose=False)
cf, dc = dividir_demandas_grandes(G, cf, dc, CONFIG['MAX_CAPACITY'] * 1000, verbose=False)
vrp = VRPSystem(G, cf, dc, s['garaje'], s['relleno'])
print("Instancia sintética:", len(cf), "clientes")

random.seed(11)
inds = [generate_cw_chromosome_numba(vrp, CONFIG['MAX_CAPACITY']),
        create_nearest_neighbor_individual(vrp, randomness=0.3)] + \
       [create_individual(vrp.customers) for _ in range(6)]

print("\n1. Evaluador")
ev = Evaluador(vrp, reparar=True)
iguales = True
for ind in inds:
    rep = repair_chromosome(ind, vrp)
    f0, rutas0 = evaluate_chromosome(rep, vrp)
    r = ev.evaluar(ev.a_posiciones(ind))
    iguales &= (r[0] == f0 and ev.a_nodos(r[1]) == rep and ev.rutas(r) == rutas0 and r[3] == len(rutas0))
check("misma aptitud, mismo cromosoma reparado y mismas rutas", iguales)
antes = ev.evaluados
r2 = ev.evaluar(ev.a_posiciones(inds[0]))
ev.nueva_generacion()
r3 = ev.evaluar(ev.a_posiciones(inds[0]))
ev.nueva_generacion()
ev.nueva_generacion()
r4 = ev.evaluar(ev.a_posiciones(inds[0]))
check("la caché devuelve lo mismo (misma generación y la siguiente) y olvida lo viejo",
      ev.evaluados == antes + 1 and r2[0] == r3[0] == r4[0] and ev.repetidos == 2)

print("\n2. Operadores sobre posiciones")
ok_c = ok_m = ok_i = True
for t in range(60):
    a, b = inds[t % len(inds)], inds[(t + 3) % len(inds)]
    random.seed(t)
    h0 = greedy_subtour_crossover(vrp, a, b, k_neighbors=20)
    e0 = random.random()
    random.seed(t)
    h1 = cruce_pos(vrp, ev.a_posiciones(a), ev.a_posiciones(b), k_neighbors=20)
    ok_c &= ev.a_nodos(h1) == h0 and random.random() == e0
    random.seed(100 + t)
    m0 = mutate(vrp, list(a))
    e0 = random.random()
    random.seed(100 + t)
    m1 = mutar_pos(vrp, ev.a_posiciones(a))
    ok_m &= ev.a_nodos(m1) == m0 and random.random() == e0
    random.seed(200 + t)
    i0 = smart_inversion_mutation(vrp, list(b))
    e0 = random.random()
    random.seed(200 + t)
    i1 = inversion_pos(vrp, ev.a_posiciones(b))
    ok_i &= ev.a_nodos(i1) == i0 and random.random() == e0
check("cruce: mismo hijo y mismo estado del generador (60 casos)", ok_c)
check("mutación por vecino: igual (60 casos)", ok_m)
check("inversión: igual (60 casos)", ok_i)

print("\n3. Los k menores")
rng = np.random.default_rng(3)
ok_k = True
for _ in range(300):
    n = int(rng.integers(2, 60))
    dist = rng.integers(0, 6, n).astype(float)          # muchos empates
    k = int(rng.integers(1, n + 1))
    ok_k &= np.array_equal(_k_menores(dist, k), np.argsort(dist, kind='stable')[:k])
check("_k_menores = argsort estable, con empates (300 casos)", ok_k)

print("\n4. Bucle genético corto: código nuevo frente al anterior")


def bucle(nuevo, gens=25, pob=12, semilla=7):
    random.seed(semilla)
    pop = [list(x) for x in inds[:pob]] + [create_individual(vrp.customers) for _ in range(pob - len(inds))]
    n_el, n_pa = 2, 6
    hist = []
    e = Evaluador(vrp, reparar=True)
    if nuevo:
        pop = [e.a_posiciones(x) for x in pop]
    for _ in range(gens):
        if nuevo:
            e.nueva_generacion()
            sc = [(r[0], r[1]) for r in (e.evaluar(x) for x in pop)]
        else:
            sc = []
            for x in pop:
                rep = repair_chromosome(x, vrp)
                sc.append((evaluate_chromosome(rep, vrp)[0], rep))
        sc.sort(key=lambda t: t[0])
        hist.append(round(sc[0][0], 6))
        nueva = [t[1] for t in sc[:n_el]]
        while len(nueva) < pob:
            p1 = random.choice(sc[:n_pa])[1]
            p2 = random.choice(sc[:n_pa])[1]
            if nuevo:
                h = cruce_pos(vrp, p1, p2, k_neighbors=CONFIG['CROSSOVER_K_NEIGHBORS'])
            else:
                h = greedy_subtour_crossover(vrp, p1, p2, k_neighbors=CONFIG['CROSSOVER_K_NEIGHBORS'])
            if random.random() < CONFIG['MUTATION_PROBABILITY']:
                if random.random() < 0.5:
                    h = mutar_pos(vrp, h) if nuevo else mutate(vrp, h)
                else:
                    h = inversion_pos(vrp, h) if nuevo else smart_inversion_mutation(vrp, h)
            nueva.append(h)
        pop = nueva
    final = [e.a_nodos(x) if nuevo else x for x in pop]
    return hist, final, (e.evaluados, e.repetidos)


h_viejo, p_viejo, _ = bucle(False)
h_nuevo, p_nuevo, (n_ev, n_rep) = bucle(True)
check("misma mejor aptitud en cada generación y la misma población final",
      h_viejo == h_nuevo and p_viejo == p_nuevo,
      f"{len(h_nuevo)} generaciones; caché: {n_rep} de {n_ev + n_rep} evaluaciones")

print("\n5. semana.correr en paralelo")
import semana  # noqa: E402
tmp = tempfile.mkdtemp()
py = sys.executable
trabajos = [(f"t{i}", [py, "-c", f"import time; time.sleep(0.2); print('hola {i}')"], f"t{i}") for i in range(5)]
trabajos.append(("falla", [py, "-c", "import sys; sys.exit(3)"], "falla"))
semana.correr(trabajos, 3, tmp)
regs = os.path.join(tmp, "registros")
check("guarda la salida de cada trabajo en registros/",
      all(open(os.path.join(regs, f"t{i}.log"), encoding="utf-8").read().strip() == f"hola {i}" for i in range(5))
      and os.path.exists(os.path.join(regs, "falla.log")))

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
