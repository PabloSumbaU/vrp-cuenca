"""
src/presentacion.py
====================
Genera una página HTML, para abrir en el navegador, que explica con mapas y
gráficos cómo se identifican los nodos, cuánta basura se modela, cómo se reparte
entre las esquinas y cómo queda la compactación. Deja además las capas en GeoJSON
para abrirlas en CARTO o QGIS.

    python -X utf8 src\\presentacion.py
    python -X utf8 src\\presentacion.py --salida resultados\\presentacion

Usa el grafo común (CONFIG['GRAFO_ZONA_PATH']) y los establecimientos guardados
(CONFIG['POIS_PATH']; si no existen, los descarga y los guarda). Los mapas usan la
base cartográfica de CARTO y Leaflet desde internet: la página necesita conexión
para verse completa.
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
def calcular(G, limite, pois, verbose=True):
    """Corre el modelo anterior y el nuevo, y arma todo lo que muestra la página."""
    campo = 'parroquia'
    clientes = [n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'cliente']

    # Modelo del 26 de octubre (para comparar): puntos + tasas heredadas + compactación v3.
    dem_old, st_old = calcular_demanda_poblacion(G, limite, pois=pois, ubicacion='puntos',
                                                 no_domiciliaria='heredada', verbose=False)
    cf_old, dc_old = compactar(G, dem_old, verbose=False)

    # Modelo nuevo: esquinas + tasas con fuente + fusión de esquinas cercanas.
    dem, st = calcular_demanda_poblacion(G, limite, pois=pois, verbose=verbose)
    red = st['red']
    cf, dc, mapa = compactar_esquinas(G, dem, st['mapa_punto'], verbose=verbose)

    xy = lambda n: (_r(G.nodes[n]['x']), _r(G.nodes[n]['y']))
    por_str = {str(n): n for n in G.nodes}

    # Basura no domiciliaria de cada esquina (para separar en los mapas).
    nodom = defaultdict(float)
    for p in st['pois_detalle']:
        if p['incluido']:
            for k, f in p['reparto'].items():
                nodom[por_str[k]] += p['kg'] * f

    nodos = [[*xy(n), CLASES.index(red['clase'][n]) if red['clase'][n] in CLASES else 4]
             for n in G.nodes]
    calles = []
    for c in red['calles']:
        if not c['receptores']:
            continue
        coords = [[_r(x), _r(y)] for x, y in c['coords']]
        calles.append({'c': coords, 'L': round(c['largo'], 1),
                       'kg': round(c.get('kg_domiciliaria', 0.0), 2),
                       'np': sum(1 for n in c['nodos'] if red['clase'][n] == 'paso'),
                       'r': len(c['receptores'])})
    esquinas = [[*xy(n), round(kg, 2), round(nodom.get(n, 0.0), 2)] for n, kg in dem.items()]
    establecimientos = []
    for p in st['pois_detalle']:
        destinos = ([[*xy(por_str[k]), round(f, 3)] for k, f in p['reparto'].items()]
                    if p['incluido'] else [])
        establecimientos.append([_r(p['lon']), _r(p['lat']), p['tipo'], round(p['kg'], 2),
                                 1 if p['incluido'] else 0,
                                 (p['nombre'] or '')[:60] if isinstance(p['nombre'], str) else '',
                                 destinos])
    miembros = defaultdict(int)
    for e in dem:
        miembros[mapa[e]] += 1
    finales = [[*xy(n), round(kg, 2), miembros[n]] for n, kg in dc.items()]
    fusiones = [[list(xy(e)), list(xy(mapa[e]))] for e in dem if mapa[e] != e]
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

    garaje = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
    relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
    return dict(st=st, st_old=st_old, red=red, n_clientes_old=len(cf_old), n_finales=len(cf),
                n_esquinas=len(dem), n_puntos=len(clientes), n_fusiones=len(fusiones),
                datos=dict(nodos=nodos, clases=CLASES, calles=calles, esquinas=esquinas,
                           establecimientos=establecimientos, finales=finales,
                           fusiones=fusiones, anteriores=anteriores,
                           parroquias={'type': 'FeatureCollection', 'features': feats},
                           garaje=list(xy(garaje)), relleno=list(xy(relleno)),
                           etiquetas=ETIQUETA_TIPO),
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


def svg_uniforme(r):
    """kg por habitante y día en cada parroquia: modelo frente a reparto uniforme por nodo."""
    par = sorted(r['parroquias'].values(), key=lambda p: p['uniforme_kg_hab'])
    W, h, x0, x1 = 760, 24, 170, 700
    vmax = max(max(p['uniforme_kg_hab'], p['modelo_kg_hab']) for p in par) * 1.1
    esc = lambda v: x0 + (x1 - x0) * v / vmax
    out = [f'<svg viewBox="0 0 {W} {len(par) * h + 40}" role="img" '
           'aria-label="Basura por habitante en cada parroquia con los dos repartos">']
    yb = 6 + len(par) * h
    paso = 0.25 if vmax < 2 else 0.5
    v = 0.0
    while v <= vmax:
        out.append(f'<line x1="{esc(v):.1f}" x2="{esc(v):.1f}" y1="2" y2="{yb}" class="grid"/>')
        out.append(f'<text x="{esc(v):.1f}" y="{yb + 14}" class="tick" text-anchor="middle">{v:.2f}</text>')
        v += paso
    out.append(f'<line x1="{esc(P.GPC_URBANA_KG):.1f}" x2="{esc(P.GPC_URBANA_KG):.1f}" y1="2" y2="{yb}" class="ref"/>')
    out.append(f'<text x="{esc(P.GPC_URBANA_KG) + 4:.1f}" y="{yb + 30}" class="tick">0.576 kg medidos por la EMAC</text>')
    for i, p in enumerate(par):
        y = 6 + i * h + h / 2
        out.append(f'<text x="{x0 - 10}" y="{y + 4}" class="lbl" text-anchor="end">{html.escape(p["nombre"])}</text>')
        a, b = sorted((p['modelo_kg_hab'], p['uniforme_kg_hab']))
        out.append(f'<line x1="{esc(a):.1f}" x2="{esc(b):.1f}" y1="{y}" y2="{y}" class="enlace"/>')
        out.append(f'<circle cx="{esc(p["uniforme_kg_hab"]):.1f}" cy="{y}" r="5" class="p-uni">'
                   f'<title>Uniforme por nodo: {p["uniforme_kg_hab"]:.2f} kg/hab</title></circle>')
        out.append(f'<circle cx="{esc(p["modelo_kg_hab"]):.1f}" cy="{y}" r="5" class="p-mod">'
                   f'<title>Modelo: {p["modelo_kg_hab"]:.2f} kg/hab</title></circle>')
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
def pagina(r):
    st, st_old = r['st'], r['st_old']
    cl = r['red']['stats']['clases']
    dias = st['dias_acumulados']
    dom = st['total_domiciliario_kg'] / 1000 / dias
    com = st['total_no_domiciliario_kg'] / 1000 / dias
    tot = dom + com
    old_tot = st_old['total_kg'] / 1000
    com_quito = P.GPC_COMERCIAL_QUITO_KG * st['poblacion_urbana'] / 1000
    old_gg = sum(v for t, v in st_old['kg_por_tipo'].items() if t in P.GRANDES_GENERADORES) / 1000
    exc = st['grandes_generadores_excluidos']
    n_exc = sum(exc.values())
    filas_par = "\n".join(
        f"<tr><td>{html.escape(p['nombre'])}</td><td>{_fmt(p['area_ha'], 0)}</td>"
        f"<td>{p['densidad']}</td><td>{_fmt(p['poblacion'], 0)}</td><td>{_fmt(p['calle_km'], 1)}</td>"
        f"<td>{_fmt(p['dom_t'], 1)}</td><td>{_fmt(p['hab_por_nodo'], 0)}</td></tr>"
        for p in sorted(r['parroquias'].values(), key=lambda p: -p['poblacion']))
    filas_tasas = "\n".join(
        f"<tr><td>{ETIQUETA_TIPO[t]}</td><td>{st['pois_por_tipo'].get(t, 0):,}</td>"
        f"<td>{P.TASAS_NO_DOMICILIARIAS[t]:.2f}</td>"
        f"<td>{P.REFERENCIAS_TASAS[t]['rango_puno'][0]:.2f}–{P.REFERENCIAS_TASAS[t]['rango_puno'][1]:.2f}</td>"
        f"<td>{P.REFERENCIAS_TASAS[t]['heredada']:.2f}</td>"
        f"<td>{st['kg_por_tipo'].get(t, 0) / 1000 / dias:,.2f}</td></tr>"
        for t in P.TASAS_NO_DOMICILIARIAS)
    filas_exc = ", ".join(f"{ETIQUETA_TIPO.get(t, t).lower()} ({n:,})"
                          for t, n in sorted(exc.items(), key=lambda x: -x[1])) or "ninguno"
    fuentes = "\n".join(f'<li id="f-{k}">{html.escape(t)} <a href="{u}">{html.escape(u)}</a></li>'
                        for k, t, u in FUENTES)
    ref = lambda k: f'<a class="cita" href="#f-{k}">[{[f[0] for f in FUENTES].index(k) + 1}]</a>'
    uni = sorted(r['parroquias'].values(), key=lambda p: p['uniforme_kg_hab'])
    datos = json.dumps(r['datos'], ensure_ascii=False, separators=(",", ":"))

    cuerpo = f"""
