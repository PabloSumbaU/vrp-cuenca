"""
src/evaluar_plan.py
====================
¿Se puede cumplir un plan de rutas si la basura real es otra?

Las rutas se planifican con una demanda supuesta y se ejecutan con la basura que
de verdad hay en cada esquina. Este script toma un plan ya optimizado (un JSON de
resultados/ guardado por main.py) y lo evalúa con otra demanda, sin volver a
optimizar. Uso típico: el plan del reparto equitativo, evaluado con la basura del
modelo (docs/18_demanda_esquinas.md, sección 5).

    python -X utf8 src\\evaluar_plan.py
    python -X utf8 src\\evaluar_plan.py --plan resultados\\mejor_solucion_equitativo_seed42.json --real modelo
    python -X utf8 src\\evaluar_plan.py --plan resultados\\mejor_solucion_seed42.json --real equitativo

Dos evaluaciones, con las mismas reglas de distancia, velocidad y tiempo de
servicio que el reporte de main.py (src/metrics.py):

  1. Plan tal cual: mismas paradas, en el mismo orden y con las mismas descargas
     en el relleno. Cuenta los viajes que con la basura real pasan de la
     capacidad del camión (12 t), y los camiones que pasan de la jornada (8 h).
  2. Operación ajustada: mismas paradas y mismo orden, pero el camión va al
     relleno cuando la siguiente parada ya no le cabe (la regla de descarga del
     programa). Cuenta los viajes extra al relleno, los km extra y los camiones
     que pasan de la jornada, con las horas de más.

El resultado se imprime y se guarda en resultados/evaluacion_<plan>_con_<real>.json.
"""
import argparse
import json
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import CONFIG
from src.costos import desglose
from src.demanda import calcular_demanda_poblacion
from src.compactacion import compactar_esquinas
from src.metrics import calculate_detailed_route_metrics
from src.vrp_problem import VRPSystem


def demanda_de_clientes(G, limite, pois, reparto, fusion_m):
    """{cliente: kg} con la basura en esquinas y la compactación de main.py."""
    dem, st = calcular_demanda_poblacion(G, limite, pois=pois, reparto=reparto, verbose=False)
    _, dc, _ = compactar_esquinas(G, dem, st['mapa_punto'], umbral_lateral_m=fusion_m, verbose=False)
    if max(dc.values()) > CONFIG['MAX_CAPACITY'] * 1000:
        raise RuntimeError("Hay clientes con más basura que la capacidad del camión: este script "
                           "no maneja la entrega dividida.")
    return dc


def _viajes(ruta, relleno):
    """Parte la ruta de un camión en viajes (listas de clientes) en cada visita al relleno."""
    viajes, actual = [], []
    for n in ruta:
        if n == relleno:
            viajes.append(actual)
            actual = []
        else:
            actual.append(n)
    viajes.append(actual)
    return [v for v in viajes if v]


def _ajustar(ruta, relleno, kg, cap_kg):
    """Misma secuencia de paradas; descarga cuando la siguiente no cabe."""
    nueva, carga = [], 0.0
    for n in (x for x in ruta if x != relleno):
        if carga + kg[n] > cap_kg + 1e-9 and carga > 0:
            nueva.append(relleno)
            carga = 0.0
        nueva.append(n)
        carga += kg[n]
    return nueva


def evaluar(G, limite, pois, plan, real='modelo', fusion_m=80.0, verbose=True):
    """Evalúa el plan (dict leído del JSON de main.py) con la demanda `real`."""
    reparto_plan = plan.get('reparto', 'modelo')
    kg_real = demanda_de_clientes(G, limite, pois, real, fusion_m)
    kg_plan = demanda_de_clientes(G, limite, pois, reparto_plan, fusion_m)
    por_str = {str(n): n for n in G.nodes}
    garaje = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
    relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
    rutas = [[por_str[x] for x in r] for r in plan['rutas']]

    clientes_plan = {n for r in rutas for n in r if n != relleno}
    if clientes_plan != set(kg_real):
        faltan, sobran = set(kg_real) - clientes_plan, clientes_plan - set(kg_real)
        raise RuntimeError(f"El plan no tiene los mismos clientes que la demanda real "
                           f"({len(faltan)} faltan, {len(sobran)} sobran). ¿Se corrió main.py con "
                           f"los mismos establecimientos (data/pois_osm.geojson) y la misma --fusion-m?")

    vrp = VRPSystem(G, list(kg_real), kg_real, garaje, relleno)   # deja la demanda real en el grafo
    cap = CONFIG['MAX_CAPACITY'] * 1000
    jornada = CONFIG['MAX_SHIFT_TIME']

    camiones = []
    for k, r in enumerate(rutas, 1):
        viajes = _viajes(r, relleno)
        carga_plan = [sum(kg_plan[n] for n in v) for v in viajes]
        carga_real = [sum(kg_real[n] for n in v) for v in viajes]
        m_tal = calculate_detailed_route_metrics(vrp, r)
        r_aj = _ajustar(r, relleno, kg_real, cap)
        m_aj = calculate_detailed_route_metrics(vrp, r_aj)
        camiones.append(dict(
            camion=k, clientes=len(clientes_plan & set(r)), viajes_plan=len(viajes),
            carga_plan_kg=carga_plan, carga_real_kg=carga_real,
            viajes_sobrecargados=sum(1 for c in carga_real if c > cap + 1e-6),
            exceso_kg=sum(max(0.0, c - cap) for c in carga_real),
            horas_plan_tal_cual=m_tal['total_time'], km_plan=m_tal['total_distance'],
            viajes_ajustado=len(_viajes(r_aj, relleno)), km_ajustado=m_aj['total_distance'],
            horas_ajustado=m_aj['total_time']))

    n = len(camiones)
    km_plan = sum(c['km_plan'] for c in camiones)
    km_aj = sum(c['km_ajustado'] for c in camiones)
    res = dict(
        plan=dict(reparto=reparto_plan, semilla=plan.get('semilla'), camiones=n),
        real=real, capacidad_kg=cap, jornada_h=jornada,
        tal_cual=dict(
            viajes=sum(c['viajes_plan'] for c in camiones),
            viajes_sobrecargados=sum(c['viajes_sobrecargados'] for c in camiones),
            camiones_con_sobrecarga=sum(1 for c in camiones if c['viajes_sobrecargados']),
            exceso_total_kg=sum(c['exceso_kg'] for c in camiones),
            exceso_max_kg=max((max(0.0, x - cap) for c in camiones for x in c['carga_real_kg']), default=0.0),
            camiones_fuera_de_jornada=sum(1 for c in camiones if c['horas_plan_tal_cual'] > jornada + 1e-9),
            costo_usd=desglose(km_plan, n)['costo_usd'], km=km_plan),
        ajustado=dict(
            viajes=sum(c['viajes_ajustado'] for c in camiones),
            viajes_extra=sum(c['viajes_ajustado'] - c['viajes_plan'] for c in camiones),
            km=km_aj, km_extra=km_aj - km_plan,
            camiones_fuera_de_jornada=sum(1 for c in camiones if c['horas_ajustado'] > jornada + 1e-9),
            horas_de_mas=sum(max(0.0, c['horas_ajustado'] - jornada) for c in camiones),
            costo_usd=desglose(km_aj, n)['costo_usd']),
        camiones=camiones)
    if verbose:
        imprimir(res)
    return res


