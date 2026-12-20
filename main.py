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
from src.escenario import cambios, texto_cambios, usar_archivo
from src.accesibilidad import verificar_accesibilidad
from src.demanda import calcular_demanda
from src.compactacion import compactar_esquinas, dividir_demandas_grandes, validar_cobertura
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
from src.evaluador import Evaluador
from src.operators_genetic import cruce_pos, mutar_pos, inversion_pos
from src.simulacion import resumen_horas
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
    parser.add_argument("--fusion-m", type=float, default=80.0,
                         help="Distancia máxima (m) para unir dos esquinas de la misma calle en "
                              "una sola parada; 0 = cada esquina es un cliente")
    parser.add_argument("--zona", type=int, default=None,
                         help="Zona de recolección de la EMAC (1 a 8; docs/propuesta_zonas.md). "
                              "Sin --zona se resuelve la ciudad entera")
    parser.add_argument("--dia", choices=["primero", "otro"], default="primero",
                         help="Con --zona: 'primero' de la semana (3 días acumulados) u 'otro' (2)")
    parser.add_argument("--reparto", choices=["zona", "parroquia"], default=CONFIG['REPARTO'],
                         help="Reparto de la basura: 'zona' (habitantes de la zona por área, "
                              "decisión D11) o 'parroquia' (el anterior). docs/02_demanda.md")
    parser.add_argument("--dias-acumulados", type=float, default=None,
                         help="Días de basura que recoge cada visita (docs/02_demanda.md). "
                              "Por defecto: 3 o 2 con --zona según --dia; 1 sin --zona")
    parser.add_argument("--reparar", choices=["si", "no"],
                         default="si" if CONFIG['REPARAR'] else "no",
                         help="Aplicar la reparación ('recoger al pasar') antes de evaluar")
    parser.add_argument("--sin-mejora", type=int, default=0,
                         help="Parar si pasan tantas generaciones sin mejorar la mejor solución "
                              "(0 = correr todas las generaciones)")
    parser.add_argument("--inicial", nargs="+", default=None,
                         help="Uno o más planes de rutas de la misma zona: una corrida anterior "
                              "(por ejemplo, su primer día) o las rutas de otro algoritmo en el "
                              "formato común (src/intercambio.py, docs/10_interfaz_resultados.md). "
                              "Cada uno entra como un individuo de la población inicial")
    parser.add_argument("--carpeta", default="resultados",
                         help="Carpeta de los resultados (JSON y reporte HTML)")
    parser.add_argument("--export", action="store_true",
                         help="Generar mapas HTML y capas GIS al final (más lento, opcional)")
    parser.add_argument("--sin-reporte", action="store_true",
                         help="No generar el reporte HTML de resultados (mapa de rutas, "
                              "resumen y modelo; src/reporte_rutas.py)")
    parser.add_argument("--parametros", default=None,
                         help="Archivo JSON de un escenario: otros valores de los parámetros "
                              "de src/config.py (src/escenario.py). Sin él, los de config.py")
    args = parser.parse_args()
    completar_args(args)
    return args


def completar_args(args):
    """Valores que dependen de otros argumentos (también para reporte_rutas)."""
    from src.zonas import dias_acumulados
    if getattr(args, 'zona', None) is None:
        args.zona = None
        if getattr(args, 'dias_acumulados', None) is None:
            args.dias_acumulados = 1.0
    elif getattr(args, 'dias_acumulados', None) is None:
        args.dias_acumulados = dias_acumulados(args.dia)
    if not hasattr(args, 'dia'):
        args.dia = None
    if getattr(args, 'reparto', None) is None:
        args.reparto = CONFIG['REPARTO']


