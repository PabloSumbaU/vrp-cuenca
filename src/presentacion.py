"""
src/presentacion.py
====================
Genera una página HTML, para abrir en el navegador, que explica con mapas y
gráficos cómo se identifican los nodos, cuánta basura se modela, cómo se reparte
entre las esquinas y cómo queda la compactación. Deja además las capas en GeoJSON
para abrirlas en CARTO o QGIS.

    python -X utf8 src\\presentacion.py --servir      # genera la página y la abre en el navegador
    python -X utf8 src\\presentacion.py --solo-servir # abre la que ya está generada

La página tiene pestañas: un mapa de la zona urbana con todas las capas (puntos de
OSM antes de compactar, esquinas, clientes finales, establecimientos, basura de
cada punto) y una pestaña por cada paso del modelo, con sus gráficos y fuentes.

Usa el grafo común (CONFIG['GRAFO_ZONA_PATH']) y los establecimientos guardados
(CONFIG['POIS_PATH']; si no existen, los descarga y los guarda). Los mapas usan un
fondo de mapa y Leaflet desde internet: la página necesita conexión
para verse completa. Con --servir se abre desde un servidor local
(http://127.0.0.1:8000): algunos fondos de mapa (OpenStreetMap, CARTO) no cargan
cuando la página se abre como archivo suelto. El fondo por defecto (Esri) sí carga.
"""
import argparse
import html
import json
import math
import os
import sys
from collections import defaultdict

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import geopandas as gpd

from src import parametros_demanda as P
from src.demanda import calcular_demanda_poblacion, cargar_pois
from src.compactacion import compactar, compactar_esquinas

NOMBRES_PARROQUIA = {
    'CANARIBAMBA': 'Cañaribamba', 'EL VECINO': 'El Vecino', 'GIL RAMIREZ DAVALOS': 'Gil Ramírez Dávalos',
    'TOTORACOCHA': 'Totoracocha', 'SAN BLAS': 'San Blas', 'YANUNCAY': 'Yanuncay',
    'BELLAVISTA': 'Bellavista', 'EL SAGRARIO': 'El Sagrario', 'SUCRE': 'Sucre',
    'EL BATAN': 'El Batán', 'SAN SEBASTIAN': 'San Sebastián', 'MONAY': 'Monay',
    'HUAYNA CAPAC': 'Huayna Cápac', 'HERMANO MIGUEL': 'Hermano Miguel', 'MACHANGARA': 'Machángara',
}
ETIQUETA_TIPO = {
    'restaurante': 'Restaurantes y cafés', 'hotel': 'Hoteles y hostales', 'bar': 'Bares',
    'panaderia': 'Panaderías', 'comercio': 'Comercios',
    'mercado': 'Mercados', 'universidad': 'Universidades', 'escuela': 'Escuelas y colegios',
    'hospital': 'Hospitales y clínicas', 'centro_comercial': 'Centros comerciales',
    'supermercado': 'Supermercados',
}
CLASES = ['esquina', 'paso', 'fin_calle', 'punto_propio', 'transito', 'estacion', 'relleno']

# Nombre en español de las etiquetas de OSM más comunes, para identificar cada local.
ETIQUETAS_OSM = {
    'amenity=restaurant': 'Restaurante', 'amenity=cafe': 'Cafetería', 'amenity=fast_food': 'Comida rápida',
    'amenity=bar': 'Bar', 'amenity=pub': 'Bar', 'amenity=marketplace': 'Mercado',
    'amenity=school': 'Escuela o colegio', 'amenity=college': 'Instituto', 'amenity=university': 'Universidad',
    'amenity=kindergarten': 'Educación inicial', 'amenity=hospital': 'Hospital', 'amenity=clinic': 'Clínica',
    'amenity=pharmacy': 'Farmacia', 'tourism=hotel': 'Hotel', 'tourism=hostel': 'Hostal',
    'tourism=guest_house': 'Casa de huéspedes', 'shop=supermarket': 'Supermercado',
    'shop=convenience': 'Tienda de barrio', 'shop=bakery': 'Panadería', 'shop=pastry': 'Pastelería',
    'shop=clothes': 'Ropa', 'shop=shoes': 'Calzado', 'shop=hardware': 'Ferretería',
    'shop=doityourself': 'Ferretería', 'shop=mobile_phone': 'Celulares', 'shop=electronics': 'Electrónica',
    'shop=beauty': 'Salón de belleza', 'shop=hairdresser': 'Peluquería', 'shop=butcher': 'Carnicería',
    'shop=greengrocer': 'Frutas y verduras', 'shop=car_repair': 'Taller mecánico', 'shop=car_parts': 'Repuestos',
    'shop=furniture': 'Muebles', 'shop=optician': 'Óptica', 'shop=jewelry': 'Joyería', 'shop=books': 'Librería',
    'shop=stationery': 'Papelería', 'shop=florist': 'Floristería', 'shop=variety_store': 'Bazar',
    'shop=gift': 'Regalos', 'shop=cosmetics': 'Cosméticos', 'shop=alcohol': 'Licorería',
    'shop=beverages': 'Bebidas', 'shop=deli': 'Delicatessen', 'shop=chemist': 'Droguería',
    'shop=pet': 'Mascotas', 'shop=bicycle': 'Bicicletas', 'shop=car': 'Concesionario de autos',
    'shop=motorcycle': 'Motos', 'shop=tyres': 'Llantas', 'shop=mall': 'Centro comercial',
    'shop=department_store': 'Tienda por departamentos', 'shop=kiosk': 'Kiosco', 'shop=laundry': 'Lavandería',
    'shop=dry_cleaning': 'Tintorería', 'shop=copyshop': 'Copias', 'shop=computer': 'Computadoras',
    'shop=sports': 'Deportes', 'shop=toys': 'Juguetes', 'shop=tailor': 'Sastrería', 'shop=paint': 'Pinturas',
    'shop=music': 'Música', 'shop=art': 'Arte', 'shop=craft': 'Artesanías', 'shop=photo': 'Fotografía',
    'shop=travel_agency': 'Agencia de viajes', 'shop=tobacco': 'Tabaco', 'shop=dairy': 'Lácteos',
    'shop=seafood': 'Mariscos', 'shop=wine': 'Vinos', 'shop=fabric': 'Telas',
    'shop=interior_decoration': 'Decoración', 'shop=houseware': 'Artículos del hogar',
    'shop=appliance': 'Electrodomésticos', 'shop=medical_supply': 'Insumos médicos',
    'shop=funeral_directors': 'Funeraria', 'shop=yes': 'Comercio sin tipo',
}


def etiqueta_es(osm):
    if osm in ETIQUETAS_OSM:
        return ETIQUETAS_OSM[osm]
    return osm.split('=', 1)[-1].replace('_', ' ').capitalize() if osm else 'Sin etiqueta'


def nombre_calle(G, tramos):
    """Nombre de OSM más frecuente entre los tramos de una calle."""
    cuenta = defaultdict(int)
    for u, v, _ in tramos:
        for a, b in ((u, v), (v, u)):
            for dd in (G.get_edge_data(a, b) or {}).values():
                x = dd.get('name')
                for nom in (x if isinstance(x, list) else [x]):
                    if nom is not None and not (isinstance(nom, float) and math.isnan(nom)):
                        cuenta[str(nom)] += 1
    return max(cuenta, key=cuenta.get) if cuenta else ""


def nombres_de_calles(G, n):
    nombres = set()
    for _, _, d in list(G.out_edges(n, data=True)) + list(G.in_edges(n, data=True)):
        x = d.get('name')
        if isinstance(x, list):
            nombres.update(str(v) for v in x)
        elif x is not None and not (isinstance(x, float) and math.isnan(x)):
            nombres.add(str(x))
    return sorted(nombres)

FUENTES = [
    ("censo", "INEC (2022). Censo de Población y Vivienda: cantón Cuenca, 596,101 habitantes.",
     "https://www.censoecuador.gob.ec/"),
    ("cvc", "Universidad del Azuay (2025). Cuenca Cómo Vamos 2025, eje 1 Demografía: 60.64 % de la "
     "población en las parroquias urbanas; densidad por parroquia (GAD Municipal, 2024).",
     "https://elmercurio.com.ec/cuenca/2025/12/16/cuenca-como-vamos-2025-ciudad-crece-envejecimiento-encuesta/"),
    ("emac_pe", "EMAC EP. Plan Estratégico 2024-2053: generación per cápita de 0.576 kg/hab/día (2019-2022).",
     "https://emac.gob.ec/wp-content/uploads/2025/07/plan_estraegico_2024_2053_Final.pdf"),
    ("emac_serv", "EMAC EP. Servicio de recolección: 475 t/día en el cantón, frecuencias L-M-V y M-J-S, "
     "servicio aparte para grandes generadores (consultado en octubre de 2026).",
     "https://emac.gob.ec/"),
    ("fiallo", "Fiallo, R. (2020). Generación per cápita y composición de residuos en Cuenca. "
     "Universidad del Azuay: 0.539 kg/hab/día urbana y 0.403 rural (muestreo 2018).",
     "https://dspace.uazuay.edu.ec/"),
    ("puno", "Municipalidad Provincial de Puno (2013). Estudio de caracterización física de residuos "
     "sólidos en el distrito de Puno, cuadros 14 y 17. SINIA, MINAM Perú.",
     "https://sinia.minam.gob.pe/sites/default/files/siar-puno/archivos/public/docs/907.pdf"),
    ("sj", "Municipalidad Distrital de Elías Soplín Vargas (2019). Estudio de caracterización de "
     "residuos sólidos municipales, Segunda Jerusalén. SINIA, MINAM Perú.",
     "https://sinia.minam.gob.pe/sites/default/files/sial-rioja/archivos/public/docs/estudio_de_caracterizacion_de_residuos_solidos_municipales_2019.pdf"),
    ("riobamba", "Saeteros-Hernández, A. et al. (2025). Quantitative and Qualitative Characterization "
     "of Food Waste ... Restaurant Sector of Riobamba, Ecuador. Biomass, 5(2), 18.",
     "https://doi.org/10.3390/biomass5020018"),
    ("quito", "Castillo, M. para EMASEO EP (2012). Estudio de caracterización de residuos sólidos "
     "urbanos domésticos y asimilables a domésticos en el DMQ.",
     "https://www.emaseo.gob.ec/documentos/pdf/Caracterizacion_residuos.pdf"),
    ("ordenanza", "Concejo Cantonal de Cuenca (2003). Ordenanza que regula la gestión integral de los "
     "desechos y residuos sólidos en el cantón Cuenca, art. 9.",
     "https://emac.gob.ec/wp-content/uploads/2020/07/ORDENANZA-QUE-REGULA-LA-GESTI%C3%93N-INTEGRAL-DE-LOS-DESECHOS-Y-RESIDUOS-S%C3%93LIDOS-EN-EL-CANT%C3%93N-CUENCA.pdf"),
    ("gad", "GAD Municipal de Cuenca. Capa ide:limites_parroquias_urbanas (GeoServer de la IDE).",
     "https://ide.cuenca.gob.ec/geoserver/ide/wfs"),
    ("osm", "OpenStreetMap, colaboradores. Red vial y establecimientos (licencia ODbL).",
     "https://www.openstreetmap.org/copyright"),
]


def _r(x, d=5):
    return round(float(x), d)


def _fmt(x, d=1):
    return f"{x:,.{d}f}"


# ---------------------------------------------------------------------------
# Cálculo
# ---------------------------------------------------------------------------
def calcular(G, limite, pois, verbose=True, fusion_m=80.0):
    """Corre los modelos que se comparan y arma todo lo que muestra la página."""
    campo = 'parroquia'
    clientes = [n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'cliente']

    # Misma demanda nueva, pero en los puntos de OSM: es la basura de cada punto antes
    # de llevarla a las esquinas.
    dem_pts, _ = calcular_demanda_poblacion(G, limite, pois=pois, ubicacion='puntos',
                                            verbose=False)
    # Modelo anterior (para comparar): puntos + tasas heredadas + compactación por puntos.
    dem_old, st_old = calcular_demanda_poblacion(G, limite, pois=pois, ubicacion='puntos',
                                                 no_domiciliaria='heredada', verbose=False)
    cf_old, dc_old = compactar(G, dem_old, verbose=False)
    # Modelo nuevo: esquinas + tasas con fuente + fusión de esquinas cercanas.
    dem, st = calcular_demanda_poblacion(G, limite, pois=pois, verbose=verbose)
    red = st['red']
    cf, dc, mapa = compactar_esquinas(G, dem, st['mapa_punto'], umbral_lateral_m=fusion_m, verbose=verbose)
    # Reparto equitativo: mismas esquinas y mismas paradas.
    dem_eq, st_eq = calcular_demanda_poblacion(G, limite, pois=pois, reparto='equitativo', verbose=False)
    for n, kg in dem.items():
        G.nodes[n]['demanda_kg'] = kg                # deja en el grafo la del modelo
    dc_eq = defaultdict(float)
    for e, kg in dem_eq.items():
        dc_eq[mapa[e]] += kg
    lista_par = sorted(st['poblacion_por_parroquia'])
    i_par = {p: k for k, p in enumerate(lista_par)}

    xy = lambda n: (_r(G.nodes[n]['x']), _r(G.nodes[n]['y']))
    por_str = {str(n): n for n in G.nodes}
    clase = red['clase']
    idx_clase = lambda n: CLASES.index(clase[n]) if clase[n] in CLASES else CLASES.index('transito')

    ids_esq = list(dem)
    i_esq = {e: i for i, e in enumerate(ids_esq)}
    ids_fin = list(dc)
    i_fin = {f: i for i, f in enumerate(ids_fin)}

    # Basura de establecimientos de cada esquina, puntos que atiende y calles que llegan.
    nodom = defaultdict(float)
    for p in st['pois_detalle']:
        if p['incluido']:
            for k, f in p['reparto'].items():
                nodom[por_str[k]] += p['kg'] * f
    n_pts = defaultdict(int)
    for c in clientes:
        n_pts[st['mapa_punto'][c]] += 1
    n_calles = defaultdict(int)
    for c in red['calles']:
        for r in set(c['receptores']):
            n_calles[r] += 1
    n_esq_fin = defaultdict(int)
    n_pts_fin = defaultdict(int)
    for e in ids_esq:
        n_esq_fin[mapa[e]] += 1
        n_pts_fin[mapa[e]] += n_pts[e]

    tabla_calles, i_calle = [], {}
    def ids_calles(n):
        out = []
        for nom in nombres_de_calles(G, n):
            if nom not in i_calle:
                i_calle[nom] = len(tabla_calles)
                tabla_calles.append(nom)
            out.append(i_calle[nom])
        return out
    i_pto = {n: i for i, n in enumerate(clientes)}
    puntos = [[*xy(n), idx_clase(n), round(dem_pts.get(n, 0.0), 2),
               i_esq.get(st['mapa_punto'].get(n), -1), ids_calles(n)] for n in clientes]
    otros = [[*xy(n), idx_clase(n)] for n, d in G.nodes(data=True)
             if d.get('tipo_nodo') != 'cliente' and not d.get('virtual_de')]
    esquinas = [[*xy(e), round(dem[e], 3), round(nodom.get(e, 0.0), 3), n_pts[e], n_calles[e],
                 i_fin[mapa[e]], i_pto.get(e, -1), round(dem_eq[e], 3), i_par[G.nodes[e]['parroquia']]]
                for e in ids_esq]
    finales = [[*xy(f), round(dc[f], 2), n_esq_fin[f], n_pts_fin[f], round(dc_eq[f], 2)] for f in ids_fin]
    calles = []
    for c in red['calles']:
        if not c['receptores']:
            continue
        calles.append({'c': [[_r(x), _r(y)] for x, y in c['coords']], 'L': round(c['largo'], 1),
                       'kg': round(c.get('kg_domiciliaria', 0.0), 4),
                       'n': nombre_calle(G, c['tramos']),
                       'np': sum(1 for n in c['nodos'] if clase[n] == 'paso'),
                       'r': [i_esq[r] for r in c['receptores'] if r in i_esq]})
    establecimientos = []
    for p in st['pois_detalle']:
        destinos = [[i_esq[por_str[k]], round(f, 4)] for k, f in p.get('reparto', {}).items()
                    if por_str.get(k) in i_esq]
        establecimientos.append([_r(p['lon']), _r(p['lat']), p['tipo'], round(p['kg'], 2),
                                 1 if p['incluido'] else 0,
                                 (p['nombre'] or '')[:60] if isinstance(p['nombre'], str) else '',
                                 destinos, etiqueta_es(p.get('osm', '')), p.get('osm', '')])
    anteriores = [[*xy(n), round(kg, 2)] for n, kg in dc_old.items()]

    # Por parroquia: población, basura del modelo y reparto uniforme por nodo.
    pob = st['poblacion_por_parroquia']
    n_par = defaultdict(int)
    for n in clientes:
        n_par[G.nodes[n][campo]] += 1
    kg_modelo = defaultdict(float)
    for n, kg in dem.items():
        kg_modelo[G.nodes[n][campo]] += kg
    total = st['total_kg']
    parroquias = {}
    for p in pob:
        uni = total * n_par[p] / len(clientes)
        parroquias[p] = dict(
            nombre=NOMBRES_PARROQUIA.get(p, p.title()), area_ha=st['area_ha_por_parroquia'][p],
            densidad=P.DENSIDAD_HAB_HA_2024[p], poblacion=pob[p], nodos=n_par[p],
            calle_km=st['calle_m_por_parroquia'].get(p, 0) / 1000,
            dom_t=pob[p] * P.GPC_URBANA_KG / 1000,
            modelo_t=kg_modelo[p] / 1000, uniforme_t=uni / 1000,
            modelo_kg_hab=kg_modelo[p] / pob[p], uniforme_kg_hab=uni / pob[p],
            hab_por_nodo=pob[p] / max(n_par[p], 1))

    lim = limite.to_crs("EPSG:4326").copy()
    lim['geometry'] = lim.geometry.simplify(0.00004, preserve_topology=True)
    feats = []
    for _, row in lim.iterrows():
        p = row[campo]
        props = {k: (round(v, 3) if isinstance(v, float) else v)
                 for k, v in parroquias.get(p, {}).items()}
        feats.append({'type': 'Feature', 'properties': props,
                      'geometry': json.loads(gpd.GeoSeries([row.geometry]).to_json())
                      ['features'][0]['geometry']})

    n_fusionadas = sum(1 for e in ids_esq if mapa[e] != e)
    return dict(st=st, st_old=st_old, red=red, fusion_m=fusion_m, n_clientes_old=len(cf_old), n_finales=len(cf),
                n_esquinas=len(dem), n_puntos=len(clientes), n_fusiones=n_fusionadas,
                ids=dict(puntos=[str(n) for n in clientes], esquinas=[str(e) for e in ids_esq],
                         finales=[str(f) for f in ids_fin]),
                datos=dict(puntos=puntos, otros=otros, clases=CLASES, calles=calles,
                           esquinas=esquinas, finales=finales,
                           establecimientos=establecimientos, anteriores=anteriores,
                           parroquias={'type': 'FeatureCollection', 'features': feats},
                           etiquetas=ETIQUETA_TIPO, nombres_calles=tabla_calles,
                           par_eq=[[NOMBRES_PARROQUIA.get(p, p.title()),
                                    round(st_eq['equitativo_por_parroquia'][p]['kg_parroquia'], 3),
                                    st_eq['equitativo_por_parroquia'][p]['esquinas'],
                                    round(st_eq['equitativo_por_parroquia'][p]['kg_esquina'], 3),
                                    round(st_eq['equitativo_por_parroquia'][p]['poblacion'], 1)]
                                   if p in st_eq['equitativo_por_parroquia'] else
                                   [NOMBRES_PARROQUIA.get(p, p.title()), 0, 0, 0, 0] for p in lista_par],
                           cifras=dict(puntos=len(clientes), esquinas=len(dem), finales=len(cf),
                                       t_dia=round(st['total_kg'] / 1000, 1),
                                       total_kg=round(sum(dem.values()), 3),
                                       anteriores=len(cf_old))),
                parroquias=parroquias)


