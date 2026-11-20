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
from src.operators_genetic import repair_chromosome, evaluate_chromosome, create_individual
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

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
