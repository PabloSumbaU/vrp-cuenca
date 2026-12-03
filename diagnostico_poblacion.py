"""
diagnostico_poblacion.py
=========================
Habitantes y basura por zona calculados de cuatro maneras, para contrastar el
reparto (docs/02_demanda.md, sección 1.1). No cambia nada del modelo: solo imprime
y guarda tablas. Requiere rasterio, que no está en requirements.txt.

  A. esquinas  (reparto por parroquia)  P_e = P_p / Q_p; la zona suma sus esquinas.
  B. área      (reparto por zona, D11)  P_p,z = P_p x área(p ∩ z) / área de p con zona.
  C. WorldPop + esq.    cada celda de WorldPop va a la esquina más cercana de su
                        parroquia; P_e = P_p x w_e / W_p (se conserva P_p).
  D. WorldPop directo   celdas de WorldPop en cada zona, escaladas a P_u
                        (referencia sin esquinas ni parroquias).

Datos: WorldPop 2022, 100 m, constrained, R2025A (CC BY 4.0):
  https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2022/ECU/v1/100m/constrained/ecu_pop_2022_CN_100m_R2025A_v1.tif

Uso (en la carpeta del repositorio; necesita `pip install rasterio`):
    python -X utf8 diagnostico_poblacion.py --worldpop data/ecu_pop_2022_CN_100m_R2025A_v1.tif
Guarda resultados/diagnostico_poblacion.csv y resultados/diagnostico_poblacion_parroquias.csv.
"""
import argparse
import os
from collections import defaultdict

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from src.config import CONFIG
from src.parametros_demanda import GPC_URBANA_KG

CRS_M = "EPSG:32717"


def celdas_worldpop(ruta_tif, limite):
    """Centros de las celdas con población dentro del límite urbano, con su parroquia."""
    import rasterio
    from rasterio.windows import from_bounds
    lim = limite.to_crs("EPSG:4326")
    with rasterio.open(ruta_tif) as src:
        if src.crs and src.crs.to_epsg() not in (4326, None):
            lim = limite.to_crs(src.crs)
        minx, miny, maxx, maxy = lim.total_bounds
        win = from_bounds(minx, miny, maxx, maxy, src.transform).round_offsets().round_lengths()
        a = src.read(1, window=win, masked=True).astype(float)
        tr = src.window_transform(win)
        crs = src.crs or "EPSG:4326"
    filas, cols = np.nonzero(~np.ma.getmaskarray(a) & (a.filled(0) > 0))
    xs, ys = tr * (cols + 0.5, filas + 0.5)
    pts = gpd.GeoDataFrame({'hab': a[filas, cols].data},
                           geometry=gpd.points_from_xy(xs, ys), crs=crs)
    pts = gpd.sjoin(pts, lim.to_crs(crs)[['parroquia', 'geometry']], predicate='within')
    pts = pts[~pts.index.duplicated()].drop(columns='index_right')
    return pts.to_crs(CRS_M)


def calcular(G, limite, Z, ruta_tif):
    from src.demanda import calcular_demanda, poblacion_por_parroquia
    from src.zonas import asignar_zonas

    pob, _ = poblacion_por_parroquia(limite)
    pu = sum(pob.values())
    dem, st = calcular_demanda(G, limite, dias_acumulados=1.0, verbose=False)
    zona_de, _ = asignar_zonas(G, Z, guardar=False)
    esq = list(dem)
    par_e = {e: G.nodes[e]['parroquia'] for e in esq}
    Q = st['por_parroquia']
    zonas = sorted(int(z) for z in Z['zona'])

    # A. Esquinas (hoy)
    A = defaultdict(float)
    for e in esq:
        A[zona_de[e]] += pob[par_e[e]] / Q[par_e[e]]['esquinas']

    # B. Área
    lim_m = limite.to_crs(CRS_M)[['parroquia', 'geometry']]
    inter = gpd.overlay(lim_m, Z[['zona', 'geometry']], how='intersection')
    inter['a'] = inter.geometry.area
    a_p = inter.groupby('parroquia')['a'].sum()
    B = defaultdict(float)
    for _, r in inter.iterrows():
        B[int(r['zona'])] += pob[r['parroquia']] * r['a'] / a_p[r['parroquia']]

    # C. WorldPop asignado a esquinas dentro de cada parroquia
    cel = celdas_worldpop(ruta_tif, limite)
    eg = gpd.GeoDataFrame({'e': esq, 'p': [par_e[e] for e in esq]},
                          geometry=gpd.points_from_xy([G.nodes[e]['x'] for e in esq],
                                                      [G.nodes[e]['y'] for e in esq]),
                          crs="EPSG:4326").to_crs(CRS_M)
    w = defaultdict(float)
    wp_par = cel.groupby('parroquia')['hab'].sum().to_dict()
    for p, ge in eg.groupby('p'):
        cp = cel[cel['parroquia'] == p]
        if cp.empty:
            continue
        arbol = cKDTree(np.c_[ge.geometry.x, ge.geometry.y])
        _, idx = arbol.query(np.c_[cp.geometry.x, cp.geometry.y])
        np.add.at(arr := np.zeros(len(ge)), idx, cp['hab'].to_numpy())
        for e, v in zip(ge['e'], arr):
            w[e] = v
    C = defaultdict(float)
    hab_C = {}
    sin_celda = []
    for e in esq:
        p = par_e[e]
        W = wp_par.get(p, 0.0)
        # Parroquia sin celdas de WorldPop: se deja el reparto por esquinas.
        hab_C[e] = pob[p] * w[e] / W if W > 0 else pob[p] / Q[p]['esquinas']
        if W > 0 and w[e] == 0:
            sin_celda.append(e)
        C[zona_de[e]] += hab_C[e]

    # D. WorldPop directo por zona (celdas dentro del límite, escaladas a P_u)
    j = gpd.sjoin_nearest(cel, Z[['zona', 'geometry']], how='left')
    j = j[~j.index.duplicated()]
    wp_tot = cel['hab'].sum()
    D = (j.groupby('zona')['hab'].sum() * pu / wp_tot).to_dict()

    filas = []
    for z in zonas:
        f = {'zona': z, 'esquinas': sum(1 for e in esq if zona_de[e] == z)}
        for k, M in (('A_esquinas', A), ('B_area', B), ('C_worldpop_esq', C), ('D_worldpop_directo', D)):
            f[f'hab_{k}'] = M.get(z, 0.0)
            f[f't_dia_{k}'] = M.get(z, 0.0) * GPC_URBANA_KG / 1000
        filas.append(f)
    tz = pd.DataFrame(filas)

    tp = pd.DataFrame([{'parroquia': p, 'P_p_modelo': pob[p], 'worldpop_bruto': wp_par.get(p, 0.0),
                        'esquinas': Q[p]['esquinas'],
                        'esquinas_sin_celda': sum(1 for e in sin_celda if par_e[e] == p)}
                       for p in sorted(pob)])
    tp['worldpop_escalado'] = tp['worldpop_bruto'] * pu / wp_tot
    ratio = np.array([hab_C[e] / (pob[par_e[e]] / Q[par_e[e]]['esquinas']) for e in esq])
    info = {'P_u': pu, 'worldpop_en_limite': wp_tot, 'celdas': len(cel), 'esquinas': len(esq),
            'esquinas_sin_celda': len(sin_celda),
            'ratio_C_A_p10_p50_p90': np.percentile(ratio, [10, 50, 90]).tolist()}
    return tz, tp, info