def individuo_inicial(ruta_json, clientes, mapa=None):
    """Recorrido gigante con las paradas de un plan de rutas, en su orden.

    El plan puede ser una corrida de main.py, un archivo del formato común o las
    secuencias del script de C&W (src/intercambio.leer). Las rutas se leen una tras
    otra; cada nodo que no es cliente se lleva a su parada con el mapa de compactación
    (otro grupo agrupa las esquinas a su manera), y los clientes que faltan van al
    final. El split vuelve a cortar el recorrido en rutas con la basura de esta
    instancia. Devuelve (individuo, info) (src/intercambio.traducir).
    """
    from src.intercambio import leer, traducir
    return traducir(leer(ruta_json)['rutas'], clientes, mapa)


def nombre_corrida(args):
    """Nombre base del JSON de resultados de la corrida."""
    if args.zona is None:
        return f"mejor_solucion_seed{args.seed}"
    return f"zona{args.zona}_{args.dia}_seed{args.seed}"


def preparar_instancia(args, marcar=lambda nombre: None):
    """Demanda y compactación, según los argumentos de la corrida.

    Devuelve (G, clientes, demandas_kg, mapa_compactacion, stats_demanda). La usa
    también src/reporte_rutas.py para reconstruir la instancia de una corrida
    guardada en resultados/ y dibujar sus rutas.
    """
    import geopandas as gpd
    print("\n[2/5] Calculando demanda...")
    G = ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])
    limite = gpd.read_file(CONFIG['POLIGONO_ZONA_PATH'])
    reparto = getattr(args, 'reparto', None) or CONFIG['REPARTO']
    Z = None
    if reparto == 'zona' or getattr(args, 'zona', None) is not None:
        from src.zonas import cargar_zonas
        Z = cargar_zonas()
    dict_demandas, stats_demanda = calcular_demanda(G, limite, dias_acumulados=args.dias_acumulados,
                                                    reparto=reparto, zonas=Z)
    mapa_punto = stats_demanda['mapa_punto']
    if getattr(args, 'zona', None) is not None:
        from src.zonas import asignar_zonas, filtrar_zona, info_zona
        zona_de, n_fuera = asignar_zonas(G, Z)
        dict_demandas, mapa_punto = filtrar_zona(dict_demandas, mapa_punto, zona_de, args.zona)
        if not dict_demandas:
            raise RuntimeError(f"La zona {args.zona} no tiene esquinas con basura.")
        iz = info_zona(Z, args.zona)
        stats_demanda['zona'] = dict(iz, esquinas=len(dict_demandas),
                                     kg=sum(dict_demandas.values()), nodos_fuera_de_zonas=n_fuera)
        print(f"  Zona {args.zona} ({iz['dias']}, {iz['hora_inicio']:02d}-{iz['hora_fin']:02d} h, "
              f"día {args.dia}): {len(dict_demandas):,} esquinas, "
              f"{sum(dict_demandas.values()) / 1000:,.2f} t ({args.dias_acumulados:g} días acumulados). "
              f"Nodos fuera de toda zona, asignados a la más cercana: {n_fuera:,}")
    marcar("demanda")

    print("\n[3/5] Compactando...")
    clientes_finales, dict_demandas, mapa_compactacion = compactar_esquinas(
        G, dict_demandas, mapa_punto, umbral_lateral_m=args.fusion_m)
    clientes_finales, dict_demandas = dividir_demandas_grandes(
        G, clientes_finales, dict_demandas, CONFIG['MAX_CAPACITY'] * 1000)
    marcar("compactación")
    return G, clientes_finales, dict_demandas, mapa_compactacion, stats_demanda