<header class="portada">
  <p class="proyecto">Optimización de rutas de recolección · zona urbana de Cuenca</p>
  <h1>Dónde se pone la basura y cuánta es</h1>
  <p class="bajada">El modelo de demanda, paso a paso: qué nodos identifica OpenStreetMap, de dónde sale cada tonelada y cómo se reparte entre las esquinas de cada calle.</p>
  <figure class="esquema">{svg_esquema()}
    <figcaption>La regla que pidió el ingeniero: los vecinos sacan la basura a la esquina. La basura de cada calle se reparte entre las dos esquinas que la limitan, aunque la calle sea larga y tenga varios nodos en medio.</figcaption>
  </figure>
  <dl class="resumen">
    <div><dt>Puntos de OSM en la zona urbana</dt><dd>{r['n_puntos']:,}</dd></div>
    <div><dt>Esquinas que reciben basura</dt><dd>{r['n_esquinas']:,}</dd></div>
    <div><dt>Clientes para el algoritmo</dt><dd>{r['n_finales']:,}</dd></div>
    <div><dt>Basura en las rutas, por día</dt><dd>{_fmt(tot)} t</dd></div>
  </dl>
</header>

<nav class="indice" aria-label="Secciones">
  <ol>
    <li><a href="#nodos">Nodos de OSM</a></li>
    <li><a href="#total">Basura total</a></li>
    <li><a href="#domiciliaria">Reparto por población</a></li>
    <li><a href="#establecimientos">Establecimientos</a></li>
    <li><a href="#esquinas">Basura en las esquinas</a></li>
    <li><a href="#compactacion">Compactación</a></li>
    <li><a href="#uniforme">Frente al reparto uniforme</a></li>
    <li><a href="#fuentes">Fuentes</a></li>
  </ol>
