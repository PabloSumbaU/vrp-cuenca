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
  6. Reparto por zona (decisión D11): habitantes por área, la tabla común de
     docs/propuesta_zonas.md, partes iguales por esquina dentro de la zona,
     main.py --reparto, reconstrucción de corridas viejas y nuevas, y las cifras
     nuevas del resumen (habitantes, horas, diésel, CO2, CO).
  7. Arranque en caliente del día 'otro' con la solución del primer día.
  8. Portada: rutas de cada día en el mapa y horario de un primer día.

    python -X utf8 tests\\test_zonas.py
"""
import argparse
import re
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
    a = argparse.Namespace(zona=3, dia=dia, dias_acumulados=None, fusion_m=80.0, seed=1,
                           reparto='parroquia')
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
from src.operators_genetic import evaluate_chromosome, repair_chromosome  # noqa: E402
from src.reporte_rutas import reconstruir, nombre_html  # noqa: E402
vrp = VRPSystem(Gz, cl, dz, s['garaje'], s['relleno'])
_, rutas = evaluate_chromosome(list(cl), vrp)
# Sin 'reparto' en el plan: corrida anterior a D11, por parroquia.
plan = {'fusion_m': 80.0, 'dias_acumulados': a.dias_acumulados, 'zona': 3, 'dia': 'primero',
        'rutas': [[str(n) for n in r] for r in rutas]}
vrp2, rutas2, _ = reconstruir(plan)
check("reporte_rutas reconstruye la misma instancia de la zona (plan viejo = por parroquia)",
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

# ---------------------------------------------------------------------------
print("\n6. Reparto por zona")
from src.demanda import poblacion_por_zona, poblacion_por_parroquia  # noqa: E402
from src.parametros_demanda import GPC_URBANA_KG  # noqa: E402
pob_p, _ = poblacion_por_parroquia(s['limite'])
pob_z, pob_pz = poblacion_por_zona(s['limite'], Z, pob_p)
check("los habitantes de las zonas suman la población urbana",
      abs(sum(pob_z.values()) - sum(pob_p.values())) < 1e-6 * sum(pob_p.values()),
      f"{sum(pob_z.values()):,.0f} hab")
check("cada parroquia reparte toda su población entre zonas",
      all(abs(sum(h for (pp, _), h in pob_pz.items() if pp == p) - pob_p[p]) < 1e-6 * pob_p[p] for p in pob_p))
# Tabla común (docs/propuesta_zonas.md, sección 4): t/día por zona, por área.
TABLA = {1: 23.69, 2: 28.17, 3: 30.07, 4: 15.42, 5: 28.71, 6: 31.03, 7: 30.56, 8: 16.95}
check("por área da la tabla común de propuesta_zonas.md",
      all(abs(pob_z[z] * GPC_URBANA_KG / 1000 - t) < 0.006 for z, t in TABLA.items()),
      ", ".join(f"z{z} {pob_z[z] * GPC_URBANA_KG / 1000:.2f}" for z in sorted(pob_z)))
dz_, stz_ = calcular_demanda(G, s['limite'], verbose=False, reparto='zona', zonas=Z)
zd = stz_['zona_de']
ok_z = all(abs(sum(kg for e, kg in dz_.items() if zd[e] == z) - pob_z[z] * GPC_URBANA_KG)
           < 0.001 * len(dz_) + 1e-6 for z in pob_z)
iguales = all(max(kg for e, kg in dz_.items() if zd[e] == z) - min(kg for e, kg in dz_.items() if zd[e] == z) < 0.002
              for z in pob_z)
check("cada zona recoge P_z × GPC, en partes iguales entre sus esquinas", ok_z and iguales)
check("el total no cambia con el reparto",
      abs(sum(dz_.values()) - sum(dem.values())) < 0.001 * len(dem) and set(dz_) == set(dem),
      f"{sum(dz_.values()) / 1000:,.2f} t/día")
try:
    calcular_demanda(G, s['limite'], verbose=False, reparto='zona')
    sin_z = False
except ValueError:
    sin_z = True
check("el reparto por zona sin zonas es un error", sin_z)
a = argparse.Namespace(zona=7, dia='primero', dias_acumulados=None, fusion_m=80.0, seed=1, reparto='zona')
main.completar_args(a)
Gz, cl, dz, mapa, stz = main.preparar_instancia(a)
check("main.py --reparto zona: la instancia recoge P_7 × GPC × 3",
      abs(sum(dz.values()) - 3 * pob_z[7] * GPC_URBANA_KG) < 0.01 * len(dz),
      f"{sum(dz.values()) / 1000:,.2f} t")
b = argparse.Namespace(zona=7, dia='primero', dias_acumulados=None, fusion_m=80.0, seed=1)
main.completar_args(b)
check("main.py usa el reparto de config.py por defecto (zona)", b.reparto == CONFIG['REPARTO'] == 'zona')
vrp = VRPSystem(Gz, cl, dz, s['garaje'], s['relleno'])
_, rutas = evaluate_chromosome(list(cl), vrp)
plan = {'fusion_m': 80.0, 'dias_acumulados': 3.0, 'zona': 7, 'dia': 'primero', 'reparto': 'zona',
        'rutas': [[str(n) for n in r] for r in rutas]}
vrp2, rutas2, _ = reconstruir(plan)
check("reporte_rutas reconstruye una corrida por zona",
      set(vrp2.customers) == set(cl) and rutas2 == rutas
      and abs(sum(vrp2.city_graph.nodes[c]['demand'] for c in vrp2.customers) - sum(dz.values()) / 1000) < 1e-6)
from src.simulacion import resumen_horas, simular_camion  # noqa: E402
hr = resumen_horas(vrp, rutas)
check("resumen_horas suma las horas de simular_camion",
      abs(hr['total'] - sum(simular_camion(vrp, r)['horas'] for r in rutas)) < 1e-9
      and len(hr['por_ruta']) == len(rutas) and 0 < hr['recoleccion'] < hr['total'])

# Cifras nuevas del resumen
tmp6 = tempfile.mkdtemp()
for _, z in Z.iterrows():
    for dia, k in (('primero', 3.0), ('otro', 2.0)):
        t = 10.0 * k
        with open(semana.ruta_resultado(tmp6, int(z['zona']), dia, 1), "w", encoding="utf-8") as f:
            json.dump({'camiones': 2, 'fitness': 100.0, 'toneladas': t, 'dias_acumulados': k, 'reparto': 'zona',
                       'horas': {'total': 10.0, 'recoleccion': 6.0, 'max_ruta': 5.0},
                       'desglose': {'km': 100.0, 'costo_usd': 100.0, 'galones': 40.0, 'co2_kg': 408.4,
                                    'co_kg': 0.784}}, f)
R6 = semana.resumir(tmp6, 1, zonas=Z)
f1 = R6['filas'][0]
check("habitantes de la zona = t / (GPC × días)",
      abs(f1['habitantes'] - 10000 / GPC_URBANA_KG) < 1e-6 and len(R6['habitantes_zona']) == 8)
lun6 = next(d for d in R6['por_dia'] if d['dia'] == 'L')
check("horas, diésel, CO2 y CO se suman por día y semana",
      lun6['horas'] == 40.0 and lun6['galones'] == 160.0 and abs(R6['semana']['co_kg'] - 6 * 4 * 0.784) < 1e-9
      and R6['semana']['horas'] == 240.0 and R6['repartos'] == ['zona'])
md6 = semana.tabla_md(R6)
check("el Markdown trae habitantes, horas, diésel y emisiones",
      "Habitantes" in md6 and "Diésel" in md6 and "kg CO" in md6 and "mezclado" not in md6)
check("una corrida sin horas (anterior) deja la cifra en blanco",
      R['semana']['horas'] is None and R['filas'][0]['reparto'] == 'parroquia')
R2b = semana.resumir(tmp6, 1, zonas=Z)
R2b['repartos'] = ['parroquia', 'zona']
check("repartos mezclados se avisan", "mezclado" in semana.tabla_md(R2b))
from src.pagina_semana import pagina as pagina_semana6, demanda_ciudad as dciudad  # noqa: E402
dcz = dciudad(s['limite'], Z, G, reparto='zona')
txt6 = pagina_semana6(R6, Z, tmp6, dc=dcz)
check("portada con reparto por zona: P_z, cifras de horas, diésel y emisiones",
      "<i>P</i><sub>p,z</sub>" in txt6 and "Habitantes y basura de cada zona" in txt6
      and 'data-c="horas"' in txt6 and 'data-c="diesel"' in txt6 and 'data-c="emisiones"' in txt6
      and abs(sum(v['poblacion'] for v in dcz['por_zona'].values()) - sum(pob_p.values())) < 1)

# ---------------------------------------------------------------------------
print("\n7. Arranque en caliente del día 'otro'")
import semana as semana_cli  # noqa: E402
tmp7 = tempfile.mkdtemp()
ap_ = argparse.Namespace(zona=7, dia='primero', dias_acumulados=None, fusion_m=80.0, seed=1, reparto='zona',
                         population=8, generations=1, reparar='si')
main.completar_args(ap_)
Gp, clp, dp, _, _ = main.preparar_instancia(ap_)
vrp_p = VRPSystem(Gp, clp, dp, s['garaje'], s['relleno'])
fit_p, rutas_p = evaluate_chromosome(repair_chromosome(list(clp), vrp_p), vrp_p)
main.guardar_checkpoint(semana.ruta_resultado(tmp7, 7, 'primero', 1), 0, fit_p, rutas_p, ap_)
ao_ = argparse.Namespace(zona=7, dia='otro', dias_acumulados=None, fusion_m=80.0, seed=1, reparto='zona')
main.completar_args(ao_)
Go, clo, do_, _, _ = main.preparar_instancia(ao_)
vrp_o = VRPSystem(Go, clo, do_, s['garaje'], s['relleno'])
ind, info_ini = main.individuo_inicial(semana.ruta_resultado(tmp7, 7, 'primero', 1), vrp_o.customers)
n_falt = info_ini['faltan']
n_plan = len(ind) - n_falt
check("el individuo inicial tiene todas las paradas del día 'otro', una vez",
      sorted(map(str, ind)) == sorted(map(str, vrp_o.customers)) and n_falt == 0, f"{n_plan:,} paradas")
fit_o, _ = evaluate_chromosome(repair_chromosome(ind, vrp_o), vrp_o)
check("con esa solución el día 'otro' no cuesta más que el primero",
      fit_o <= fit_p + 1e-6, f"{fit_o:,.2f} ≤ {fit_p:,.2f} USD")
ind2, info2 = main.individuo_inicial(semana.ruta_resultado(tmp7, 7, 'primero', 1), vrp_o.customers[:-3])
f2 = info2['faltan']
check("las paradas que no son de la instancia se saltan",
      len(ind2) == len(vrp_o.customers) - 3 and f2 == 0)
main.guardar_checkpoint(semana.ruta_resultado(tmp7, 7, 'primero', 2), 0, fit_p - 1, rutas_p, ap_)
check("semana.py arranca desde la semilla de menor costo del primer día",
      semana_cli.mejor_primero(tmp7, 7, [1, 2, 3]) == semana.ruta_resultado(tmp7, 7, 'primero', 2)
      and semana_cli.mejor_primero(tmp7, 5, [1, 2]) is None)

# ---------------------------------------------------------------------------
print("\n8. Portada: rutas por día y horario")
from src import pagina_semana as ps  # noqa: E402
from src.reporte_rutas import nombre_rutas_json  # noqa: E402
check("calendario de la semana: L y M son primer día; X, J, V, S son otro día",
      [(d, t) for d, _, t in ps.DIAS_SEMANA] == [('L', 'primero'), ('M', 'primero'), ('X', 'otro'),
                                                ('J', 'otro'), ('V', 'otro'), ('S', 'otro')])
txt0 = pagina_semana6(R6, Z, tmp6, dc=dcz)
check("sin los .rutas.json, la portada explica cómo ver las rutas", "semana.py --reportes" in txt0
      and 'id="dia-rutas"' not in txt0)
for f in R6['filas']:
    h0 = f['hora_inicio'] - 0.75
    with open(os.path.join(tmp6, nombre_rutas_json(ps.nombre_reporte(f['zona'], f['dia'], f['semilla']))), "w") as fh:
        json.dump({'zona': f['zona'], 'dia': f['dia'], 'con_hora': True,
                   'rutas': [{'id': 1, 'h': [h0, h0 + 6.0], 'l': [[-7899000, -290000, 100, 100]]}]}, fh)
rs = ps.rutas_semana(R6, tmp6)
txt8 = pagina_semana6(R6, Z, tmp6, dc=dcz)
check("con los .rutas.json: selector de día y rutas en los datos del mapa",
      len(rs) == 16 and 'id="dia-rutas"' in txt8 and '"1_primero": [[[-7899000' in txt8)
svg8 = ps.svg_horario_dia(R6, rs)
check("horario de un primer día: las 8 zonas con su ventana y sus rutas",
      len(re.findall(r'Zona \d: ventana de recolección', svg8)) == 8 and "07:15" in svg8)
check("Resultados muestra el horario de los cuatro días distintos, con 4 zonas cada uno",
      "Un día por dentro" in txt8 and txt8.count('data-pane="dia"') == 4
      and all(len(re.findall(r'Zona \d: ventana de recolección', ps.svg_horario_dia(R6, rs, t, grupo=g))) == 4
              for g, t, _, _ in ps.TIPOS_DIA))

E8 = ps.estadisticas_zonas(R6, rs)
e1 = E8[0]
check("estadísticas por zona: semana = primer día + 2 × otro y USD/t = costo / t",
      len(E8) == 8 and abs(e1['t'] - (30.0 + 2 * 20.0)) < 1e-9 and e1['rutas'] == 6
      and abs(e1['usd_t'] - e1['costo'] / e1['t']) < 1e-9 and e1['km_tipo'] is None)
check("costo por zona = tripulación + diésel + mantenimiento",
      abs(e1['tripulacion'] + e1['diesel'] + e1['mantenimiento']
          - (6 * ps.costo_tripulacion_jornada() + e1['km'] * ps.costo_variable_km())) < 1e-6)
check("pestaña Zonas con sus gráficos, fórmulas y variables",
      'id="p-zonas"' in txt8 and "Cuánto cuesta recoger una tonelada" in txt8 and txt8.count('<article class="tz') == 8 and "Qué es cada variable" in txt8
      and "USD por habitante al mes" in txt8)
check("Basura: las zonas primero, las parroquias al final (desplegable)",
      txt8.index("Habitantes y basura de cada zona") < txt8.index("Detalle por parroquia")
      and "<details class=\"detalle\">" in txt8 and "Qué es cada variable" in txt8)
check("Resultados: costo de la semana por zona y la tabla plegada",
      "Costo de la semana por zona" in txt8 and "Ver la tabla completa por zona" in txt8)

ll8 = {('LMV', 'primero'): {10: 2, 11: 1}, ('MJS', 'otro'): {12: 4}}
check("llegadas al relleno: dice que son camiones y solo dibuja las del día pedido",
      "Número de camiones" in ps.svg_llegadas(ll8, ('LMV', 'primero'))
      and ps.svg_llegadas(ll8, ('LMV', 'primero')).count("<title>") == 2)
cal8 = ps._html_calendario(R6).split('data-pane="medida"')[1]
check("calendario: cada zona tiene 3 días y el total de la semana son las toneladas",
      cal8.count('class="vacia"') == 24 and f"{R6['semana']['toneladas']:,.0f}</td></tr></table>" in cal8)
check("el contraste con la EMAC y la columna de grupo no están en la vista Usuario",
      "<th>Grupo</th>" not in txt8 and re.search(r'<div class="solo-experto">\s*<h2>Contraste', txt8))

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
