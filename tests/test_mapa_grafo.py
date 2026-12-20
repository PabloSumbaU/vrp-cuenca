"""
tests/test_mapa_grafo.py
========================
Validación, sin conexión, de las capas del grafo del mapa de la portada
(src/mapa_grafo.py y la pestaña Mapa de src/pagina_semana.py), sobre el grafo
sintético.

  1. Calles: cada tramo una vez (sin el sentido contrario), separadas en doble
     sentido y un sentido, y empiezan en un nodo del grafo.
  2. Nodos: todos los nodos, cada uno en su clase (src/esquinas.construir_red).
  3. Paradas: las mismas que arma main.py por zona (demanda de un día, filtro por
     zona y fusión); no se pierde basura ni nodos atendidos.
  4. grafo_mapa.js: se escribe con su clave y se rehace si cambia el reparto.
  5. Portada: las casillas de las capas si existe grafo_mapa.js; un aviso si no.

    python -X utf8 tests\\test_mapa_grafo.py
"""
import json
import os
import sys
import tempfile
sys.path.insert(0, os.getcwd())

from tests.grafo_sintetico import construir
from src.config import CONFIG
from src.compactacion import compactar_esquinas
from src.demanda import calcular_demanda
from src.esquinas import construir_red
from src.reporte_rutas import _decodificar
from src.zonas import cargar_zonas, asignar_zonas, filtrar_zona
from src import mapa_grafo as mg

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" — {detalle}" if detalle and not cond else ""))


S = construir()
G, limite = S['G'], S['limite']
Z = cargar_zonas()

print("\n1. Calles")
cal = mg.calles(G)
tramos = {frozenset((u, v)) for u, v in G.edges() if u != v}
check("cada tramo una sola vez", len(cal['doble']) + len(cal['un_sentido']) == len(tramos),
      f"{len(cal['doble'])} + {len(cal['un_sentido'])} != {len(tramos)}")
un = sum(1 for k in tramos if len(k) == 2 and not all(G.has_edge(a, b) for a in k for b in k if a != b))
check("un sentido = tramos sin la arista contraria", len(cal['un_sentido']) == un, f"{len(cal['un_sentido'])} != {un}")
xy = {(round(d['x'], 5), round(d['y'], 5)) for _, d in G.nodes(data=True)}
ini = [tuple(round(c, 5) for c in _decodificar(c)[0]) for c in cal['doble'][:200]]
check("las calles empiezan en un nodo del grafo", all(p in xy for p in ini))

print("\n2. Nodos")
clase = construir_red(G)['clase']
nod = mg.nodos(G, clase)
check("todos los nodos, una vez", sum(len(v) // 2 for v in nod.values()) == G.number_of_nodes())
check("clases de construir_red (esquinas, fin de calle, garaje, relleno…)",
      {'esquina', 'estacion', 'relleno'} <= set(nod) and len(nod['estacion']) == 2)

print("\n3. Paradas")
lista, fus = mg.paradas(G, Z, reparto='zona', limite=limite)
dem, st = calcular_demanda(G, limite, dias_acumulados=1.0, reparto='zona', zonas=Z, verbose=False)
zona_de, _ = asignar_zonas(G, Z, guardar=False)
n_par, n_esq, n_pun = 0, 0, 0
for z in sorted(int(x) for x in Z['zona']):
    esq, mapa = filtrar_zona(dem, st['mapa_punto'], zona_de, z)
    if esq:
        cl, _, _ = compactar_esquinas(G, esq, mapa, verbose=False)
        n_par += len(cl); n_esq += len(esq); n_pun += len(mapa)
check("mismas paradas que main.py por zona", len(lista) == n_par, f"{len(lista)} != {n_par}")
check("la basura de un día se conserva", abs(sum(p[3] for p in lista) - sum(dem.values())) <= 0.05 * len(lista) + 1e-6,   # redondeo a 0.1 kg
      f"{sum(p[3] for p in lista):.1f} vs {sum(dem.values()):.1f}")
check("cada esquina con basura cuenta en una parada", sum(p[4] for p in lista) == n_esq)
check("cada nodo cliente atendido cuenta una vez", sum(p[5] for p in lista) == n_pun)
check("una línea por esquina fusionada", len(fus) == n_esq - n_par, f"{len(fus)} != {n_esq - n_par}")
check("zonas de 1 a 8 en las paradas", {p[2] for p in lista} <= set(range(1, 9)))

print("\n4. grafo_mapa.js")
tmp = tempfile.mkdtemp()
ruta_g = os.path.join(tmp, "grafo.graphml")
import osmnx as ox
ox.save_graphml(G, ruta_g)
CONFIG['GRAFO_ZONA_PATH'] = ruta_g
check("sin archivo no está vigente", not mg.vigente(tmp, 'zona'))
ruta, d = mg.escribir(tmp, G, Z, 'zona', limite=limite)
txt = open(ruta, encoding="utf-8").read()
check("archivo con clave y datos", txt.startswith("window.GRAFO_CLAVE = ") and "\nwindow.GRAFO = " in txt)
datos = json.loads(txt.split("\nwindow.GRAFO = ", 1)[1].rstrip().rstrip(";"))
check("datos completos", datos['grafo']['nodos'] == G.number_of_nodes() and len(datos['paradas']) == len(lista)
      and datos['reparto'] == 'zona' and datos['fusion_m'] == mg.FUSION_M)
check("vigente con el mismo grafo y reparto", mg.vigente(tmp, 'zona'))
check("se rehace si cambia el reparto", not mg.vigente(tmp, 'parroquia'))

print("\n5. Portada")
from src import pagina_semana as ps
check("casillas de las 4 capas con grafo_mapa.js",
      all(f'data-capa="{k}"' in ps._html_capas_grafo(tmp) for k in ('calles', 'nodos', 'paradas', 'fusiones'))
      and ps._archivo_grafo(tmp) == mg.ARCHIVO)
vacia = tempfile.mkdtemp()
check("aviso sin grafo_mapa.js", 'data-capa' not in ps._html_capas_grafo(vacia)
      and "grafo_urbano_cuenca.graphml" in ps._html_capas_grafo(vacia) and ps._archivo_grafo(vacia) is None)
check("el guion de la página carga el archivo y arma las capas",
      "D.grafo" in ps._GUION and "construir[k]" in ps._GUION and "createPane" in ps._GUION)

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