</nav>

<main>
<section id="nodos">
  <h2><span class="paso-n">1</span>Qué identifica OpenStreetMap en el grafo</h2>
  <p>El grafo común sale de la red vial de OpenStreetMap, recortada con el límite oficial de las 15 parroquias urbanas {ref('gad')}. Cada nodo trae una etiqueta del recorte (<em>cliente</em> si está dentro del límite, <em>tránsito</em> si solo es parte del camino al relleno, más el garaje y Pichacay) y su parroquia.</p>
  <p>No todos los nodos de OSM son esquinas. OSM agrega nodos para dibujar curvas y para marcar dónde cambia un atributo de la vía. Por eso cada nodo cliente se clasifica por el número de calles distintas que llegan a él:</p>
  <ul class="clases">
    <li><i class="k k-esquina"></i><b>Esquina</b>, 3 o más vecinos: {cl.get('esquina', 0):,} nodos.</li>
    <li><i class="k k-paso"></i><b>Nodo de paso</b>, 2 vecinos (curva o cambio de atributo): {cl.get('paso', 0):,}.</li>
    <li><i class="k k-fin_calle"></i><b>Fin de calle</b>, 1 vecino (fondo de una calle sin salida): {cl.get('fin_calle', 0):,}.</li>
    <li><i class="k k-transito"></i><b>Tránsito, garaje y relleno</b>: {cl.get('transito', 0) + cl.get('estacion', 0) + cl.get('relleno', 0):,}, fuera del servicio.</li>
  </ul>
  <p class="nota">Las calles de doble sentido tienen dos aristas en el grafo dirigido; para contar vecinos se toman una sola vez. Activa y desactiva cada clase en el mapa para revisar la identificación en cualquier barrio.</p>
  <div class="mapa" id="mapa-nodos" data-mapa="nodos"></div>
</section>

<section id="total">
  <h2><span class="paso-n">2</span>Cuánta basura entra en las rutas</h2>
  <p>El punto de partida es un dato medido: la EMAC recolecta en promedio {P.RECOLECCION_EMAC_T_DIA:.0f} t por día en todo el cantón {ref('emac_serv')}. A eso se le resta la parte rural, estimada con la generación rural medida en 2018 {ref('fiallo')}. Quedan unas {_fmt(st['recoleccion_emac_urbana_estimada_kg'] / 1000)} t para la zona urbana.</p>
  <p>De ese total, el modelo calcula de abajo hacia arriba solo lo que recogen las rutas domiciliarias:</p>
  <ul>
    <li><b>Domiciliaria: {_fmt(dom)} t.</b> Son 596,101 habitantes del cantón {ref('censo')} por 60.64 % urbano {ref('cvc')}, por 0.576 kg por habitante y día, la generación per cápita de la EMAC {ref('emac_pe')}.</li>
    <li><b>Restaurantes, hoteles, bares y comercios: {_fmt(com, 2)} t.</b> Son {sum(st['pois_por_tipo'].values()):,} establecimientos de OSM por su tasa de generación (sección 4).</li>
  </ul>
  <p>Los grandes generadores quedan fuera: mercados, universidades, escuelas y colegios, hospitales, centros comerciales y supermercados. La EMAC los atiende con un servicio aparte, con contenedores en sus predios, y la ordenanza les exige su propio espacio de almacenamiento {ref('ordenanza')}. Así lo indicó el ingeniero. OSM registra {n_exc:,} de ellos en la zona: {filas_exc}.</p>
  <figure class="grafico">{svg_cascada(r)}
    <figcaption>De lo que recolecta la EMAC a lo que entra en las rutas. La barra roja agrupa lo que no recogen las rutas domiciliarias o que el modelo no puede ubicar: grandes generadores, barrido de calles y comercios que OSM no registra.</figcaption>
  </figure>
  <p class="nota">El modelo del 26 de octubre daba {_fmt(old_tot)} t. De la diferencia con las {_fmt(tot)} t de ahora, {_fmt(old_gg)} t son los mercados, universidades y centros educativos que hoy se excluyen (los mercados con una tasa heredada sin fuente de 7.2 t por mercado grande). El resto, {_fmt(old_tot - tot - old_gg, 1)} t, es el cambio de las tasas de los demás establecimientos.</p>
</section>

