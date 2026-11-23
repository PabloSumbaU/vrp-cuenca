"""
tests/test_zonas.py
====================
Validación, sin conexión, de las zonas de la EMAC en el programa (src/zonas.py,
src/semana.py y main.py --zona). Detalle: docs/propuesta_zonas.md.

  1. El archivo de zonas: 8 zonas, 4 por grupo, horarios de 4 h.
  2. Cada nodo cliente recibe una zona: la del polígono que lo contiene o la más
     cercana.
  3. Las esquinas se reparten entre zonas sin perder ni repetir basura; los días
     acumulados son 3 y 2.
  4. main.preparar_instancia con --zona: solo clientes de la zona, la fusión no
     cruza zonas, y reporte_rutas reconstruye la misma instancia.
  5. Resumen de la semana: camiones por día y costo semanal.

    python -X utf8 tests\\test_zonas.py
"""
import argparse
import json
import os
import sys
import tempfile
sys.path.insert(0, os.getcwd())

import osmnx as ox
from shapely.geometry import Point
import geopandas as gpd

from tests.grafo_sintetico import construir
from src.config import CONFIG
from src.demanda import calcular_demanda
from src.zonas import cargar_zonas, asignar_zonas, filtrar_zona, dias_acumulados, CRS_METRICO
from src import semana

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


# ---------------------------------------------------------------------------
print("1. Archivo de zonas")
Z = cargar_zonas()
check("8 zonas, 4 LMV y 4 MJS", len(Z) == 8 and (Z['dias'] == 'LMV').sum() == 4
      and (Z['dias'] == 'MJS').sum() == 4, str(list(zip(Z['zona'], Z['dias']))))
check("cada grupo tiene los horarios 08, 13, 15 y 20, de 4 h",
      all(sorted(Z[Z['dias'] == g]['hora_inicio']) == [8, 13, 15, 20] for g in ('LMV', 'MJS'))
      and all(Z['hora_fin'] - Z['hora_inicio'] == 4))

# ---------------------------------------------------------------------------
print("\n2. Zona de cada nodo")
s = construir()
G = s['G']
zona_de, n_fuera = asignar_zonas(G, Z)
clientes = [n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'cliente']
check("todos los nodos cliente tienen zona (1 a 8)",
      set(zona_de) == set(clientes) and set(zona_de.values()) <= set(range(1, 9))
      and all(G.nodes[n].get('zona') == zona_de[n] for n in clientes),
      f"{len(clientes):,} nodos; {n_fuera:,} fuera de toda zona")
pts = gpd.GeoSeries([Point(G.nodes[n]['x'], G.nodes[n]['y']) for n in clientes],
                    crs="EPSG:4326").to_crs(CRS_METRICO)
geo = dict(zip(Z['zona'], Z.geometry))
dentro_ok = fuera_ok = True
n_d = n_f = 0
for n, p in zip(clientes, pts):
    contiene = [z for z, g in geo.items() if g.contains(p)]
    if contiene:
        n_d += 1
        dentro_ok &= zona_de[n] == min(contiene)
    else:
        n_f += 1
        dist = {z: g.distance(p) for z, g in geo.items()}
        fuera_ok &= abs(dist[zona_de[n]] - min(dist.values())) < 1e-6
check("dentro de un polígono: esa zona (la menor si se solapan)", dentro_ok, f"{n_d:,} nodos")
check("fuera de todos: la zona más cercana", fuera_ok and n_f == n_fuera, f"{n_f:,} nodos")

# ---------------------------------------------------------------------------
print("\n3. Reparto de esquinas y días acumulados")
dem, st = calcular_demanda(G, s['limite'], verbose=False)
partes = {z: filtrar_zona(dem, st['mapa_punto'], zona_de, z) for z in range(1, 9)}
todas = [e for z in partes for e in partes[z][0]]
check("cada esquina está en exactamente una zona", len(todas) == len(set(todas)) == len(dem))
check("la basura de las zonas suma la total",
      abs(sum(sum(p[0].values()) for p in partes.values()) - sum(dem.values())) < 1e-6,
      f"{sum(dem.values()) / 1000:,.2f} t/día")
check("cada punto queda con la zona de su esquina",
      all(zona_de[e] == z for z, (_, m) in partes.items() for e in m.values())
      and sum(len(m) for _, m in partes.values()) == len(st['mapa_punto']))
check("días acumulados: primero 3, otro 2", dias_acumulados('primero') == 3 and dias_acumulados('otro') == 2)

# ---------------------------------------------------------------------------
print("\n4. main.py --zona")
ruta_g = os.path.join(tempfile.mkdtemp(), "grafo_sintetico.graphml")
ox.save_graphml(G, ruta_g)
CONFIG['GRAFO_ZONA_PATH'] = ruta_g
import main  # noqa: E402

res = {}
for dia in ('primero', 'otro'):
    a = argparse.Namespace(zona=3, dia=dia, dias_acumulados=None, fusion_m=80.0, seed=1)
    main.completar_args(a)
    Gz, cl, dz, mapa, stz = main.preparar_instancia(a)
    res[dia] = (Gz, cl, dz, mapa, stz, a)
Gz, cl, dz, mapa, stz, a = res['primero']
reales = [c for c in cl if c in zona_de]          # los nodos virtuales no están en el grafo original
check("solo clientes de la zona y la fusión no cruza zonas",
      len(reales) >= 0.9 * len(cl) and all(zona_de[c] == 3 for c in reales)
      and all(Gz.nodes[c].get('zona') == 3 for c in reales),
      f"{len(cl):,} clientes, {sum(dz.values()) / 1000:,.2f} t")