# ---------------------------------------------------------------------------
# Gráficos (SVG estático)
# ---------------------------------------------------------------------------
def svg_cascada(r):
    """De lo que recolecta la EMAC a lo que entra en las rutas."""
    st = r['st']
    emac = P.RECOLECCION_EMAC_T_DIA
    rural = st['total_rural_descontado_kg'] / 1000
    urb = emac - rural
    dom = st['total_domiciliario_kg'] / 1000 / st['dias_acumulados']
    com = st['total_no_domiciliario_kg'] / 1000 / st['dias_acumulados']
    resto = urb - dom - com
    filas = [
        ("Recolección de la EMAC, todo el cantón", 0, emac, 'total', f"{_fmt(emac)} t"),
        (f"Parte rural ({P.POBLACION_CANTON_2022 * P.PROPORCION_RURAL:,.0f} hab × {P.GPC_RURAL_KG} kg)",
         urb, emac, 'fuera', f"−{_fmt(rural)} t"),
        ("Zona urbana", 0, urb, 'total', f"{_fmt(urb)} t"),
        ("Grandes generadores, barrido, locales sin registro", dom + com, urb, 'fuera',
         f"−{_fmt(resto)} t"),
        ("Restaurantes, hoteles, bares y comercios", dom, dom + com, 'com', f"{_fmt(com, 2)} t"),
        (f"Domiciliaria ({st['poblacion_urbana']:,.0f} hab × {P.GPC_URBANA_KG} kg)", 0, dom, 'dom',
         f"{_fmt(dom)} t"),
        ("Basura en las rutas domiciliarias", 0, dom + com, 'modelo', f"{_fmt(dom + com)} t"),
    ]
    W, h, x0, x1 = 780, 34, 350, 700
    esc = lambda t: x0 + (x1 - x0) * t / emac
    out = [f'<svg viewBox="0 0 {W} {len(filas) * h + 30}" role="img" '
           f'aria-label="Cascada de la basura: de {emac:.0f} t a {dom + com:.1f} t por día">']
    yb = 10 + len(filas) * h
    for t in range(0, int(emac) + 1, 100):
        out.append(f'<line x1="{esc(t):.1f}" x2="{esc(t):.1f}" y1="8" y2="{yb}" class="grid"/>')
        out.append(f'<text x="{esc(t):.1f}" y="{yb + 14}" class="tick" text-anchor="middle">{t}</text>')
    for i, (txt, a, b, cls, val) in enumerate(filas):
        y = 10 + i * h
        out.append(f'<text x="{x0 - 12}" y="{y + 20}" class="lbl" text-anchor="end">{html.escape(txt)}</text>')
        out.append(f'<rect x="{esc(a):.1f}" y="{y + 5}" width="{max(esc(b) - esc(a), 1):.1f}" '
                   f'height="{h - 12}" class="b-{cls}"/>')
        out.append(f'<text x="{esc(b) + 6:.1f}" y="{y + 20}" class="val">{val}</text>')
    out.append('</svg>')
    return "\n".join(out)


def svg_tasas():
    """Tasa adoptada (Puno 2013), su rango por tamaño de local y los contrastes, en escala log."""
    tipos = ['restaurante', 'hotel', 'bar', 'panaderia', 'comercio']
    W, h, x0, x1 = 760, 46, 190, 730
    lo, hi = math.log10(0.2), math.log10(30)
    esc = lambda v: x0 + (x1 - x0) * (math.log10(v) - lo) / (hi - lo)
    out = [f'<svg viewBox="0 0 {W} {len(tipos) * h + 40}" role="img" '
           'aria-label="Tasas por tipo de establecimiento comparadas con otros estudios">']
    yb = 8 + len(tipos) * h
    for v in (0.2, 0.5, 1, 2, 5, 10, 20):
        out.append(f'<line x1="{esc(v):.1f}" x2="{esc(v):.1f}" y1="4" y2="{yb}" class="grid"/>')
        out.append(f'<text x="{esc(v):.1f}" y="{yb + 14}" class="tick" text-anchor="middle">{v:g}</text>')
    out.append(f'<text x="{x1}" y="{yb + 30}" class="tick" text-anchor="end">kg por establecimiento y día (escala logarítmica)</text>')
    for i, t in enumerate(tipos):
        y = 8 + i * h + h / 2
        ref = P.REFERENCIAS_TASAS[t]
        a, b = ref['rango_puno']
        out.append(f'<text x="{x0 - 14}" y="{y + 5}" class="lbl" text-anchor="end">{ETIQUETA_TIPO[t]}</text>')
        out.append(f'<line x1="{esc(a):.1f}" x2="{esc(b):.1f}" y1="{y}" y2="{y}" class="rango"/>')
        for k, v in ref.items():
            if k == 'rango_puno':
                continue
            cls = 'p-her' if k == 'heredada' else 'p-otro'
            out.append(f'<circle cx="{esc(v):.1f}" cy="{y}" r="5.5" class="{cls}"><title>{html.escape(k)}: {v} kg/día</title></circle>')
        v = P.TASAS_NO_DOMICILIARIAS[t]
        out.append(f'<rect x="{esc(v) - 6:.1f}" y="{y - 6}" width="12" height="12" class="p-adop" '
                   f'transform="rotate(45 {esc(v):.1f} {y})"><title>Adoptada (Puno 2013): {v} kg/día</title></rect>')
        out.append(f'<text x="{esc(v):.1f}" y="{y - 12}" class="val" text-anchor="middle">{v:g}</text>')
    out.append('</svg>')
    return "\n".join(out)


def svg_esquema():
    """La regla en un dibujo: una calle con nodos de paso y sus dos esquinas."""
    return """<svg viewBox="0 0 720 210" role="img" aria-label="Una calle entre dos esquinas: la basura de la calle se reparte mitad y mitad">
  <line x1="40" y1="110" x2="680" y2="110" class="e-calle"/>
  <line x1="140" y1="30" x2="140" y2="190" class="e-calle e-cruce"/>
  <line x1="580" y1="30" x2="580" y2="190" class="e-calle e-cruce"/>
  <g class="e-casas">
    <rect x="175" y="72" width="34" height="26"/><rect x="221" y="72" width="34" height="26"/>
    <rect x="267" y="72" width="34" height="26"/><rect x="313" y="72" width="34" height="26"/>
    <rect x="359" y="72" width="34" height="26"/><rect x="405" y="72" width="34" height="26"/>
    <rect x="451" y="72" width="34" height="26"/><rect x="497" y="72" width="34" height="26"/>
    <rect x="175" y="122" width="34" height="26"/><rect x="221" y="122" width="34" height="26"/>
    <rect x="267" y="122" width="34" height="26"/><rect x="313" y="122" width="34" height="26"/>
    <rect x="359" y="122" width="34" height="26"/><rect x="405" y="122" width="34" height="26"/>
    <rect x="451" y="122" width="34" height="26"/><rect x="497" y="122" width="34" height="26"/>
  </g>
  <path d="M 330 60 C 260 30, 190 40, 152 92" class="e-flecha"/>
  <path d="M 390 60 C 460 30, 530 40, 568 92" class="e-flecha"/>
  <text x="246" y="34" class="e-txt" text-anchor="middle">50 %</text>
  <text x="474" y="34" class="e-txt" text-anchor="middle">50 %</text>
  <circle cx="290" cy="110" r="5" class="e-paso"/><circle cx="430" cy="110" r="5" class="e-paso"/>
  <circle cx="140" cy="110" r="14" class="e-esq"/><circle cx="580" cy="110" r="14" class="e-esq"/>
  <text x="140" y="206" class="e-lbl" text-anchor="middle">Esquina A</text>
  <text x="580" y="206" class="e-lbl" text-anchor="middle">Esquina B</text>
  <text x="360" y="178" class="e-lbl" text-anchor="middle">nodos de paso de OSM: no reciben basura</text>
</svg>"""


# ---------------------------------------------------------------------------
# Página
# ---------------------------------------------------------------------------
PESTANAS = [
    ('mapa', 'Mapa'), ('nodos', 'Nodos de OSM'), ('total', 'Basura total'),
    ('reparto', 'Reparto por parroquia'), ('establecimientos', 'Establecimientos'),
    ('esquinas', 'Esquinas: modelo'), ('equitativo', 'Esquinas: equitativo'),
    ('comparacion', 'Comparación'), ('compactacion', 'Compactación'),
    ('fuentes', 'Fuentes'),
]


def _ver(capas, vista='ciudad', texto='Ver en el mapa'):
    return (f'<button type="button" class="ver" data-capas="{capas}" data-vista="{vista}">'
            f'{texto}</button>')


def _n(x, d=0):
    """Número con separador de miles y d decimales."""
    return f"{x:,.{d}f}"


def _ficha(valores, ecuaciones, datos, ref):
    """Bloque principal de cada pestaña.

    valores:    [(número, unidad, qué es)]
    ecuaciones: [(lado izquierdo, fórmula, reemplazo con números[, qué es])]; reemplazo puede ser ''
    datos:      [(símbolo, dato, valor, clave de fuente o '')]
    """
    vals = "".join(f'<div class="valor"><span class="num">{v}</span> <span class="uni">{u}</span>'
                   f'<span class="que">{q}</span></div>' for v, u, q in valores)
    ecs = ""
    for ec in ecuaciones:
        izq, formula, reemplazo = ec[:3]
        desc = f'<small class="desc">{ec[3]}</small>' if len(ec) > 3 and ec[3] else ''
        if izq or formula:
            ecs += (f'<div class="ec"><span class="izq">{izq}</span><span>=</span>'
                    f'<span class="der">{formula}{desc}</span></div>')
        if reemplazo:
            ecs += f'<div class="ec rem"><span></span><span>=</span><span class="der">{reemplazo}</span></div>'
    filas = "".join(f'<tr><td class="sim">{s}</td><td>{d}</td><td>{v}</td><td>{ref(k) if k else "—"}</td></tr>'
                    for s, d, v, k in datos)
    tabla = (f'<table class="datos"><thead><tr><th></th><th>Dato</th><th>Valor</th><th>Fuente</th></tr></thead>'
             f'<tbody>{filas}</tbody></table>') if datos else ""
    if not vals and not ecs:
        return tabla
    return f'<div class="ficha"><div class="valores">{vals}</div><div class="ecs">{ecs}</div></div>{tabla}'


def textos_calles(d, ip):
    """Nombres de las calles que se cruzan en el punto ip, como 'A, B y C'."""
    if ip is None or ip < 0:
        return ""
    u = list(dict.fromkeys(d['nombres_calles'][i] for i in d['puntos'][ip][5]))
    return u[0] if len(u) == 1 else (", ".join(u[:-1]) + " y " + u[-1] if u else "")


def tramo_hasta(d, c, i):
    """'Calle X, hasta Y': nombre de la calle y la esquina donde termina el tramo."""
    nom = c.get('n') or 'Calle sin nombre'
    otra = [j for j in c['r'] if j != i]
    if not otra:
        return f"{nom} (sin salida)"
    cruces = [x for x in textos_calles(d, d['esquinas'][otra[0]][7]).replace(' y ', ', ').split(', ')
              if x and x != nom]
    return f"{nom}, hasta {cruces[0]}" if cruces else nom


DIF_BINS = [(-0.5, '#A8455A', 'menos de la mitad'), (-0.2, '#DBA3AE', 'entre 50 y 80 %'),
            (0.2, '#B9C0C5', 'parecido (±20 %)'), (0.5, '#9DB8E0', 'entre 1.2 y 1.5 veces'),
            (math.inf, '#2F5DA8', 'más de 1.5 veces')]


