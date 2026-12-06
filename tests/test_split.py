"""
tests/test_split.py
====================
Validación, sin conexión, de la partición óptima del cromosoma (D.5).
Detalle: docs/04_algoritmo.md, sección 6.

  1. Las rutas del split son factibles según la simulación única del camión
     (src/simulacion.py, el kernel compilado no puede llamarla): carga de cada
     viaje <= capacidad, jornada <= jornada efectiva, recolección <=
     MAX_COLLECTION_TIME, todos los clientes en el orden del cromosoma.
  2. Los km del split son el recorrido completo de cada camión, y el costo que
     minimiza el split es exactamente la aptitud que se reporta.
  3. Nunca es peor que llenar el camión mientras quepa (un corte que el split
     también considera).
  4. Es el óptimo exacto de su modelo: en instancias chicas coincide con la fuerza
     bruta sobre todos los cortes en jornadas.
  5. Informativo: cuánto se pierde por descargar al llenarse en vez de elegir el
     mejor lugar (fuerza bruta sobre jornadas Y descargas).

    python -X utf8 tests\\test_split.py
"""
import itertools
import random
import sys
import time
sys.path.append(".")

from tests.grafo_sintetico import construir
from src.config import CONFIG
from src.demanda import calcular_demanda
from src.compactacion import compactar_esquinas, dividir_demandas_grandes
from src.vrp_problem import VRPSystem
from src.clarke_wright_numba import generate_cw_chromosome_numba
from src.operators_genetic import (evaluate_chromosome, repair_chromosome, create_individual,
                                   create_nearest_neighbor_individual)
from src.split import pesos_aptitud
from src.simulacion import simular_camion, factible as factible_sim

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


class con_config:
    def __init__(self, **cambios):
        self.cambios = cambios

    def __enter__(self):
        self.prev = {k: CONFIG[k] for k in self.cambios}
        CONFIG.update(self.cambios)

    def __exit__(self, *a):
        CONFIG.update(self.prev)


s = construir()
G = s['G']
dem, st = calcular_demanda(G, s['limite'], verbose=False)
cf, dc, _ = compactar_esquinas(G, dem, st['mapa_punto'], verbose=False)
cf, dc = dividir_demandas_grandes(G, cf, dc, CONFIG['MAX_CAPACITY'] * 1000, verbose=False)
vrp = VRPSystem(G, cf, dc, s['garaje'], s['relleno'])
g, l = vrp.garage, vrp.landfill
dist = vrp.get_dist_km
qd = {c: G.nodes[c]['demand'] for c in vrp.customers}


# ---------------------------------------------------------------------------
# Referencia: la simulación única del camión (src/simulacion.py)
# ---------------------------------------------------------------------------
def simular(ruta):
    """(km, horas, cargas por viaje) de una jornada con descargas marcadas."""
    sim = simular_camion(vrp, ruta)
    return sim['km'], sim['horas'], [v['carga_t'] for v in sim['viajes']]


def costo_solucion(rutas):
    w_km, w_truck = pesos_aptitud()
    km = sum(simular(r)[0] for r in rutas)
    return w_km * km + w_truck * len(rutas), km


def con_descargas_al_llenarse(clientes):
    ruta, carga = [], 0.0
    for i, c in enumerate(clientes):
        if i and carga + qd[c] > CONFIG['MAX_CAPACITY'] + 1e-9:
            ruta.append(l)
            carga = 0.0
        ruta.append(c)
        carga += qd[c]
    return ruta


def factible(ruta):
    return factible_sim(simular_camion(vrp, ruta))


def corte_llenando(crom):
    """Llenar el camión mientras quepa (descargas al llenarse) y abrir otro."""
    rutas, actual = [], []
    for c in crom:
        if actual and not factible(con_descargas_al_llenarse(actual + [c])):
            rutas.append(con_descargas_al_llenarse(actual))
            actual = []
        actual.append(c)
    rutas.append(con_descargas_al_llenarse(actual))
    return rutas


