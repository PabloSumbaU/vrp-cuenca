"""
main.py
========
Programa principal: demanda -> compactación -> VRPSystem -> población inicial ->
bucle genético -> cobertura, reportes en consola, JSON de la solución y reporte HTML
(y, con --export, mapas y capas GIS). La verificación de accesibilidad es opcional
(--check-accesibilidad).

Toda la configuración se pasa por argumentos de línea de comandos (H14: el código
heredado la pedía por consola). Uso y argumentos: README.md; algoritmo:
docs/04_algoritmo.md.
"""

import argparse
import random
import time
import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import osmnx as ox

from src.config import CONFIG
from src.accesibilidad import verificar_accesibilidad
from src.pipeline_demanda import calcular_demanda
from src.demanda import calcular_demanda_poblacion, cargar_pois
from src.compactacion import (compactar, compactar_esquinas, dividir_demandas_grandes,
                              validar_cobertura)
from src.vrp_problem import VRPSystem
# Versión numba validada como idéntica al original (tests/test_cw_numba.py).
# El original sigue en src/clarke_wright.py como referencia de validación.
from src.clarke_wright_numba import generate_cw_chromosome_numba as generate_cw_chromosome
from src.operators_genetic import (
    repair_chromosome, evaluate_chromosome, create_individual,
    create_nearest_neighbor_individual, greedy_subtour_crossover,
    mutate, smart_inversion_mutation,
)
from src.split import contar_eventos
from src.costos import (desglose, imprimir_desglose, costo_variable_km,
                        costo_tripulacion_jornada, emisiones_kg_km)
from src.metrics import print_detailed_solution_analysis, print_detailed_trips_table
from src.exporters import (
    export_routes_to_html, export_routes_to_json,
    save_solution_to_gpkg, export_full_network,
)


def parse_args():
    parser = argparse.ArgumentParser(description="Optimización de rutas VRP -- EMAC Cuenca")
    parser.add_argument("--population", type=int, default=CONFIG['POPULATION_SIZE'])
    parser.add_argument("--generations", type=int, default=CONFIG['GENERATIONS'])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--check-accesibilidad", action="store_true",
                         help="Verificar accesibilidad de clientes (opcional: recorte.py ya garantiza "
                              "ida y vuelta al conservar solo la componente fuertemente conexa)")
    parser.add_argument("--demanda", choices=["poblacion", "heredada"], default="poblacion",
                         help="'poblacion': modelo por población (docs/02_demanda.md). 'heredada': reparto "
                              "del programa anterior, con su compactación, para comparar")
    parser.add_argument("--ubicacion", choices=["esquinas", "puntos"], default="esquinas",
                         help="'esquinas': la basura de cada calle se reparte entre sus dos "
                              "esquinas. 'puntos': en los nodos de OSM, con la compactación "
                              "por puntos (docs/02_demanda.md, docs/03_compactacion.md)")
    parser.add_argument("--no-domiciliaria", choices=["fuentes", "heredada"], default="fuentes",
                         help="'fuentes': sin grandes generadores (servicio aparte de la EMAC) y "
                              "tasas con fuente. 'heredada': tasas heredadas con mercados y "
                              "centros educativos (docs/02_demanda.md)")
    parser.add_argument("--reparto", choices=["modelo", "equitativo"], default="modelo",
                         help="Con --ubicacion esquinas: 'modelo' (basura de las calles y locales de "
                              "cada esquina) o 'equitativo' (la basura de cada parroquia, en partes "
                              "iguales entre sus esquinas; docs/02_demanda.md, sección 7)")
    parser.add_argument("--fusion-m", type=float, default=80.0,
                         help="Con --ubicacion esquinas: distancia máxima (m) para unir dos esquinas "
                              "de la misma calle en una sola parada; 0 = cada esquina es un cliente")
    parser.add_argument("--actualizar-pois", action="store_true",
                         help="Volver a descargar los establecimientos de OSM (por defecto se "
                              "leen de CONFIG['POIS_PATH'] si existe)")
    parser.add_argument("--dias-acumulados", type=float, default=1.0,
                         help="Días de generación que se recogen en una visita (solo modelo por población)")
    parser.add_argument("--aptitud", choices=["costo", "heredada"], default=CONFIG['APTITUD'],
                         help="'costo': USD de la operación (docs/05_costos.md). 'heredada': km + "
                              "penalizaciones del programa anterior, para comparar")
    parser.add_argument("--decodificacion", choices=["split", "heredada"],
                         default=CONFIG['DECODIFICACION'],
                         help="'split': corte óptimo en camiones (docs/04_algoritmo.md). 'heredada': llenar "
                              "el camión mientras quepa, para comparar")
    parser.add_argument("--reparar", choices=["si", "no"],
                         default="si" if CONFIG['REPARAR'] else "no",
                         help="Aplicar la reparación ('recoger al pasar') antes de evaluar")
    parser.add_argument("--export", action="store_true",
                         help="Generar mapas HTML y capas GIS al final (más lento, opcional)")
    parser.add_argument("--sin-reporte", action="store_true",
                         help="No generar el reporte HTML de resultados (mapa de rutas, "
                              "resumen y modelo; src/reporte_rutas.py)")
    args = parser.parse_args()
    if args.reparto == "equitativo" and (args.ubicacion != "esquinas" or args.demanda == "heredada"):
        parser.error("--reparto equitativo requiere --ubicacion esquinas y --demanda poblacion")
    return args


