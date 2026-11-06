"""
tests/test_aptitud_costo.py
============================
Validación, sin conexión y en segundos, de la aptitud en costo (fase 2, H4).
Detalle: docs/16_aptitud_costo.md.

  1. El modo 'heredada' reproduce EXACTAMENTE la aptitud del código anterior
     (referencia guardada en tests/datos/aptitud_heredada_referencia.json).
  2. El modo 'costo' es exactamente (combustible + mantenimiento) x km +
     tripulación x camiones, y no depende de las penalizaciones heredadas.
  3. Los parámetros de costo dan los valores calculados a mano.
  4. Los km siguen siendo el recorrido completo de cada camión; la flota sigue
     limitada; la penalización opcional por deadheading se suma bien.

    python tests\\test_aptitud_costo.py
"""
import json
import sys
sys.path.append(".")

from tests.grafo_sintetico import construir
from src.config import CONFIG
# Estas pruebas validan las fórmulas de la aptitud sobre la decodificación heredada
# (la que reproduce la referencia); el split se prueba en tests/test_split.py.
CONFIG['DECODIFICACION'] = 'heredada'
from src import costos
from src.demanda import calcular_demanda_poblacion
from src.compactacion import compactar, dividir_demandas_grandes
from src.vrp_problem import VRPSystem
from src.operators_genetic import evaluate_chromosome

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
print("3 -- Parámetros de costo (cálculo a mano)")
fuel_km = 3.113 / 4.5                                   # USD/gal / km/gal
mant_km = 0.454 / 1.609344                              # ATRI, USD/mi -> USD/km
factor = 1 + 0.1215 + 1 / 12 + 1 / 12 + 1 / 24          # cargas de ley
recolector = 665 * factor + 482 / 12                    # + décimo cuarto
conductor = 801 * factor + 482 / 12
jornada = (3 * recolector + conductor) / (5 * 52 / 12)
check("combustible por km", abs(costos.costo_combustible_km() - fuel_km) < 1e-12,
      f"{fuel_km:.4f} USD/km")
check("combustible + mantenimiento por km", abs(costos.costo_variable_km() - (fuel_km + mant_km)) < 1e-12,
      f"{fuel_km + mant_km:.4f} USD/km")
check("tripulación por jornada", abs(costos.costo_tripulacion_jornada() - jornada) < 1e-9,
      f"{jornada:.2f} USD (3 recolectores + 1 conductor)")
check("emisiones por km", abs(costos.emisiones_kg_km() - 10.21 / 4.5) < 1e-12,
      f"{10.21 / 4.5:.3f} kg CO2/km")

# ---------------------------------------------------------------------------
s = construir()
G = s['G']
dem, _ = calcular_demanda_poblacion(G, s['limite'], pois=s['pois'], ubicacion='puntos', no_domiciliaria='heredada', verbose=False)
cf, dc = compactar(G, dem, verbose=False)
cf, dc = dividir_demandas_grandes(G, cf, dc, CONFIG['MAX_CAPACITY'] * 1000, verbose=False)
vrp = VRPSystem(G, cf, dc, s['garaje'], s['relleno'])
por_nombre = {str(n): n for n in vrp.customers}

ref = json.load(open("tests/datos/aptitud_heredada_referencia.json", encoding="utf-8"))
casos = {k: [por_nombre[x] for x in v['cromosoma']] for k, v in ref['casos'].items()}

# ---------------------------------------------------------------------------
print("\n1 -- El modo heredado reproduce el código anterior")
for k, crom in casos.items():
    esperado = ref['casos'][k]['aptitud']
    with con_config(APTITUD='heredada'):
        f, rutas = evaluate_chromosome(crom, vrp)
    check(f"{k}: misma aptitud y camiones que antes",
          abs(f - esperado) <= 1e-9 * max(1.0, abs(esperado))
          and len(rutas) == ref['casos'][k]['camiones'],
          f"{f:,.2f} (antes {esperado:,.2f}), {len(rutas)} camiones")

# ---------------------------------------------------------------------------
print("\n2 -- El modo costo es la fórmula exacta")
for k in ('cw_reparado', 'nn_reparado', 'azar_reparado'):
    crom = casos[k]
    with con_config(APTITUD='costo', MAX_TRUCKS=10_000):
        f, rutas, info = evaluate_chromosome(crom, vrp, con_desglose=True)
        with con_config(PENALTY_DEADHEADING=123456.0, PENALTY_TRUCK=98765.0):
            f2, _ = evaluate_chromosome(crom, vrp)
    formula = info['km'] * (fuel_km + mant_km) + info['camiones'] * jornada
    check(f"{k}: aptitud = km x {fuel_km + mant_km:.4f} + camiones x {jornada:.2f}",
          abs(f - formula) < 1e-6 * formula,
          f"{info['km']:,.1f} km, {info['camiones']} camiones -> {f:,.2f} USD")
    check(f"{k}: no depende de las penalizaciones heredadas", f2 == f)

# km de la aptitud = recorrido de cada camión (corrección H3 se conserva)
crom = casos['cw_reparado']
with con_config(APTITUD='costo'):
    f, rutas, info = evaluate_chromosome(crom, vrp, con_desglose=True)
g, l = vrp.garage, vrp.landfill
manual = sum(sum(vrp.get_dist_km(a, b) for a, b in zip(seq, seq[1:]))
             for seq in ([g] + list(r) + [l, g] for r in rutas))
check("km del desglose = recorrido completo de cada camión", abs(info['km'] - manual) < 1e-6,
      f"{manual:,.2f} km")

# ---------------------------------------------------------------------------
print("\n4 -- Flota y penalización opcional")
lim = max(1, info['camiones'] - 2)
with con_config(APTITUD='costo', MAX_TRUCKS=lim):
    f_lim, _ = evaluate_chromosome(crom, vrp)
check("cada camión sobre la flota suma PENALTY_FLEET_EXCESS",
      abs((f_lim - f) - 2 * CONFIG['PENALTY_FLEET_EXCESS']) < 1e-3, f"flota {lim}")
with con_config(APTITUD='costo', PENALTY_DEADHEADING_USD=50.0):
    f_dh, _ = evaluate_chromosome(crom, vrp)
check("PENALTY_DEADHEADING_USD suma por evento", abs((f_dh - f) - 50.0 * info['eventos']) < 1e-6,
      f"{info['eventos']} eventos")
d = costos.desglose(info['km'], info['camiones'], info['eventos'])
check("desglose: el total es la suma de sus partes y coincide con la aptitud",
      abs(d['costo_usd'] - f) < 1e-6
      and abs(d['costo_usd'] - (d['combustible_usd'] + d['mantenimiento_usd']
                                + d['tripulacion_usd'])) < 1e-6)
try:
    with con_config(APTITUD='otra'):
        evaluate_chromosome(crom, vrp)
    check("un modo de aptitud desconocido se rechaza", False)
except ValueError:
    check("un modo de aptitud desconocido se rechaza", True)

costos.imprimir_desglose(d, titulo="Ejemplo: Clarke & Wright reparado (grafo sintético)")

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
