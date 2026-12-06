"""
tests/test_reparacion.py
=========================
Validación, sin conexión y en segundos, de la reparación ("recoger al pasar") y de
los parámetros del bucle genético:

  1. La reparación devuelve una permutación de los clientes, deja menos eventos de
     deadheading y baja el costo.
  2. Simula cada camión con su propio reloj (H1): reordena también la segunda mitad
     del cromosoma, no solo el principio.
  3. Élite y grupo de padres proporcionales a la población (H6); ninguna constante
     de negocio escrita en las funciones.
  4. Las versiones rápidas dan lo mismo que las de referencia en Python: la
     reparación compilada (src/reparacion_numba.py), también con otros parámetros,
     y el vecino más cercano con numpy.

Usa el grafo sintético de tests/grafo_sintetico.py.

    python -X utf8 tests\\test_reparacion.py
"""
import random
import sys
sys.path.append(".")

from tests.grafo_sintetico import construir
from src.config import CONFIG
from src.demanda import calcular_demanda
from src.compactacion import compactar_esquinas, dividir_demandas_grandes
from src.vrp_problem import VRPSystem
from src.clarke_wright_numba import generate_cw_chromosome_numba
import time
from src.operators_genetic import (repair_chromosome, repair_chromosome_python, evaluate_chromosome,
                                   create_individual, create_nearest_neighbor_individual,
                                   create_nearest_neighbor_individual_python,
                                   greedy_subtour_crossover, greedy_subtour_crossover_python,
                                   mutate, mutate_python, smart_inversion_mutation,
                                   smart_inversion_mutation_python)
from src.split import contar_eventos

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


s = construir()
G = s['G']
dem, st = calcular_demanda(G, s['limite'], verbose=False)
cf, dc, _ = compactar_esquinas(G, dem, st['mapa_punto'], verbose=False)
cf, dc = dividir_demandas_grandes(G, cf, dc, CONFIG['MAX_CAPACITY'] * 1000, verbose=False)
print("Instancia sintética:", len(cf), "clientes,", round(sum(dc.values()) / 1000, 1), "t")
vrp = VRPSystem(G, cf, dc, s['garaje'], s['relleno'])

random.seed(5)
cw = generate_cw_chromosome_numba(vrp, CONFIG['MAX_CAPACITY'])
azar = create_individual(vrp.customers)


def eventos(crom):
    _, rutas = evaluate_chromosome(crom, vrp)
    return contar_eventos(rutas, vrp)


print("\n1. Reparación")
for nombre, crom in [("Clarke & Wright", cw), ("aleatorio", azar)]:
    rep = repair_chromosome(crom, vrp)
    check(f"{nombre}: devuelve una permutación de los clientes",
          sorted(map(str, rep)) == sorted(map(str, crom)))
    e0, e1 = eventos(crom), eventos(rep)
    check(f"{nombre}: deja menos eventos de deadheading", e1 < e0, f"{e0} -> {e1}")
    f0, _ = evaluate_chromosome(crom, vrp)
    f1, _ = evaluate_chromosome(rep, vrp)
    check(f"{nombre}: baja el costo", f1 < f0, f"{f0:,.2f} -> {f1:,.2f} USD")

print("\n2. Un reloj por camión")
rep = repair_chromosome(azar, vrp)
mitad = len(azar) // 2
pos = {n: i for i, n in enumerate(rep)}
movidos = sum(1 for i, n in enumerate(azar) if i >= mitad and pos[n] != i)
check("reordena clientes de la segunda mitad del cromosoma", movidos > 0.1 * (len(azar) - mitad),
      f"{movidos} de {len(azar) - mitad}")

print("\n3. Parámetros")
n_elite = max(1, round(CONFIG['ELITE_FRACTION'] * 60))
n_padres = max(2, round(CONFIG['PARENT_POOL_FRACTION'] * 60))
check("con población 60 se reproducen los valores heredados (élite 10, padres 30)",
      (n_elite, n_padres) == (10, 30))
check("con población 20 la élite ya no es la mitad ni los padres toda la población",
      (max(1, round(CONFIG['ELITE_FRACTION'] * 20)),
       max(2, round(CONFIG['PARENT_POOL_FRACTION'] * 20))) == (3, 10))