def preparar_instancia(args, marcar=lambda nombre: None):
    """Demanda y compactación, según los argumentos de la corrida.

    Devuelve (G, clientes, demandas_kg, mapa_compactacion, stats_demanda). La usa
    también src/reporte_rutas.py para reconstruir la instancia de una corrida
    guardada en resultados/ y dibujar sus rutas.
    """
    print("\n[2/5] Calculando demanda...")
    if args.demanda == "heredada":
        G, dict_demandas, stats_demanda = calcular_demanda(
            grafo_zona_path=CONFIG['GRAFO_ZONA_PATH'],
            polygon_path=CONFIG['POLIGONO_ZONA_PATH'],
            total_basura_ton=CONFIG['MAX_BASURA_SUBGRAFO'],
        )
    else:
        import geopandas as gpd
        G = ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])
        limite = gpd.read_file(CONFIG['POLIGONO_ZONA_PATH'])
        pois = cargar_pois(limite, CONFIG.get('POIS_PATH'), actualizar=args.actualizar_pois)
        dict_demandas, stats_demanda = calcular_demanda_poblacion(
            G, limite, pois=pois, dias_acumulados=args.dias_acumulados,
            no_domiciliaria=args.no_domiciliaria, ubicacion=args.ubicacion,
            reparto=args.reparto)

    marcar("demanda (incluye descarga de POIs)")
    print("\n[3/5] Compactando...")
    if args.demanda == "heredada":
        # Reproduce la compactación del programa anterior (v2).
        clientes_finales, dict_demandas, mapa_compactacion = compactar(
            G, dict_demandas, exigir_destino_cliente=False, devolver_mapa=True)
    elif args.ubicacion == "esquinas":
        clientes_finales, dict_demandas, mapa_compactacion = compactar_esquinas(
            G, dict_demandas, stats_demanda['mapa_punto'], umbral_lateral_m=args.fusion_m)
        clientes_finales, dict_demandas = dividir_demandas_grandes(
            G, clientes_finales, dict_demandas, CONFIG['MAX_CAPACITY'] * 1000)
    else:
        clientes_finales, dict_demandas, mapa_compactacion = compactar(
            G, dict_demandas, devolver_mapa=True)
        clientes_finales, dict_demandas = dividir_demandas_grandes(
            G, clientes_finales, dict_demandas, CONFIG['MAX_CAPACITY'] * 1000)
    marcar("compactación")
    return G, clientes_finales, dict_demandas, mapa_compactacion, stats_demanda