def svg_ejemplo_eq(ej):
    """Dos esquinas de la misma parroquia: basura con el modelo y con el reparto equitativo."""
    W, x0, x1 = 760, 250, 690
    vmax = max(max(e['modelo'], e['eq']) for e in ej) * 1.15
    esc = lambda v: x0 + (x1 - x0) * v / vmax
    out = [f'<svg viewBox="0 0 {W} {len(ej) * 96 + 10}" role="img" '
           'aria-label="Dos esquinas de la misma parroquia con el modelo y con el reparto equitativo">']
    for i, e in enumerate(ej):
        y = 6 + i * 96
        out.append(f'<text x="0" y="{y + 16}" class="val">{html.escape(e["nombre"][:38])}</text>')
        pl = lambda n, a, b: f"{_n(n)} {a if n == 1 else b}"
        out.append(f'<text x="0" y="{y + 34}" class="tick">{pl(e["calles"], "calle", "calles")}, '
                   f'{_n(e["metros"])} m de calle a su cargo, {pl(e["locales"], "local", "locales")}</text>')
        for j, (k, cls, etq) in enumerate((('modelo', 'b-mod', 'Modelo'), ('eq', 'b-eq', 'Equitativo'))):
            yy = y + 44 + j * 22
            out.append(f'<text x="{x0 - 10}" y="{yy + 13}" class="lbl" text-anchor="end">{etq}</text>')
            out.append(f'<rect x="{x0}" y="{yy}" width="{max(esc(e[k]) - x0, 1):.1f}" height="17" class="{cls}"/>')
            out.append(f'<text x="{esc(e[k]) + 6:.1f}" y="{yy + 13}" class="val">{e[k]:.1f} kg</text>')
    out.append('</svg>')
    return "\n".join(out)


def svg_dif_eq(esquinas):
    """Cuántas esquinas reciben, con el modelo, más o menos que con el reparto equitativo."""
    cuenta = [0] * len(DIF_BINS)
    for e in esquinas:
        r = e[2] / e[8] - 1 if e[8] else 0
        cuenta[next(k for k, (m, _, _) in enumerate(DIF_BINS) if r <= m)] += 1
    n = sum(cuenta)
    W, h, x0, x1 = 760, 34, 230, 650
    vmax = max(cuenta) * 1.1 or 1
    esc = lambda v: x0 + (x1 - x0) * v / vmax
    out = [f'<svg viewBox="0 0 {W} {len(DIF_BINS) * h + 10}" role="img" '
           'aria-label="Esquinas según cuánto les da el modelo frente al reparto equitativo">']
    for k, ((_, color, etq), c) in enumerate(zip(DIF_BINS, cuenta)):
        y = 4 + k * h
        out.append(f'<text x="{x0 - 10}" y="{y + 19}" class="lbl" text-anchor="end">{etq}</text>')
        out.append(f'<rect x="{x0}" y="{y + 5}" width="{max(esc(c) - x0, 1):.1f}" height="20" fill="{color}"/>')
        out.append(f'<text x="{esc(c) + 6:.1f}" y="{y + 19}" class="val">{_n(c)} {"esquina" if c == 1 else "esquinas"} '
                   f'({c / n * 100:.0f} %)</text>')
    out.append('</svg>')
    return "\n".join(out)


