r"""
tests/test_demanda_chico.py
============================
Prueba rápida del reparto heredado (calcular_demanda) con un puñado de clientes, para iterar
rápido mientras se desarrolla/corrige, sin esperar la descarga de POIs de toda la
ciudad.

IMPORTANTE: este script NO modifica nada de src/ -- llama a calcular_demanda() tal
cual está en producción. Solo genera DATOS temporales (prefijo "_" = descartable):

  data/_prueba_zona_chica.graphml
  data/_prueba_zona_chica.geojson

Qué borrar cuando termines de probar:
  - Esos 2 archivos generados (son datos, no código -- bórralos del explorador de
    archivos de VS Code o con `Remove-Item data\_prueba_*` en PowerShell).
  - Nada en src/. Si algo en pipeline_demanda.py falla durante la prueba, el error
    señala qué corregir en pipeline_demanda.py directamente -- este script solo
    es el "disparador" rápido, no contiene lógica de negocio que luego haya que
    desmontar.
  - Este archivo de prueba lo puedes DEJAR en tests/ (sirve para la próxima vez que
    cambies algo del reparto heredado y quieras probar rápido de nuevo) o borrarlo si no lo
    quieres mantener -- a diferencia de los .graphml/.geojson generados, dejarlo no
    ensucia nada porque nunca se ejecuta solo, hay que correrlo a propósito.
"""

import sys
import json

sys.path.append(".")

import osmnx as ox
from shapely.geometry import MultiPoint

from src.config import CONFIG
from src.pipeline_demanda import calcular_demanda

N_CLIENTES_PRUEBA = 80
RUTA_GRAFO_PRUEBA = "data/_prueba_zona_chica.graphml"
RUTA_POLIGONO_PRUEBA = "data/_prueba_zona_chica.geojson"

# 1. Cargar el grafo real de zona urbana (ya lo tienes, no se vuelve a generar)
print("Cargando grafo real de zona urbana...")
G = ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])

clientes = [n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'cliente']
print(f"Clientes totales disponibles: {len(clientes)}")

# 2. Tomar un subconjunto chico (los primeros N -- simple y determinista para comparar
#    resultados entre corridas mientras pruebas cambios)
clientes_prueba = set(clientes[:N_CLIENTES_PRUEBA])
especiales = {n for n, d in G.nodes(data=True) if d.get('tipo_nodo') in ('estacion', 'relleno')}
G_prueba = G.subgraph(clientes_prueba | especiales).copy()

n_cli_final = sum(1 for _, d in G_prueba.nodes(data=True) if d.get('tipo_nodo') == 'cliente')
print(f"Grafo de prueba: {G_prueba.number_of_nodes()} nodos, {n_cli_final} clientes")
ox.save_graphml(G_prueba, RUTA_GRAFO_PRUEBA)

# 3. Polígono de búsqueda CHICO -- solo el área de esos clientes, no toda la ciudad.
#    Esto es lo que realmente hace la prueba rápida: Overpass solo busca POIs en una
#    zona diminuta, en vez de toda Cuenca.
coords = [(G.nodes[n]['x'], G.nodes[n]['y']) for n in clientes_prueba]
poligono_prueba = MultiPoint(coords).convex_hull.buffer(0.003)
with open(RUTA_POLIGONO_PRUEBA, "w", encoding="utf-8") as f:
    json.dump(
        {"type": "Polygon", "coordinates": [list(poligono_prueba.exterior.coords)]},
        f,
    )

# 4. Llamar a la función de PRODUCCIÓN tal cual -- sin copiar ni modificar su lógica
print("\nCorriendo calcular_demanda() con datos de prueba...")
G_resultado, dict_demandas, stats = calcular_demanda(
    grafo_zona_path=RUTA_GRAFO_PRUEBA,
    polygon_path=RUTA_POLIGONO_PRUEBA,
    total_basura_ton=5.0,  # meta chica, arbitraria solo para la prueba
)

print("\n--- Resultado de la prueba ---")
print(stats)
print("\nSi esto corrió sin error y los números tienen sentido, pipeline_demanda.py")
print("está listo para probarse con la zona completa (va a tardar mucho más).")