<section id="domiciliaria">
  <h2><span class="paso-n">3</span>Cómo se reparte la basura domiciliaria</h2>
  <p>La basura de los hogares sigue a la gente, así que se reparte en dos pasos con datos oficiales:</p>
  <ol class="pasos">
    <li><b>Entre parroquias</b>, en proporción a densidad × área. La densidad es la del GAD Municipal de 2024 y el área se mide en la capa oficial {ref('cvc')} {ref('gad')}. Solo se usa como proporción: el total sigue siendo el del censo.</li>
    <li><b>Dentro de cada parroquia</b>, en proporción a los metros de calle. A igual densidad, más calle significa más casas frente a ella. Cada parroquia tiene así una tasa en kg por metro de calle y por día.</li>
  </ol>
  <p>Con esa tasa, cada calle tiene su basura, y esa basura va a sus esquinas (sección 5). Pasa el cursor sobre una parroquia para ver sus cifras.</p>
  <div class="mapa" id="mapa-parroquias" data-mapa="parroquias"></div>
  <details>
    <summary>Tabla por parroquia</summary>
    <table>
      <thead><tr><th>Parroquia</th><th>Área (ha)</th><th>Densidad (hab/ha)</th><th>Población</th><th>Calle (km)</th><th>Domiciliaria (t/día)</th><th>Hab. por nodo</th></tr></thead>
      <tbody>{filas_par}</tbody>
    </table>
  </details>
</section>

<section id="establecimientos">
  <h2><span class="paso-n">4</span>Establecimientos: qué tasa tiene cada tipo y de dónde sale</h2>
  <p>Las tasas por tipo eran heredadas y no tenían fuente. Ahora salen de un estudio de caracterización con muestreo por tipo y por tamaño de local: el de Puno, Perú, de 2013 {ref('puno')}. Es una ciudad andina con una generación domiciliaria parecida a la de Cuenca (0.53 frente a 0.576 kg por habitante y día). La tasa de cada tipo es el promedio ponderado por número de locales.</p>
  <p>Para contrastar se usan otros dos estudios: Segunda Jerusalén, Perú, de 2019 {ref('sj')}, y restaurantes turísticos de Riobamba, de 2025 {ref('riobamba')}. Las tasas heredadas caen dentro de esos rangos, salvo la de comercio, que era {P.REFERENCIAS_TASAS['comercio']['heredada'] / P.TASAS_NO_DOMICILIARIAS['comercio']:.1f} veces la de Puno.</p>
  <figure class="grafico">{svg_tasas()}
    <figcaption><span class="ley l-adop"></span> tasa adoptada (Puno) <span class="ley l-rango"></span> rango en Puno según el tamaño del local <span class="ley l-otro"></span> otros estudios <span class="ley l-her"></span> tasa heredada.</figcaption>
  </figure>
  <table>
    <thead><tr><th>Tipo</th><th>En OSM</th><th>Tasa (kg/día)</th><th>Rango Puno</th><th>Heredada</th><th>Total (t/día)</th></tr></thead>
    <tbody>{filas_tasas}</tbody>
  </table>
  <p class="nota">Control de arriba hacia abajo: en Quito, la generación comercial medida es 0.138 kg por habitante y día {ref('quito')}, lo que en Cuenca serían unas {_fmt(com_quito)} t. Los comercios de OSM suman {_fmt(com, 1)} t, es decir, OSM registra solo una parte de los locales de la ciudad. El resto queda dentro de lo no modelado. Como lo domiciliario es el {dom / tot * 100:.0f} % de la basura de las rutas, esto cambia poco el reparto.</p>
  <div class="mapa" id="mapa-establecimientos" data-mapa="establecimientos"></div>
</section>

<section id="esquinas">
  <h2><span class="paso-n">5</span>La basura en las esquinas</h2>
  <p>Una <b>calle</b> es la cadena de tramos de OSM entre dos esquinas, sin importar cuántos nodos de paso tenga. La basura se reparte así:</p>
  <ul>
    <li><b>Domiciliaria:</b> mitad y mitad entre las dos esquinas de la calle. En las calles sin salida, toda va a la esquina de entrada; los recolectores caminan el tramo.</li>
    <li><b>Establecimientos:</b> se ubican en su calle y se reparten según su posición. Un restaurante a la cuarta parte del largo desde la esquina A deja 75 % en A y 25 % en B.</li>
  </ul>
  <p>Resultado: {r['n_esquinas']:,} esquinas reciben basura, y ningún nodo de paso ni fin de calle la recibe. La masa se conserva exactamente: lo que sale de esos nodos llega a las esquinas. Haz clic en una calle para ver su basura y su reparto, o en una esquina para ver lo que recibe.</p>
  <div class="mapa alto" id="mapa-esquinas" data-mapa="esquinas"></div>
</section>

<section id="compactacion">
  <h2><span class="paso-n">6</span>Compactación: de esquinas a clientes</h2>
  <p>Con la basura ya en las esquinas, la regla de los callejones sobra: su basura ya está en la esquina de entrada. Se mantiene la fusión de paradas: dos esquinas de la <b>misma calle</b> a 80 m o menos <b>por la red, en ambos sentidos</b>, se atienden en una sola parada. La demanda se suma en una de ellas.</p>
  <dl class="embudo">
    <div><dt>Puntos de OSM</dt><dd>{r['n_puntos']:,}</dd></div>
    <div><dt>Esquinas con basura</dt><dd>{r['n_esquinas']:,}</dd></div>
    <div><dt>Esquinas fusionadas</dt><dd>{r['n_fusiones']:,}</dd></div>
    <div><dt>Clientes finales</dt><dd>{r['n_finales']:,}</dd></div>
  </dl>
  <p>Cada punto original queda atendido por un cliente final, y el programa lo verifica al terminar cada corrida. La compactación del 26 de octubre dejaba {r['n_clientes_old']:,} clientes y se puede activar en el mapa para comparar.</p>
  <div class="mapa" id="mapa-clientes" data-mapa="clientes"></div>