check("la basura de la instancia es la de la zona × 3 días",
      abs(sum(dz.values()) - 3 * sum(partes[3][0].values())) < 0.01 * len(dz) + 1e-6)
check("día 'otro' = 2/3 del día 'primero'",
      abs(sum(res['otro'][2].values()) / sum(dz.values()) - 2 / 3) < 1e-3)
check("nombre del resultado", main.nombre_corrida(a) == "zona3_primero_seed1")

from src.vrp_problem import VRPSystem  # noqa: E402
from src.operators_genetic import evaluate_chromosome  # noqa: E402
from src.reporte_rutas import reconstruir, nombre_html  # noqa: E402
vrp = VRPSystem(Gz, cl, dz, s['garaje'], s['relleno'])
_, rutas = evaluate_chromosome(list(cl), vrp)
plan = {'fusion_m': 80.0, 'dias_acumulados': a.dias_acumulados, 'zona': 3, 'dia': 'primero',
        'rutas': [[str(n) for n in r] for r in rutas]}
vrp2, rutas2, _ = reconstruir(plan)
check("reporte_rutas reconstruye la misma instancia de la zona",
      set(vrp2.customers) == set(cl) and rutas2 == rutas)
check("nombre del reporte HTML", os.path.basename(nombre_html("resultados/zona3_primero_seed1.json"))
      == "reporte_rutas_zona3_primero_seed1.html"
      and os.path.basename(nombre_html("resultados/mejor_solucion_seed1.json")) == "reporte_rutas_seed1.html")

# ---------------------------------------------------------------------------
print("\n5. Resumen de la semana")
check("camiones del día = máx(mañana, tarde + noche)",
      semana.camiones_del_dia({8: 10, 13: 4, 15: 5, 20: 3}) == 12
      and semana.camiones_del_dia({8: 15, 13: 4, 15: 5, 20: 3}) == 15)
tmp = tempfile.mkdtemp()
esperado = 0.0
for _, z in Z.iterrows():
    for dia, k in (('primero', 1), ('otro', 2)):
        rutas_n = int(z['zona']) + (3 if dia == 'primero' else 0)
        costo = 1000.0 * int(z['zona']) + (500 if dia == 'primero' else 0)
        esperado += k * costo
        with open(semana.ruta_resultado(tmp, int(z['zona']), dia, 7), "w", encoding="utf-8") as f:
            json.dump({'camiones': rutas_n, 'fitness': costo, 'toneladas': 10.0,
                       'desglose': {'km': 100.0, 'costo_usd': costo}}, f)
R = semana.resumir(tmp, 7, zonas=Z)
# Una segunda semilla más barata en una zona y día: el resumen debe tomarla.
with open(semana.ruta_resultado(tmp, 1, 'primero', 8), "w", encoding="utf-8") as f:
    json.dump({'camiones': 3, 'fitness': 100.0, 'toneladas': 25.0,
               'desglose': {'km': 50.0, 'costo_usd': 100.0}}, f)
R2 = semana.resumir(tmp, [7, 8], zonas=Z)
f1 = next(f for f in R2['filas'] if f['zona'] == 1 and f['dia'] == 'primero')
check("con varias semillas toma la de menor costo; mínimo de rutas por capacidad",
      f1['semilla'] == 8 and f1['n_semillas'] == 2 and f1['rutas_min'] == 3
      and abs(R2['semana']['costo_usd'] - (esperado - 1500 + 100)) < 1e-6)
check("costo de la semana = Σ (primero + 2 × otro)", R['completo'] and abs(R['semana']['costo_usd'] - esperado) < 1e-6,
      f"{R['semana']['costo_usd']:,.0f} USD")
lun = next(d for d in R['por_dia'] if d['dia'] == 'L')
zl = {int(z['zona']): int(z['hora_inicio']) for _, z in Z.iterrows() if z['dias'] == 'LMV'}
man = sum(zz + 3 for zz, h in zl.items() if h < 12)
resto = sum(zz + 3 for zz, h in zl.items() if h >= 12)
check("lunes: camiones según los horarios de las zonas LMV", lun['camiones'] == max(man, resto),
      f"{lun['camiones']} camiones")
check("el resumen en Markdown se genera", "| L | LMV |" in semana.tabla_md(R))
from src.pagina_semana import generar as generar_pagina  # noqa: E402
html_sem = generar_pagina(R2, tmp, zonas=Z)
txt = open(html_sem, encoding="utf-8").read()
check("la portada de la semana se genera con las 8 zonas y la tabla por zona",
      os.path.basename(html_sem) == "semana_seeds7-8.html" and txt.count('"zona":') >= 8
      and "reporte_rutas_zona1_primero_seed8.html" in txt)
from src.pagina_semana import demanda_ciudad, pagina as pagina_semana  # noqa: E402
dc = demanda_ciudad(s['limite'], Z, G)
t_par = sum(v['kg'] for v in dc['parroquias'].values())
t_zon = sum(sum(v['kg_parroquia'].values()) for v in dc['zonas'].values())
check("pestaña Basura: la suma de las zonas es la de las parroquias",
      abs(t_par - t_zon) < 1e-3 * t_par and dc['esquinas'] == sum(v['esquinas'] for v in dc['zonas'].values()),
      f"{t_zon / 1000:,.1f} t/día en {dc['esquinas']:,} esquinas")
txt_b = pagina_semana(R2, Z, tmp, dc=dc)
check("la portada trae la pestaña Basura con las 15 parroquias y las zonas",
      'id="p-basura"' in txt_b and txt_b.count("class='bloque-par'") == len(dc['parroquias'])
      and "De las parroquias a las zonas" in txt_b)

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