def guardar_checkpoint(ruta, gen, fitness, rutas, args, desglose_costo=None, historial=None,
                       minutos=None, toneladas=None, horas=None):
    """Guarda la mejor solución hasta el momento (corrección H13: sin puntos de control).

    Guarda también los argumentos de la corrida, para que src/reporte_rutas.py pueda
    reconstruir la misma instancia, y el historial de la mejor aptitud por generación.
    """
    import json
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({'generacion': gen, 'fitness': fitness,
                   'camiones': len(rutas), 'desglose': desglose_costo,
                   'semilla': args.seed, 'poblacion': args.population,
                   'generaciones': args.generations, 'reparar': args.reparar,
                   'sin_mejora': getattr(args, 'sin_mejora', 0),
                   'fusion_m': args.fusion_m, 'dias_acumulados': args.dias_acumulados,
                   'zona': args.zona, 'dia': args.dia if args.zona is not None else None,
                   'reparto': args.reparto, 'toneladas': toneladas, 'horas': horas,
                   'max_viajes_por_ruta': CONFIG['MAX_VIAJES_POR_RUTA'],
                   # Parámetros que difieren de src/config.py (escenario; {} = por defecto).
                   'parametros': cambios(CONFIG),
                   'inicial': (", ".join(os.path.basename(x) for x in args.inicial)
                               if getattr(args, 'inicial', None) else None),
                   # Cada plan inicial evaluado en la generación 0 (Hito 12).
                   'iniciales': getattr(args, 'iniciales_evaluados', None),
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
    if args.parametros:
        # Escenario (Hito 11). También queda en VRP_PARAMETROS para reporte_rutas.
        cambiados = usar_archivo(CONFIG, args.parametros)
        print(f"[escenario] {args.parametros}: "
              f"{texto_cambios(cambiados) if cambiados else 'sin cambios'}")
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
    print(f"  Aptitud: costo en USD -- {costo_variable_km():.3f} USD/km "
          f"(diésel + mantenimiento), {costo_tripulacion_jornada():.2f} USD por camión "
          f"(tripulación), {emisiones_kg_km():.2f} kg CO2/km | reparación: {args.reparar}")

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
    iniciales = []      # (archivo, posición en la población, info de la traducción)
    if getattr(args, 'inicial', None):
        # Arranque en caliente y planes de otros algoritmos: cada uno reemplaza a un
        # individuo del final de la población (aleatorios, si los hay).
        from src.intercambio import texto_info
        if len(args.inicial) > len(pop) - 1:
            raise SystemExit(f"--inicial: {len(args.inicial)} planes no caben en una población de {len(pop)}.")
        for k, archivo in enumerate(args.inicial, start=1):
            ind, info = individuo_inicial(archivo, vrp.customers, mapa_compactacion)
            pop[-k] = ind
            iniciales.append((archivo, len(pop) - k, info))
            print(f"  -> Plan inicial {os.path.basename(archivo)}: {texto_info(info, vrp.customers)}")

    marcar("población inicial")
    best_fitness = float('inf')
    best_sol = []
    best_info = {'km': 0.0, 'eventos': 0, 'camiones': 0}
    ruta_checkpoint = os.path.join(args.carpeta, nombre_corrida(args) + ".json")

    def eventos_mejor():
        # La evaluación no cuenta los eventos de deadheading (es lo más caro); se
        # cuentan solo para la mejor solución, al reportarla.
        if best_info['eventos'] is None:
            best_info['eventos'] = contar_eventos(best_sol, vrp)
        return best_info['eventos']

    def desglose_mejor():
        return desglose(best_info['km'], best_info['camiones'], eventos_mejor())

    # Mejor solución al final de cada generación: [gen, aptitud, camiones, km].
    historial = []
    ultima_mejora = 0

    # Hito 9: los cromosomas son arreglos de posiciones y la evaluación usa caché
    # (src/evaluador.py). Mismas soluciones que repair_chromosome + evaluate_chromosome.
    ev = Evaluador(vrp, reparar=CONFIG['REPARAR'])
    pop = [ev.a_posiciones(ind) for ind in pop]
    args.iniciales_evaluados = []
    for archivo, pos, info in iniciales:
        # Costo de cada plan inicial en este modelo: su orden, reparado y cortado por el split.
        r = ev.evaluar(pop[pos])
        args.iniciales_evaluados.append({'archivo': os.path.basename(archivo), 'aptitud': round(r[0], 2),
                                         'camiones': r[3], 'km': round(r[2], 2), **info})
        print(f"  -> {os.path.basename(archivo)} en este modelo: {r[3]} rutas, {r[2]:,.1f} km, {r[0]:,.2f} USD")
    for gen in range(args.generations):
        ev.nueva_generacion()
        scored = []
        for ind in pop:
            r = ev.evaluar(ind)
            fitness = r[0]
            scored.append((fitness, r[1]))
            if fitness < best_fitness:
                if fitness < best_fitness - 1e-9:
                    ultima_mejora = gen
                best_fitness = fitness
                best_sol = ev.rutas(r)
                best_info = {'km': r[2], 'eventos': None, 'camiones': r[3]}

        scored.sort(key=lambda x: x[0])
        historial.append([gen, round(best_fitness, 2), best_info['camiones'], round(best_info['km'], 2)])
        elite = [s[1] for s in scored[:n_elite]]
        new_pop = elite[:]

        while len(new_pop) < args.population:
            p1 = random.choice(scored[:n_padres])[1]
            p2 = random.choice(scored[:n_padres])[1]
            child = cruce_pos(vrp, p1, p2, k_neighbors=CONFIG['CROSSOVER_K_NEIGHBORS'])
            if random.random() < CONFIG['MUTATION_PROBABILITY']:
                child = (mutar_pos(vrp, child) if random.random() < 0.5
                         else inversion_pos(vrp, child))
            new_pop.append(child)
        pop = new_pop

        parar = args.sin_mejora > 0 and gen - ultima_mejora >= args.sin_mejora
        if (gen + 1) % CONFIG['CHECKPOINT_EVERY'] == 0 or gen == args.generations - 1 or parar:
            guardar_checkpoint(ruta_checkpoint, gen, best_fitness, best_sol, args,
                               desglose_mejor(), historial, (time.time() - t0) / 60,
                               toneladas=sum(dict_demandas.values()) / 1000,
                               horas=resumen_horas(vrp, best_sol,
                                                   (stats_demanda.get('zona') or {}).get('hora_inicio')))

        if gen % 10 == 0 or gen == args.generations - 1:
            elapsed_min = (time.time() - t0) / 60
            print(f"  Gen {gen:4d} | Aptitud: {best_fitness:,.2f} USD | "
                  f"Camiones: {best_info['camiones']} | Km: {best_info['km']:,.1f} | "
                  f"Eventos: {eventos_mejor()} | Transcurrido: {elapsed_min:.1f} min")
        if parar:
            print(f"  Se detiene en la generación {gen}: {args.sin_mejora} generaciones sin mejorar "
                  f"(última mejora en la {ultima_mejora}).")
            break

    t_ga = time.time() - t_etapa[0]
    print(f"  [tiempo] algoritmo genético: {t_ga:.1f} s ({t_ga / (gen + 1) * 1000:.1f} ms por generación)")
    print(f"  Evaluaciones: {ev.evaluados:,} nuevas, {ev.repetidos:,} tomadas de la caché "
          f"({ev.repetidos / max(1, ev.evaluados + ev.repetidos) * 100:.0f} %)")
    # Reportes finales
    print("\n" + "=" * 60)
    print(f"RESULTADOS FINALES (Aptitud: {best_fitness:,.2f} USD)")
    print("=" * 60)
    completa, faltantes = validar_cobertura(best_sol, mapa_compactacion, G)
    print(f"  Cobertura: {'COMPLETA' if completa else f'FALTAN {len(faltantes)} puntos'} "
          f"({len(mapa_compactacion)} puntos originales) | camiones: {len(best_sol)} "
          f"de {CONFIG['MAX_TRUCKS']} disponibles"
          + (" -- EXCEDE LA FLOTA" if len(best_sol) > CONFIG['MAX_TRUCKS'] else ""))
    print(f"  Mejor solución guardada en {ruta_checkpoint}")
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
            from src.reporte_rutas import nombre_html
            html = nombre_html(ruta_checkpoint)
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