def pagina(r):
    st, st_old = r['st'], r['st_old']
    d = r['datos']
    cl = r['red']['stats']['clases']
    dias = st['dias_acumulados']
    dom = st['total_domiciliario_kg'] / 1000 / dias
    com = st['total_no_domiciliario_kg'] / 1000 / dias
    tot = dom + com
    old_tot = st_old['total_kg'] / 1000
    old_gg = sum(v for t, v in st_old['kg_por_tipo'].items() if t in P.GRANDES_GENERADORES) / 1000
    com_quito = P.GPC_COMERCIAL_QUITO_KG * st['poblacion_urbana'] / 1000
    exc = st['grandes_generadores_excluidos']
    pob_c, u, g = P.POBLACION_CANTON_2022, P.PROPORCION_URBANA, P.GPC_URBANA_KG
    pob_u = st['poblacion_urbana']
    claves = [f[0] for f in FUENTES]
    ref = lambda k: f'<a class="cita" href="#f-{k}" data-ir="fuentes">[{claves.index(k) + 1}]</a>'
    fuentes = "\n".join(f'<li id="f-{k}">{html.escape(t)} <a href="{u_}">{html.escape(u_)}</a></li>'
                        for k, t, u_ in FUENTES)
    par = r['parroquias']
    datos_js = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    tabs = "\n".join(
        f'<button type="button" role="tab" id="t-{k}" aria-controls="p-{k}" '
        f'aria-selected="{"true" if k == "mapa" else "false"}" tabindex="{0 if k == "mapa" else -1}">'
        f'{t}</button>' for k, t in PESTANAS)

    # --- Nodos -------------------------------------------------------------
    n_esq, n_paso, n_fin = cl.get('esquina', 0), cl.get('paso', 0), cl.get('fin_calle', 0)
    n_otros_cli = cl.get('punto_propio', 0)
    ficha_nodos = _ficha(
        [(_n(n_esq), 'esquinas', '3 o más calles se cruzan'),
         (_n(n_paso), 'nodos de paso', 'curvas o cambios de la vía'),
         (_n(n_fin), 'fines de calle', 'fondo de una calle sin salida')],
        [('<i>g</i>(<i>n</i>)', 'número de vecinos distintos del nodo <i>n</i> (sin contar la ida y la vuelta dos veces)', ''),
         ('clase', 'esquina si <i>g</i> ≥ 3 · nodo de paso si <i>g</i> = 2 · fin de calle si <i>g</i> = 1', ''),
         ('total', 'esquinas + nodos de paso + fines de calle' + (' + puntos propios' if n_otros_cli else ''),
          f'{_n(n_esq)} + {_n(n_paso)} + {_n(n_fin)}' + (f' + {_n(n_otros_cli)}' if n_otros_cli else '')
          + f' = <b>{_n(r["n_puntos"])} puntos de OSM</b>')],
        [('', 'Red vial y nodos', 'OpenStreetMap, descarga del recorte', 'osm'),
         ('', 'Zona urbana (nodos cliente)', 'límite oficial de las 15 parroquias urbanas', 'gad')],
        ref)

    # --- Total -------------------------------------------------------------
    tipos = list(P.TASAS_NO_DOMICILIARIAS)
    n_tipo = {t: st['pois_por_tipo'].get(t, 0) for t in tipos}
    suma_e = " + ".join(f"{_n(n_tipo[t])} × {P.TASAS_NO_DOMICILIARIAS[t]:.2f}" for t in tipos)
    ficha_total = _ficha(
        [(_n(tot, 1), 't/día', 'basura que recogen las rutas domiciliarias'),
         (_n(dom, 1), 't', 'domiciliaria'), (_n(com, 1), 't', 'establecimientos')],
        [('<i>B</i>', '<i>D</i> + <i>E</i>', f'{_n(dom, 1)} + {_n(com, 1)} = <b>{_n(tot, 1)} t/día</b>'),
         ('<i>D</i>', '<i>P</i> × <i>u</i> × <i>g</i>',
          f'{_n(pob_c)} × {u:.4f} × {g} kg = {_n(dom * 1000)} kg = <b>{_n(dom, 1)} t/día</b>'),
         ('<i>E</i>', 'Σ <i>n<sub>i</sub></i> × <i>t<sub>i</sub></i>',
          f'{suma_e} = {_n(com * 1000)} kg = <b>{_n(com, 1)} t/día</b>')],
        [('<i>P</i>', 'Población del cantón Cuenca', f'{_n(pob_c)} hab', 'censo'),
         ('<i>u</i>', 'Proporción urbana', f'{u * 100:.2f} %', 'cvc'),
         ('<i>g</i>', 'Generación per cápita domiciliaria', f'{g} kg/hab/día', 'emac_pe'),
         ('<i>n<sub>i</sub></i>', 'Establecimientos de cada tipo en la zona urbana',
          ", ".join(f"{_n(n_tipo[t])} {ETIQUETA_TIPO[t].lower()}" for t in tipos), 'osm'),
         ('<i>t<sub>i</sub></i>', 'Tasa por tipo (pestaña Establecimientos)', 'kg/día por local', 'puno')],
        ref)
    excl_txt = ", ".join(f"{ETIQUETA_TIPO.get(t, t).lower()} ({n:,})"
                         for t, n in sorted(exc.items(), key=lambda x: -x[1])) or "ninguno"

    # --- Reparto por parroquia ------------------------------------------------
    suma_rho_a = st['poblacion_densidad_x_area']
    orden_par = sorted(par.items(), key=lambda kv: -kv[1]['poblacion'])
    def ecs_par(p):
        k = p['dom_t'] * 1000 / (p['calle_km'] * 1000)
        rho_a = p['densidad'] * p['area_ha']
        return _ficha(
            [(_n(p['poblacion']), 'hab', f'población de {html.escape(p["nombre"])}'),
             (_n(p['dom_t'] * 1000), 'kg/día', 'basura domiciliaria de la parroquia'),
             (f"{k:.4f}", 'kg/m', 'basura por metro de calle')],
            [('<i>P<sub>p</sub></i>', '<i>P<sub>u</sub></i> × (<i>ρ<sub>p</sub></i> × <i>A<sub>p</sub></i>) / Σ(<i>ρ</i> × <i>A</i>)',
              f'{_n(pob_u)} × ({p["densidad"]} × {_n(p["area_ha"], 1)}) / {_n(suma_rho_a)} '
              f'= {_n(pob_u)} × {_n(rho_a)} / {_n(suma_rho_a)} = <b>{_n(p["poblacion"])} hab</b>',
              'población de la parroquia: la población urbana del censo, repartida según densidad × área'),
             ('<i>D<sub>p</sub></i>', '<i>P<sub>p</sub></i> × <i>g</i>',
              f'{_n(p["poblacion"])} × {g} = <b>{_n(p["dom_t"] * 1000)} kg/día</b>',
              'basura domiciliaria que genera la parroquia en un día'),
             ('<i>k<sub>p</sub></i>', '<i>D<sub>p</sub></i> / <i>L<sub>p</sub></i>',
              f'{_n(p["dom_t"] * 1000)} kg / {_n(p["calle_km"] * 1000)} m = <b>{k:.4f} kg/m</b>',
              'basura que le toca a cada metro de calle de la parroquia')],
            [], ref)
    opciones = "".join(f'<option value="{kk}">{html.escape(p["nombre"])}</option>' for kk, p in orden_par)
    bloques_par = "".join(f'<div class="par-calc" data-par="{kk}"{"" if i == 0 else " hidden"}>{ecs_par(p)}</div>'
                          for i, (kk, p) in enumerate(orden_par))
    datos_par = _ficha([], [], [
        ('<i>P<sub>u</sub></i>', 'Población urbana = <i>P</i> × <i>u</i>', f'{_n(pob_u)} hab', 'censo'),
        ('<i>ρ<sub>p</sub></i>', 'Densidad de la parroquia', 'hab/ha, GAD Municipal 2024', 'cvc'),
        ('<i>A<sub>p</sub></i>', 'Área de la parroquia', 'ha, medida en la capa oficial', 'gad'),
        ('Σ(<i>ρ</i> × <i>A</i>)', 'Suma de densidad × área de las 15 parroquias: los habitantes que dan las densidades '
         'del GAD. No coincide exactamente con el censo; por eso solo se usa como proporción',
         f'{_n(suma_rho_a)} hab', 'cvc'),
        ('<i>g</i>', 'Generación per cápita domiciliaria', f'{g} kg/hab/día', 'emac_pe'),
        ('<i>L<sub>p</sub></i>', 'Metros de calle de la parroquia', 'm, medidos en el grafo de OSM', 'osm')], ref)
    filas_par = "\n".join(
        f"<tr><td>{html.escape(p['nombre'])}</td><td>{p['densidad']}</td><td>{_n(p['area_ha'], 1)}</td>"
        f"<td>{_n(p['poblacion'])}</td><td>{_n(p['dom_t'], 2)}</td><td>{_n(p['calle_km'], 1)}</td>"
        f"<td>{p['dom_t'] / p['calle_km']:.4f}</td></tr>" for _, p in orden_par)

    # --- Establecimientos -------------------------------------------------------
    filas_tasas = "".join(
        f"<tr><td>{ETIQUETA_TIPO[t]}</td>"
        f"<td>{_n(P.PUNO_2013[t]['kg_dia'], 2)} kg / {_n(P.PUNO_2013[t]['locales'])}</td>"
        f"<td><b>{P.TASAS_NO_DOMICILIARIAS[t]:.2f}</b></td><td>{_n(n_tipo[t])}</td>"
        f"<td>{_n(n_tipo[t] * P.TASAS_NO_DOMICILIARIAS[t])}</td></tr>" for t in tipos)
    ficha_estab = _ficha(
        [(_n(com, 1), 't/día', f'de {_n(sum(n_tipo.values()))} establecimientos de OSM')],
        [('<i>t<sub>i</sub></i>', '<i>K<sub>i</sub></i> / <i>m<sub>i</sub></i>', '',
          'tasa de un local del tipo <i>i</i>: basura del tipo en Puno entre sus locales'),
         ('<i>E</i>', 'Σ <i>n<sub>i</sub></i> × <i>t<sub>i</sub></i>', f'<b>{_n(com * 1000)} kg/día</b> (tabla)',
          'basura de todos los establecimientos de Cuenca en un día')],
        [('<i>K<sub>i</sub></i>', 'Basura del tipo <i>i</i> en Puno', 'kg/día', 'puno'),
         ('<i>m<sub>i</sub></i>', 'Locales del tipo <i>i</i> en Puno', 'locales', 'puno'),
         ('<i>n<sub>i</sub></i>', 'Locales del tipo <i>i</i> en la zona urbana de Cuenca', 'locales', 'osm')],
        ref)
    t_rest = P.TASAS_NO_DOMICILIARIAS['restaurante']
    t_rio = P.REFERENCIAS_TASAS['restaurante']['Riobamba 2025 (turísticos)']
    delta_rio = n_tipo['restaurante'] * (t_rio - t_rest) / 1000
    filas_ecuador = (
        f"<tr><td>Riobamba 2025 {ref('riobamba')}</td><td>13 restaurantes turísticos, todo su residuo</td>"
        f"<td>{t_rio:.2f} kg/día por restaurante</td><td>{t_rest:.2f}</td></tr>"
        f"<tr><td>Quito 2012 {ref('quito')}</td><td>generación comercial de toda la ciudad</td>"
        f"<td>{P.GPC_COMERCIAL_QUITO_KG} kg/hab/día → {_n(com_quito, 1)} t/día en Cuenca</td>"
        f"<td>{_n(com, 1)} t/día</td></tr>")

    # --- Esquinas: cálculo de una esquina real ----------------------------------------
    calles_de = defaultdict(list)
    for c in d['calles']:
        for ie in c['r']:
            calles_de[ie].append(c)
    locales_de = defaultdict(list)
    for e in d['establecimientos']:
        if e[4]:
            for ie, f in e[6]:
                locales_de[ie].append((e, f))
    nombres_esq = lambda i: textos_calles(d, d['esquinas'][i][7])
    cand = [i for i in range(len(d['esquinas']))
            if 3 <= len(calles_de[i]) <= 4 and 1 <= len(locales_de[i]) <= 3
            and any(f < 0.999 for _, f in locales_de[i]) and nombres_esq(i)]
    cand = cand or [i for i in range(len(d['esquinas'])) if calles_de[i]]
    cx, cy = -79.0045, -2.8985                     # centro histórico
    i_ej = min(cand, key=lambda i: (d['esquinas'][i][0] - cx) ** 2 + (d['esquinas'][i][1] - cy) ** 2)
    e_ej = d['esquinas'][i_ej]
    terminos, valores_t = [], []
    for c in calles_de[i_ej]:
        s_ = 1 / len(c['r'])
        k = c['kg'] / c['L'] if c['L'] else 0
        terminos.append(f'{"½" if len(c["r"]) == 2 else "1"} × {_n(c["L"], 1)} × {k:.4f}')
        valores_t.append(s_ * c['kg'])
    for e, f in locales_de[i_ej]:
        terminos.append(f'{f:.2f} × {e[3]:.2f}')
        valores_t.append(f * e[3])
    nom_ej = nombres_esq(i_ej) or 'calles sin nombre en OSM'
    assert abs(sum(valores_t) - e_ej[2]) < 0.01, "el ejemplo de esquina no cuadra con su total"
    detalle_ej = "".join(
        f"<tr><td>{html.escape(tramo_hasta(d, c, i_ej))}</td><td>{'½' if len(c['r']) == 2 else '1'}</td>"
        f"<td>{_n(c['L'], 1)}</td><td>{c['kg'] / c['L']:.4f}</td><td>{c['kg'] / len(c['r']):.3f}</td></tr>"
        for c in calles_de[i_ej]) + "".join(
        f"<tr><td>{html.escape(e[5] or 'Sin nombre')} ({html.escape(e[7].lower())})</td><td>{f:.2f}</td>"
        f"<td></td><td>{e[3]:.2f} kg</td><td>{f * e[3]:.3f}</td></tr>" for e, f in locales_de[i_ej])
    suma_esq = sum(e[2] for e in d['esquinas']) / 1000
    ficha_esq = _ficha(
        [(f"{e_ej[2]:.2f}", 'kg/día', f'esquina de {html.escape(nom_ej)} (ejemplo)'),
         (_n(r['n_esquinas']), 'esquinas', 'reciben basura'),
         (_n(suma_esq, 1), 't/día', 'suman entre todas: igual al total')],
        [('<i>B<sub>A</sub></i>', 'Σ<sub>calles</sub> <i>s</i> × <i>L</i> × <i>k<sub>p</sub></i> + Σ<sub>locales</sub> <i>f</i> × <i>t<sub>i</sub></i>',
          f'{" + ".join(terminos)} = <b>{e_ej[2]:.2f} kg/día</b>',
          'basura de la esquina <i>A</i>: la de cada calle que llega a ella, más la de los locales de esas calles'),
         ('<i>s</i>', '½ si la calle termina en dos esquinas · 1 si es una calle sin salida', '',
          'parte de la basura de la calle que va a esta esquina'),
         ('<i>f</i>', '1 − <i>x</i>, para un local a una fracción <i>x</i> del largo de la calle desde <i>A</i>', '',
          'parte de la basura del local que va a esta esquina')],
        [('<i>L</i>', 'Largo de la calle, de esquina a esquina', 'm, del grafo de OSM', 'osm'),
         ('<i>k<sub>p</sub></i>', 'Basura por metro de calle de su parroquia', 'kg/m (pestaña Reparto)', ''),
         ('<i>t<sub>i</sub></i>', 'Tasa del local', 'kg/día (pestaña Establecimientos)', 'puno'),
         ('<i>x</i>', 'Posición del local en su calle', 'de 0 (en <i>A</i>) a 1 (en la otra esquina)', 'osm')],
        ref)

    # --- Compactación ---------------------------------------------------------------
    fusion_m = r.get('fusion_m', 80)
    ficha_comp = _ficha(
        [(_n(r['n_esquinas']), 'esquinas con basura', 'donde se deja la basura'),
         (_n(r['n_finales']), 'clientes', 'paradas del camión')],
        [('cliente', f'una esquina, o varias esquinas de la misma calle a ≤ {fusion_m:.0f} m entre sí por la red, en ambos sentidos', '',
          'el camión se detiene una vez y recoge la basura de todas'),
         ('<i>B</i><sub>cliente</sub>', 'Σ <i>B<sub>A</sub></i> de sus esquinas', '', 'basura del cliente'),
         ('clientes', 'esquinas con basura − esquinas que se unen a otra',
          f'{_n(r["n_esquinas"])} − {_n(r["n_fusiones"])} = <b>{_n(r["n_finales"])}</b>', '')],
        [('', 'Puntos de OSM en la zona urbana', _n(r['n_puntos']), 'osm'),
         ('', 'Clientes de la compactación por puntos (modelo anterior)', _n(r['n_clientes_old']), '')],
        ref)

    # --- Reparto equitativo -------------------------------------------------------------
    par_eq = d['par_eq']                       # [nombre, B_p, Q_p, B_p / Q_p, P_p] por parroquia
    orden_eq = sorted(range(len(par_eq)), key=lambda k: -par_eq[k][1])
    B_eq = sum(x[1] for x in par_eq)
    P_eq = sum(x[4] for x in par_eq)
    def ficha_par_eq(k):
        nom, bp, qp, be, pp = par_eq[k]
        return _ficha(
            [(f"{be:.2f}", 'kg/día', f'en cada esquina de {html.escape(nom)}'),
             (_n(bp), 'kg/día', 'basura total de la parroquia'),
             (_n(qp), 'esquinas', 'con basura en la parroquia')],
            [('<i>B<sub>p</sub></i>', '<i>B</i> × <i>P<sub>p</sub></i> / <i>P<sub>u</sub></i>',
              f'{_n(B_eq)} × {_n(pp)} / {_n(P_eq)} = <b>{_n(bp, 1)} kg/día</b>',
              'basura de la parroquia: el total de la ciudad, repartido solo por población'),
             ('<i>B<sub>A</sub></i>', '<i>B<sub>p</sub></i> / <i>Q<sub>p</sub></i>',
              f'{_n(bp, 1)} kg / {_n(qp)} esquinas = <b>{be:.2f} kg/día</b>',
              'basura de cada esquina: la de su parroquia, en partes iguales')],
            [], ref)
    opciones_eq = "".join(f'<option value="{k}">{html.escape(par_eq[k][0])}</option>' for k in orden_eq)
    bloques_eq = "".join(f'<div class="eq-calc" data-par="{k}"{"" if j == 0 else " hidden"}>{ficha_par_eq(k)}</div>'
                         for j, k in enumerate(orden_eq))
    datos_eq = _ficha([], [], [
        ('<i>B</i>', 'Basura total de la ciudad: la misma del modelo, para comparar con la misma carga',
         f'{_n(B_eq)} kg/día (pestaña Basura total)', ''),
        ('<i>P<sub>p</sub></i>', 'Población de la parroquia', 'hab (pestaña Reparto por parroquia)', 'censo'),
        ('<i>P<sub>u</sub></i>', 'Población urbana', f'{_n(P_eq)} hab', 'censo'),
        ('<i>Q<sub>p</sub></i>', 'Esquinas con basura de la parroquia', 'esquinas, del grafo de OSM', 'osm')], ref)
    filas_eq = "".join(f"<tr><td>{html.escape(par_eq[k][0])}</td><td>{_n(par_eq[k][4])}</td><td>{_n(par_eq[k][1])}</td>"
                       f"<td>{_n(par_eq[k][2])}</td><td>{par_eq[k][3]:.2f}</td></tr>" for k in orden_eq)

    # --- Modelo frente a equitativo ------------------------------------------------------
    tot_kg = sum(e[2] for e in d['esquinas'])
    cambia = sum(abs(e[2] - e[8]) for e in d['esquinas']) / 2 / 1000
    # Ejemplo: la esquina con menos y la con más basura del modelo, en la parroquia del
    # ejemplo de la pestaña Esquinas.
    k_ej = e_ej[9]
    misma = [i for i, e in enumerate(d['esquinas']) if e[9] == k_ej and calles_de[i]]
    i_min = min(misma, key=lambda i: d['esquinas'][i][2])
    i_max = max(misma, key=lambda i: d['esquinas'][i][2])
    def resumen_esq(i):
        cs = calles_de[i]
        return dict(nombre=nombres_esq(i) or 'calles sin nombre', calles=len(cs),
                    metros=sum(c['L'] / len(c['r']) for c in cs), locales=len(locales_de[i]),
                    modelo=d['esquinas'][i][2], eq=d['esquinas'][i][8])
    ej2 = [resumen_esq(i_min), resumen_esq(i_max)]
    ficha_comp_eq = _ficha(
        [(_n(cambia, 1), 't/día', f'de {_n(tot, 1)} t cambian de esquina al pasar de una versión a otra '
          f'({cambia / tot * 100:.0f} %)')],
        [('<i>B<sub>A</sub></i> modelo', 'Σ <i>s</i> × <i>L</i> × <i>k<sub>p</sub></i> + Σ <i>f</i> × <i>t<sub>i</sub></i>', '',
          'cada esquina recibe la basura de sus calles y de sus locales'),
         ('<i>B<sub>A</sub></i> equitativo', '<i>B<sub>p</sub></i> / <i>Q<sub>p</sub></i>', '',
          'todas las esquinas de la parroquia reciben lo mismo, con B_p = B × P_p / P_u'),
         ('cambia', '½ Σ |<i>B<sub>A</sub></i> modelo − <i>B<sub>A</sub></i> equitativo|',
          f'<b>{_n(cambia, 1)} t</b> de {_n(tot, 1)} t', 'basura que una versión pone en otra esquina que la otra')],
        [], ref)

    nota_fusion = (
        '<p class="nota">En este grafo ninguna esquina queda a menos de esa distancia de otra de su calle: '
        'esquinas y clientes coinciden.</p>' if r['n_fusiones'] == 0 else
        f'<p class="nota">Para que cada esquina sea su propio cliente: <code>main.py --fusion-m 0</code> '
        f'(y <code>presentacion.py --fusion-m 0</code>).</p>')

    cuerpo = f"""
<header class="barra">
  <div class="titulo">
    <h1>Dónde se pone la basura y cuánta es</h1>
    <p>Modelo de demanda de la zona urbana de Cuenca</p>
  </div>
  <nav class="pestanas" role="tablist" aria-label="Secciones">{tabs}</nav>
</header>

<section class="panel panel-mapa" id="p-mapa" role="tabpanel" aria-labelledby="t-mapa">
  <aside class="lateral" aria-label="Capas del mapa">
    <dl class="cifras">
      <div><dt>Puntos de OSM</dt><dd>{r['n_puntos']:,}</dd></div>
      <div><dt>Esquinas con basura</dt><dd>{r['n_esquinas']:,}</dd></div>
      <div><dt>Clientes (paradas)</dt><dd>{r['n_finales']:,}</dd></div>
      <div><dt>Basura por día</dt><dd>{_n(tot, 1)} t</dd></div>
    </dl>
    <fieldset class="fondos rep">
      <legend>Reparto de la basura</legend>
      <label><input type="radio" name="reparto" value="modelo" checked> Modelo (calles y locales)</label>
      <label><input type="radio" name="reparto" value="equitativo"> Equitativo (igual por esquina en cada parroquia)</label>
    </fieldset>
    <div id="capas"></div>
    <fieldset class="fondos">
      <legend>Fondo del mapa</legend>
      <div id="fondos"></div>
      <form id="clave-form" class="clave">
        <label for="clave-carto">Clave de CARTO</label>
        <div><input id="clave-carto" type="password" autocomplete="off" placeholder="Pega tu clave"><button type="submit">Usar</button></div>
        <small>Gratuita para uso no comercial: <a href="https://carto.com/basemaps/apikey" target="_blank" rel="noopener">carto.com/basemaps/apikey</a>. Queda guardada en este navegador.</small>
      </form>
      <p class="aviso" id="aviso-fondo" hidden>Este fondo no está cargando. Revisa la clave de CARTO o, para OpenStreetMap, abre la página con <code>python -X utf8 src\\presentacion.py --solo-servir</code>. El fondo de Esri siempre carga.</p>
    </fieldset>
  </aside>
  <div class="zona-mapa">
    <div id="mapa" class="mapa-grande" tabindex="0" aria-label="Mapa de la zona urbana"></div>
    <div class="info" id="info" aria-live="polite">
      <p class="vacio">Haz clic en un punto, una esquina, un cliente, una calle o un establecimiento para ver su basura y a dónde va.</p>
    </div>
  </div>
</section>

<section class="panel" id="p-nodos" role="tabpanel" aria-labelledby="t-nodos" hidden>
  <h2>Nodos de OpenStreetMap</h2>
  {ficha_nodos}
  {_ver('puntos_clase,parroquias,especiales', 'centro', 'Ver la clasificación en el mapa')}
  <details><summary>Más detalle</summary>
    <p>Cada nodo del grafo trae del recorte su tipo: <em>cliente</em> (dentro del límite urbano), <em>tránsito</em> (camino al relleno), garaje o relleno, y su parroquia. Solo los nodos cliente se clasifican.</p>
    <p>OSM agrega nodos en medio de una calle para dibujar curvas o marcar un cambio de nombre, carriles o sentido: esos son los nodos de paso, y no reciben basura.</p>
    <p>Tránsito, garaje y relleno: {cl.get('transito', 0) + cl.get('estacion', 0) + cl.get('relleno', 0):,} nodos, fuera del servicio.</p>
  </details>
</section>

<section class="panel" id="p-total" role="tabpanel" aria-labelledby="t-total" hidden>
  <h2>Basura total</h2>
  {ficha_total}
  <p class="nota">No incluye grandes generadores (mercados, universidades, escuelas y colegios, hospitales, centros comerciales, supermercados): la EMAC los atiende con un servicio aparte {ref('emac_serv')} {ref('ordenanza')}.</p>
  <details><summary>Más detalle: comparación con lo que recolecta la EMAC</summary>
    <figure class="grafico">{svg_cascada(r)}
      <figcaption>La EMAC recolecta {P.RECOLECCION_EMAC_T_DIA:.0f} t/día en todo el cantón {ref('emac_serv')}. Restando la parte rural ({_n(P.POBLACION_CANTON_2022 * P.PROPORCION_RURAL)} hab × {P.GPC_RURAL_KG} kg {ref('fiallo')}) quedan {_n(st['recoleccion_emac_urbana_estimada_kg'] / 1000, 1)} t urbanas. La barra roja es lo que no recogen las rutas domiciliarias o que OSM no registra.</figcaption>
    </figure>
    <p>Grandes generadores registrados en OSM y excluidos: {excl_txt}.</p>
    <p>Modelo anterior (puntos de OSM y tasas heredadas): {_n(old_tot, 1)} t/día. Diferencia: {_n(old_gg, 1)} t de mercados, universidades y centros educativos, hoy excluidos, y {_n(old_tot - tot - old_gg, 1)} t por el cambio de tasas de los demás locales.</p>
  </details>
</section>

<section class="panel" id="p-reparto" role="tabpanel" aria-labelledby="t-reparto" hidden>
  <h2>Reparto de la basura domiciliaria por parroquia</h2>
  <label class="selector">Parroquia <select id="sel-par">{opciones}</select></label>
  {bloques_par}
  {datos_par}
  <p class="siguiente">Con <i>k<sub>p</sub></i> se calcula la basura de cada calle y de cada esquina: <a href="#esquinas" data-ir="esquinas">pestaña Esquinas</a>.</p>
  {_ver('parroquias_color,parroquias', 'ciudad', 'Ver las parroquias en el mapa')}
  <details><summary>Más detalle: las 15 parroquias</summary>
    <table>
      <thead><tr><th>Parroquia</th><th><i>ρ<sub>p</sub></i> (hab/ha)</th><th><i>A<sub>p</sub></i> (ha)</th><th><i>P<sub>p</sub></i> (hab)</th><th><i>D<sub>p</sub></i> (t/día)</th><th><i>L<sub>p</sub></i> (km)</th><th><i>k<sub>p</sub></i> (kg/m)</th></tr></thead>
      <tbody>{filas_par}</tbody>
    </table>
    <p>Por metro de calle, porque a igual densidad más calle significa más casas frente a ella.</p>
  </details>
</section>

<section class="panel" id="p-establecimientos" role="tabpanel" aria-labelledby="t-establecimientos" hidden>
  <h2>Establecimientos</h2>
  {ficha_estab}
  <table class="tasas">
    <thead><tr><th>Tipo</th><th><i>K<sub>i</sub></i> / <i>m<sub>i</sub></i> (Puno)</th><th><i>t<sub>i</sub></i> (kg/día)</th><th><i>n<sub>i</sub></i> (OSM)</th><th><i>n<sub>i</sub></i> × <i>t<sub>i</sub></i> (kg/día)</th></tr></thead>
    <tbody>{filas_tasas}<tr class="suma"><td>Total</td><td></td><td></td><td>{_n(sum(n_tipo.values()))}</td><td>{_n(com * 1000)}</td></tr></tbody>
  </table>
  <h3>Contraste con estudios de Ecuador</h3>
  <table class="datos">
    <thead><tr><th>Estudio</th><th>Qué midió</th><th>Valor</th><th>En el modelo</th></tr></thead>
    <tbody>{filas_ecuador}</tbody>
  </table>
  <p class="nota">No se usan como base porque no dan una tasa por tipo de local: Riobamba solo midió restaurantes turísticos y Quito da un total por habitante. Si los {_n(n_tipo['restaurante'])} restaurantes tuvieran la tasa de Riobamba, <i>E</i> subiría {_n(delta_rio, 1)} t y el total pasaría de {_n(tot, 1)} a {_n(tot + delta_rio, 1)} t/día ({delta_rio / tot * 100:+.0f} %).</p>
  {_ver('establecimientos,excluidos,esquinas,parroquias', 'centro', 'Ver los establecimientos en el mapa')}
  <details><summary>Más detalle: por qué Puno</summary>
    <p>Estudio de caracterización con la metodología del MINAM, con muestreo por tipo y tamaño de local {ref('puno')}. Puno es andina y su generación domiciliaria (0.53 kg/hab/día) es parecida a la de Cuenca (0.576).</p>
    <figure class="grafico">{svg_tasas()}
      <figcaption><span class="ley l-adop"></span> tasa usada (Puno) <span class="ley l-rango"></span> rango en Puno por tamaño de local <span class="ley l-otro"></span> Segunda Jerusalén 2019 {ref('sj')} y Riobamba 2025 {ref('riobamba')} <span class="ley l-her"></span> tasa heredada sin fuente.</figcaption>
    </figure>
    <p>OSM no registra todos los locales: la cifra de Quito sugiere que falta una parte, que queda fuera del modelo. La basura domiciliaria es el {dom / tot * 100:.0f} % de la de las rutas. Las farmacias de OSM (<code>amenity=pharmacy</code>) cuentan como comercio.</p>
  </details>
</section>

<section class="panel" id="p-esquinas" role="tabpanel" aria-labelledby="t-esquinas" hidden>
  <h2>Basura de cada esquina</h2>
  {ficha_esq}
  <table class="tasas">
    <thead><tr><th>Ejemplo: esquina de {html.escape(nom_ej)}</th><th>Parte para esta esquina (<i>s</i> o <i>f</i>)</th><th><i>L</i> (m)</th><th><i>k<sub>p</sub></i> (kg/m) o <i>t<sub>i</sub></i></th><th>Aporta (kg/día)</th></tr></thead>
    <tbody>{detalle_ej}<tr class="suma"><td>Total de la esquina</td><td></td><td></td><td></td><td>{e_ej[2]:.3f}</td></tr></tbody>
  </table>
  <p class="nota">½: la calle va de esta esquina a otra y su basura se reparte mitad para cada una. 1: calle sin salida, toda para esta esquina. En los locales, la fracción de su basura que va a esta esquina según dónde está en la calle.</p>
  <button type="button" class="ver" data-capas="calles,esquinas,establecimientos,reparto" data-vista="esquina:{i_ej}">Ver esta esquina en el mapa</button>
  <p class="siguiente">Todas las esquinas se calculan igual; en el mapa, haz clic en cualquiera para ver su basura y sus locales. Si dos esquinas cercanas se unen en una sola parada, la parada suma las dos: <a href="#compactacion" data-ir="compactacion">pestaña Compactación</a>.</p>
  <details><summary>Más detalle</summary>
    <figure class="esquema">{svg_esquema()}</figure>
    <p>Una calle es la cadena de tramos de OSM entre dos esquinas, con todos sus nodos de paso. Ningún nodo de paso ni fin de calle recibe basura.</p>
    <p>Una calle sin esquinas (un callejón que sale de un nodo de tránsito) queda como su propio punto. Un anillo sin esquinas (una rotonda aislada) toma uno de sus nodos como esquina.</p>
  </details>
</section>

<section class="panel" id="p-equitativo" role="tabpanel" aria-labelledby="t-equitativo" hidden>
  <h2>Basura de cada esquina: reparto equitativo</h2>
  <p class="entrada">El total de la ciudad se reparte entre parroquias solo por población, sin tipos de local, y cada parroquia lo divide en partes iguales entre sus esquinas.</p>
  <label class="selector">Parroquia <select id="sel-eq">{opciones_eq}</select></label>
  {bloques_eq}
  {datos_eq}
  <button type="button" class="ver" data-capas="esquinas,parroquias" data-vista="ciudad" data-reparto="equitativo">Ver el reparto equitativo en el mapa</button>
  <p class="siguiente">Para correr las rutas con esta versión: <code>main.py --reparto equitativo</code>.</p>
  <details><summary>Más detalle: las 15 parroquias</summary>
    <table>
      <thead><tr><th>Parroquia</th><th><i>P<sub>p</sub></i> (hab)</th><th><i>B<sub>p</sub></i> (kg/día)</th><th><i>Q<sub>p</sub></i> (esquinas)</th><th><i>B<sub>A</sub></i> (kg/día)</th></tr></thead>
      <tbody>{filas_eq}</tbody>
    </table>
  </details>
</section>

<section class="panel" id="p-comparacion" role="tabpanel" aria-labelledby="t-comparacion" hidden>
  <h2>Modelo frente a reparto equitativo</h2>
  <p class="entrada">Las dos versiones tienen el mismo total de la ciudad. El modelo reparte por metro de calle y ubica la basura de cada local; el equitativo da lo mismo a cada esquina de una parroquia.</p>
  <h3>Dos esquinas de {html.escape(par_eq[k_ej][0])}</h3>
  <figure class="grafico">{svg_ejemplo_eq(ej2)}
    <figcaption><span class="ley l-mod2"></span> modelo: según sus calles y sus locales <span class="ley l-eq"></span> equitativo: {par_eq[k_ej][3]:.1f} kg en cada esquina de la parroquia.</figcaption>
  </figure>
  <h3>Todas las esquinas: cuánto les da el modelo frente al equitativo</h3>
  <figure class="grafico">{svg_dif_eq(d['esquinas'])}
    <figcaption>Por ejemplo, "menos de la mitad" son las esquinas a las que el modelo da menos de la mitad de lo que les da el reparto equitativo: esquinas con poca calle a su cargo y sin locales.</figcaption>
  </figure>
  {ficha_comp_eq}
  <button type="button" class="ver" data-capas="dif_eq,parroquias" data-vista="ciudad">Ver la diferencia esquina por esquina</button>
  <p class="nota">Los costos de las rutas con cada versión salen de <code>main.py</code> y <code>main.py --reparto equitativo</code>, con la misma semilla.</p>
</section>

<section class="panel" id="p-compactacion" role="tabpanel" aria-labelledby="t-compactacion" hidden>
  <h2>Esquinas y clientes</h2>
  <p class="entrada">La esquina es donde se deja la basura; el cliente es la parada del camión. Cuando dos esquinas de la misma calle están muy cerca, el camión las atiende en una sola parada: dos esquinas, un cliente.</p>
  {ficha_comp}
  {nota_fusion}
  {_ver('finales,fusiones,parroquias', 'centro', 'Ver los clientes en el mapa')}
  <details><summary>Más detalle</summary>
    <p>La basura de los callejones ya está en su esquina de entrada, así que no hace falta otra regla. Cada punto de OSM queda atendido por un cliente, y el programa lo verifica en cada corrida.</p>
  </details>
</section>

<section class="panel" id="p-fuentes" role="tabpanel" aria-labelledby="t-fuentes" hidden>
  <h2>Fuentes</h2>
  <ol class="fuentes">{fuentes}</ol>
  <p class="nota">Generada por <code>src/presentacion.py</code>. Capas en GeoJSON en la carpeta <code>capas/</code>. Metodología: <code>docs/02_demanda.md</code>.</p>
</section>
"""
    return PLANTILLA.replace("__CUERPO__", cuerpo).replace("__DATOS__", datos_js)