# ---------------------------------------------------------------------------
random.seed(3)
casos = {
    'cw_reparado': repair_chromosome(generate_cw_chromosome_numba(vrp, CONFIG['MAX_CAPACITY']), vrp),
    'nn_reparado': repair_chromosome(create_nearest_neighbor_individual(vrp, 0.2), vrp),
}
for i in range(6):
    casos[f"azar_reparado_{i}"] = repair_chromosome(create_individual(vrp.customers), vrp)

print("1-2 -- Factibilidad, km y costo")
peor = 0
mejoras = []
for k, crom in casos.items():
    with con_config(MAX_TRUCKS=10_000):
        f, rutas, info = evaluate_chromosome(crom, vrp, con_desglose=True)
    sec = [n for r in rutas for n in r if n != l]
    ok_orden = sec == list(crom)
    ok_fact = all(factible(r) for r in rutas)
    c_ind, km_ind = costo_solucion(rutas)
    ok_km = abs(km_ind - info['km']) < 1e-6
    ok_costo = abs(c_ind - f) < 1e-6 * max(1.0, f)
    check(f"{k}: rutas factibles, mismo orden, km y costo exactos",
          ok_orden and ok_fact and ok_km and ok_costo,
          f"{info['camiones']} camiones, {info['km']:,.1f} km, {f:,.2f} USD")
    fh = costo_solucion(corte_llenando(crom))[0]
    mejoras.append((f - fh) / fh * 100)
    if f > fh + 1e-6:
        peor += 1

print("\n2b -- Viajes al relleno por ruta (D12)")
crom = casos['cw_reparado']
res = {}
for mv in (1, 3):
    with con_config(MAX_CAPACITY=4.0, MAX_VIAJES_POR_RUTA=mv, MAX_TRUCKS=10_000,
                    MAX_COLLECTION_TIME=10.0, MAX_SHIFT_TIME=16.0):
        f, rutas = evaluate_chromosome(crom, vrp)
        res[mv] = (f, len(rutas), max(len(simular_camion(vrp, r)['viajes']) for r in rutas),
                   all(factible(r) for r in rutas))
check("con 1 viaje por ruta ninguna ruta descarga a mitad de camino; con 3, sí hay",
      res[1][2] == 1 and res[3][2] > 1 and res[1][3] and res[3][3],
      f"máx. viajes: {res[1][2]} y {res[3][2]} (capacidad 4 t, ventana de 10 h)")
check("quitar opciones nunca abarata: con 1 viaje, igual o más rutas y costo",
      res[1][1] >= res[3][1] and res[1][0] >= res[3][0] - 1e-6,
      f"{res[1][1]} rutas, {res[1][0]:,.0f} USD frente a {res[3][1]} rutas, {res[3][0]:,.0f} USD")
with con_config(MAX_CAPACITY=4.0, MAX_VIAJES_POR_RUTA=1):
    dos = con_descargas_al_llenarse(crom[:80])
    check("simulacion.factible rechaza una ruta con dos viajes",
          dos.count(l) >= 1 and not factible(dos))

print("\n3 -- Nunca peor que llenar el camión mientras quepa")
check("en ningún cromosoma el split cuesta más que llenar mientras quepa", peor == 0,
      f"{len(casos)} cromosomas; cambio del costo entre {min(mejoras):+.1f} % y "
      f"{max(mejoras):+.1f} % (promedio {sum(mejoras) / len(mejoras):+.1f} %)")

