"""
tests/humo_main_sintetico.py
=============================
Corre main.py completo (demanda, compactación, VRPSystem, población inicial, bucle
evolutivo, reportes y punto de control) sobre el grafo sintético, sin el grafo
común y sin descargar establecimientos de Overpass. Sirve para comprobar que el
programa funciona de punta a punta después de un cambio.

Acepta los mismos argumentos que main.py, que se agregan a una corrida chica:

    python -X utf8 tests\\humo_main_sintetico.py
    python -X utf8 tests\\humo_main_sintetico.py --aptitud heredada --decodificacion heredada

La mejor solución queda en resultados/mejor_solucion_seed3.json (carpeta no versionada).
"""
import os
import sys
import tempfile
sys.path.insert(0, os.getcwd())

import osmnx as ox

from tests.grafo_sintetico import construir
from src.config import CONFIG
import src.demanda as demanda

s = construir()
ruta = os.path.join(tempfile.mkdtemp(), "grafo_sintetico.graphml")
ox.save_graphml(s['G'], ruta)
CONFIG['GRAFO_ZONA_PATH'] = ruta
CONFIG['POIS_PATH'] = None                              # no guardar los inventados
demanda.descargar_pois = lambda limite: s['pois']      # establecimientos inventados, sin red

import main  # noqa: E402

sys.argv = ['main.py', '--population', '8', '--generations', '4', '--seed', '3'] + sys.argv[1:]
main.main()