PLANTILLA = r"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Demanda en las esquinas</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Public+Sans:ital,wght@0,400;0,600;0,800;1,400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<style>
:root {
  --papel: #F5F7F8; --blanco: #FFFFFF; --tinta: #1C2B36; --tenue: #5B6B76; --linea: #D5DDE2;
  --domo: #2F5DA8; --rio: #3B8C6E; --ocre: #C08A22; --gris: #9AA4AB; --excl: #A8455A;
  --fondo-mapa: #E9EEF1; --alto-barra: 104px;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--papel); color: var(--tinta);
  font: 400 16px/1.6 "Public Sans", system-ui, sans-serif; font-variant-numeric: tabular-nums; }
a { color: var(--domo); }
:focus-visible { outline: 3px solid var(--ocre); outline-offset: 2px; }
.barra { position: sticky; top: 0; z-index: 1100; background: var(--blanco); border-bottom: 1px solid var(--linea); }
.titulo { display: flex; gap: 16px; align-items: baseline; flex-wrap: wrap; padding: 12px 24px 4px; }
.titulo h1 { font-size: 22px; font-weight: 800; letter-spacing: -0.01em; margin: 0; }
.titulo p { margin: 0; color: var(--tenue); font-size: 14px; }
.pestanas { display: flex; gap: 2px; padding: 0 16px; overflow-x: auto; scrollbar-width: thin; }
.pestanas button { font: 600 14px "Public Sans", sans-serif; color: var(--tenue); background: none;
  border: 0; border-bottom: 3px solid transparent; padding: 10px 10px 9px; cursor: pointer; white-space: nowrap; }
.pestanas button:hover { color: var(--tinta); }
.pestanas button[aria-selected="true"] { color: var(--domo); border-bottom-color: var(--domo); }
.panel { max-width: 900px; margin: 0 auto; padding: 32px 24px 64px; }
.panel[hidden] { display: none; }
.panel > p, .panel > ul, .panel > ol, .clases { max-width: 70ch; }
.ficha { display: grid; grid-template-columns: minmax(0, 1fr); gap: 18px; margin: 4px 0 18px;
  padding: 20px 0 6px; border-top: 3px solid var(--tinta); }
.valores { display: flex; flex-wrap: wrap; gap: 8px 40px; }
.valores:empty, .ecs:empty { display: none; }
.valor { display: block; }
.valor .num { font-size: 48px; line-height: 1; font-weight: 800; letter-spacing: -0.02em; }
.valor:first-child .num { color: var(--domo); }
.valor .uni { font-size: 18px; font-weight: 600; }
.valor .que { display: block; font-size: 14px; color: var(--tenue); margin-top: 4px; max-width: 26ch; }
.ecs { display: grid; grid-template-columns: max-content max-content minmax(0, 1fr); gap: 6px 10px;
  font-size: 18px; line-height: 1.45; align-items: baseline; }
.ec { display: contents; }
.ec .izq { text-align: right; font-weight: 600; }
.ec.rem .der { color: var(--domo); font-variant-numeric: tabular-nums; }
.ec.rem .der b { color: var(--tinta); }
.ec + .ec:not(.rem) > * { padding-top: 8px; }
table.datos { font-size: 14px; margin: 0 0 16px; }
table.datos th, table.datos td { vertical-align: top; text-align: left; }
table.datos td.sim { width: 5.5em; font-weight: 600; white-space: nowrap; }
table.datos td:last-child, table.datos th:last-child { text-align: left; width: 4.5em; }
table.tasas { margin-top: 0; }
table.tasas tr.suma td { font-weight: 800; border-top: 2px solid var(--tinta); }
.entrada { font-size: 18px; margin: -4px 0 14px; }
.siguiente { font-size: 16px; margin: 12px 0; }
.panel h3 { font-size: 18px; margin: 26px 0 6px; }
.b-mod { fill: var(--domo); } .b-eq { fill: var(--ocre); }
.l-mod2 { background: var(--domo); } .l-eq { background: var(--ocre); }
.rep { margin: 0 0 12px; padding-bottom: 10px; border-bottom: 1px solid var(--linea); }
.calc { width: 100%; font-size: 12.5px; margin: 6px 0; }
.calc th, .calc td { padding: 3px 4px; }
.calc td:first-child { max-width: 140px; }
.calc tr.suma td { font-weight: 800; border-top: 2px solid var(--tinta); }
.formula-info { font-size: 13px; margin: 4px 0; }
.formula-info b { color: var(--domo); }
.enlace-btn { font: 600 13px "Public Sans", sans-serif; color: var(--domo); background: none; border: 0; padding: 0; cursor: pointer; text-decoration: underline; }
.ec .desc { display: block; font-size: 13px; line-height: 1.35; color: var(--tenue); margin-top: 2px; }
.selector { display: inline-flex; gap: 10px; align-items: center; font-weight: 600; margin: 0 0 6px; }
.selector select { font: inherit; padding: 4px 8px; border: 1px solid var(--linea); border-radius: 4px; background: var(--blanco); }
.par-calc .ficha { border-top-width: 1px; padding-top: 14px; }
details { margin: 18px 0; border-top: 1px solid var(--linea); padding-top: 10px; }
details summary { cursor: pointer; color: var(--domo); font-weight: 600; }
details[open] summary { margin-bottom: 10px; }
.b-nodos { fill: var(--excl); } .b-pob { fill: var(--rio); }
.l-nodos { background: var(--excl); } .l-pob { background: var(--rio); }
h2 { font-size: 28px; line-height: 1.2; font-weight: 800; letter-spacing: -0.01em; margin: 0 0 16px; }
.nota { color: var(--tenue); font-size: 15px; }
.panel-mapa { max-width: none; padding: 0; display: grid; grid-template-columns: 320px 1fr;
  height: calc(100vh - var(--alto-barra)); }
.lateral { overflow-y: auto; background: var(--blanco); border-right: 1px solid var(--linea); padding: 16px; font-size: 14px; }
.zona-mapa { position: relative; min-height: 0; }
.mapa-grande { height: 100%; background: var(--fondo-mapa); }
.mapa-grande:focus-visible { outline: 2px solid var(--ocre); outline-offset: -2px; }
.cifras { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 12px; margin: 0 0 14px;
  padding-bottom: 14px; border-bottom: 1px solid var(--linea); }
