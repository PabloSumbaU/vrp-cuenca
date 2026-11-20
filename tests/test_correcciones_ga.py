"""
tests/test_correcciones_ga.py
==============================
Validación, sin conexión y en segundos, de las correcciones del algoritmo genético
respecto del código heredado:
  H1  reparación con reloj y carga por camión
  H3  regreso al garaje de cada camión y límite de flota
  H6  parámetros en config.py y selección proporcional a la población

Usa el grafo sintético de tests/grafo_sintetico.py con la demanda por población.

    python tests\\test_correcciones_ga.py
"""
import sys
sys.path.append(".")

from tests.grafo_sintetico import construir
from src.config import CONFIG
# Estas pruebas validan las correcciones con la aptitud heredada, cuya aptitud es km + penalizaciones: se fija el
# modo heredado (la aptitud en costo se prueba en tests/test_aptitud_costo.py).
CONFIG['APTITUD'] = 'heredada'
# ...y la decodificación heredada (el split se prueba en tests/test_split.py).
CONFIG['DECODIFICACION'] = 'heredada'
from src.demanda import calcular_demanda_poblacion
from src.compactacion import compactar, dividir_demandas_grandes
from src.vrp_problem import VRPSystem
from src.clarke_wright_numba import generate_cw_chromosome_numba
from src.operators_genetic import (repair_chromosome, repair_chromosome_heredado,
                                   evaluate_chromosome, create_individual)

OK = []


def check(nombre, cond, detalle=""):
    OK.append(cond)
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


s = construir()
G = s['G']
dem, _ = calcular_demanda_poblacion(G, s['limite'], pois=s['pois'], ubicacion='puntos', no_domiciliaria='heredada', verbose=False)
cf, dc = compactar(G, dem, verbose=False)
cf, dc = dividir_demandas_grandes(G, cf, dc, CONFIG['MAX_CAPACITY'] * 1000, verbose=False)
print("Instancia sintética:", len(cf), "clientes,", round(sum(dc.values()) / 1000, 1), "t")
vrp = VRPSystem(G, cf, dc, s['garaje'], s['relleno'])


def con_config(**cambios):
    """Ejecuta con valores temporales de CONFIG (y los restaura)."""
    class Ctx:
        def __enter__(self):
            self.prev = {k: CONFIG[k] for k in cambios}
            CONFIG.update(cambios)
        def __exit__(self, *a):
            CONFIG.update(self.prev)
    return Ctx()


def eventos(crom):
    """Eventos de deadheading de un cromosoma (penalización 1e9, el resto en 0)."""
    with con_config(PENALTY_DEADHEADING=1e9, PENALTY_TRUCK=0.0, PENALTY_FLEET_EXCESS=0.0):
        f, _ = evaluate_chromosome(crom, vrp)
    return int(f // 1e9)


cw = generate_cw_chromosome_numba(vrp, CONFIG['MAX_CAPACITY'])
azar = create_individual(vrp.customers)

print("\nH1 -- Reparación por camión")
for nombre, crom in [("Clarke & Wright", cw), ("aleatorio", azar)]:
    r_old = repair_chromosome_heredado(crom, vrp)
    r_new = repair_chromosome(crom, vrp)
    check(f"{nombre}: la reparación devuelve una permutación de los clientes",
          sorted(map(str, r_new)) == sorted(map(str, crom)))
    e0, e_old, e_new = eventos(crom), eventos(r_old), eventos(r_new)
    check(f"{nombre}: la reparación corregida deja menos eventos que la heredada",
          e_new < e_old, f"sin reparar {e0}, heredada {e_old}, corregida {e_new} "
          f"({(e_new - e_old) / e_old * 100:+.0f} %)")

print("\nH3 -- Regreso al garaje y límite de flota")
with con_config(PENALTY_DEADHEADING=0.0, PENALTY_TRUCK=0.0, PENALTY_FLEET_EXCESS=0.0):
    rep = repair_chromosome(cw, vrp)
    km, rutas = evaluate_chromosome(rep, vrp)
g, l = vrp.garage, vrp.landfill
manual = 0.0
for r in rutas:
    seq = [g] + list(r) + [l, g]
    manual += sum(vrp.get_dist_km(a, b) for a, b in zip(seq, seq[1:]))
check("km de la aptitud = recorrido completo de cada camión (incluye volver al garaje)",
      abs(km - manual) < 1e-6, f"{len(rutas)} camiones, {km:,.2f} km")
falta = (len(rutas) - 1) * vrp.get_dist_km(l, g)
check("antes faltaban (camiones - 1) regresos relleno -> garaje", falta > 0,
      f"{falta:,.1f} km = {falta / km * 100:.1f} % del total")
lim = max(1, len(rutas) - 3)
with con_config(MAX_TRUCKS=lim):
    f_lim, _ = evaluate_chromosome(rep, vrp)
f_ok, _ = evaluate_chromosome(rep, vrp)
check("cada camión sobre la flota máxima suma PENALTY_FLEET_EXCESS",
      abs((f_lim - f_ok) - 3 * CONFIG['PENALTY_FLEET_EXCESS']) < 1e-3,
      f"flota {lim}, camiones {len(rutas)}")

print("\nH6 -- Parámetros")
n_elite = max(1, round(CONFIG['ELITE_FRACTION'] * 60))
n_padres = max(2, round(CONFIG['PARENT_POOL_FRACTION'] * 60))
check("con población 60 se reproducen los valores heredados (élite 10, padres 30)",
      (n_elite, n_padres) == (10, 30))
check("con población 20 la élite ya no es la mitad ni los padres toda la población",
      (max(1, round(CONFIG['ELITE_FRACTION'] * 20)),
       max(2, round(CONFIG['PARENT_POOL_FRACTION'] * 20))) == (3, 10))
src = open("src/operators_genetic.py", encoding="utf-8").read()
corregidas = src[src.index("def _velocidad"):]
check("sin constantes de negocio escritas en las funciones corregidas",
      all(x not in corregidas for x in ("0.122", "0.25 ", "5000.0", "2000.0")))

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