</section>

<section id="uniforme">
  <h2><span class="paso-n">7</span>Por qué no repartir lo mismo en cada nodo</h2>
  <p>La alternativa propuesta en clase es fijar un total y darle la misma cantidad a cada nodo. Pero en OSM los nodos siguen a las calles, no a la gente. En Machángara hay {_fmt(r['parroquias'].get('MACHANGARA', {}).get('hab_por_nodo', 0), 0)} habitantes por nodo; en Cañaribamba, {_fmt(r['parroquias'].get('CANARIBAMBA', {}).get('hab_por_nodo', 0), 0)}.</p>
  <p>Con el reparto uniforme, el mismo total haría que un habitante de {html.escape(uni[-1]['nombre'])} genere {uni[-1]['uniforme_kg_hab']:.2f} kg por día y uno de {html.escape(uni[0]['nombre'])}, {uni[0]['uniforme_kg_hab']:.2f} kg. La EMAC mide 0.576 kg para toda la ciudad. El modelo respeta ese valor en cada parroquia y solo se aparta donde hay comercios.</p>
  <figure class="grafico">{svg_uniforme(r)}
    <figcaption>Basura por habitante y día en cada parroquia, con el mismo total. <span class="ley l-uni"></span> reparto uniforme por nodo <span class="ley l-mod"></span> modelo por población y establecimientos.</figcaption>
  </figure>
</section>

<section id="fuentes">
  <h2>Fuentes</h2>
  <ol class="fuentes">{fuentes}</ol>
  <p class="nota">Página generada por <code>src/presentacion.py</code> con el grafo común y los establecimientos guardados en <code>data/pois_osm.geojson</code>. Las capas de cada mapa están en la carpeta <code>capas/</code>, en GeoJSON, para abrirlas en CARTO o QGIS. Metodología completa: <code>docs/18_demanda_esquinas.md</code>.</p>
