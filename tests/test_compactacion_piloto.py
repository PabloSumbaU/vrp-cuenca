r"""
tests/test_compactacion_piloto.py
===================================
Valida compactacion.py contra el resultado CONOCIDO del grupo anterior: zona piloto,
~1,487 clientes -> ~950-1,000 tras compactar (documentado en explicacion_codigo.md
y reporte_optimizacion.md).

NO toca código de producción. Genera un polígono temporal (convex hull de los
clientes piloto, con buffer) solo para esta prueba -- no tenemos el polígono
original exacto de las 7 calles límite, así que esto es una aproximación razonable
únicamente para validar el ORDEN DE MAGNITUD del resultado de compactación, no para
reproducir el experimento original al detalle.

Qué borrar después de la prueba:
  data/_prueba_piloto.geojson   (dato temporal)
Nada en src/ -- este script no modifica producción.
"""

import sys
import json

sys.path.append(".")

import osmnx as ox
from shapely.geometry import MultiPoint

from src.pipeline_demanda import calcular_demanda
from src.compactacion import compactar

RUTA_GRAFO_PILOTO = "data/grafo_limpio.graphml"
RUTA_POLIGONO_PRUEBA = "data/_prueba_piloto.geojson"
TOTAL_BASURA_PILOTO_TON = 60.0  # valor reportado en reporte_optimizacion.md

print("Cargando grafo piloto original (el heredado del grupo anterior)...")
G = ox.load_graphml(RUTA_GRAFO_PILOTO)
if str(G.graph.get("crs", "")).upper() != "EPSG:4326":
    G = ox.project_graph(G, to_crs="epsg:4326")

clientes = [n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'cliente']
print(f"Clientes en zona piloto: {len(clientes)}")

# Polígono aproximado SOLO para esta prueba (convex hull de los clientes piloto)
coords = [(G.nodes[n]['x'], G.nodes[n]['y']) for n in clientes]
poligono = MultiPoint(coords).convex_hull.buffer(0.003)
with open(RUTA_POLIGONO_PRUEBA, "w", encoding="utf-8") as f:
    json.dump({"type": "Polygon", "coordinates": [list(poligono.exterior.coords)]}, f)

print("\nCalculando demanda (descarga POIs de la zona piloto, puede tardar)...")
G, dict_demandas, stats = calcular_demanda(
    grafo_zona_path=RUTA_GRAFO_PILOTO,
    polygon_path=RUTA_POLIGONO_PRUEBA,
    total_basura_ton=TOTAL_BASURA_PILOTO_TON,
)

print("\nCompactando...")
clientes_finales, dict_demandas = compactar(G, dict_demandas)

print("\n--- VALIDACIÓN ---")
print(f"Clientes antes de compactar:     {len(clientes)}")
print(f"Clientes después de compactar:   {len(clientes_finales)}")
print("Esperado (documentación del grupo anterior): ~950-1,000")
if 900 <= len(clientes_finales) <= 1050:
    print("Resultado razonablemente cercano al esperado -- compactacion.py parece correcto.")
else:
    print("Resultado alejado de lo esperado -- revisar umbral_lateral_m o la lógica "
          "de colapsar_callejones() antes de usarlo con la zona completa.")
