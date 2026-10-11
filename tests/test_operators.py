# tests/test_operadores.py (temporal, no toca producción)
import sys
sys.path.append(".")
from src.config import CONFIG
from src.pipeline_demanda import calcular_demanda
from src.compactacion import compactar
from src.vrp_problem import VRPSystem
from src.clarke_wright import generate_cw_chromosome
from src.operators_genetic import (
    create_nearest_neighbor_individual, evaluate_chromosome, repair_chromosome
)

G, dict_demandas, stats = calcular_demanda(
    grafo_zona_path=CONFIG['GRAFO_ZONA_PATH'],
    polygon_path=CONFIG['POLIGONO_ZONA_PATH'],
    total_basura_ton=CONFIG['MAX_BASURA_SUBGRAFO'],
)
clientes_finales, dict_demandas = compactar(G, dict_demandas)
garage = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
vrp = VRPSystem(G, clientes_finales, dict_demandas, garage, relleno)


ind_cw = generate_cw_chromosome(vrp, CONFIG['MAX_CAPACITY'])
ind_cw_reparado = repair_chromosome(ind_cw, vrp)          # <- el paso que faltaba
fitness_cw, rutas_cw = evaluate_chromosome(ind_cw_reparado, vrp)
print(f"Clarke & Wright -> fitness: {fitness_cw:.2f} | camiones: {len(rutas_cw)}")

ind_nn = create_nearest_neighbor_individual(vrp, randomness=0.2)
ind_nn_reparado = repair_chromosome(ind_nn, vrp)           # <- el paso que faltaba
fitness_nn, rutas_nn = evaluate_chromosome(ind_nn_reparado, vrp)
print(f"Nearest Neighbor -> fitness: {fitness_nn:.2f} | camiones: {len(rutas_nn)}")