</section>
</main>
"""
    return PLANTILLA.replace("__CUERPO__", cuerpo).replace("__DATOS__", datos)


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
  --papel: #F5F7F8; --tinta: #1C2B36; --tenue: #5B6B76; --linea: #D5DDE2;
  --domo: #2F5DA8; --rio: #3B8C6E; --ocre: #C08A22; --gris: #9AA4AB; --excl: #A8455A;
  --fondo-mapa: #E9EEF1;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
@media (prefers-reduced-motion: reduce) { html { scroll-behavior: auto; } }
body { margin: 0; background: var(--papel); color: var(--tinta);
  font: 400 17px/1.6 "Public Sans", system-ui, sans-serif; font-variant-numeric: tabular-nums; }
a { color: var(--domo); }
a:focus-visible, summary:focus-visible { outline: 3px solid var(--ocre); outline-offset: 2px; }
.portada, main > section { max-width: 1080px; margin: 0 auto; padding: 0 24px; }
.portada { padding-top: 56px; padding-bottom: 24px; }
.proyecto { color: var(--tenue); margin: 0 0 10px; font-size: 15px; }
h1 { font-size: clamp(34px, 6vw, 60px); line-height: 1.04; font-weight: 800; letter-spacing: -0.02em;
  margin: 0 0 16px; max-width: 14ch; }
.bajada { font-size: 20px; max-width: 58ch; margin: 0 0 28px; color: var(--tenue); }
h2 { font-size: 28px; line-height: 1.2; font-weight: 800; letter-spacing: -0.01em; margin: 0 0 14px;
  display: flex; gap: 14px; align-items: baseline; }
.paso-n { color: var(--domo); font-size: 22px; min-width: 1.2em; }
main > section { padding-top: 56px; padding-bottom: 8px; border-top: 1px solid var(--linea); margin-top: 40px; }
section > p, section > ul, section > ol, section > details, section > table, .clases { max-width: 70ch; }
.nota { color: var(--tenue); font-size: 15px; }
.esquema { margin: 0 0 28px; }
.esquema svg { width: 100%; max-width: 760px; display: block; }
.esquema figcaption, figure.grafico figcaption { font-size: 15px; color: var(--tenue); max-width: 70ch; margin-top: 6px; }
.e-calle { stroke: var(--linea); stroke-width: 22; stroke-linecap: round; }
.e-cruce { stroke-width: 18; }
.e-casas rect { fill: #fff; stroke: var(--gris); }
.e-flecha { fill: none; stroke: var(--rio); stroke-width: 3; marker-end: none; }
.e-txt { font: 800 20px "Public Sans", sans-serif; fill: var(--rio); }
.e-paso { fill: #fff; stroke: var(--gris); stroke-width: 2; }
.e-esq { fill: var(--domo); }
.e-lbl { font: 600 14px "Public Sans", sans-serif; fill: var(--tinta); }
.resumen, .embudo { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0; margin: 0;
  border-top: 2px solid var(--tinta); }
.resumen div, .embudo div { padding: 12px 16px 4px 0; }
dt { font-size: 14px; color: var(--tenue); }
dd { margin: 2px 0 0; font-size: 30px; font-weight: 800; }
.embudo { max-width: 760px; margin: 20px 0; }
.indice { position: sticky; top: 0; z-index: 1000; background: rgba(245,247,248,.95);
  border-bottom: 1px solid var(--linea); backdrop-filter: blur(4px); }
.indice ol { list-style: none; display: flex; gap: 4px 20px; flex-wrap: wrap; max-width: 1080px;
  margin: 0 auto; padding: 10px 24px; font-size: 14px; }
.indice a { color: var(--tinta); text-decoration: none; }
.indice a:hover { color: var(--domo); text-decoration: underline; }
.clases { list-style: none; padding: 0; }
.clases li { margin: 4px 0; }
.k { display: inline-block; width: 12px; height: 12px; border-radius: 50%; margin-right: 8px; vertical-align: -1px; }
.k-esquina { background: var(--domo); } .k-paso { background: var(--gris); }
.k-fin_calle { background: var(--ocre); } .k-transito { background: var(--excl); }
.mapa { height: 560px; margin: 22px 0 10px; background: var(--fondo-mapa); border-radius: 4px; }
.mapa.alto { height: 680px; }
figure.grafico { margin: 22px 0; max-width: 820px; }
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
.p-her { fill: var(--gris); }
.p-uni { fill: var(--excl); } .p-mod { fill: var(--rio); }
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
details summary { cursor: pointer; color: var(--domo); margin: 10px 0; }
.cita { text-decoration: none; font-size: 14px; }
.fuentes { font-size: 15px; padding-left: 24px; }
.fuentes li { margin-bottom: 8px; }
.fuentes a { word-break: break-all; }
.pasos { padding-left: 22px; }
.leaflet-container { font: 400 13px/1.4 "Public Sans", sans-serif; }
.leyenda { background: rgba(255,255,255,.94); padding: 8px 10px; border-radius: 4px; line-height: 1.7; }
.leyenda i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; }
.leaflet-tooltip b { font-weight: 600; }
@media (max-width: 720px) {
  body { font-size: 16px; }
  .portada, main > section { padding-left: 16px; padding-right: 16px; }
  .resumen, .embudo { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  dd { font-size: 24px; }
  .mapa, .mapa.alto { height: 440px; }
  table { font-size: 13px; } th, td { padding: 5px 6px; }
}
@media print { .indice { position: static; } .mapa { break-inside: avoid; } }
</style>
</head>
<body>
__CUERPO__
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script>
const D = __DATOS__;
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const C = { domo: css('--domo'), rio: css('--rio'), ocre: css('--ocre'), gris: css('--gris'),
            excl: css('--excl'), tinta: css('--tinta') };
const COLOR_CLASE = { esquina: C.domo, paso: C.gris, fin_calle: C.ocre, punto_propio: C.rio,
                      transito: C.excl, estacion: C.tinta, relleno: C.tinta };
const NOMBRE_CLASE = { esquina: 'Esquinas', paso: 'Nodos de paso', fin_calle: 'Fines de calle',
  punto_propio: 'Puntos propios', transito: 'Tránsito', estacion: 'Garaje', relleno: 'Relleno' };
const COLOR_TIPO = { restaurante: '#C08A22', hotel: '#7A5BA6', bar: '#B5662E', panaderia: '#8C6D2C',
  comercio: '#5F7F8F' };
const fmt = (x, d = 1) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const centro = [-2.8974, -79.0045];

function base(id, zoom = 13, pos) {
  const m = L.map(id, { preferCanvas: true, scrollWheelZoom: false, zoomSnap: 0.5 })
    .setView(pos || [-2.9005, -79.0050], zoom);
  L.tileLayer('https://{s}.basemaps.cartocdn.com/light_nolabels/{z}/{x}/{y}{r}.png', {
    attribution: '&copy; colaboradores de OpenStreetMap &copy; CARTO', maxZoom: 20, subdomains: 'abcd'
  }).addTo(m);
  m.on('focus', () => m.scrollWheelZoom.enable());
  m.on('blur', () => m.scrollWheelZoom.disable());
  return m;
}
function contornos(m, estilo) {
  return L.geoJSON(D.parroquias, { style: estilo || { color: C.tinta, weight: 1, opacity: .5, fill: false },
    interactive: false }).addTo(m);
}
function leyenda(m, html) {
  const c = L.control({ position: 'bottomright' });
  c.onAdd = () => { const d = L.DomUtil.create('div', 'leyenda'); d.innerHTML = html; return d; };
  c.addTo(m);
}
const radio = kg => Math.max(2, Math.sqrt(kg) * 0.55);

const MAPAS = {
  nodos(id) {
    const m = base(id, 13);
    contornos(m);
    const capas = {};
    D.clases.forEach(c => capas[c] = L.layerGroup());
    const r = renderer();
    D.nodos.forEach(([x, y, k]) => {
      const c = D.clases[k];
      L.circleMarker([y, x], { renderer: r, radius: c === 'esquina' ? 2.6 : 2.2, stroke: false,
        fillColor: COLOR_CLASE[c], fillOpacity: .9 }).addTo(capas[c]);
    });
    const ctrl = {};
    D.clases.forEach(c => { if (capas[c].getLayers().length) {
      const n = capas[c].getLayers().length.toLocaleString('en-US');
      ctrl[`<i style="background:${COLOR_CLASE[c]}"></i>${NOMBRE_CLASE[c]} (${n})`] = capas[c];
      if (c !== 'transito') capas[c].addTo(m); } });
    L.control.layers(null, ctrl, { collapsed: false, position: 'topright' }).addTo(m);
    L.marker([D.garaje[1], D.garaje[0]], { title: 'Garaje' }).addTo(m).bindTooltip('Garaje');
  },
  parroquias(id) {
    const m = base(id, 12.5);
    const vals = D.parroquias.features.map(f => f.properties.dom_t / f.properties.area_ha * 1000);
    const vmax = Math.max(...vals);
    L.geoJSON(D.parroquias, {
      style: f => ({ color: '#fff', weight: 1.5, fillColor: C.rio,
        fillOpacity: .15 + .7 * (f.properties.dom_t / f.properties.area_ha * 1000) / vmax }),
      onEachFeature: (f, l) => { const p = f.properties; l.bindTooltip(
        `<b>${p.nombre}</b><br>${fmt(p.poblacion, 0)} habitantes · ${p.densidad} hab/ha<br>` +
        `${fmt(p.calle_km)} km de calle · ${fmt(p.dom_t)} t/día domiciliarias<br>` +
        `${fmt(p.dom_t * 1e6 / (p.calle_km * 1000) / 1000, 3)} kg por metro de calle`, { sticky: true }); }
    }).addTo(m);
    leyenda(m, `Basura domiciliaria por hectárea<br><i style="background:${C.rio};opacity:.2"></i>menos · <i style="background:${C.rio}"></i>más`);
  },
  establecimientos(id) {
    const m = base(id, 14, centro);
    contornos(m);
    const r = renderer(), dentro = L.layerGroup().addTo(m), fuera = L.layerGroup().addTo(m);
    D.establecimientos.forEach(([x, y, t, kg, inc, nom]) => {
      const etq = D.etiquetas[t] || t;
      if (inc) L.circleMarker([y, x], { renderer: r, radius: t === 'comercio' ? 2.5 : 3.5, stroke: false,
          fillColor: COLOR_TIPO[t] || C.ocre, fillOpacity: .85 })
        .bindTooltip(`<b>${nom || etq}</b><br>${etq} · ${fmt(kg, 2)} kg/día`).addTo(dentro);
      else L.circleMarker([y, x], { renderer: r, radius: 6, color: C.excl, weight: 2, fill: false })
        .bindTooltip(`<b>${nom || etq}</b><br>${etq}: gran generador, servicio aparte (no entra)`).addTo(fuera);
    });
    L.control.layers(null, { 'Establecimientos que entran': dentro, 'Grandes generadores excluidos': fuera },
      { collapsed: false }).addTo(m);
    leyenda(m, Object.entries(COLOR_TIPO).map(([t, c]) => `<i style="background:${c}"></i>${D.etiquetas[t]}`).join('<br>') +
      `<br><i style="border:2px solid ${C.excl};background:none"></i>Excluidos`);
  },
  esquinas(id) {
    const m = base(id, 17, centro);
    const r = renderer();
    const calles = L.layerGroup().addTo(m), paso = L.layerGroup().addTo(m),
          esq = L.layerGroup().addTo(m), enl = L.layerGroup();
    D.calles.forEach(c => L.polyline(c.c.map(([x, y]) => [y, x]), { renderer: r, color: C.gris,
        weight: 3, opacity: .55 }).bindPopup(
        `<b>Calle de ${fmt(c.L, 0)} m</b><br>${c.np} nodo(s) de paso<br>${fmt(c.kg, 2)} kg/día domiciliarios<br>` +
        (c.r === 2 ? `${fmt(c.kg / 2, 2)} kg a cada una de sus dos esquinas` : 'todo a su única esquina')).addTo(calles));
    D.nodos.forEach(([x, y, k]) => { if (D.clases[k] === 'paso' || D.clases[k] === 'fin_calle')
      L.circleMarker([y, x], { renderer: r, radius: 2.5, color: C.gris, weight: 1, fillColor: '#fff',
        fillOpacity: 1 }).addTo(paso); });
    D.establecimientos.forEach(([x, y, t, kg, inc, nom, dest]) => { if (!inc) return;
      dest.forEach(([ex, ey, f]) => L.polyline([[y, x], [ey, ex]], { renderer: r, color: C.ocre,
        weight: 1 + 2 * f, opacity: .8 }).addTo(enl));
      L.circleMarker([y, x], { renderer: r, radius: 2.5, stroke: false, fillColor: C.ocre, fillOpacity: 1 })
        .bindTooltip(`<b>${nom || D.etiquetas[t]}</b><br>${fmt(kg, 2)} kg/día: ` +
          dest.map(d => `${Math.round(d[2] * 100)} %`).join(' y ')).addTo(enl); });
    D.esquinas.forEach(([x, y, kg, nd]) => L.circleMarker([y, x], { renderer: r, radius: radio(kg),
        stroke: false, fillColor: C.domo, fillOpacity: .8 })
      .bindPopup(`<b>Esquina</b><br>${fmt(kg, 1)} kg/día<br>${fmt(kg - nd, 1)} domiciliarios · ${fmt(nd, 1)} de establecimientos`).addTo(esq));
    L.control.layers(null, { 'Calles': calles, 'Nodos de paso y fines de calle': paso,
      'Esquinas (tamaño = kg/día)': esq, 'Establecimientos y su reparto': enl }, { collapsed: false }).addTo(m);
    m.on('zoomend', () => { if (m.getZoom() >= 16 && !m.hasLayer(enl)) enl.addTo(m); });
    enl.addTo(m);
  },
  clientes(id) {
    const m = base(id, 15, centro);
    contornos(m);
    const r = renderer(), fin = L.layerGroup().addTo(m), fus = L.layerGroup().addTo(m), ant = L.layerGroup();
    D.fusiones.forEach(([a, b]) => L.polyline([[a[1], a[0]], [b[1], b[0]]], { renderer: r, color: C.excl,
      weight: 2.5 }).addTo(fus));
    D.finales.forEach(([x, y, kg, n]) => L.circleMarker([y, x], { renderer: r, radius: radio(kg),
      stroke: false, fillColor: C.domo, fillOpacity: .8 })
      .bindTooltip(`${fmt(kg, 1)} kg/día` + (n > 1 ? ` · ${n} esquinas en una parada` : '')).addTo(fin));
    D.anteriores.forEach(([x, y, kg]) => L.circleMarker([y, x], { renderer: r, radius: radio(kg),
      color: C.tinta, weight: 1, fill: false }).bindTooltip(`Compactación anterior: ${fmt(kg, 1)} kg/día`).addTo(ant));
    L.control.layers(null, { 'Clientes finales': fin, 'Esquinas fusionadas (≤ 80 m)': fus,
      'Clientes de la compactación anterior': ant }, { collapsed: false }).addTo(m);
  },
};
function renderer() { return L.canvas({ padding: 0.3, tolerance: 4 }); }

const obs = new IntersectionObserver(es => es.forEach(e => {
  if (e.isIntersecting && !e.target.dataset.listo) {
    e.target.dataset.listo = 1; e.target.tabIndex = 0; MAPAS[e.target.dataset.mapa](e.target.id);
  } }), { rootMargin: '300px' });
document.querySelectorAll('.mapa').forEach(el => obs.observe(el));
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Capas para CARTO / QGIS
# ---------------------------------------------------------------------------
def exportar_capas(r, carpeta):
    import pandas as pd
    from shapely.geometry import Point, LineString
    os.makedirs(carpeta, exist_ok=True)
    d = r['datos']
    capas = {
        'nodos_clasificados': gpd.GeoDataFrame(
            {'clase': [d['clases'][k] for _, _, k in d['nodos']]},
            geometry=[Point(x, y) for x, y, _ in d['nodos']], crs="EPSG:4326"),
        'calles': gpd.GeoDataFrame(
            {'largo_m': [c['L'] for c in d['calles']], 'kg_domiciliaria': [c['kg'] for c in d['calles']],
             'nodos_paso': [c['np'] for c in d['calles']], 'esquinas': [c['r'] for c in d['calles']]},
            geometry=[LineString(c['c']) if len(c['c']) > 1 else Point(c['c'][0]) for c in d['calles']],
            crs="EPSG:4326"),
        'esquinas_demanda': gpd.GeoDataFrame(
            {'kg_dia': [e[2] for e in d['esquinas']], 'kg_establecimientos': [e[3] for e in d['esquinas']]},
            geometry=[Point(e[0], e[1]) for e in d['esquinas']], crs="EPSG:4326"),
        'establecimientos': gpd.GeoDataFrame(
            {'tipo': [e[2] for e in d['establecimientos']], 'kg_dia': [e[3] for e in d['establecimientos']],
             'incluido': [bool(e[4]) for e in d['establecimientos']],
             'nombre': [e[5] for e in d['establecimientos']]},
            geometry=[Point(e[0], e[1]) for e in d['establecimientos']], crs="EPSG:4326"),
        'clientes_finales': gpd.GeoDataFrame(
            {'kg_dia': [f[2] for f in d['finales']], 'esquinas': [f[3] for f in d['finales']]},
            geometry=[Point(f[0], f[1]) for f in d['finales']], crs="EPSG:4326"),
    }
    par = gpd.GeoDataFrame.from_features(d['parroquias']['features'], crs="EPSG:4326")
    capas['parroquias'] = par
    for nombre, g in capas.items():
        g.to_file(os.path.join(carpeta, f"{nombre}.geojson"), driver="GeoJSON")
    return list(capas)


def generar(G, limite, pois, salida, verbose=True):
    r = calcular(G, limite, pois, verbose=verbose)
    os.makedirs(salida, exist_ok=True)
    ruta = os.path.join(salida, "presentacion_demanda.html")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(pagina(r))
    capas = exportar_capas(r, os.path.join(salida, "capas"))
    if verbose:
        print(f"\n  Página: {ruta} ({os.path.getsize(ruta) / 1e6:.1f} MB)")
        print(f"  Capas para CARTO/QGIS: {os.path.join(salida, 'capas')} ({', '.join(capas)})")
    return ruta, r


if __name__ == "__main__":
    import osmnx as ox
    from src.config import CONFIG
    ap = argparse.ArgumentParser(description="Presentación HTML de la demanda y la compactación")
    ap.add_argument("--salida", default=os.path.join("resultados", "presentacion"))
    ap.add_argument("--actualizar-pois", action="store_true")
    a = ap.parse_args()
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    G = ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])
    limite = gpd.read_file(CONFIG['POLIGONO_ZONA_PATH'])
    pois = cargar_pois(limite, CONFIG['POIS_PATH'], actualizar=a.actualizar_pois)
    generar(G, limite, pois, a.salida)