# ---------------------------------------------------------------------------
print("\n4-5 -- Fuerza bruta en instancias chicas")
n_chico = 9
iguales = 0
brechas = []
probadas = 0
estructura = []
rng = random.Random(11)
base = casos['cw_reparado']
while probadas < 15:
    ini = rng.randrange(0, len(base) - n_chico)
    clientes = base[ini:ini + n_chico] if probadas % 2 == 0 else rng.sample(vrp.customers, n_chico)
    total = sum(qd[c] for c in clientes)
    Q = max(max(qd[c] for c in clientes), total / 3)
    with con_config(MAX_CAPACITY=Q, MAX_SHIFT_TIME=1e9, OFF_ROUTE_FRACTION=0.0,
                    MAX_COLLECTION_TIME=1e9):
        t_solo = max(simular([c])[1] for c in clientes)
        t_todo = simular(con_descargas_al_llenarse(clientes))[1]
    H = max(t_solo * 1.05, t_todo * 0.45)
    # En la mitad de las instancias, la ventana de recolección también limita.
    Hc = 1e9 if probadas % 2 == 0 else 0.6 * H
    # D12: la mitad de las instancias con 1 viaje por ruta y la otra con hasta 3.
    mv = 1 if probadas < 8 else 3
    with con_config(MAX_CAPACITY=Q, MAX_SHIFT_TIME=H, OFF_ROUTE_FRACTION=0.0,
                    MAX_COLLECTION_TIME=Hc, MAX_TRUCKS=10_000, MAX_VIAJES_POR_RUTA=mv):
        try:
            f_split, rutas_split = evaluate_chromosome(clientes, vrp)
        except RuntimeError:
            continue
        # (a) Todas las particiones en jornadas, descargas al llenarse (modelo del split).
        mejor_a = float('inf')
        for cortes in itertools.product((0, 1), repeat=n_chico - 1):
            jornadas, actual = [], [clientes[0]]
            for c, corta in zip(clientes[1:], cortes):
                if corta:
                    jornadas.append(actual)
                    actual = []
                actual.append(c)
            jornadas.append(actual)
            rutas = [con_descargas_al_llenarse(j) for j in jornadas]
            if all(factible(r) for r in rutas):
                mejor_a = min(mejor_a, costo_solucion(rutas)[0])
        # (b) Jornadas y descargas libres: cada hueco es seguir, descargar o cortar.
        mejor_b = float('inf')
        for huecos in itertools.product((0, 1, 2), repeat=n_chico - 1):
            rutas, actual = [], [clientes[0]]
            for c, h in zip(clientes[1:], huecos):
                if h == 2:
                    rutas.append(actual)
                    actual = []
                elif h == 1:
                    actual.append(l)
                actual.append(c)
            rutas.append(actual)
            if all(factible(r) for r in rutas):
                mejor_b = min(mejor_b, costo_solucion(rutas)[0])
    probadas += 1
    estructura.append((len(rutas_split), sum(r.count(l) for r in rutas_split), mv))
    if abs(f_split - mejor_a) < 1e-6 * mejor_a:
        iguales += 1
    brechas.append((f_split - mejor_b) / mejor_b * 100)

check("el split coincide con el óptimo por fuerza bruta de su modelo (cortes en jornadas)",
      iguales == probadas, f"{iguales}/{probadas} instancias de {n_chico} clientes; "
      f"{sum(e[0] for e in estructura) / probadas:.1f} jornadas y "
      f"{sum(e[1] for e in estructura) / probadas:.1f} descargas intermedias en promedio")
check("las instancias chicas no son triviales (varias jornadas o descargas)",
      all(e[0] > 1 or e[1] > 0 for e in estructura))
check("D12 en la fuerza bruta: sin descargas intermedias con 1 viaje; con 3, alguna",
      all(e[1] == 0 for e in estructura if e[2] == 1) and any(e[1] > 0 for e in estructura if e[2] == 3))
print(f"  [info] diferencia contra el óptimo con descargas libres: promedio "
      f"{sum(brechas) / len(brechas):.2f} %, máximo {max(brechas):.2f} %, "
      f"igual en {sum(b < 1e-6 for b in brechas)}/{len(brechas)}")

# ---------------------------------------------------------------------------
crom = casos['cw_reparado']
t = time.perf_counter()
for _ in range(20):
    evaluate_chromosome(crom, vrp)
print(f"\n  [info] {(time.perf_counter() - t) / 20 * 1000:.1f} ms por evaluación ({len(crom)} clientes)")

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
