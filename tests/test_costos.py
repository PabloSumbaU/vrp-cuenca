"""
tests/test_costos.py
=====================
Validación, sin conexión y en segundos, de la aptitud en costo (src/costos.py).
Detalle: docs/05_costos.md.

  1. Los parámetros de costo dan los valores calculados a mano.
  2. La aptitud es exactamente (combustible + mantenimiento) x km + tripulación x
     camiones, con los km del recorrido completo de cada camión.
  3. Cada camión sobre la flota suma PENALTY_FLEET_EXCESS; el precio del carbono
     se suma por km; el desglose cuadra.

    python -X utf8 tests\\test_costos.py
"""
import random
import sys
sys.path.append(".")

from tests.grafo_sintetico import construir
from src.config import CONFIG
from src import costos
from src.demanda import calcular_demanda
from src.compactacion import compactar_esquinas, dividir_demandas_grandes
from src.vrp_problem import VRPSystem
from src.clarke_wright_numba import generate_cw_chromosome_numba
from src.operators_genetic import (evaluate_chromosome, repair_chromosome,
                                   create_nearest_neighbor_individual, create_individual)

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


class con_config:
    """Valores temporales de CONFIG (se restauran al salir)."""
    def __init__(self, **cambios):
        self.cambios = cambios

    def __enter__(self):
        self.prev = {k: CONFIG[k] for k in self.cambios}
        CONFIG.update(self.cambios)

    def __exit__(self, *a):
        CONFIG.update(self.prev)


# ---------------------------------------------------------------------------
print("1. Parámetros de costo (cálculo a mano)")
fuel_km = 3.019 / 2.5                                   # USD/gal / km/gal
mant_km = 1_320_414.19 / (4377 * 312)                   # EMAC 2024: USD/año ÷ km/año
factor = 1 + 0.1215 + 1 / 12 + 1 / 12 + 1 / 24          # cargas de ley
recolector = 482 * factor + 482 / 12                    # + décimo cuarto
conductor = 722.44 * factor + 482 / 12
jornada = (4 * recolector + conductor) / (5 * 52 / 12)
check("combustible por km", abs(costos.costo_combustible_km() - fuel_km) < 1e-12,
      f"{fuel_km:.4f} USD/km")
check("combustible + mantenimiento por km", abs(costos.costo_variable_km() - (fuel_km + mant_km)) < 1e-12,
      f"{fuel_km + mant_km:.4f} USD/km")
check("tripulación por jornada", abs(costos.costo_tripulacion_jornada() - jornada) < 1e-9,
      f"{jornada:.2f} USD (4 recolectores + 1 conductor)")
check("emisiones por km", abs(costos.emisiones_kg_km() - 10.21 / 2.5) < 1e-12,
      f"{10.21 / 2.5:.3f} kg CO2/km")

# ---------------------------------------------------------------------------
s = construir()
G = s['G']
dem, st = calcular_demanda(G, s['limite'], verbose=False)
cf, dc, _ = compactar_esquinas(G, dem, st['mapa_punto'], verbose=False)
cf, dc = dividir_demandas_grandes(G, cf, dc, CONFIG['MAX_CAPACITY'] * 1000, verbose=False)
vrp = VRPSystem(G, cf, dc, s['garaje'], s['relleno'])
random.seed(7)
casos = {
    'cw_reparado': repair_chromosome(generate_cw_chromosome_numba(vrp, CONFIG['MAX_CAPACITY']), vrp),
    'nn_reparado': repair_chromosome(create_nearest_neighbor_individual(vrp, 0.2), vrp),
    'azar_reparado': repair_chromosome(create_individual(vrp.customers), vrp),
}

print("\n2. La aptitud es la fórmula exacta")
for k, crom in casos.items():
    with con_config(MAX_TRUCKS=10_000):
        f, rutas, info = evaluate_chromosome(crom, vrp, con_desglose=True)
    formula = info['km'] * (fuel_km + mant_km) + info['camiones'] * jornada
    check(f"{k}: aptitud = km x {fuel_km + mant_km:.4f} + camiones x {jornada:.2f}",
          abs(f - formula) < 1e-6 * formula,
          f"{info['km']:,.1f} km, {info['camiones']} camiones -> {f:,.2f} USD")

crom = casos['cw_reparado']
with con_config(MAX_TRUCKS=10_000):
    f, rutas, info = evaluate_chromosome(crom, vrp, con_desglose=True)
g, l = vrp.garage, vrp.landfill
manual = sum(sum(vrp.get_dist_km(a, b) for a, b in zip(seq, seq[1:]))
             for seq in ([g] + list(r) + [l, g] for r in rutas))
check("km del desglose = recorrido completo de cada camión", abs(info['km'] - manual) < 1e-6,
      f"{manual:,.2f} km")

# ---------------------------------------------------------------------------
print("\n3. Flota, carbono y desglose")
lim = max(1, info['camiones'] - 2)
with con_config(MAX_TRUCKS=lim):
    f_lim = costos.aptitud(info['km'], info['camiones'])
with con_config(MAX_TRUCKS=10_000):
    f = costos.aptitud(info['km'], info['camiones'])
check("cada camión sobre la flota suma PENALTY_FLEET_EXCESS",
      abs((f_lim - f) - 2 * CONFIG['PENALTY_FLEET_EXCESS']) < 1e-3, f"flota {lim}")
with con_config(CO2_PRICE_USD_PER_KG=0.05, MAX_TRUCKS=10_000):
    f_co2 = costos.aptitud(info['km'], info['camiones'])
check("el precio del carbono suma km x kg CO2/km x precio",
      abs((f_co2 - f) - info['km'] * costos.emisiones_kg_km() * 0.05) < 1e-6)
d = costos.desglose(info['km'], info['camiones'])
check("desglose: el total es la suma de sus partes y coincide con la aptitud sin penalización",
      abs(d['costo_usd'] - f) < 1e-6
      and abs(d['costo_usd'] - (d['combustible_usd'] + d['mantenimiento_usd']
                                + d['tripulacion_usd'])) < 1e-6)

check("desglose: diésel = km / rendimiento; CO2 y CO = galones × su factor",
      abs(d['galones'] - info['km'] / CONFIG['KM_PER_GALLON']) < 1e-9
      and abs(d['co2_kg'] - d['galones'] * CONFIG['CO2_KG_PER_GALLON']) < 1e-9
      and abs(d['co_kg'] - d['galones'] * CONFIG['CO_KG_PER_GALLON']) < 1e-9
      and abs(CONFIG['CO_KG_PER_GALLON'] - 6.10e-3 * CONFIG['CO2_KG_PER_GALLON'] / 3.180) < 1e-4,
      f"{d['galones']:.1f} gal, {d['co2_kg']:.1f} kg CO2, {d['co_kg']:.3f} kg CO")
costos.imprimir_desglose(d, titulo="Ejemplo: Clarke & Wright reparado (grafo sintético)")

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
