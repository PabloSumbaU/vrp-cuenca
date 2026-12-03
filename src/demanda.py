"""
src/demanda.py
===============
Demanda de basura: cuántos kg recoge el camión en cada esquina.

Dos repartos (docs/02_demanda.md):

  'zona' (por defecto en main.py; decisión D11, pedido del ingeniero):
    P_p,z = P_p x área(p ∩ z) / área(p ∩ zonas)    habitantes de p que caen en z
    P_z   = Σ_p P_p,z                              habitantes de la zona
    B_A   = P_z x GPC / Q_z x días                 cada esquina A de la zona z

  'parroquia' (el anterior; queda para comparar):
    B_p = P_p x GPC                  total de la parroquia p
    B_A = B_p / Q_p x días           cada esquina A de la parroquia p

  En los dos: B = P_u x GPC (total de la zona urbana, kg/día).
  P_u      población urbana del censo 2022 (cantón x proporción urbana).
  P_p      población de la parroquia: P_u repartida en proporción a densidad x área.
  área     de los polígonos oficiales de las parroquias (límite urbano) y de las
           zonas de la EMAC; solo cuenta la parte de la parroquia que tiene zona.
  GPC      generación per cápita urbana de la EMAC.
  Q_p, Q_z número de esquinas de la parroquia o de la zona (src/esquinas.py).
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
REPARTOS = ('zona', 'parroquia')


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


def poblacion_por_zona(limite_gdf, zonas_gdf, pob=None, campo="parroquia"):
    """Habitantes de cada zona por área: P_p,z = P_p x área(p ∩ z) / área(p ∩ zonas).

    Devuelve (pob_z, pob_pz): {zona: habitantes} y {(parroquia, zona): habitantes}.
    Una parroquia sin ninguna parte dentro de una zona es un error: su gente no
    tendría a dónde ir.
    """
    import geopandas as gpd
    if pob is None:
        pob, _ = poblacion_por_parroquia(limite_gdf, campo)
    par = limite_gdf.to_crs(CRS_METRICO)[[campo, 'geometry']]
    Z = zonas_gdf.to_crs(CRS_METRICO)[['zona', 'geometry']]
    inter = gpd.overlay(par, Z, how='intersection', keep_geom_type=True)
    inter['a'] = inter.geometry.area
    inter = inter[inter['a'] > 0]
    a_p = inter.groupby(campo)['a'].sum()
    sin_zona = sorted(p for p in pob if pob[p] > 0 and p not in a_p.index)
    if sin_zona:
        raise RuntimeError(f"Parroquias sin ninguna parte dentro de una zona: {sin_zona}")
    pob_pz = defaultdict(float)
    for p, z, a in zip(inter[campo], inter['zona'].astype(int), inter['a']):
        pob_pz[(p, z)] += pob[p] * a / a_p[p]
    pob_z = defaultdict(float)
    for (p, z), h in pob_pz.items():
        pob_z[z] += h
    return dict(pob_z), dict(pob_pz)


def calcular_demanda(G, limite_gdf, dias_acumulados=1.0, campo="parroquia", verbose=True,
                     reparto="parroquia", zonas=None):
    """Devuelve (dict_demandas_kg, stats). Escribe 'demanda_kg' en las esquinas de G.

    reparto='parroquia': B_p / Q_p por esquina. reparto='zona': P_z x GPC / Q_z por
    esquina; necesita `zonas` (GeoDataFrame de src/zonas.cargar_zonas).
    Las claves del resultado son las esquinas que reciben basura (y los puntos
    propios de las calles sin esquina, src/esquinas.py). stats['mapa_punto'] dice
    qué esquina atiende a cada nodo cliente original; con reparto='zona',
    stats['zona_de'] dice la zona de cada nodo cliente.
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
    if reparto not in REPARTOS:
        raise ValueError(f"Reparto '{reparto}' desconocido; use {list(REPARTOS)}.")
    if reparto == 'zona' and zonas is None:
        raise ValueError("El reparto por zona necesita las zonas (src/zonas.cargar_zonas).")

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
        if reparto == 'parroquia':
            for n in esquinas:
                demandas[n] = round(kg_esq * dias_acumulados, 3)

    por_zona, zona_de = None, None
    if reparto == 'zona':
        from src.zonas import asignar_zonas
        zona_de, _ = asignar_zonas(G, zonas, guardar=False)
        pob_z, pob_pz = poblacion_por_zona(limite_gdf, zonas, pob, campo)
        sin_z = [n for n in red['receptores'] if n not in zona_de]
        if sin_z:
            raise RuntimeError(f"{len(sin_z)} esquinas sin zona (no son nodos 'cliente').")
        esq_z = defaultdict(list)
        for n in red['receptores']:
            esq_z[zona_de[n]].append(n)
        sin_esq_z = sorted(z for z in pob_z if pob_z[z] > 0 and not esq_z[z])
        if sin_esq_z:
            raise RuntimeError(f"Zonas con habitantes y sin esquinas: {sin_esq_z}")
        por_zona = {}
        for z, esquinas in sorted(esq_z.items()):
            kg_z = pob_z.get(z, 0.0) * P.GPC_URBANA_KG
            kg_esq = kg_z / len(esquinas)
            por_zona[z] = {'poblacion': pob_z.get(z, 0.0), 'kg_zona': kg_z,
                           'esquinas': len(esquinas), 'kg_esquina': kg_esq,
                           'poblacion_por_parroquia': {p: h for (p, zz), h in pob_pz.items() if zz == z}}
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
    # Con el reparto por zona, el total se conserva si toda parroquia tiene zona
    # (poblacion_por_zona lo exige) y toda zona con gente tiene esquinas.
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
        'reparto': reparto,
        'por_zona': por_zona,
        'zona_de': zona_de,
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
    if s.get('reparto') == 'zona':
        print("  Reparto por zona: P_z por área de las parroquias; cada esquina, P_z x GPC / Q_z (por día)")
        print(f"  {'Zona':<6}{'P_z (hab)':>11}{'B_z (kg)':>11}{'Q_z':>7}{'B_A (kg)':>10}")
        for z, v in sorted(s['por_zona'].items()):
            print(f"  {z:<6}{v['poblacion']:>11,.0f}{v['kg_zona']:>11,.1f}{v['esquinas']:>7,}"
                  f"{v['kg_esquina']:>10.2f}")
        return
    print("  Reparto por parroquia: B_p = P_p x GPC; cada esquina, B_p / Q_p (por día)")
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
