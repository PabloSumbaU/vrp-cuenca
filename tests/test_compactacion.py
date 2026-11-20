"""
tests/test_compactacion.py
===========================
Validación, sin conexión y en segundos, de:
  - la fusión de esquinas (compactacion.compactar_esquinas): la búsqueda acotada
    da los mismos grupos que Dijkstra completo por par;
  - la entrega dividida y la cobertura;
  - src/vrp_problem.py (aristas paralelas: se usa la más corta).

Usa el grafo sintético de tests/grafo_sintetico.py. Cada prueba compara contra un
cálculo independiente.

    python -X utf8 tests\\test_compactacion.py
"""

import sys
import random

sys.path.append(".")

import networkx as nx

from src.demanda import calcular_demanda
from src.compactacion import (compactar_esquinas, nombres_calles, dividir_demandas_grandes,
                              validar_cobertura)
from src.vrp_problem import VRPSystem

random.seed(1)
OK = []


def check(nombre, cond, detalle=""):
    OK.append(cond)
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


from tests.grafo_sintetico import construir

_s = construir()
G, limite = _s['G'], _s['limite']
garaje, relleno = _s['garaje'], _s['relleno']
u0, v0, metros = _s['u0'], _s['v0'], _s['metros']
random.seed(2)
dem, st = calcular_demanda(G, limite, verbose=False)

# ---------------------------------------------------------------------------
print("\n1. Fusión de esquinas")
# En el grafo sintético las esquinas están a ~130 m: con 150 m hay pares que fusionar.
UMBRAL = 150
esquinas = list(dem)
calles = {}
for c in esquinas:
    for nm in nombres_calles(G, c):
        calles.setdefault(nm, []).append(c)
pares_ref = set()
for nm, miembros in calles.items():
    for i, a in enumerate(miembros):
        for b in miembros[i + 1:]:
            if metros(a, b) > UMBRAL:   # la distancia por red nunca es menor que la recta
                continue
            try:
                ok = (nx.shortest_path_length(G, a, b, weight='length') <= UMBRAL and
                      nx.shortest_path_length(G, b, a, weight='length') <= UMBRAL)
            except nx.NetworkXNoPath:
                ok = False
            if ok:
                pares_ref.add((a, b))
uf = {c: c for c in esquinas}
def f(x):
    while uf[x] != x:
        x = uf[x]
    return x
for a, b in pares_ref:
    ra, rb = f(a), f(b)
    if ra != rb:
        uf[min(ra, rb)] = max(ra, rb)
grupos_ref = {c: f(c) for c in uf}
cf, dc, mapa = compactar_esquinas(G, dem, st['mapa_punto'], umbral_lateral_m=UMBRAL, verbose=False)
check("búsqueda acotada da los mismos grupos que Dijkstra completo por par",
      {c: mapa[c] for c in esquinas} == grupos_ref and len(pares_ref) > 0,
      f"{len(pares_ref)} pares a <= {UMBRAL} m")
check("la fusión conserva el total de basura", abs(sum(dc.values()) - sum(dem.values())) < 0.1)
check("todo representante es un punto de recolección",
      all(G.nodes[p]['tipo_nodo'] == 'cliente' for p in dc))
cf4, _, _ = compactar_esquinas(G, dem, st['mapa_punto'], umbral_lateral_m=UMBRAL,
                               solo_un_sentido=True, verbose=False)
check("variante 'solo un sentido' fusiona menos", len(cf4) > len(cf), f"{len(cf)} vs {len(cf4)}")
cf3, dc3, mapa3 = compactar_esquinas(G, dem, st['mapa_punto'], verbose=False)

# ---------------------------------------------------------------------------
print("\n2. Entrega dividida y matriz de distancias")
grande = cf3[10]
dc3[grande] = 30_000.0
cfv, dcv = dividir_demandas_grandes(G, cf3, dc3, 12_000, verbose=False)
virt = [n for n in cfv if G.nodes[n].get('virtual_de') == grande]
check("30 t con capacidad 12 t -> 3 clientes de 10 t",
      len(virt) == 2 and all(abs(dcv[n] - 10_000) < 1e-6 for n in virt + [grande]))
check("la división conserva el total", abs(sum(dcv.values()) - sum(dc3.values())) < 0.01)
vrp = VRPSystem(G, cfv, dcv, garaje, relleno)
check("distancia a un cliente virtual = distancia a su nodo real",
      abs(vrp.get_dist_km(garaje, virt[0]) - vrp.get_dist_km(garaje, grande)) < 1e-9)
otro = cfv[200]
camino = vrp.get_path(garaje, otro)
check("ningún cliente virtual aparece como nodo intermedio de un camino",
      not any(G.nodes[n].get('virtual_de') for n in camino[1:-1]))
d_nx = nx.shortest_path_length(G, u0, v0, weight='length') / 1000
check("arista paralela: se usa la más corta (antes se sumaban)",
      abs(vrp.get_dist_km(u0, v0) - d_nx) < 1e-9 if u0 in vrp._interest_pos else True,
      f"{vrp.n_aristas_paralelas} paralelas")
muestra = random.sample(cfv[:300], 15)
err = max(abs(vrp.get_dist_km(a, b) - nx.shortest_path_length(G, a, b, weight='length') / 1000)
          for a in muestra for b in muestra)
check("matriz scipy = networkx en una muestra", err < 1e-9, f"error máx {err:.2e} km")
ok, falt = validar_cobertura([cfv], mapa3, G)
check("validar_cobertura: solución completa", ok)
ok2, falt2 = validar_cobertura([[n for n in cfv if n != grande and n not in virt]], mapa3, G)
check("validar_cobertura detecta un punto no visitado", not ok2 and len(falt2) >= 1)

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