def _h(x):
    h, m = divmod(round(x * 60), 60)
    return f"{h}h {m:02d}m"


def imprimir(res):
    t, a = res['tal_cual'], res['ajustado']
    print("\n" + "=" * 78)
    print(f"PLAN '{res['plan']['reparto']}' (semilla {res['plan']['semilla']}, {res['plan']['camiones']} camiones) "
          f"EJECUTADO CON LA BASURA DEL '{res['real']}'")
    print("=" * 78)
    print(f"\n{'Camión':<7}{'Viajes':>7}  {'Carga planificada (t)':<24}{'Carga real (t)':<24}{'Horas':>8}")
    for c in res['camiones']:
        cp = " + ".join(f"{x / 1000:.2f}" for x in c['carga_plan_kg'])
        cr = " + ".join(f"{x / 1000:.2f}" + ("*" if x > res['capacidad_kg'] + 1e-6 else "")
                        for x in c['carga_real_kg'])
        print(f"{c['camion']:<7}{c['viajes_plan']:>7}  {cp:<24}{cr:<24}{_h(c['horas_plan_tal_cual']):>8}")
    print(f"  * pasa de la capacidad ({res['capacidad_kg'] / 1000:.0f} t)")
    print("\n1. PLAN TAL CUAL (mismas paradas y mismas descargas)")
    print(f"   Viajes que pasan de {res['capacidad_kg'] / 1000:.0f} t: {t['viajes_sobrecargados']} de {t['viajes']} "
          f"(en {t['camiones_con_sobrecarga']} camiones)")
    print(f"   Exceso total: {t['exceso_total_kg']:,.0f} kg | mayor exceso en un viaje: {t['exceso_max_kg']:,.0f} kg")
    print(f"   Camiones que pasan de la jornada de {res['jornada_h']:.0f} h: {t['camiones_fuera_de_jornada']}")
    print("\n2. OPERACIÓN AJUSTADA (descarga cuando la siguiente parada no cabe)")
    print(f"   Viajes al relleno: {a['viajes']} ({a['viajes_extra']:+d} frente al plan)")
    print(f"   Distancia: {a['km']:,.1f} km ({a['km_extra']:+,.1f} km) | costo: {a['costo_usd']:,.2f} USD "
          f"({a['costo_usd'] - t['costo_usd']:+,.2f} USD)")
    print(f"   Camiones que pasan de la jornada: {a['camiones_fuera_de_jornada']} "
          f"({_h(a['horas_de_mas'])} de más en total)")
    print("=" * 78)


if __name__ == "__main__":
    import geopandas as gpd
    import osmnx as ox
    from src.demanda import cargar_pois
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Evalúa un plan de rutas con otra demanda")
    ap.add_argument("--plan", default=os.path.join("resultados", "mejor_solucion_equitativo_seed42.json"))
    ap.add_argument("--real", choices=["modelo", "equitativo"], default="modelo",
                    help="Demanda con la que se ejecuta el plan")
    ap.add_argument("--fusion-m", type=float, default=80.0)
    a = ap.parse_args()
    with open(a.plan, encoding="utf-8") as f:
        plan = json.load(f)
    G = ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])
    limite = gpd.read_file(CONFIG['POLIGONO_ZONA_PATH'])
    pois = cargar_pois(limite, CONFIG['POIS_PATH'])
    res = evaluar(G, limite, pois, plan, real=a.real, fusion_m=a.fusion_m)
    nombre = os.path.splitext(os.path.basename(a.plan))[0]
    salida = os.path.join("resultados", f"evaluacion_{nombre}_con_{a.real}.json")
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(f"  Guardado en {salida}")