.cifras dt { font-size: 12px; color: var(--tenue); }
.cifras dd { margin: 0; font-size: 22px; font-weight: 800; }
.grupo { margin: 0 0 12px; }
.grupo h3 { font-size: 13px; font-weight: 600; color: var(--tenue); margin: 10px 0 4px; }
.capa { display: flex; align-items: center; gap: 8px; padding: 3px 0; cursor: pointer; }
.capa input { margin: 0; accent-color: var(--domo); }
.capa .n { margin-left: auto; color: var(--tenue); font-size: 12px; }
.sw { width: 12px; height: 12px; border-radius: 50%; flex: none; }
.sw.linea { border-radius: 2px; height: 4px; width: 16px; }
.sw.anillo { background: none !important; border: 2px solid; }
.escala { display: flex; margin: 2px 0 4px 20px; font-size: 11px; color: var(--tenue); }
.escala span { flex: 1; text-align: center; padding-top: 12px; position: relative; }
.escala span::before { content: ""; position: absolute; top: 0; left: 1px; right: 1px; height: 9px; background: var(--c); }
.fondos { border: 0; padding: 0; margin: 12px 0; }
.fondos legend { font-size: 13px; font-weight: 600; color: var(--tenue); padding: 0; margin-bottom: 4px; }
.fondos label { display: block; padding: 2px 0; cursor: pointer; }
.fondos small { color: var(--tenue); }
.clave { margin: 8px 0 4px; }
.clave label { font-size: 13px; font-weight: 600; color: var(--tenue); }
.clave div { display: flex; gap: 6px; margin: 3px 0; }
.clave input { flex: 1; min-width: 0; font: inherit; padding: 4px 6px; border: 1px solid var(--linea); border-radius: 4px; }
.clave button { font: 600 13px "Public Sans", sans-serif; border: 0; border-radius: 4px; background: var(--domo); color: #fff; padding: 4px 10px; cursor: pointer; }
.clave small { display: block; font-size: 12px; color: var(--tenue); }
.aviso { background: #FBF3E2; border-left: 3px solid var(--ocre); padding: 6px 8px; font-size: 13px; }
.info { position: absolute; z-index: 1000; top: 12px; right: 12px; width: 370px; max-height: calc(100% - 60px);
  overflow-y: auto; background: rgba(255,255,255,.97); border: 1px solid var(--linea); border-radius: 6px;
  padding: 10px 12px; font-size: 14px; box-shadow: 0 2px 8px rgba(28,43,54,.12); }
.info .cerrar { float: right; border: 0; background: none; font-size: 18px; line-height: 1; cursor: pointer; color: var(--tenue); }
.info h4 { margin: 0 0 4px; font-size: 15px; }
.info dl { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: 3px 10px; margin: 6px 0; }
.info dt { color: var(--tenue); } .info dd { margin: 0; text-align: right; font-weight: 600; }
.vacio { color: var(--tenue); }
.info h5 { font-size: 13px; margin: 10px 0 2px; color: var(--tenue); font-weight: 600; }
.lista { list-style: none; margin: 0; padding: 0; }
.lista li { display: flex; justify-content: space-between; gap: 8px; border-top: 1px solid var(--linea); padding: 4px 0; }
.lista small { display: block; color: var(--tenue); font-size: 12px; }
.lista b { white-space: nowrap; }
.info dd small { color: var(--tenue); font-weight: 400; }
.ver { font: 600 15px "Public Sans", sans-serif; color: var(--blanco); background: var(--domo);
  border: 0; border-radius: 4px; padding: 10px 16px; cursor: pointer; margin: 8px 0 16px; }
.ver:hover { background: #244C8C; }
.clases { list-style: none; padding: 0; }
.clases li { margin: 4px 0; }
.k { display: inline-block; width: 12px; height: 12px; border-radius: 50%; margin-right: 8px; vertical-align: -1px; }
.k-esquina { background: var(--domo); } .k-paso { background: var(--gris); }
.k-fin_calle { background: var(--ocre); } .k-transito { background: var(--excl); }
.esquema { margin: 0 0 20px; }
.esquema svg { width: 100%; max-width: 720px; display: block; }
figure figcaption { font-size: 15px; color: var(--tenue); max-width: 70ch; margin-top: 6px; }
.e-calle { stroke: var(--linea); stroke-width: 22; stroke-linecap: round; }
.e-cruce { stroke-width: 18; }
.e-casas rect { fill: #fff; stroke: var(--gris); }
.e-flecha { fill: none; stroke: var(--rio); stroke-width: 3; }
.e-txt { font: 800 20px "Public Sans", sans-serif; fill: var(--rio); }
.e-paso { fill: #fff; stroke: var(--gris); stroke-width: 2; }
.e-esq { fill: var(--domo); }
.e-lbl { font: 600 14px "Public Sans", sans-serif; fill: var(--tinta); }
.embudo { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); margin: 20px 0;
  border-top: 2px solid var(--tinta); max-width: 760px; }
.embudo div { padding: 12px 16px 4px 0; }
.embudo dt { font-size: 14px; color: var(--tenue); }
.embudo dd { margin: 2px 0 0; font-size: 28px; font-weight: 800; }
figure.grafico { margin: 22px 0; }
figure.grafico svg { width: 100%; display: block; }
svg .lbl { font: 400 13px "Public Sans", sans-serif; fill: var(--tinta); }
svg .val { font: 600 13px "Public Sans", sans-serif; fill: var(--tinta); }
svg .tick { font: 400 11px "Public Sans", sans-serif; fill: var(--tenue); }
svg .grid { stroke: var(--linea); }
svg .ref { stroke: var(--rio); stroke-dasharray: 4 3; stroke-width: 1.5; }
.b-total { fill: var(--tinta); } .b-fuera { fill: var(--excl); opacity: .8; }
.b-dom { fill: var(--rio); } .b-com { fill: var(--ocre); } .b-modelo { fill: var(--domo); }
.rango { stroke: var(--ocre); stroke-width: 8; stroke-linecap: round; opacity: .35; }
.p-adop { fill: var(--ocre); } .p-otro { fill: #fff; stroke: var(--tinta); stroke-width: 2; }
.p-her { fill: var(--gris); } .p-uni { fill: var(--excl); } .p-mod { fill: var(--rio); }
.enlace { stroke: var(--linea); stroke-width: 3; }
.ley { display: inline-block; width: 12px; height: 12px; margin: 0 4px 0 12px; vertical-align: -1px; }
.ley:first-child { margin-left: 0; }
.l-adop { background: var(--ocre); transform: rotate(45deg) scale(.8); }
.l-rango { background: var(--ocre); opacity: .35; border-radius: 6px; width: 22px; height: 8px; vertical-align: 1px; }
.l-otro { border: 2px solid var(--tinta); border-radius: 50%; }
.l-her { background: var(--gris); border-radius: 50%; }
.l-uni { background: var(--excl); border-radius: 50%; } .l-mod { background: var(--rio); border-radius: 50%; }
table { border-collapse: collapse; width: 100%; font-size: 15px; margin: 14px 0; }
th, td { text-align: right; padding: 6px 10px; border-bottom: 1px solid var(--linea); }
th:first-child, td:first-child { text-align: left; }
th { font-weight: 600; color: var(--tenue); border-bottom: 2px solid var(--tinta); }
.cita { text-decoration: none; font-size: 14px; }
.fuentes { font-size: 15px; padding-left: 24px; }
.fuentes li { margin-bottom: 8px; }
.fuentes a { word-break: break-all; }
.pasos { padding-left: 22px; }
.leaflet-container { font: 400 13px/1.4 "Public Sans", sans-serif; }
@media (max-width: 760px) {
  .titulo { padding: 10px 16px 2px; } .titulo h1 { font-size: 18px; }
  .panel { padding: 24px 16px 48px; }
  .panel-mapa { display: flex; flex-direction: column-reverse; height: auto; }
  .zona-mapa, .mapa-grande { height: 62vh; }
  .info { left: 8px; right: 8px; width: auto; top: auto; bottom: 28px; max-height: 45%; }
  .lateral { border-right: 0; border-top: 1px solid var(--linea); }
  .embudo { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .valor .num { font-size: 36px; }
  .ecs { font-size: 15px; grid-template-columns: max-content max-content minmax(0, 1fr); }
  table { font-size: 13px; } th, td { padding: 5px 6px; }
}
</style>
</head>
<body>
__CUERPO__
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script src="clave_carto.js"></script>
<script>
const D = __DATOS__;
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const C = { domo: css('--domo'), rio: css('--rio'), ocre: css('--ocre'), gris: css('--gris'),
            excl: css('--excl'), tinta: css('--tinta') };
const COLOR_CLASE = { esquina: C.domo, paso: C.gris, fin_calle: C.ocre, punto_propio: C.rio,
                      transito: C.excl, estacion: C.tinta, relleno: C.tinta };
const NOMBRE_CLASE = { esquina: 'Esquina', paso: 'Nodo de paso', fin_calle: 'Fin de calle',
  punto_propio: 'Punto propio', transito: 'Tránsito', estacion: 'Garaje', relleno: 'Relleno' };
const COLOR_TIPO = { restaurante: '#C08A22', hotel: '#7A5BA6', bar: '#B5662E', panaderia: '#8C6D2C',
  comercio: '#5F7F8F' };
const ESCALA = ['#D3E1F4', '#A2C0E8', '#6E99D4', '#3F6FB8', '#1E4686'];
const fmt = (x, d = 1) => Number(x).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// ---------- Pestañas ----------
const tabs = [...document.querySelectorAll('[role="tab"]')];
let mapa = null;
function mostrar(id, enfocar) {
  tabs.forEach(t => { const on = t.id === 't-' + id;
    t.setAttribute('aria-selected', on); t.tabIndex = on ? 0 : -1;
    document.getElementById(t.getAttribute('aria-controls')).hidden = !on;
    if (on && enfocar) t.focus(); });
  if (id === 'mapa') { iniciarMapa(); setTimeout(() => mapa.invalidateSize(), 0); }
  if (location.hash !== '#' + id) history.replaceState(null, '', '#' + id);
  window.scrollTo(0, 0);
}
tabs.forEach((t, i) => {
  t.addEventListener('click', () => mostrar(t.id.slice(2)));
  t.addEventListener('keydown', e => {
    const j = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : null;
    if (j === null) return;
    e.preventDefault(); mostrar(tabs[(j + tabs.length) % tabs.length].id.slice(2), true);
  });
});
document.querySelectorAll('[data-ir]').forEach(a => a.addEventListener('click', () => mostrar(a.dataset.ir)));
const selEq = document.getElementById('sel-eq');
if (selEq) selEq.addEventListener('change', () => document.querySelectorAll('.eq-calc')
  .forEach(b => { b.hidden = b.dataset.par !== selEq.value; }));
const selPar = document.getElementById('sel-par');
if (selPar) selPar.addEventListener('change', () => document.querySelectorAll('.par-calc')
  .forEach(b => { b.hidden = b.dataset.par !== selPar.value; }));

// ---------- Escala de colores por kg (quintiles) ----------
function quintiles(vals) {
  const v = vals.filter(x => x > 0).sort((a, b) => a - b);
  return [0.2, 0.4, 0.6, 0.8].map(q => v[Math.min(v.length - 1, Math.floor(q * v.length))] || 0);
}
const colorKg = (kg, q) => ESCALA[q.filter(b => kg > b).length];
const radio = (kg, k = 0.6) => Math.max(3, Math.sqrt(kg) * k);
// Reparto activo en el mapa: 'modelo' o 'equitativo'.
let REP = 'modelo';
const kgE = e => REP === 'modelo' ? e[2] : e[8];
const kgF = f => REP === 'modelo' ? f[2] : f[5];
const Q = {
  puntos: quintiles(D.puntos.map(p => p[3])),
  esquinas: { modelo: quintiles(D.esquinas.map(e => e[2])), equitativo: quintiles(D.esquinas.map(e => e[8])) },
  finales: { modelo: quintiles(D.finales.map(f => f[2])), equitativo: quintiles(D.finales.map(f => f[5])) },
};
function escalaHtml(q) {
  const lim = [0, ...q];
  return '<div class="escala">' + ESCALA.map((c, i) => `<span style="--c:${c}">${i < 4 ? '≤ ' + fmt(lim[i + 1], 0) : '> ' + fmt(lim[4], 0)}</span>`).join('') + '</div>';
}

// Modelo frente a equitativo, por esquina (mismos tramos que el gráfico de la página).
const DIF = [{ max: -0.5, c: '#A8455A', t: 'menos de la mitad' }, { max: -0.2, c: '#DBA3AE', t: 'entre 50 y 80 %' },
  { max: 0.2, c: '#B9C0C5', t: 'parecido (±20 %)' }, { max: 0.5, c: '#9DB8E0', t: 'entre 1.2 y 1.5 veces' },
  { max: Infinity, c: '#2F5DA8', t: 'más de 1.5 veces' }];
const colorDif = r => DIF.find(b => r <= b.max).c;

// Calles que dan basura a cada esquina.
const callesEsq = D.esquinas.map(() => []);
D.calles.forEach(c => c.r.forEach(ie => callesEsq[ie].push(c)));
function tramoHasta(c, i) {
  const nom = c.n || 'Calle sin nombre';
  const otra = c.r.find(j => j !== i);
  if (otra === undefined) return nom + ' (toda a esta esquina)';
  const cr = [...new Set(callesDe(D.esquinas[otra][7]))].filter(x => x && x !== nom);
  return cr.length ? `${nom}, hasta ${cr[0]}` : nom;
}
// Tabla del cálculo del modelo para la esquina i (igual que en la pestaña Esquinas).
function tablaModelo(i) {
  const e = D.esquinas[i];
  let h = '<table class="calc"><thead><tr><th>Calle o local</th><th>Parte</th><th><i>L</i> (m)</th>' +
    '<th><i>k</i> o <i>t</i></th><th>kg</th></tr></thead><tbody>';
  callesEsq[i].forEach(c => { const s = 1 / c.r.length;
    h += `<tr><td>${esc(tramoHasta(c, i))}</td><td>${c.r.length === 2 ? '½' : '1'}</td><td>${fmt(c.L, 1)}</td>` +
      `<td>${fmt(c.kg / c.L, 4)}</td><td>${fmt(s * c.kg, 3)}</td></tr>`; });
  porEsquina[i].forEach(([k, f]) => { const q = D.establecimientos[k]; if (!q[4]) return;
    h += `<tr><td>${esc(q[5] || 'Sin nombre')} <small>(${esc(q[7].toLowerCase())})</small></td><td>${fmt(f, 2)}</td><td></td>` +
      `<td>${fmt(q[3], 2)}</td><td>${fmt(f * q[3], 3)}</td></tr>`; });
  return h + `<tr class="suma"><td>Total</td><td></td><td></td><td></td><td>${fmt(e[2], 3)}</td></tr></tbody></table>` +
    '<p class="vacio" style="font-size:12px">Parte: ½ si la calle se reparte con la esquina del otro extremo, 1 si es sin salida; en los locales, según su posición en la calle.</p>';
}
function excluidosCerca(i) {
  const ex = porEsquina[i].map(([k]) => D.establecimientos[k]).filter(q => !q[4]);
  return ex.length ? '<h5>Grandes generadores junto a esta esquina (no suman, servicio aparte)</h5><ul class="lista">' +
    ex.map(q => `<li><span>${esc(q[5] || 'Sin nombre')}<small>${esc(q[7])}</small></span></li>`).join('') + '</ul>' : '';
}

// ---------- Qué hay en cada esquina ----------
const porEsquina = D.esquinas.map(() => []);
D.establecimientos.forEach((e, k) => e[6].forEach(([ie, f]) => porEsquina[ie].push([k, f])));
const callesDe = ip => (ip >= 0 ? D.puntos[ip][5] : []).map(i => D.nombres_calles[i]);
function textoCalles(lista) {
  const u = [...new Set(lista)];
  if (!u.length) return 'sin nombre en OSM';
  return u.length === 1 ? u[0] : u.slice(0, -1).join(', ') + ' y ' + u[u.length - 1];
}
// Lista de establecimientos [[índice, fracción], ...] de una o varias esquinas.
function listaEstab(pares, x, y) {
  const suma = new Map();
  pares.forEach(([k, f]) => suma.set(k, (suma.get(k) || 0) + f));
  const inc = [], exc = [];
  suma.forEach((f, k) => { const e = D.establecimientos[k]; (e[4] ? inc : exc).push([e, f]);
    linea(ll(x, y), ll(e[0], e[1]), e[4] ? C.ocre : C.excl, e[4] ? 1.5 : 1); });
  inc.sort((a, b) => b[0][3] * b[1] - a[0][3] * a[1]);
  const fila = ([e, f], kg) => `<li><span>${esc(e[5] || 'Sin nombre')}<small>${esc(e[7])}` +
    (kg ? (f < 0.999 ? ` · ${Math.round(f * 100)} % de su basura` : '') : '') + '</small></span>' +
    (kg ? `<b>${fmt(e[3] * f, 2)} kg</b>` : '') + '</li>';
  let h = '';
  if (inc.length) h += `<h5>Establecimientos que aportan basura (${inc.length})</h5><ul class="lista">` +
    inc.slice(0, 15).map(p => fila(p, true)).join('') +
    (inc.length > 15 ? `<li><span class="vacio">y ${inc.length - 15} más</span></li>` : '') + '</ul>';
  else h += '<p class="vacio">Ningún establecimiento de OSM aporta basura a este punto: es solo domiciliaria.</p>';
  if (exc.length) h += `<h5>Grandes generadores junto a este punto (no suman, servicio aparte)</h5><ul class="lista">` +
    exc.map(p => fila(p, false)).join('') + '</ul>';
  return h;
}

// ---------- Mapa y capas ----------
let lienzo, resalte, info, AYUDA;
const ll = (x, y) => [y, x];
function verInfo(html) { info.innerHTML = '<button type="button" class="cerrar" aria-label="Cerrar" onclick="limpiar();info.innerHTML=AYUDA">×</button>' + html; }
function filas(pares) { return '<dl>' + pares.map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join('') + '</dl>'; }
function limpiar() { resalte.clearLayers(); }
function linea(a, b, color, peso = 2) { L.polyline([a, b], { renderer: lienzo, color, weight: peso, opacity: .9 }).addTo(resalte); }
function anillo(p, color, r = 9) { L.circleMarker(p, { renderer: lienzo, radius: r, color, weight: 3, fill: false }).addTo(resalte); }

function clicPunto(i) {
  limpiar(); const [x, y, k, kg, ie] = D.puntos[i]; const c = D.clases[k];
  anillo(ll(x, y), C.tinta, 6);
  let dest = 'ninguna';
  if (ie >= 0) { const e = D.esquinas[ie]; linea(ll(x, y), ll(e[0], e[1]), C.excl, 3); anillo(ll(e[0], e[1]), C.excl, radio(kgE(e)) + 4);
    dest = c === 'esquina' || c === 'punto_propio' ? 'ella misma' : 'la resaltada'; }
  verInfo(`<h4>Punto de OSM: ${NOMBRE_CLASE[c].toLowerCase()}</h4>` + filas([
    ['Calles', esc(textoCalles(callesDe(i)))],
    ['Basura antes de llevarla a la esquina', fmt(kg, 2) + ' kg/día'],
    ['Esquina que lo atiende', dest]]) +
    (c === 'paso' ? '<p class="vacio">Un nodo de paso no recibe basura: la de su calle va a las dos esquinas.</p>' : '') +
    (ie >= 0 ? `<button type="button" class="enlace-btn" onclick="clicEsquina(${ie})">Ver el cálculo de su esquina</button>` : ''));
}
function clicEsquina(i) {
  limpiar(); const e = D.esquinas[i]; const [x, y, kg, nd, np, nc, jf, ip, kgEq, kp] = e;
  const pe = D.par_eq[kp];
  callesEsq[i].forEach(c => L.polyline(c.c.map(q => ll(...q)), { renderer: lienzo, color: C.excl, weight: 5, opacity: .45 }).addTo(resalte));
  porEsquina[i].forEach(([k]) => { const q = D.establecimientos[k]; if (q[4]) linea(ll(x, y), ll(q[0], q[1]), C.ocre, 1.5); });
  anillo(ll(x, y), C.excl, radio(kgE(e)) + 4);
  const f = D.finales[jf]; const fus = f[0] !== x || f[1] !== y;
  if (fus) linea(ll(x, y), ll(f[0], f[1]), C.tinta, 3);
  const eq = `<p class="formula-info"><i>B<sub>A</sub></i> = <i>B<sub>p</sub></i> / <i>Q<sub>p</sub></i> = ${fmt(pe[1], 1)} / ${fmt(pe[2], 0)} = <b>${fmt(kgEq, 2)} kg/día</b> <small>(${esc(pe[0])})</small></p>`;
  const mod = `<p class="formula-info"><i>B<sub>A</sub></i> = Σ <i>s</i> × <i>L</i> × <i>k</i> + Σ <i>f</i> × <i>t</i> = <b>${fmt(kg, 2)} kg/día</b></p>` + tablaModelo(i);
  verInfo(`<h4>Esquina de ${esc(textoCalles(callesDe(ip)))}</h4>` +
    (REP === 'modelo'
      ? '<h5>Modelo</h5>' + mod + '<h5>Con reparto equitativo</h5>' + eq
      : '<h5>Reparto equitativo</h5>' + eq + `<details><summary>Con el modelo: ${fmt(kg, 2)} kg/día</summary>${mod}</details>`) +
    filas([['Puntos de OSM que atiende', np],
      ['Cliente', fus ? 'unida a otra esquina en una parada (línea negra)' : 'es su propio cliente']]) +
    excluidosCerca(i));
}
function clicFinal(j) {
  limpiar(); const fj = D.finales[j]; const [x, y, , ne, np] = fj; const kg = kgF(fj);
  anillo(ll(x, y), C.excl, radio(kg) + 4);
  const pares = [], calles = [], miembros = [];
  D.esquinas.forEach((e, i) => { if (e[6] !== j) return;
    if (e[0] !== x || e[1] !== y) linea(ll(x, y), ll(e[0], e[1]), C.excl, 3);
    pares.push(...porEsquina[i]); calles.push(...callesDe(e[7])); miembros.push([i, kgE(e)]); });
  const suma = miembros.length > 1
    ? `<p class="formula-info"><i>B</i><sub>cliente</sub> = ${miembros.map(m => fmt(m[1], 2)).join(' + ')} = <b>${fmt(kg, 2)} kg/día</b></p>` +
      '<p>' + miembros.map(m => `<button type="button" class="enlace-btn" onclick="clicEsquina(${m[0]})">Cálculo de la esquina de ${esc(textoCalles(callesDe(D.esquinas[m[0]][7])))}</button>`).join('<br>') + '</p>'
    : `<p><button type="button" class="enlace-btn" onclick="clicEsquina(${miembros[0][0]})">Ver el cálculo de su esquina</button></p>`;
  verInfo(`<h4>Cliente en ${esc(textoCalles(calles))}</h4>` + filas([['Basura (' + REP + ')', fmt(kg, 1) + ' kg/día'],
    ['Esquinas que reúne', ne], ['Puntos de OSM que atiende', np]]) + suma + listaEstab(pares, x, y));
}
function clicCalle(c) {
  limpiar(); L.polyline(c.c.map(p => ll(...p)), { renderer: lienzo, color: C.excl, weight: 6, opacity: .7 }).addTo(resalte);
  c.r.forEach(ie => { const e = D.esquinas[ie]; anillo(ll(e[0], e[1]), C.excl, radio(kgE(e)) + 4); });
  verInfo('<h4>Calle</h4>' + filas([['Largo', fmt(c.L, 0) + ' m'], ['Nodos de paso', c.np],
    ['Basura domiciliaria', fmt(c.kg, 2) + ' kg/día'],
    ['Reparto', c.r.length === 2 ? `${fmt(c.kg / 2, 2)} kg a cada esquina` : 'todo a su única esquina']]));
}
function clicEstab(e) {
  limpiar(); const [x, y, t, kg, inc, nom, dest, etqOsm, osm] = e; const etq = D.etiquetas[t] || t;
  anillo(ll(x, y), inc ? C.ocre : C.excl, 7);
  dest.forEach(([ie, f]) => { const q = D.esquinas[ie]; linea(ll(x, y), ll(q[0], q[1]), inc ? C.ocre : C.excl, inc ? 1 + 4 * f : 1.5); });
  const base = [['Qué es en OSM', `${esc(etqOsm)} <small>(${esc(osm)})</small>`], ['Grupo del modelo', etq]];
  verInfo(`<h4>${esc(nom || 'Sin nombre en OSM')}</h4>` + filas(inc ? [...base, ['Basura', fmt(kg, 2) + ' kg/día'],
      ['Reparto entre esquinas', dest.map(d => Math.round(d[1] * 100) + ' %').join(' y ') || '—']]
    : [...base, ['Basura en las rutas', 'no entra: gran generador con servicio aparte']]));
}

function puntos(filtro, estilo, clic) {
  const g = L.layerGroup();
  D.puntos.forEach((p, i) => { if (filtro(p)) L.circleMarker(ll(p[0], p[1]), { renderer: lienzo, ...estilo(p) })
    .on('click', () => clicPunto(i)).addTo(g); });
  return g;
}
const CAPAS = [
  { grupo: 'Zona urbana', id: 'parroquias', nombre: 'Límite de parroquias', sw: 'linea', color: C.tinta, on: true,
    crear: () => L.geoJSON(D.parroquias, { style: { color: C.tinta, weight: 1.2, opacity: .6, fill: false }, interactive: false }) },
  { grupo: 'Zona urbana', id: 'parroquias_color', nombre: 'Basura domiciliaria por hectárea', color: C.rio,
    crear: () => { const vmax = Math.max(...D.parroquias.features.map(f => f.properties.dom_t / f.properties.area_ha));
      return L.geoJSON(D.parroquias, { style: f => ({ color: '#fff', weight: 1, fillColor: C.rio,
          fillOpacity: .12 + .6 * (f.properties.dom_t / f.properties.area_ha) / vmax }),
        onEachFeature: (f, l) => l.on('click', () => { limpiar(); const p = f.properties;
          verInfo(`<h4>${esc(p.nombre)}</h4>` + filas([['Población', fmt(p.poblacion, 0)], ['Densidad', p.densidad + ' hab/ha'],
            ['Calle', fmt(p.calle_km) + ' km'], ['Domiciliaria', fmt(p.dom_t) + ' t/día'],
            ['Basura por metro de calle', fmt(p.dom_t / p.calle_km, 3) + ' kg'], ['Habitantes por nodo', fmt(p.hab_por_nodo, 0)]])); }) }); } },
  { grupo: 'Antes de llevar la basura a las esquinas', id: 'puntos_clase', nombre: 'Puntos de OSM por clase', color: C.gris,
    n: D.puntos.length, leyenda: () => ['esquina', 'paso', 'fin_calle'].map(c => `<span class="capa"><i class="sw" style="background:${COLOR_CLASE[c]}"></i>${NOMBRE_CLASE[c]}</span>`).join(''),
    crear: () => puntos(() => true, p => ({ radius: 3, stroke: false, fillColor: COLOR_CLASE[D.clases[p[2]]], fillOpacity: .9 })) },
  { grupo: 'Antes de llevar la basura a las esquinas', id: 'puntos_kg', nombre: 'Puntos de OSM por basura (kg/día)', color: ESCALA[3],
    n: D.puntos.length, leyenda: () => escalaHtml(Q.puntos),
    crear: () => puntos(p => p[3] > 0, p => ({ radius: 3.5, stroke: false, fillColor: colorKg(p[3], Q.puntos), fillOpacity: .95 })) },
  { grupo: 'Antes de llevar la basura a las esquinas', id: 'calles', nombre: 'Calles (clic: su basura y reparto)', sw: 'linea', color: C.gris,
    n: D.calles.length, crear: () => { const g = L.layerGroup(); D.calles.forEach(c => L.polyline(c.c.map(p => ll(...p)),
      { renderer: lienzo, color: C.gris, weight: 3, opacity: .5 }).on('click', () => clicCalle(c)).addTo(g)); return g; } },
  { grupo: 'Basura en las esquinas', id: 'esquinas', nombre: 'Esquinas por basura (kg/día)', color: C.domo, on: true, segunReparto: true,
    n: D.esquinas.length, leyenda: () => escalaHtml(Q.esquinas[REP]),
    crear: () => { const g = L.layerGroup(); D.esquinas.forEach((e, i) => L.circleMarker(ll(e[0], e[1]), { renderer: lienzo,
      radius: radio(kgE(e)), stroke: false, fillColor: colorKg(kgE(e), Q.esquinas[REP]), fillOpacity: .9 }).on('click', () => clicEsquina(i)).addTo(g)); return g; } },
  { grupo: 'Basura en las esquinas', id: 'reparto', nombre: 'Reparto de cada establecimiento', sw: 'linea', color: C.ocre,
    crear: () => { const g = L.layerGroup(); D.establecimientos.forEach(e => { if (!e[4]) return;
      e[6].forEach(([ie, f]) => { const q = D.esquinas[ie]; L.polyline([ll(e[0], e[1]), ll(q[0], q[1])], { renderer: lienzo, color: C.ocre, weight: 1 + 2 * f, opacity: .7 }).addTo(g); }); }); return g; } },
  { grupo: 'Establecimientos', id: 'establecimientos', nombre: 'Que entran en la demanda', color: C.ocre,
    n: D.establecimientos.filter(e => e[4]).length,
    leyenda: () => Object.entries(COLOR_TIPO).map(([t, c]) => `<span class="capa"><i class="sw" style="background:${c}"></i>${D.etiquetas[t]}</span>`).join(''),
    crear: () => { const g = L.layerGroup(); D.establecimientos.forEach(e => { if (e[4]) L.circleMarker(ll(e[0], e[1]), { renderer: lienzo,
      radius: e[2] === 'comercio' ? 3 : 4, stroke: false, fillColor: COLOR_TIPO[e[2]] || C.ocre, fillOpacity: .9 }).on('click', () => clicEstab(e)).addTo(g); }); return g; } },
  { grupo: 'Establecimientos', id: 'excluidos', nombre: 'Grandes generadores excluidos', sw: 'anillo', color: C.excl,
    n: D.establecimientos.filter(e => !e[4]).length,
    crear: () => { const g = L.layerGroup(); D.establecimientos.forEach(e => { if (!e[4]) L.circleMarker(ll(e[0], e[1]), { renderer: lienzo,
      radius: 7, color: C.excl, weight: 2.5, fill: true, fillOpacity: 0 }).on('click', () => clicEstab(e)).addTo(g); }); return g; } },
  { grupo: 'Modelo frente a equitativo', id: 'dif_eq', nombre: 'Lo que da el modelo frente al equitativo', color: '#9DB8E0',
    n: D.esquinas.length, leyenda: () => DIF.map(b => `<span class="capa"><i class="sw" style="background:${b.c}"></i>${b.t}</span>`).join(''),
    crear: () => { const g = L.layerGroup(); D.esquinas.forEach((e, i) => L.circleMarker(ll(e[0], e[1]), { renderer: lienzo,
      radius: 3.5, stroke: false, fillColor: colorDif(e[2] / e[8] - 1), fillOpacity: .95 })
      .on('click', () => clicEsquina(i)).addTo(g)); return g; } },
  { grupo: 'Compactación', id: 'finales', nombre: 'Clientes (paradas) por basura (kg/día)', color: ESCALA[4],
    n: D.finales.length, leyenda: () => escalaHtml(Q.finales[REP]), segunReparto: true,
    crear: () => { const g = L.layerGroup(); D.finales.forEach((f, j) => L.circleMarker(ll(f[0], f[1]), { renderer: lienzo,
      radius: radio(kgF(f)), color: '#fff', weight: f[3] > 1 ? 1.5 : 0, fillColor: colorKg(kgF(f), Q.finales[REP]), fillOpacity: .9 })
      .on('click', () => clicFinal(j)).addTo(g)); return g; } },
  { grupo: 'Compactación', id: 'fusiones', nombre: 'Esquinas fusionadas (≤ 80 m)', sw: 'linea', color: C.excl,
    n: D.esquinas.filter(e => { const f = D.finales[e[6]]; return f[0] !== e[0] || f[1] !== e[1]; }).length,
    crear: () => { const g = L.layerGroup(); D.esquinas.forEach(e => { const f = D.finales[e[6]];
      if (f[0] !== e[0] || f[1] !== e[1]) L.polyline([ll(e[0], e[1]), ll(f[0], f[1])], { renderer: lienzo, color: C.excl, weight: 3 }).addTo(g); }); return g; } },
  { grupo: 'Compactación', id: 'anteriores', nombre: 'Clientes de la compactación por puntos', sw: 'anillo', color: C.tinta,
    n: D.anteriores.length,
    crear: () => { const g = L.layerGroup(); D.anteriores.forEach(a => L.circleMarker(ll(a[0], a[1]), { renderer: lienzo,
      radius: radio(a[2], 0.4), color: C.tinta, weight: 1, fill: false }).bindTooltip(`Compactación por puntos: ${fmt(a[2], 1)} kg/día`).addTo(g)); return g; } },
  { grupo: 'Compactación', id: 'especiales', nombre: 'Garaje, relleno y tránsito', color: C.excl, on: true, n: D.otros.length,
    crear: () => { const g = L.layerGroup(); D.otros.forEach(o => { const c = D.clases[o[2]];
      L.circleMarker(ll(o[0], o[1]), { renderer: lienzo, radius: c === 'transito' ? 2.5 : 8, stroke: c !== 'transito',
        color: '#fff', weight: 2, fillColor: COLOR_CLASE[c], fillOpacity: 1 }).bindTooltip(NOMBRE_CLASE[c]).addTo(g); }); return g; } },
];
function activar(id, on) {
  const c = CAPAS.find(k => k.id === id); if (!c) return;
  if (on && !c.layer) c.layer = c.crear();
  if (on) c.layer.addTo(mapa); else if (c.layer) mapa.removeLayer(c.layer);
  const cb = document.getElementById('c-' + id); if (cb) cb.checked = on;
  const lg = document.getElementById('l-' + id); if (lg) lg.hidden = !on;
}
function cambiarReparto(v) {
  if (v === REP) return;
  REP = v;
  document.querySelectorAll('input[name="reparto"]').forEach(r => { r.checked = r.value === v; });
  CAPAS.forEach(c => { if (!c.segunReparto) return;
    const activa = c.layer && mapa.hasLayer(c.layer);
    if (c.layer) mapa.removeLayer(c.layer); c.layer = null;
    const lg = document.getElementById('l-' + c.id); if (lg) lg.innerHTML = c.leyenda();
    if (activa) activar(c.id, true); });
  limpiar(); info.innerHTML = AYUDA;
}
function panelCapas() {
  let html = '', g = null;
  CAPAS.forEach(c => {
    if (c.grupo !== g) { html += (g ? '</div>' : '') + `<div class="grupo"><h3>${c.grupo}</h3>`; g = c.grupo; }
    const sw = c.sw === 'linea' ? `<i class="sw linea" style="background:${c.color}"></i>`
      : c.sw === 'anillo' ? `<i class="sw anillo" style="border-color:${c.color}"></i>`
      : `<i class="sw" style="background:${c.color}"></i>`;
    html += `<label class="capa"><input type="checkbox" id="c-${c.id}">${sw}${c.nombre}` +
      (c.n !== undefined ? `<span class="n">${c.n.toLocaleString('en-US')}</span>` : '') + '</label>';
    if (c.leyenda) html += `<div id="l-${c.id}" hidden>${c.leyenda()}</div>`;
  });
  document.getElementById('capas').innerHTML = html + '</div>';
  CAPAS.forEach(c => document.getElementById('c-' + c.id).addEventListener('change', e => activar(c.id, e.target.checked)));
}
const FONDOS = [
  { id: 'esri', nombre: 'Gris claro (Esri)', url: 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}',
    o: { attribution: 'Esri, HERE, Garmin, &copy; colaboradores de OpenStreetMap', maxNativeZoom: 16, maxZoom: 20 } },
  { id: 'osm', nombre: 'OpenStreetMap', servidor: true, url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    o: { attribution: '&copy; colaboradores de OpenStreetMap', maxNativeZoom: 19, maxZoom: 20 } },
  { id: 'voyager', nombre: 'CARTO Voyager (calles y lugares)', carto: true,
    url: 'https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=',
    o: { attribution: '&copy; colaboradores de OpenStreetMap &copy; CARTO', maxZoom: 20 } },
  { id: 'carto', nombre: 'CARTO claro', carto: true,
    url: 'https://basemaps.cartocdn.com/rastertiles/light_all/{z}/{x}/{y}{r}.png?key=',
    o: { attribution: '&copy; colaboradores de OpenStreetMap &copy; CARTO', maxZoom: 20 } },
  { id: 'ninguno', nombre: 'Sin fondo' },
];
let fondo = null, claveManual = null;
// La clave de CARTO (gratuita para uso no comercial) se pega en el panel y queda en
// este navegador, o la deja el script en clave_carto.js junto a la página.
function claveCarto() {
  if (claveManual !== null) return claveManual;
  try { const k = localStorage.getItem('carto_key'); if (k) return k; } catch (e) {}
  return window.CARTO_KEY || '';
}
function listaFondos() {
  const hayClave = !!claveCarto();
  // OpenStreetMap no carga desde un archivo suelto; CARTO pide clave desde sept. 2026.
  const archivo = location.protocol === 'file:';
  const inicio = hayClave ? 'voyager' : 'esri';
  document.getElementById('fondos').innerHTML = FONDOS.map(f => {
    const falta = f.carto && !hayClave ? 'requiere clave de CARTO' : (f.servidor && archivo ? 'requiere --servir' : '');
    return `<label><input type="radio" name="fondo" value="${f.id}" ${f.id === inicio ? 'checked' : ''} ${f.carto && !hayClave ? 'disabled' : ''}> ${f.nombre}` +
      (falta ? ` <small>(${falta})</small>` : '') + '</label>'; }).join('');
  document.querySelectorAll('input[name="fondo"]').forEach(r => r.addEventListener('change', () => ponerFondo(r.value)));
  document.getElementById('clave-carto').value = claveCarto();
  ponerFondo(inicio);
}
function ponerFondo(id) {
  if (fondo) mapa.removeLayer(fondo); fondo = null;
  document.getElementById('aviso-fondo').hidden = true;
  const f = FONDOS.find(k => k.id === id); if (!f.url) return;
  let errores = 0;
  fondo = L.tileLayer(f.carto ? f.url + encodeURIComponent(claveCarto()) : f.url, f.o).on('tileerror', () => { if (++errores > 3) document.getElementById('aviso-fondo').hidden = false; }).addTo(mapa);
  fondo.bringToBack();
}
const VISTAS = { ciudad: null, centro: [[-2.9035, -79.0110], 15], detalle: [[-2.8985, -79.0045], 17] };
function vista(v) {
  if (v && v.startsWith('esquina:')) { const i = +v.split(':')[1]; const e = D.esquinas[i];
    mapa.setView([e[1], e[0]], 18); setTimeout(() => clicEsquina(i), 50); return; }
  if (v === 'ciudad' || !VISTAS[v]) mapa.fitBounds(L.geoJSON(D.parroquias).getBounds(), { padding: [10, 10] });
  else mapa.setView(...VISTAS[v]);
}
function iniciarMapa() {
  if (mapa) return;
  mapa = L.map('mapa', { preferCanvas: true, zoomSnap: 0.5 });
  lienzo = L.canvas({ padding: 0.3, tolerance: 5 });
  resalte = L.layerGroup().addTo(mapa);
  info = document.getElementById('info'); AYUDA = info.innerHTML;
  vista('ciudad');
  listaFondos();
  document.getElementById('clave-form').addEventListener('submit', e => {
    e.preventDefault();
    const k = document.getElementById('clave-carto').value.trim();
    try { if (k) localStorage.setItem('carto_key', k); else localStorage.removeItem('carto_key'); } catch (err) {}
    claveManual = k; listaFondos();
  });
  panelCapas();
  CAPAS.forEach(c => { if (c.on) activar(c.id, true); });
  document.querySelectorAll('input[name="reparto"]').forEach(r => r.addEventListener('change', () => cambiarReparto(r.value)));
}
document.querySelectorAll('.ver').forEach(b => b.addEventListener('click', () => {
  mostrar('mapa'); limpiar(); info.innerHTML = AYUDA;
  cambiarReparto(b.dataset.reparto || 'modelo');
  const quiero = b.dataset.capas.split(',');
  CAPAS.forEach(c => activar(c.id, quiero.includes(c.id)));
  vista(b.dataset.vista);
}));
const barra = document.querySelector('.barra');
function altoBarra() { document.documentElement.style.setProperty('--alto-barra', barra.offsetHeight + 'px');
  if (mapa) mapa.invalidateSize(); }
window.addEventListener('resize', altoBarra); altoBarra();
const inicial = location.hash.slice(1);
mostrar(tabs.some(t => t.id === 't-' + inicial) ? inicial : 'mapa');
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Capas para CARTO / QGIS
# ---------------------------------------------------------------------------
def exportar_capas(r, carpeta):
    from shapely.geometry import Point, LineString
    os.makedirs(carpeta, exist_ok=True)
    d, ids = r['datos'], r['ids']
    cls = d['clases']
    nc = d['nombres_calles']
    calles_de = lambda ip: " y ".join(nc[i] for i in d['puntos'][ip][5]) if ip >= 0 else ""
    estab_de = defaultdict(list)
    for e in d['establecimientos']:
        for ie, f in e[6]:
            if e[4]:
                estab_de[ie].append(f"{e[5] or 'Sin nombre'} ({e[7]}, {e[3] * f:.2f} kg)")
    capas = {
        'puntos_osm': gpd.GeoDataFrame(
            {'id': ids['puntos'], 'clase': [cls[p[2]] for p in d['puntos']],
             'calles': [" y ".join(nc[i] for i in p[5]) for p in d['puntos']],
             'kg_dia_antes': [p[3] for p in d['puntos']],
             'esquina_id': [ids['esquinas'][p[4]] if p[4] >= 0 else None for p in d['puntos']]},
            geometry=[Point(p[0], p[1]) for p in d['puntos']], crs="EPSG:4326"),
        'calles': gpd.GeoDataFrame(
            {'largo_m': [c['L'] for c in d['calles']], 'kg_domiciliaria': [c['kg'] for c in d['calles']],
             'nodos_paso': [c['np'] for c in d['calles']], 'esquinas': [len(c['r']) for c in d['calles']]},
            geometry=[LineString(c['c']) if len(c['c']) > 1 else Point(c['c'][0]) for c in d['calles']],
            crs="EPSG:4326"),
        'esquinas': gpd.GeoDataFrame(
            {'id': ids['esquinas'], 'calles': [calles_de(e[7]) for e in d['esquinas']],
             'establecimientos': ["; ".join(estab_de[i]) for i in range(len(d['esquinas']))],
             'kg_dia': [e[2] for e in d['esquinas']],
             'kg_dia_equitativo': [e[8] for e in d['esquinas']],
             'kg_establecimientos': [e[3] for e in d['esquinas']], 'puntos': [e[4] for e in d['esquinas']],
             'n_calles': [e[5] for e in d['esquinas']],
             'cliente_final_id': [ids['finales'][e[6]] for e in d['esquinas']]},
            geometry=[Point(e[0], e[1]) for e in d['esquinas']], crs="EPSG:4326"),
        'establecimientos': gpd.GeoDataFrame(
            {'tipo': [e[2] for e in d['establecimientos']], 'etiqueta_osm': [e[8] for e in d['establecimientos']],
             'que_es': [e[7] for e in d['establecimientos']],
             'esquinas_id': [", ".join(ids['esquinas'][ie] for ie, _ in e[6]) for e in d['establecimientos']],
             'kg_dia': [e[3] for e in d['establecimientos']],
             'incluido': [bool(e[4]) for e in d['establecimientos']],
             'nombre': [e[5] for e in d['establecimientos']]},
            geometry=[Point(e[0], e[1]) for e in d['establecimientos']], crs="EPSG:4326"),
        'clientes_finales': gpd.GeoDataFrame(
            {'id': ids['finales'], 'kg_dia': [f[2] for f in d['finales']],
             'kg_dia_equitativo': [f[5] for f in d['finales']],
             'esquinas': [f[3] for f in d['finales']], 'puntos': [f[4] for f in d['finales']]},
            geometry=[Point(f[0], f[1]) for f in d['finales']], crs="EPSG:4326"),
        'clientes_26oct': gpd.GeoDataFrame(
            {'kg_dia': [a[2] for a in d['anteriores']]},
            geometry=[Point(a[0], a[1]) for a in d['anteriores']], crs="EPSG:4326"),
    }
    capas['parroquias'] = gpd.GeoDataFrame.from_features(d['parroquias']['features'], crs="EPSG:4326")
    for nombre, g in capas.items():
        g.to_file(os.path.join(carpeta, f"{nombre}.geojson"), driver="GeoJSON")
    return list(capas)


def generar(G, limite, pois, salida, verbose=True, fusion_m=80.0):
    r = calcular(G, limite, pois, verbose=verbose, fusion_m=fusion_m)
    os.makedirs(salida, exist_ok=True)
    ruta = os.path.join(salida, "presentacion_demanda.html")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(pagina(r))
    capas = exportar_capas(r, os.path.join(salida, "capas"))
    if verbose:
        print(f"\n  Página: {ruta} ({os.path.getsize(ruta) / 1e6:.1f} MB)")
        print(f"  Capas para CARTO/QGIS: {os.path.join(salida, 'capas')} ({', '.join(capas)})")
    return ruta, r


def guardar_clave_carto(carpeta, clave):
    """Escribe clave_carto.js junto a la página. La carpeta resultados/ no se versiona,
    así que la clave no llega a GitHub; pero quien reciba la carpeta podrá verla."""
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, "clave_carto.js")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(f"window.CARTO_KEY = {json.dumps(clave)};\n")
    print(f"  Clave de CARTO guardada en {ruta}")


def servir(carpeta, archivo="presentacion_demanda.html", puerto=8000):
    """Abre la página desde un servidor local: algunos fondos de mapa (OpenStreetMap,
    CARTO) no cargan cuando la página se abre como archivo suelto."""
    import functools
    import http.server
    import webbrowser
    import socket

    class Servidor(http.server.ThreadingHTTPServer):
        # En Windows, SO_REUSEADDR deja que dos servidores tomen el mismo puerto y el
        # navegador termina en el viejo (404). Se pide el puerto en exclusiva.
        allow_reuse_address = False

        def server_bind(self):
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            super().server_bind()

    if not os.path.exists(os.path.join(carpeta, archivo)):
        print(f"\n  [ERROR] No existe {os.path.join(carpeta, archivo)}: genere la página primero.")
        return
    manejador = functools.partial(http.server.SimpleHTTPRequestHandler, directory=carpeta)
    srv = None
    for p in range(puerto, puerto + 20):
        try:
            srv = Servidor(("127.0.0.1", p), manejador)
            break
        except OSError:
            print(f"  El puerto {p} está ocupado (¿otra página abierta?); se prueba el {p + 1}.")
    if srv is None:
        print("  [ERROR] No hay puertos libres; cierre los otros servidores con Ctrl+C.")
        return
    puerto = p
    with srv:
        url = f"http://127.0.0.1:{puerto}/{archivo}"
        print(f"\n  Abriendo {url}  (Ctrl+C para cerrar el servidor)")
        webbrowser.open(url)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    import osmnx as ox
    from src.config import CONFIG
    ap = argparse.ArgumentParser(description="Presentación HTML de la demanda y la compactación")
    ap.add_argument("--salida", default=os.path.join("resultados", "presentacion"))
    ap.add_argument("--actualizar-pois", action="store_true",
                    help="Volver a descargar los establecimientos de OSM")
    ap.add_argument("--servir", action="store_true",
                    help="Abrir la página en el navegador desde un servidor local (al terminar)")
    ap.add_argument("--solo-servir", action="store_true",
                    help="No volver a calcular: solo abrir la página ya generada")
    ap.add_argument("--puerto", type=int, default=8000)
    ap.add_argument("--fusion-m", type=float, default=80.0,
                    help="Distancia máxima para unir dos esquinas de la misma calle en una parada "
                         "(0 = cada esquina es su propio cliente)")
    ap.add_argument("--carto-key", default=os.environ.get("CARTO_API_KEY"),
                    help="Clave de los mapas base de CARTO (o variable de entorno CARTO_API_KEY). "
                         "Se guarda en clave_carto.js junto a la página, no en el repositorio")
    a = ap.parse_args()
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    if not a.solo_servir:
        G = ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])
        limite = gpd.read_file(CONFIG['POLIGONO_ZONA_PATH'])
        pois = cargar_pois(limite, CONFIG['POIS_PATH'], actualizar=a.actualizar_pois)
        generar(G, limite, pois, a.salida, fusion_m=a.fusion_m)
    if a.carto_key:
        guardar_clave_carto(a.salida, a.carto_key)
    if a.servir or a.solo_servir:
        servir(os.path.abspath(a.salida), puerto=a.puerto)