def imprimir(tz, tp, info):
    print(f"\nP_u = {info['P_u']:,.0f} hab; WorldPop dentro del límite = {info['worldpop_en_limite']:,.0f} hab "
          f"en {info['celdas']:,} celdas")
    print(f"Esquinas: {info['esquinas']:,}; sin ninguna celda asignada (C les da 0 hab): {info['esquinas_sin_celda']:,}")
    r = info['ratio_C_A_p10_p50_p90']
    print(f"Habitantes por esquina, C / A: p10 {r[0]:.2f}, mediana {r[1]:.2f}, p90 {r[2]:.2f}")
    print("\nt/día por zona (diferencia frente a A, el reparto por parroquia)")
    print(f"{'Zona':>4} {'A esq.':>8} {'B área':>14} {'C WP+esq':>14} {'D WP dir.':>14}")
    for _, f in tz.iterrows():
        a = f['t_dia_A_esquinas']
        cols = [f"{f[k]:6.2f} ({(f[k] / a - 1) * 100:+4.0f}%)" for k in
                ('t_dia_B_area', 't_dia_C_worldpop_esq', 't_dia_D_worldpop_directo')]
        print(f"{int(f['zona']):>4} {a:8.2f} " + " ".join(f"{c:>14}" for c in cols))
    print(f"{'Tot':>4} {tz['t_dia_A_esquinas'].sum():8.2f} {tz['t_dia_B_area'].sum():14.2f} "
          f"{tz['t_dia_C_worldpop_esq'].sum():14.2f} {tz['t_dia_D_worldpop_directo'].sum():14.2f}")
    print("\nPor parroquia: población del modelo frente a WorldPop escalado")
    for _, f in tp.sort_values('P_p_modelo', ascending=False).iterrows():
        d = (f['worldpop_escalado'] / f['P_p_modelo'] - 1) * 100 if f['P_p_modelo'] else 0
        print(f"  {f['parroquia']:<22}{f['P_p_modelo']:>9,.0f}{f['worldpop_escalado']:>9,.0f} ({d:+4.0f}%)"
              f"  sin celda: {int(f['esquinas_sin_celda'])}/{int(f['esquinas'])}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--worldpop', default="data/ecu_pop_2022_CN_100m_R2025A_v1.tif")
    args = ap.parse_args()
    import osmnx as ox
    from src.zonas import cargar_zonas
    G = ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])
    limite = gpd.read_file(CONFIG['POLIGONO_ZONA_PATH'])
    tz, tp, info = calcular(G, limite, cargar_zonas(), args.worldpop)
    imprimir(tz, tp, info)
    os.makedirs("resultados", exist_ok=True)
    tz.to_csv("resultados/diagnostico_poblacion.csv", index=False)
    tp.to_csv("resultados/diagnostico_poblacion_parroquias.csv", index=False)
    print("\nGuardado resultados/diagnostico_poblacion.csv y _parroquias.csv")


if __name__ == "__main__":
    main()