src = open("src/operators_genetic.py", encoding="utf-8").read()
check("sin constantes de negocio escritas en operators_genetic.py",
      all(x not in src for x in ("0.122", "0.25 ", "5000.0", "2000.0")))

print("\n4. Versiones rápidas = referencia en Python")
random.seed(9)
cromos = [cw, azar] + [create_individual(vrp.customers) for _ in range(6)]
iguales = all(repair_chromosome(c, vrp) == repair_chromosome_python(c, vrp) for c in cromos)
check("reparación compilada = Python (parámetros actuales)", iguales, f"{len(cromos)} cromosomas")
otros = dict(MAX_CAPACITY=5.0, MAX_COLLECTION_TIME=2.0, LANDFILL_TIME_H=0.1, SPEED_COLLECTING=8.0,
             SPEED_DEADHEAD=25.0, STOP_TIME_SEC=10.0, SERVICE_SEC_PER_KG=0.122, OFF_ROUTE_FRACTION=0.3)
prev = {k: CONFIG[k] for k in otros}
CONFIG.update(otros)
iguales2 = all(repair_chromosome(c, vrp) == repair_chromosome_python(c, vrp) for c in cromos)
CONFIG.update(prev)
check("reparación compilada = Python (otros parámetros)", iguales2)
# D12: con un viaje por ruta la reparación nunca descarga a mitad de ruta; con varios, sí.
from src.split import decodificar  # noqa: E402
prev = {k: CONFIG[k] for k in ('MAX_CAPACITY', 'MAX_VIAJES_POR_RUTA', 'MAX_COLLECTION_TIME', 'MAX_SHIFT_TIME')}
CONFIG.update(MAX_CAPACITY=4.0, MAX_VIAJES_POR_RUTA=3, MAX_COLLECTION_TIME=10.0, MAX_SHIFT_TIME=16.0)
iguales3 = all(repair_chromosome(c, vrp) == repair_chromosome_python(c, vrp) for c in cromos)
varios = sum(r.count(vrp.landfill) for r in decodificar(repair_chromosome(cw, vrp), vrp)[1])
CONFIG.update(MAX_VIAJES_POR_RUTA=1)
iguales1 = all(repair_chromosome(c, vrp) == repair_chromosome_python(c, vrp) for c in cromos)
uno = sum(r.count(vrp.landfill) for r in decodificar(repair_chromosome(cw, vrp), vrp)[1])
CONFIG.update(prev)
check("D12: reparación compilada = Python con 1 y con 3 viajes por ruta, y el límite se respeta",
      iguales1 and iguales3 and uno == 0 and varios > 0,
      f"descargas intermedias: {uno} con 1 viaje, {varios} con 3 (capacidad 4 t, ventana de 10 h)")
t = time.perf_counter()
for c in cromos:
    repair_chromosome_python(c, vrp)
t_py = (time.perf_counter() - t) / len(cromos)
t = time.perf_counter()
for c in cromos:
    repair_chromosome(c, vrp)
t_nb = (time.perf_counter() - t) / len(cromos)
print(f"  [info] reparación: {t_py * 1000:.1f} ms en Python, {t_nb * 1000:.2f} ms compilada "
      f"({t_py / t_nb:.0f} veces más rápida, {len(vrp.customers)} clientes)")
same = 0
for sem in range(5):
    random.seed(sem)
    a = create_nearest_neighbor_individual(vrp, 0.2)
    random.seed(sem)
    b = create_nearest_neighbor_individual_python(vrp, 0.2)
    same += a == b
check("vecino más cercano con numpy = Python (misma semilla)", same == 5, f"{same}/5 semillas")
ok_ops = True
for sem in range(40):
    p1, p2 = random.sample(cromos, 2)
    for rapido, ref, args in [(greedy_subtour_crossover, greedy_subtour_crossover_python, (p1, p2, 30)),
                              (mutate, mutate_python, (p1,)),
                              (smart_inversion_mutation, smart_inversion_mutation_python, (p1,))]:
        salidas = []
        for f in (rapido, ref):
            random.seed(sem)
            r = f(vrp, *[list(x) if isinstance(x, list) else x for x in args])
            salidas.append((r, random.random()))     # el siguiente número muestra el consumo del azar
        ok_ops &= salidas[0] == salidas[1]
check("cruce y mutaciones con numpy = Python (mismo resultado y mismo consumo del azar)", ok_ops,
      "40 semillas × 3 operadores")

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