def guardar_checkpoint(ruta, gen, fitness, rutas, args, desglose_costo=None, historial=None,
                       minutos=None):
    """Guarda la mejor solución hasta el momento (corrección H13: sin puntos de control).

    Guarda también los argumentos de la corrida, para que src/reporte_rutas.py pueda
    reconstruir la misma instancia, y el historial de la mejor aptitud por generación.
    """
    import json
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({'generacion': gen, 'fitness': fitness, 'aptitud': args.aptitud,
                   'camiones': len(rutas), 'desglose': desglose_costo,
                   'semilla': args.seed, 'poblacion': args.population,
                   'generaciones': args.generations,
                   'decodificacion': args.decodificacion, 'reparar': args.reparar,
                   'demanda': args.demanda, 'ubicacion': args.ubicacion,
                   'reparto': args.reparto, 'fusion_m': args.fusion_m,
                   'dias_acumulados': args.dias_acumulados,
                   'no_domiciliaria': args.no_domiciliaria,
                   'minutos': minutos, 'historial': historial or [],
                   'rutas': [[str(n) for n in r] for r in rutas]},
                  f, ensure_ascii=False)
    os.replace(tmp, ruta)


def main():
    # Corrección H13: la consola de Windows usa cp1252 al redirigir la salida a un
    # archivo, y el reporte final fallaba con UnicodeEncodeError.
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    args = parse_args()
    CONFIG['APTITUD'] = args.aptitud
    CONFIG['DECODIFICACION'] = args.decodificacion
    CONFIG['REPARAR'] = args.reparar == "si"
    random.seed(args.seed)
    import numpy as np
    np.random.seed(args.seed)    # corrección H13: una sola semilla para todo el programa
    t0 = time.time()

    # Cronómetro por etapa: t0 corre desde el inicio del programa, así que el tiempo
    # 'transcurrido' del bucle incluye TODO el preprocesamiento, no solo la población.
    t_etapa = [time.time()]

    def marcar(nombre):
        ahora = time.time()
        print(f"  [tiempo] {nombre}: {(ahora - t_etapa[0]) / 60:.1f} min")
        t_etapa[0] = ahora

    print("=" * 70)
    print("OPTIMIZACIÓN DE RUTAS VRP -- ZONA URBANA DE CUENCA")
    print("=" * 70)

    # Accesibilidad. No se corre por defecto: recorte.py conserva solo la
    # componente fuertemente conexa, así que todo cliente tiene ida y vuelta por
    # construcción (verificado: 0 excluidos de 10,586). Queda como chequeo opcional.
    if args.check_accesibilidad:
        print("\n[1/5] Verificando accesibilidad...")
        G = ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])
        G, excluidos = verificar_accesibilidad(G)
        if excluidos:
            # El grafo con las etiquetas 'no_accesible' se usa solo en esta corrida:
            # se escribe en un archivo temporal y el original no se modifica.
            import tempfile
            ruta_tmp = os.path.join(tempfile.mkdtemp(), "grafo_accesible.graphml")
            ox.save_graphml(G, ruta_tmp)
            CONFIG['GRAFO_ZONA_PATH'] = ruta_tmp

    marcar("accesibilidad")
    G, clientes_finales, dict_demandas, mapa_compactacion, stats_demanda = preparar_instancia(
        args, marcar)

    # Distancias y caminos entre puntos de interés
    print("\n[4/5] Construyendo VRPSystem...")
    garage = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
    relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
    vrp = VRPSystem(G, clientes_finales, dict_demandas, garage, relleno)

    marcar("VRPSystem (matriz scipy)")
    print(f"\n[5/5] Optimizando {len(vrp.customers)} clientes "
          f"(población={args.population}, generaciones={args.generations})...")

    # Población inicial mixta (proporciones heredadas, ahora en config.py)
    cw_count = min(CONFIG['CW_INDIVIDUALS'], args.population)
    nn_count = int(args.population * CONFIG['NN_FRACTION'])
    random_count = max(0, args.population - nn_count - cw_count)
    # Corrección H6: élite y grupo de padres proporcionales a la población. Con
    # población 60 reproducen los valores fijos heredados (10 y 30).
    n_elite = max(1, round(CONFIG['ELITE_FRACTION'] * args.population))
    n_padres = max(2, round(CONFIG['PARENT_POOL_FRACTION'] * args.population))
    print(f"  Parámetros: élite {n_elite}, padres entre los {n_padres} mejores, "
          f"probabilidad de mutación {CONFIG['MUTATION_PROBABILITY']}, "
          f"población inicial {cw_count} C&W + {nn_count} vecino más cercano + "
          f"{random_count} al azar, flota máxima {CONFIG['MAX_TRUCKS']}, "
          f"capacidad {CONFIG['MAX_CAPACITY']} t")
    if args.aptitud == 'costo':
        print(f"  Aptitud: costo en USD -- {costo_variable_km():.3f} USD/km "
              f"(diésel + mantenimiento), {costo_tripulacion_jornada():.2f} USD por camión "
              f"(tripulación), {emisiones_kg_km():.2f} kg CO2/km")
    else:
        print("  Aptitud: heredada (km + penalizaciones), para comparar con el programa anterior")
    print(f"  Decodificación: {args.decodificacion} | reparación: {args.reparar}")

    pop = []
    print("  -> Generando semillas de élite con Clarke & Wright...")
    if cw_count:
        pop.append(generate_cw_chromosome(vrp, CONFIG['MAX_CAPACITY'], randomness=0.0))
    for _ in range(cw_count - 1):
        pop.append(generate_cw_chromosome(vrp, CONFIG['MAX_CAPACITY'],
                                          randomness=CONFIG['CW_RANDOMNESS']))
    for _ in range(nn_count):
        pop.append(create_nearest_neighbor_individual(vrp, randomness=CONFIG['NN_RANDOMNESS']))
    for _ in range(random_count):
        pop.append(create_individual(vrp.customers))

    marcar("población inicial")
    best_fitness = float('inf')
    best_sol = []
    best_info = {'km': 0.0, 'eventos': 0, 'camiones': 0}
    unidad = "USD" if args.aptitud == 'costo' else "pts"
    sufijo = "_equitativo" if args.reparto == "equitativo" else ""
    ruta_checkpoint = os.path.join("resultados", f"mejor_solucion{sufijo}_seed{args.seed}.json")

    def eventos_mejor():
        # Con el split y la aptitud en costo, la evaluación no cuenta los eventos
        # (es lo más caro); se cuentan solo para la mejor solución, al reportarla.
        if best_info['eventos'] is None:
            best_info['eventos'] = contar_eventos(best_sol, vrp)
        return best_info['eventos']

    def desglose_mejor():
        return desglose(best_info['km'], best_info['camiones'], eventos_mejor())

    # Mejor solución al final de cada generación: [gen, aptitud, camiones, km].
    historial = []

    for gen in range(args.generations):
        scored = []
        for ind in pop:
            repaired = repair_chromosome(ind, vrp) if CONFIG['REPARAR'] else ind
            fitness, routes, info = evaluate_chromosome(repaired, vrp, con_desglose=True)
            scored.append((fitness, repaired, routes))
            if fitness < best_fitness:
                best_fitness = fitness
                best_sol = routes
                best_info = info

        scored.sort(key=lambda x: x[0])
        historial.append([gen, round(best_fitness, 2), best_info['camiones'], round(best_info['km'], 2)])
        elite = [s[1] for s in scored[:n_elite]]
        new_pop = elite[:]

        while len(new_pop) < args.population:
            p1 = random.choice(scored[:n_padres])[1]
            p2 = random.choice(scored[:n_padres])[1]
            child = greedy_subtour_crossover(vrp, p1, p2,
                                             k_neighbors=CONFIG['CROSSOVER_K_NEIGHBORS'])
            if random.random() < CONFIG['MUTATION_PROBABILITY']:
                child = (mutate(vrp, child) if random.random() < 0.5
                         else smart_inversion_mutation(vrp, child))
            new_pop.append(child)
        pop = new_pop

        if (gen + 1) % CONFIG['CHECKPOINT_EVERY'] == 0 or gen == args.generations - 1:
            guardar_checkpoint(ruta_checkpoint, gen, best_fitness, best_sol, args,
                               desglose_mejor(), historial, (time.time() - t0) / 60)

        if gen % 10 == 0 or gen == args.generations - 1:
            elapsed_min = (time.time() - t0) / 60
            print(f"  Gen {gen:4d} | Aptitud: {best_fitness:,.2f} {unidad} | "
                  f"Camiones: {best_info['camiones']} | Km: {best_info['km']:,.1f} | "
                  f"Eventos: {eventos_mejor()} | Transcurrido: {elapsed_min:.1f} min")

    # Reportes finales
    print("\n" + "=" * 60)
    print(f"RESULTADOS FINALES (Aptitud {args.aptitud}: {best_fitness:,.2f} {unidad})")
    print("=" * 60)
    completa, faltantes = validar_cobertura(best_sol, mapa_compactacion, G)
    print(f"  Cobertura: {'COMPLETA' if completa else f'FALTAN {len(faltantes)} puntos'} "
          f"({len(mapa_compactacion)} puntos originales) | camiones: {len(best_sol)} "
          f"de {CONFIG['MAX_TRUCKS']} disponibles"
          + (" -- EXCEDE LA FLOTA" if len(best_sol) > CONFIG['MAX_TRUCKS'] else ""))
    print(f"  Mejor solución guardada en {ruta_checkpoint}")
    # El costo se reporta en ambos modos, para poder comparar soluciones.
    imprimir_desglose(desglose_mejor(), titulo="COSTO DE LA OPERACIÓN (mejor solución)")
    print_detailed_solution_analysis(vrp, best_sol, title="SOLUCIÓN OPTIMIZADA FINAL")
    print_detailed_trips_table(vrp, best_sol)

    # Exportación -- opcional, se omite por defecto porque es costosa
    if args.export:
        print("\nExportando mapas y capas GIS...")
        try:
            export_routes_to_html(vrp, best_sol, filename="rutas_optimizadas.html")
            export_routes_to_json(vrp, best_sol, filename="rutas_optimizadas.json")
            save_solution_to_gpkg(vrp, best_sol, layer_name="rutas_optimizadas", export_trajectory=True)
            export_full_network(vrp, filename="solucion_gis.gpkg")
        except Exception as e:
            print(f"[ERROR] Exportación: {e}")
            import traceback
            traceback.print_exc()

    if not args.sin_reporte:
        try:
            import json
            from src.reporte_rutas import generar as generar_reporte
            with open(ruta_checkpoint, encoding="utf-8") as f:
                corrida = json.load(f)
            corrida['minutos'] = (time.time() - t0) / 60
            corrida['cobertura'] = {'completa': completa, 'faltantes': len(faltantes),
                                    'puntos': len(mapa_compactacion)}
            html = ruta_checkpoint.replace("mejor_solucion", "reporte_rutas").replace(".json", ".html")
            generar_reporte(vrp, best_sol, corrida, html)
        except Exception as e:
            print(f"[ERROR] Reporte HTML: {e}")
            import traceback
            traceback.print_exc()

    tiempo_total_min = (time.time() - t0) / 60
    print(f"\nPROCESO FINALIZADO en {tiempo_total_min:.1f} minutos "
          f"({tiempo_total_min/60:.2f} horas).")


if __name__ == "__main__":
    main()