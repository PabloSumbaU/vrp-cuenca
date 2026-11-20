"""
src/demanda.py
===============
Demanda de basura: cuántos kg recoge el camión en cada esquina.

Reparto equitativo por parroquia (docs/02_demanda.md):

    B   = P_u x GPC                  total de la zona urbana (kg/día)
    B_p = P_p x GPC                  total de la parroquia p
    B_A = B_p / Q_p x días           cada esquina A de la parroquia p

  P_u      población urbana del censo 2022 (cantón x proporción urbana).
  P_p      población de la parroquia: P_u repartida en proporción a densidad x área.
  GPC      generación per cápita urbana de la EMAC.
  Q_p      número de esquinas de la parroquia (src/esquinas.py).
  días     días de basura acumulados que recoge cada visita.

Solo es basura domiciliaria: los grandes generadores tienen un servicio aparte de
la EMAC. Todos los datos de entrada, con su fuente, están en
src/parametros_demanda.py.
"""

import os
import sys
from collections import defaultdict

if __name__ == "__main__":
    # Permite correr "python src/demanda.py" desde la raíz del proyecto.
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import parametros_demanda as P

CRS_METRICO = "EPSG:32717"


def poblacion_por_parroquia(limite_gdf, campo="parroquia"):
    """Población urbana del censo 2022 repartida por densidad x área."""
    g = limite_gdf.to_crs(CRS_METRICO)
    area_ha = dict(zip(g[campo], g.geometry.area / 1e4))
    faltan = set(area_ha) - set(P.DENSIDAD_HAB_HA_2024)
    if faltan:
        raise RuntimeError(f"Parroquias sin densidad: {sorted(faltan)}")
    bruta = {p: P.DENSIDAD_HAB_HA_2024[p] * a for p, a in area_ha.items()}
    total_bruto = sum(bruta.values())
    pob_urbana = P.POBLACION_CANTON_2022 * P.PROPORCION_URBANA
    pob = {p: pob_urbana * b / total_bruto for p, b in bruta.items()}
    return pob, {'poblacion_urbana': pob_urbana,
                 'poblacion_densidad_x_area': total_bruto,
                 'area_ha': area_ha}


def calcular_demanda(G, limite_gdf, dias_acumulados=1.0, campo="parroquia", verbose=True):
    """Devuelve (dict_demandas_kg, stats). Escribe 'demanda_kg' en las esquinas de G.

    Las claves del resultado son las esquinas que reciben basura (y los puntos
    propios de las calles sin esquina, src/esquinas.py). stats['mapa_punto'] dice
    qué esquina atiende a cada nodo cliente original.
    """
    from src.esquinas import construir_red

    clientes = [n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'cliente']
    if not clientes:
        raise RuntimeError("El grafo no tiene nodos 'cliente'.")
    sin_parroquia = [n for n in clientes if not G.nodes[n].get(campo)]
    if sin_parroquia:
        raise RuntimeError(f"{len(sin_parroquia)} clientes sin '{campo}'. "
                           "Generar el grafo con recorte.py y campo_parroquia.")
    if dias_acumulados <= 0:
        raise ValueError("dias_acumulados debe ser positivo.")

    pob, info_pob = poblacion_por_parroquia(limite_gdf, campo)
    red = construir_red(G, verbose=verbose)

    esq_p = defaultdict(list)
    for n in red['receptores']:
        esq_p[G.nodes[n][campo]].append(n)
    sin_esq = sorted(p for p in pob if pob[p] > 0 and not esq_p[p])
    if sin_esq:
        raise RuntimeError(f"Parroquias sin esquinas: {sin_esq}")
    sin_pob = sorted(set(esq_p) - set(pob))
    if sin_pob:
        raise RuntimeError(f"Esquinas en parroquias sin población: {sin_pob}")

    por_parroquia = {}
    demandas = {}
    for p, esquinas in esq_p.items():
        kg_p = pob[p] * P.GPC_URBANA_KG
        kg_esq = kg_p / len(esquinas)
        por_parroquia[p] = {'poblacion': pob[p], 'kg_parroquia': kg_p,
                            'esquinas': len(esquinas), 'kg_esquina': kg_esq}
        for n in esquinas:
            demandas[n] = round(kg_esq * dias_acumulados, 3)

    # --- Validaciones -------------------------------------------------------
    sin_destino = {c for c, e in red['mapa_punto'].items() if e not in demandas}
    if sin_destino:
        raise RuntimeError(f"{len(sin_destino)} puntos asignados a una esquina sin basura.")
    vmin = min(demandas.values())
    if vmin <= 0:
        raise RuntimeError(f"Demanda no positiva ({vmin} kg): error del modelo.")
    total = sum(demandas.values())
    esperado = sum(v['kg_parroquia'] for v in por_parroquia.values()) * dias_acumulados
    if abs(total - esperado) > 0.001 * esperado:
        raise RuntimeError(f"Total {total:.0f} kg distinto del esperado {esperado:.0f} kg.")

    for n, kg in demandas.items():
        G.nodes[n]['demanda_kg'] = kg

    stats = {
        'n_clientes': len(clientes),
        'n_esquinas': len(demandas),
        'gpc_kg': P.GPC_URBANA_KG,
        'poblacion_urbana': info_pob['poblacion_urbana'],
        'poblacion_densidad_x_area': info_pob['poblacion_densidad_x_area'],
        'poblacion_por_parroquia': pob,
        'area_ha_por_parroquia': info_pob['area_ha'],
        'por_parroquia': por_parroquia,
        'dias_acumulados': dias_acumulados,
        'total_kg': total,
        'demanda_min_kg': vmin,
        'demanda_max_kg': max(demandas.values()),
        'red': red,
        'mapa_punto': red['mapa_punto'],
    }
    if verbose:
        imprimir_resumen(stats)
    return demandas, stats


def imprimir_resumen(s):
    print(f"  Población urbana (censo 2022): {s['poblacion_urbana']:,.0f} hab "
          f"(densidad x área: {s['poblacion_densidad_x_area']:,.0f}, "
          f"{(s['poblacion_densidad_x_area'] / s['poblacion_urbana'] - 1) * 100:+.1f} %)")
    print(f"  Basura: {s['poblacion_urbana']:,.0f} hab x {s['gpc_kg']} kg/hab/día "
          f"x {s['dias_acumulados']:g} días = {s['total_kg'] / 1000:,.1f} t "
          f"en {s['n_esquinas']:,} esquinas ({s['n_clientes']:,} nodos cliente)")
    print("  Reparto equitativo: B_p = P_p x GPC; cada esquina, B_p / Q_p (por día)")
    print(f"  {'Parroquia':<22}{'P_p (hab)':>11}{'B_p (kg)':>11}{'Q_p':>7}{'B_A (kg)':>10}")
    for p, v in sorted(s['por_parroquia'].items(), key=lambda kv: -kv[1]['kg_parroquia']):
        print(f"  {p:<22}{v['poblacion']:>11,.0f}{v['kg_parroquia']:>11,.1f}{v['esquinas']:>7,}"
              f"{v['kg_esquina']:>10.2f}")


if __name__ == "__main__":
    import geopandas as gpd
    import osmnx as ox
    from src.config import CONFIG

    G = ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])
    limite = gpd.read_file(CONFIG['POLIGONO_ZONA_PATH'])
    calcular_demanda(G, limite)
