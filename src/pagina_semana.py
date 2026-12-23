"""
src/pagina_semana.py
=====================
Portada de la semana: una página HTML que reúne las 16 corridas por zona y tipo de
día (src/semana.py) para presentarlas. Se abre en la vista Usuario, pensada para el
personal de la EMAC; la vista Experto muestra además lo técnico (src/vista.py). Tiene
siete pestañas (Basura y Parámetros, solo en la vista Experto):

  - Mapa: las 8 zonas de la EMAC (recortadas al límite urbano) a pantalla completa,
    con sus días, horario, toneladas, rutas y costo, y el enlace a la página de rutas
    de cada zona y día (reporte_rutas_zona<Z>_<dia>_seed<S>.html).
  - Basura: de la población a cada esquina, con el reparto de las corridas (por zona,
    decisión D11, o por parroquia): fórmulas, una parroquia paso a paso, las 15
    parroquias y los habitantes y la basura de cada zona. Las esquinas necesitan el
    grafo; sin él se muestran la población y los habitantes por zona sin esquinas.
  - Parámetros: cada valor del modelo con su cálculo y su fuente.
  - Resultados: la semana en cifras; cada cifra muestra cómo se calculó. Debajo, por
    día, por zona y el contraste con las cifras de referencia.
  - Zonas: indicadores de eficiencia de cada zona.
  - Escenario (Hito 11): los parámetros de src/config.py como campos editables, con
    su valor por defecto. Con la página abierta desde semana.py --servir, corre la
    semana con esos valores (src/servidor.py) y enlaza la portada del escenario; sin
    servidor, permite descargar el archivo de parámetros para semana.py --parametros.
  - Ayuda: el diccionario del usuario y, en la vista Experto, el del experto
    (src/diccionario.py).

La genera semana.py junto al resumen en Markdown.
"""

import html
import json
import os
from collections import defaultdict

from src.config import CONFIG
from src import diccionario, vista
from src.escenario import (GRUPOS as GRUPOS_ESCENARIO, BASICOS, EDITABLES, OCULTOS, LIMITES_CORRIDA, MAX_SEMILLAS, ARCHIVO as ARCHIVO_ESCENARIO,
                           por_defecto, texto_cambios)
from src.costos import (costo_combustible_km, costo_variable_km, costo_mensual_trabajador,
                        costo_tripulacion_jornada)
from src.parametros_demanda import (GPC_URBANA_KG, POBLACION_CANTON_2022, PROPORCION_URBANA,
                                    DENSIDAD_HAB_HA_2024)
from src.recorte import LON_ESTACION, LAT_ESTACION, LON_RELLENO, LAT_RELLENO
from src.reporte_rutas import svg_barras_h, _limite_geojson

# Pasteles por grupo de días (Hito 15): sirven de relleno. Para texto y botones se usa un
# tono más oscuro del mismo color (--domo-txt, --ocre-txt), porque los pasteles no llegan
# al contraste AA.
COLOR = {'LMV': ['#5C85AD', '#7FA5CB', '#A6C2DD', '#3F6690'],
         'MJS': ['#C89B63', '#DAB483', '#EACFA9', '#A5773F']}
TONOS_CLAROS = {'LMV': ['#A9C4DD', '#C6D8E9', '#94B5D3'], 'MJS': ['#EACFA9', '#F1E0C8', '#DDBB8E']}
from src.zonas import CALENDARIO as _CAL
# [(día, grupo, tipo)] de lunes a sábado, del calendario de src/zonas.py.
DIAS_SEMANA = [(d, g, t) for d in 'LMXJVS' for g, cal in _CAL.items() for t, v in cal.items() if d in v]
DIA_LARGO = {'L': 'Lunes', 'M': 'Martes', 'X': 'Miércoles', 'J': 'Jueves', 'V': 'Viernes', 'S': 'Sábado'}
FUSION_M = 80          # esquinas de una misma calle a <= 80 m se atienden en una parada


def _e(x):
    return html.escape(str(x))


def _n(x, d=0):
    return "—" if x is None else f"{x:,.{d}f}"


def nombre_reporte(zona, dia, semilla):
    return f"reporte_rutas_zona{zona}_{dia}_seed{semilla}.html"


def rutas_semana(R, carpeta):
    """Rutas de cada zona y día, de los .rutas.json que escribe src/reporte_rutas.py
    junto a cada página de rutas. {"zona_dia": {...}}; vacío si no se generaron."""
    import json
    from src.reporte_rutas import nombre_rutas_json
    out = {}
    for f in R['filas']:
        ruta = os.path.join(carpeta, nombre_rutas_json(nombre_reporte(f['zona'], f['dia'], f['semilla'])))
        if os.path.exists(ruta):
            with open(ruta, encoding="utf-8") as fh:
                out[f"{f['zona']}_{f['dia']}"] = json.load(fh)
    return out


def svg_horario_dia(R, rutas, dia='primero', ancho=760, alto_fila=26, grupo=None, horas=None):
    """Horario de las 8 zonas (o de las de un grupo, LMV o MJS) en un día del tipo `dia`: de la primera salida del garaje
    al último regreso de sus rutas (claro) y la ventana de recolección (oscuro)."""
    filas = sorted((f for f in R['filas'] if f['dia'] == dia and grupo in (None, f['dias'])), key=lambda f: (f['dias'] != 'LMV', f['hora_inicio']))
    datos = []
    for f in filas:
        r = rutas.get(f"{f['zona']}_{dia}")
        hs = [x['h'] for x in (r or {}).get('rutas', []) if x.get('h')]
        if not r or not r.get('con_hora') or not hs:
            return ''
        datos.append((f, min(h[0] for h in hs), max(h[1] for h in hs)))
    if not datos:
        return ''
    h0 = int(min(d[1] for d in datos))
    h1 = int(max(d[2] for d in datos)) + 1
    if horas:                       # misma escala en los cuatro gráficos
        h0, h1 = horas
    izq, der, top = 130, 150, 8
    w = ancho - izq - der
    alto_g = len(datos) * alto_fila

    def x(h):
        return izq + (h - h0) / (h1 - h0) * w

    out = [f'<svg viewBox="0 0 {ancho} {top + alto_g + 44}" role="img" aria-label="Horario de las zonas">']
    for h in range(h0, h1 + 1, 2):
        out.append(f'<line x1="{x(h):.1f}" x2="{x(h):.1f}" y1="{top}" y2="{top + alto_g}" stroke="#E2E6E0"/>'
                   f'<text x="{x(h):.1f}" y="{top + alto_g + 16}" text-anchor="middle" font-size="11" fill="#63706B">{h % 24:02d}:00</text>')
    prev = None
    for i, (f, a, b) in enumerate(datos):
        y = top + i * alto_fila
        if prev and prev != f['dias']:
            out.append(f'<line x1="0" x2="{ancho}" y1="{y}" y2="{y}" stroke="#2C3531" stroke-width="1"/>')
        prev = f['dias']
        col = COLOR[f['dias']][0]
        out.append(f'<text x="{izq - 10}" y="{y + alto_fila / 2 + 4:.1f}" text-anchor="end" font-size="12" fill="#2C3531">'
                   f'Zona {f["zona"]}{"" if grupo else " · " + f["dias"]}</text>'
                   f'<rect x="{x(a):.1f}" y="{y + 6}" width="{x(b) - x(a):.1f}" height="{alto_fila - 12}" fill="{col}" opacity=".3">'
                   f'<title>Zona {f["zona"]}: primera salida {_hora(a)}, último regreso {_hora(b)}</title></rect>'
                   f'<rect x="{x(f["hora_inicio"]):.1f}" y="{y + 6}" width="{x(f["hora_fin"]) - x(f["hora_inicio"]):.1f}" '
                   f'height="{alto_fila - 12}" fill="{col}"><title>Zona {f["zona"]}: ventana de recolección '
                   f'{f["hora_inicio"]:02d}:00–{f["hora_fin"] % 24:02d}:00</title></rect>'
                   f'<text x="{ancho - der + 10}" y="{y + alto_fila / 2 + 4:.1f}" font-size="12" fill="#63706B">'
                   f'{f["rutas"]} rutas · {_hora(a)}–{_hora(b)}</text>')
    out.append(f'<text x="{izq}" y="{top + alto_g + 36}" font-size="12" fill="#63706B">Oscuro: horario de recolección. '
               f'Claro: viajes desde el garaje, al relleno y de regreso.</text></svg>')
    return "".join(out)


def _hora(h):
    m = round(h * 60) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def _zonas_geojson(R, zonas):
    """Zonas recortadas al límite urbano, con los datos de la semana en sus propiedades."""
    import geopandas as gpd
    lim = gpd.read_file(CONFIG['POLIGONO_ZONA_PATH']).to_crs(zonas.crs).union_all()
    Z = zonas.copy()
    Z['geometry'] = Z.geometry.intersection(lim).simplify(8)
    feats = []
    for _, z in Z.to_crs("EPSG:4326").iterrows():
        f = {d: next((x for x in R['filas'] if x['zona'] == z['zona'] and x['dia'] == d), None)
             for d in ('primero', 'otro')}
        orden = sorted(Z[Z['dias'] == z['dias']]['hora_inicio']).index(z['hora_inicio'])
        c = z.geometry.representative_point()
        props = {'zona': int(z['zona']), 'dias': z['dias'], 'horario': f"{z['hora_inicio']:02d}–{z['hora_fin']:02d}",
                 'hi': int(z['hora_inicio']), 'hf': int(z['hora_fin']),
                 'color': COLOR[z['dias']][orden % 4], 'centro': [round(c.y, 5), round(c.x, 5)]}
        hab = (R.get('habitantes_zona') or {}).get(int(z['zona']))
        if hab:
            props['habitantes'] = round(hab)
        for d, x in f.items():
            if x:
                props[d] = {'t': round(x['toneladas'] or 0, 1), 'rutas': x['rutas'],
                            'horas': None if x.get('horas') is None else round(x['horas'], 1),
                            'gal': None if x.get('galones') is None else round(x['galones']),
                            'costo': round(x['costo_usd'] or 0, 2), 'km': round(x['km'] or 0, 1),
                            'reporte': nombre_reporte(x['zona'], d, x['semilla'])}
        feats.append({'type': 'Feature', 'properties': props,
                      'geometry': json.loads(gpd.GeoSeries([z.geometry]).to_json())['features'][0]['geometry']})
    return {'type': 'FeatureCollection', 'features': feats}


# ---------------------------------------------------------------------------
# Pestaña de basura: de la población a cada esquina y a cada zona
# ---------------------------------------------------------------------------
def demanda_ciudad(limite, Z=None, G=None, reparto="parroquia"):
    """Cálculo de la basura, como en src/demanda.py, para mostrarlo.

    reparto='parroquia': sin grafo solo hay población y basura por parroquia; con el
    grafo (G) se agregan las esquinas de cada parroquia (Q_p), la basura de cada
    esquina y cuánto aporta cada parroquia a cada zona.
    reparto='zona': habitantes de cada zona por área (P_p,z y P_z, sin grafo) y, con
    el grafo, las esquinas de cada zona (Q_z) y la basura de cada esquina.
    """
    from src.demanda import poblacion_por_parroquia, poblacion_por_zona
    pob, info = poblacion_por_parroquia(limite)
    par = {p: {'densidad': DENSIDAD_HAB_HA_2024[p], 'area_ha': info['area_ha'][p], 'poblacion': pob[p],
               'kg': pob[p] * GPC_URBANA_KG, 'esquinas': None, 'kg_esquina': None} for p in pob}
    out = {'poblacion_urbana': info['poblacion_urbana'], 'suma_densidad_area': info['poblacion_densidad_x_area'],
           'parroquias': par, 'zonas': None, 'esquinas': None, 'reparto': reparto, 'por_zona': None}
    if reparto == 'zona' and Z is not None:
        pob_z, pob_pz = poblacion_por_zona(limite, Z, pob)
        out['por_zona'] = {z: {'poblacion': h, 'kg': h * GPC_URBANA_KG, 'esquinas': None, 'kg_esquina': None,
                               'poblacion_por_parroquia': {p: v for (p, zz), v in pob_pz.items() if zz == z}}
                           for z, h in sorted(pob_z.items())}
    if G is None or Z is None:
        return out
    from src.demanda import calcular_demanda
    from src.zonas import asignar_zonas, filtrar_zona
    if reparto == 'zona':
        dem, st = calcular_demanda(G, limite, dias_acumulados=1.0, verbose=False, reparto='zona', zonas=Z)
        for z, v in st['por_zona'].items():
            out['por_zona'][z].update(esquinas=v['esquinas'], kg_esquina=v['kg_esquina'])
        for p, v in st['por_parroquia'].items():
            par[p]['esquinas'] = v['esquinas']
        out['esquinas'] = len(dem)
        return out
    dem, st = calcular_demanda(G, limite, dias_acumulados=1.0, verbose=False)
    for p, v in st['por_parroquia'].items():
        par[p]['esquinas'] = v['esquinas']
        par[p]['kg_esquina'] = v['kg_esquina']
    zona_de, _ = asignar_zonas(G, Z, guardar=False)
    zonas = {}
    for z in sorted(int(x) for x in Z['zona']):
        dz, _ = filtrar_zona(dem, st['mapa_punto'], zona_de, z)
        kg = defaultdict(float)
        for e, k in dz.items():
            kg[G.nodes[e]['parroquia']] += k
        zonas[z] = {'esquinas': len(dz), 'kg_parroquia': dict(kg)}
    out['zonas'] = zonas
    out['esquinas'] = len(dem)
    return out


def _titulo(p):
    """'GIL RAMIREZ DAVALOS' -> 'Gil Ramírez Dávalos'."""
    t = {'CANARIBAMBA': 'Cañaribamba', 'GIL RAMIREZ DAVALOS': 'Gil Ramírez Dávalos', 'EL BATAN': 'El Batán',
         'SAN SEBASTIAN': 'San Sebastián', 'HUAYNA CAPAC': 'Huayna Cápac', 'MACHANGARA': 'Machángara'}
    return t.get(p, str(p).title())


def _html_basura(dc, R):
    if dc is None:
        return "<p class='aviso'>No se pudo calcular la basura por parroquia (falta el límite urbano).</p>"
    if dc.get('reparto') == 'zona' and dc.get('por_zona'):
        return _html_basura_zona(dc, R)
    par = dc['parroquias']
    con_esq = dc['zonas'] is not None
    pu, sda = dc['poblacion_urbana'], dc['suma_densidad_area']
    orden = sorted(par, key=lambda p: -par[p]['kg'])
    total_kg = sum(v['kg'] for v in par.values())

    ecs = f'''
<div class="ecs">
<div class="ec"><span class="lhs"><i>P</i><sub>u</sub></span> = <i>P</i><sub>cantón</sub> × 60.64 % = {POBLACION_CANTON_2022:,} × {PROPORCION_URBANA:.4f} = <b>{pu:,.0f} hab</b><span class="dice">población urbana (censo 2022; Cuenca Cómo Vamos)</span></div>
<div class="ec"><span class="lhs"><i>P</i><sub>p</sub></span> = <i>P</i><sub>u</sub> × <i>ρ</i><sub>p</sub> <i>A</i><sub>p</sub> ÷ Σ <i>ρ</i> <i>A</i><span class="dice">población de la parroquia p: densidad (hab/ha, Dirección de Planificación 2024) × área (ha), reescalada al censo. Σ <i>ρ A</i> = {sda:,.0f}</span></div>
<div class="ec"><span class="lhs"><i>B</i><sub>p</sub></span> = <i>P</i><sub>p</sub> × GPC, con GPC = {GPC_URBANA_KG} kg/hab/día<span class="dice">basura domiciliaria de la parroquia por día (GPC: EMAC, 2023). Σ <i>B</i><sub>p</sub> = {total_kg / 1000:,.1f} t/día</span></div>
<div class="ec"><span class="lhs"><i>B</i><sub>e</sub></span> = <i>B</i><sub>p</sub> ÷ <i>Q</i><sub>p</sub> × <i>d</i><span class="dice">basura de cada esquina e de la parroquia: Q<sub>p</sub> esquinas (nodos con 3 o más calles); d = días acumulados (3 el primer día, 2 los demás)</span></div>
<div class="ec"><span class="lhs"><i>B</i><sub>z</sub></span> = Σ <i>B</i><sub>e</sub> de las esquinas que caen en la zona z<span class="dice">la zona no cambia la cantidad: solo decide qué día y en qué horario se recoge cada esquina</span></div>
</div>'''

    # Bloque de cada parroquia, con sus números
    aporta = defaultdict(dict)                       # parroquia -> {zona: kg/día}
    if con_esq:
        for z, v in dc['zonas'].items():
            for p, kg in v['kg_parroquia'].items():
                aporta[p][z] = kg
    bloques = []
    for p in orden:
        v = par[p]
        lin = [f"<tr><td><i>P</i><sub>p</sub></td><td>{pu:,.0f} × {v['densidad']} × {v['area_ha']:,.1f} ÷ {sda:,.0f}</td><td>{v['poblacion']:,.0f} hab</td></tr>",
               f"<tr><td><i>B</i><sub>p</sub></td><td>{v['poblacion']:,.0f} × {GPC_URBANA_KG}</td><td>{v['kg']:,.1f} kg/día ({v['kg'] / 1000:.2f} t)</td></tr>"]
        if v['esquinas']:
            be = v['kg_esquina']
            lin += [f"<tr><td><i>Q</i><sub>p</sub></td><td>esquinas de la parroquia</td><td>{v['esquinas']:,}</td></tr>",
                    f"<tr><td><i>B</i><sub>e</sub> (1 día)</td><td>{v['kg']:,.1f} ÷ {v['esquinas']:,}</td><td>{be:.2f} kg</td></tr>",
                    f"<tr><td><i>B</i><sub>e</sub> primer día</td><td>{be:.2f} × 3</td><td>{be * 3:.2f} kg</td></tr>",
                    f"<tr><td><i>B</i><sub>e</sub> otros días</td><td>{be:.2f} × 2</td><td>{be * 2:.2f} kg</td></tr>"]
        zz = ""
        if aporta.get(p):
            zz = ("<p class='nota'>Sus esquinas se recogen en: " +
                  "; ".join(f"zona {z} ({kg / 1000:.2f} t/día, {kg / v['kg'] * 100:.0f} %)"
                            for z, kg in sorted(aporta[p].items(), key=lambda x: -x[1])) + ".</p>")
        bloques.append(f"<div class='bloque-par' data-p='{_e(p)}' hidden><h3>{_e(_titulo(p))}</h3>"
                       f"<table class='cuenta'>{''.join(lin)}</table>{zz}</div>")
    opciones = "".join(f"<option value='{_e(p)}'>{_e(_titulo(p))}</option>" for p in orden)

    # Tabla de las 15 parroquias
    filas = []
    for p in orden:
        v = par[p]
        esq = f"<td>{v['esquinas']:,}</td><td>{v['kg_esquina']:.2f}</td>" if v['esquinas'] else ""
        filas.append(f"<tr><td>{_e(_titulo(p))}</td><td>{v['densidad']}</td><td>{v['area_ha']:,.1f}</td>"
                     f"<td>{v['poblacion']:,.0f}</td><td>{v['kg'] / 1000:,.2f}</td>{esq}</tr>")
    esq_tot = ""
    if con_esq:
        esq_tot = f"<td>{sum(v['esquinas'] for v in par.values()):,}</td><td></td>"
    filas.append(f"<tr class='total'><td>Total</td><td></td><td>{sum(v['area_ha'] for v in par.values()):,.1f}</td>"
                 f"<td>{sum(v['poblacion'] for v in par.values()):,.0f}</td><td>{total_kg / 1000:,.1f}</td>{esq_tot}</tr>")
    cab_esq = "<th><i>Q</i><sub>p</sub> (esquinas)</th><th><i>B</i><sub>e</sub> (kg/día)</th>" if con_esq else ""
    tabla = (f"<table class='calc'><tr><th>Parroquia</th><th><i>ρ</i><sub>p</sub> (hab/ha)</th><th><i>A</i><sub>p</sub> (ha)</th>"
             f"<th><i>P</i><sub>p</sub> (hab)</th><th><i>B</i><sub>p</sub> (t/día)</th>{cab_esq}</tr>{''.join(filas)}</table>")

    # De las parroquias a las zonas
    if con_esq:
        fz = []
        for z, v in dc['zonas'].items():
            tz = sum(v['kg_parroquia'].values()) / 1000
            partes = " + ".join(f"{_e(_titulo(p))} {kg / 1000:.1f}"
                                for p, kg in sorted(v['kg_parroquia'].items(), key=lambda x: -x[1]) if kg >= 50)
            info = next((f for f in R['filas'] if f['zona'] == z), None)
            dias = info['dias'] if info else ""
            fz.append(f"<tr><td>{z}</td><td>{dias}</td><td class='partes'>{partes}</td><td>{v['esquinas']:,}</td>"
                      f"<td><b>{tz:.1f}</b></td><td>{tz * 3:.1f}</td><td>{tz * 2:.1f}</td></tr>")
        zonas = (f"<h2>De las parroquias a las zonas</h2>"
                 f"<p class='nota'>Cada esquina se recoge en la zona de la EMAC donde cae (o la más cercana). La basura de una zona es la suma de sus esquinas, que pueden venir de varias parroquias. Todas las esquinas tienen zona, así que la suma de las zonas es la de la ciudad. Las corridas usan estas cantidades; la parada que junta esquinas a ≤ {FUSION_M} m suma su basura. En la lista se omiten los aportes de menos de 0.05 t/día.</p>"
                 f"<table class='calc pzonas'><tr><th>Zona</th><th>Días</th><th>Aporte de cada parroquia (t/día)</th><th>Esquinas</th>"
                 f"<th><i>B</i><sub>z</sub> (t/día)</th><th>Primer día (×3)</th><th>Otros días (×2)</th></tr>{''.join(fz)}"
                 f"<tr class='total'><td>Total</td><td></td><td></td><td>{dc['esquinas']:,}</td><td><b>{total_kg / 1000:.1f}</b></td><td></td><td></td></tr></table>")
    else:
        zonas = ("<p class='aviso'>Las esquinas de cada parroquia (<i>Q</i><sub>p</sub>) y el aporte de cada parroquia a cada zona "
                 "necesitan el grafo de la ciudad (data/grafo_urbano_cuenca.graphml); al generar la página sin él solo se muestra "
                 "la población y la basura de cada parroquia.</p>")

    return f'''<h2>Basura de cada esquina</h2>
<p class="nota">La basura domiciliaria se calcula por parroquia y se reparte en partes iguales entre las esquinas de la parroquia. Así se llega a la cantidad de cada parada de las rutas.</p>
{ecs}
<h2>Una parroquia, paso a paso</h2>
<label class="selector">Parroquia <select id="sel-par">{opciones}</select></label>
{''.join(bloques)}
<h2>Las 15 parroquias</h2>
{tabla}
{zonas}'''


def svg_habitantes_zona(dc, R, ancho=760, alto_fila=34):
    """Habitantes de cada zona, divididos por la parroquia de la que vienen; a la
    derecha, la basura por día."""
    pz = dc['por_zona']
    zonas = sorted(pz)
    hmax = max(v['poblacion'] for v in pz.values()) or 1
    izq, der, top = 70, 175, 6
    w = ancho - izq - der
    out = [f'<svg viewBox="0 0 {ancho} {top + len(zonas) * alto_fila + 24}" role="img" '
           f'aria-label="Habitantes de cada zona por parroquia" class="svg-hab">']
    for k, z in enumerate(zonas):
        v = pz[z]
        y = top + k * alto_fila
        info = next((f for f in R['filas'] if f['zona'] == z), None)
        dias = info['dias'] if info else 'LMV'
        tonos = TONOS_CLAROS[dias]
        x = izq
        out.append(f'<text x="{izq - 10}" y="{y + alto_fila / 2 + 4:.1f}" text-anchor="end" font-size="13" '
                   f'font-weight="600" fill="#2C3531">Zona {z}</text>')
        partes = sorted(v['poblacion_por_parroquia'].items(), key=lambda kv: -kv[1])
        for n, (p, h) in enumerate(partes):
            ww = h / hmax * w
            out.append(f'<rect x="{x:.1f}" y="{y + 5}" width="{ww:.1f}" height="{alto_fila - 10}" fill="{tonos[n % 3]}" '
                       f'stroke="#fff" stroke-width="1"><title>{_e(_titulo(p))}: {h:,.0f} habitantes en la zona {z} '
                       f'({h / v["poblacion"] * 100:.0f} % de la zona)</title></rect>')
            if ww > 78:
                nombre = _titulo(p)
                nombre = nombre if len(nombre) * 6.6 < ww - 8 else nombre[:max(3, int((ww - 8) / 6.6)) - 1] + '…'
                out.append(f'<text x="{x + 5:.1f}" y="{y + alto_fila / 2 + 4:.1f}" font-size="11" fill="#2C3531" '
                           f'pointer-events="none">{_e(nombre)}</text>')
            x += ww
        out.append(f'<text x="{x + 8:.1f}" y="{y + alto_fila / 2 + 4:.1f}" font-size="13" fill="#2C3531">'
                   f'<tspan font-weight="600">{v["poblacion"]:,.0f} hab</tspan>'
                   f'<tspan fill="#63706B"> · {v["kg"] / 1000:.1f} t/día</tspan></text>')
    out.append('</svg>')
    return "".join(out)


def _tabla_variables(filas):
    f = "".join(f"<tr><td class='sim'>{a}</td><td>{b}</td><td class='valor'>{c}</td><td class='como'>{d}</td></tr>"
                for a, b, c, d in filas)
    return (f"<table class='vars'><tr><th>Símbolo</th><th>Qué es</th><th>Valor</th><th>Fuente</th></tr>{f}</table>")


def _html_basura_zona(dc, R):
    """Pestaña Basura con el reparto por zona (decisión D11): primero las zonas, al
    final el detalle de las parroquias."""
    par, pz = dc['parroquias'], dc['por_zona']
    pu, sda = dc['poblacion_urbana'], dc['suma_densidad_area']
    orden = sorted(par, key=lambda p: -par[p]['poblacion'])
    total_kg = sum(v['kg'] for v in pz.values())
    total_hab = sum(v['poblacion'] for v in pz.values())
    con_esq = dc['esquinas'] is not None
    ecs = f"""
<div class="ecs">
<div class="ec"><span class="lhs"><i>P</i><sub>u</sub></span> = <i>P</i><sub>cantón</sub> × <i>u</i> = {POBLACION_CANTON_2022:,} × {PROPORCION_URBANA:.4f} = <b>{pu:,.0f} hab</b><span class="dice">población urbana</span></div>
<div class="ec"><span class="lhs"><i>P</i><sub>p</sub></span> = <i>P</i><sub>u</sub> × <i>ρ</i><sub>p</sub> <i>A</i><sub>p</sub> ÷ Σ<sub>q</sub> <i>ρ</i><sub>q</sub> <i>A</i><sub>q</sub><span class="dice">población de la parroquia p: su densidad por su área, reescalada para que las 15 sumen <i>P</i><sub>u</sub> (Σ <i>ρ A</i> = {sda:,.0f})</span></div>
<div class="ec"><span class="lhs"><i>P</i><sub>p,z</sub></span> = <i>P</i><sub>p</sub> × <i>A</i>(p ∩ z) ÷ <i>A</i>(p ∩ zonas)<span class="dice">habitantes de la parroquia p que viven en la zona z: la parroquia reparte su población según el área que cae en cada zona</span></div>
<div class="ec"><span class="lhs"><i>P</i><sub>z</sub></span> = Σ<sub>p</sub> <i>P</i><sub>p,z</sub><span class="dice">habitantes de la zona; las 8 zonas suman {total_hab:,.0f} hab</span></div>
<div class="ec"><span class="lhs"><i>B</i><sub>z</sub></span> = <i>P</i><sub>z</sub> × GPC<span class="dice">basura de la zona por día; las 8 suman {total_kg / 1000:,.1f} t/día</span></div>
<div class="ec"><span class="lhs"><i>B</i><sub>e</sub></span> = <i>B</i><sub>z</sub> ÷ <i>Q</i><sub>z</sub> × <i>d</i><span class="dice">basura que recoge cada visita a una esquina e de la zona</span></div>
</div>"""
    variables = _tabla_variables([
        ("<i>P</i><sub>cantón</sub>", "Población del cantón Cuenca", f"{POBLACION_CANTON_2022:,} hab", "Censo de Población y Vivienda 2022 (INEC)"),
        ("<i>u</i>", "Proporción de la población que vive en la zona urbana", f"{PROPORCION_URBANA * 100:.2f} %", "Cuenca Cómo Vamos 2025, eje de demografía"),
        ("<i>ρ</i><sub>p</sub>", "Densidad de la parroquia p", "hab/ha (tabla al final)", "Dirección de Planificación del GAD de Cuenca, 2024"),
        ("<i>A</i><sub>p</sub>", "Área de la parroquia p", "ha (tabla al final)", "Polígonos oficiales del límite urbano (data/limite_urbano_oficial.json)"),
        ("<i>A</i>(p ∩ z)", "Área de la parroquia p que cae dentro de la zona z", "m²", "Intersección de los polígonos de parroquias y de zonas"),
        ("<i>A</i>(p ∩ zonas)", "Área de la parroquia que tiene zona; el 6.4 % del límite urbano (cerros y parques) no tiene", "m²", "Mapa de zonas de recolección de la EMAC"),
        ("GPC", "Basura domiciliaria por habitante y día", f"{GPC_URBANA_KG} kg/hab/día", "EMAC, línea base 2023 de la zona urbana"),
        ("<i>Q</i><sub>z</sub>", "Esquinas de la zona: nodos de la red con 3 o más calles", f"{dc['esquinas']:,} en total" if con_esq else "requiere el grafo",
         "Red vial de OpenStreetMap; cada esquina toma la zona que la contiene o la más cercana"),
        ("<i>d</i>", "Días de basura acumulada que recoge cada visita", "3 el primer día · 2 los demás", "Calendario de la EMAC: día por medio y sin recolección el domingo"),
    ])
    grafico = svg_habitantes_zona(dc, R)
    # Tabla por zona
    fz = []
    for z, v in pz.items():
        info = next((f for f in R['filas'] if f['zona'] == z), None)
        dias = info['dias'] if info else ""
        tz = v['kg'] / 1000
        esq = (f"<td>{v['esquinas']:,}</td><td>{v['kg_esquina']:.2f}</td>" if v['esquinas'] else "")
        fz.append(f"<tr><td>{z}</td><td>{dias}</td><td><b>{v['poblacion']:,.0f}</b></td><td>{v['poblacion'] / total_hab * 100:.1f} %</td>"
                  f"<td><b>{tz:.2f}</b></td>{esq}<td>{tz * 3:.1f}</td><td>{tz * 2:.1f}</td></tr>")
    cab_esq = "<th><i>Q</i><sub>z</sub> (esquinas)</th><th><i>B</i><sub>e</sub> por día (kg)</th>" if con_esq else ""
    tot_esq = f"<td>{dc['esquinas']:,}</td><td></td>" if con_esq else ""
    tabla_z = (f"<table class='calc'><tr><th>Zona</th><th>Días</th><th><i>P</i><sub>z</sub> (hab)</th><th>% de la ciudad</th>"
               f"<th><i>B</i><sub>z</sub> (t/día)</th>{cab_esq}<th>Primer día, <i>d</i> = 3 (t)</th><th>Otros días, <i>d</i> = 2 (t)</th></tr>"
               f"{''.join(fz)}<tr class='total'><td>Total</td><td></td><td>{total_hab:,.0f}</td><td>100 %</td>"
               f"<td><b>{total_kg / 1000:.1f}</b></td>{tot_esq}<td>{total_kg / 1000 * 3:.1f}</td><td>{total_kg / 1000 * 2:.1f}</td></tr></table>")
    # Detalle: una parroquia paso a paso y las 15 parroquias
    bloques = []
    for p in orden:
        v = par[p]
        lin = [f"<tr><td><i>P</i><sub>p</sub></td><td>{pu:,.0f} × {v['densidad']} × {v['area_ha']:,.1f} ÷ {sda:,.0f}</td><td>{v['poblacion']:,.0f} hab</td></tr>"]
        for z in sorted(pz):
            h = pz[z]['poblacion_por_parroquia'].get(p)
            if h:
                lin.append(f"<tr><td><i>P</i><sub>p,{z}</sub></td><td>{v['poblacion']:,.0f} × {h / v['poblacion'] * 100:.1f} % del área con zona</td>"
                           f"<td>{h:,.0f} hab → zona {z}</td></tr>")
        bloques.append(f"<div class='bloque-par' data-p='{_e(p)}' hidden><h3>{_e(_titulo(p))}</h3>"
                       f"<table class='cuenta'>{''.join(lin)}</table></div>")
    opciones = "".join(f"<option value='{_e(p)}'>{_e(_titulo(p))}</option>" for p in orden)
    filas = [f"<tr><td>{_e(_titulo(p))}</td><td>{par[p]['densidad']}</td><td>{par[p]['area_ha']:,.1f}</td>"
             f"<td>{par[p]['poblacion']:,.0f}</td></tr>" for p in orden]
    filas.append(f"<tr class='total'><td>Total</td><td></td><td>{sum(v['area_ha'] for v in par.values()):,.1f}</td>"
                 f"<td>{sum(v['poblacion'] for v in par.values()):,.0f}</td></tr>")
    tabla_p = (f"<table class='calc'><tr><th>Parroquia</th><th><i>ρ</i><sub>p</sub> (hab/ha)</th><th><i>A</i><sub>p</sub> (ha)</th>"
               f"<th><i>P</i><sub>p</sub> (hab)</th></tr>{''.join(filas)}</table>")
    aviso = ("" if con_esq else
             "<p class='aviso'>Las esquinas de cada zona (<i>Q</i><sub>z</sub>) necesitan el grafo de la ciudad "
             "(data/grafo_urbano_cuenca.graphml).</p>")
    return f"""<h2>Habitantes y basura de cada zona</h2>
<p class="nota">La basura se calcula por zona de recolección: primero cuántos habitantes tiene cada zona, después cuánta basura generan, y esa basura se reparte en partes iguales entre las esquinas de la zona. Cada barra muestra los habitantes de una zona, divididos por la parroquia de la que vienen (pase el mouse sobre una parte).</p>
<figure>{grafico}</figure>
<h2>Cómo se calcula</h2>
{ecs}
<h3>Qué es cada variable</h3>
{variables}
<h2>Tabla por zona</h2>
{tabla_z}
<p class="nota">La parada que junta esquinas de una misma calle a ≤ {FUSION_M} m suma su basura.</p>
{aviso}
<details class="detalle"><summary>Detalle por parroquia: población de cada parroquia y cómo se reparte entre zonas</summary>
<h3>Una parroquia, paso a paso</h3>
<label class="selector">Parroquia <select id="sel-par">{opciones}</select></label>
{''.join(bloques)}
<h3>Las 15 parroquias</h3>
{tabla_p}
</details>"""



# ---------------------------------------------------------------------------
# Gráficos de barras apiladas y estadísticas por zona
# ---------------------------------------------------------------------------
def svg_apiladas(filas, series, unidad, d=1, ancho=760, alto_fila=30, izq=70, der=190, ref=None):
    """filas: [(etiqueta, [valor por serie], texto a la derecha)]; series: [(nombre, color)].
    ref: (valor, texto) dibuja una línea vertical de referencia."""
    vmax = max((sum(v for v in vs if v) for _, vs, _ in filas), default=1) or 1
    if ref:
        vmax = max(vmax, ref[0])
    w = ancho - izq - der
    top = 8
    alto = top + len(filas) * alto_fila + 34
    out = [f'<svg viewBox="0 0 {ancho} {alto}" role="img" class="svg-apil">']
    if ref:                         # debajo de las cifras, para que no las tape
        xr = izq + ref[0] / vmax * w
        out.append(f'<line x1="{xr:.1f}" x2="{xr:.1f}" y1="{top}" y2="{top + len(filas) * alto_fila}" '
                   f'stroke="#2C3531" stroke-dasharray="4 3"/><text x="{xr:.1f}" y="{top + len(filas) * alto_fila + 14}" '
                   f'text-anchor="middle" font-size="11.5" fill="#2C3531">{_e(ref[1])}</text>')
    for k, (et, vs, txt) in enumerate(filas):
        y = top + k * alto_fila
        out.append(f'<text x="{izq - 10}" y="{y + alto_fila / 2 + 4:.1f}" text-anchor="end" font-size="13" '
                   f'font-weight="600" fill="#2C3531">{_e(et)}</text>')
        x = izq
        for (nombre, col), v in zip(series, vs):
            if not v:
                continue
            ww = v / vmax * w
            out.append(f'<rect x="{x:.1f}" y="{y + 5}" width="{ww:.1f}" height="{alto_fila - 10}" fill="{col}">'
                       f'<title>{_e(et)}, {_e(nombre)}: {v:,.{d}f} {unidad}</title></rect>')
            x += ww
        out.append(f'<text x="{x + 8:.1f}" y="{y + alto_fila / 2 + 4:.1f}" font-size="12.5" fill="#2C3531" '
                   f'stroke="#fff" stroke-width="5" stroke-linejoin="round" paint-order="stroke">{txt}</text>')
    out.append('</svg>')
    ley = "".join(f'<span><i style="background:{c}"></i>{_e(n)}</span>' for n, c in series)
    return "".join(out) + f'<div class="leyenda-ap">{ley}</div>'


def svg_costo_semana_zona(R):
    """Costo de la semana por zona: el primer día y los otros días (× 2)."""
    filas = []
    for z in sorted({f['zona'] for f in R['filas']}):
        p = next((f for f in R['filas'] if f['zona'] == z and f['dia'] == 'primero'), None)
        o = next((f for f in R['filas'] if f['zona'] == z and f['dia'] == 'otro'), None)
        cp, co = (p or {}).get('costo_usd') or 0, (o or {}).get('costo_usd') or 0
        rp, ro = (p or {}).get('rutas') or 0, (o or {}).get('rutas') or 0
        filas.append((f"Zona {z}", [cp, 2 * co], f"{cp + 2 * co:,.0f} USD · {rp + 2 * ro} rutas"))
    return svg_apiladas(filas, [("Primer día (lunes o martes)", "#5C85AD"), ("Otros dos días", "#B5CBE0")], "USD", d=0)


def estadisticas_zonas(R, rutas):
    """Indicadores de la semana por zona (semana = primer día + 2 × otro día).

    Con los .rutas.json de las páginas de rutas se agregan los km por tipo y los
    viajes al relleno; sin ellos, esos campos quedan en None."""
    C = CONFIG
    c_cam = costo_tripulacion_jornada()
    out = []
    for z in sorted({f['zona'] for f in R['filas']}):
        fs = {f['dia']: f for f in R['filas'] if f['zona'] == z}
        if 'primero' not in fs or 'otro' not in fs:
            continue
        k = {'primero': 1, 'otro': 2}
        sem = lambda campo: sum((fs[d].get(campo) or 0) * m for d, m in k.items())
        e = {'zona': z, 'dias': fs['primero']['dias'], 'horario': f"{fs['primero']['hora_inicio']:02d}–{fs['primero']['hora_fin']:02d}",
             'habitantes': fs['primero'].get('habitantes'), 't': sem('toneladas'), 'rutas': sem('rutas'),
             'km': sem('km'), 'costo': sem('costo_usd'), 'horas': sem('horas'), 'galones': sem('galones'),
             'co2': sem('co2_kg')}
        e['tripulacion'] = c_cam * e['rutas']
        e['diesel'] = e['km'] / C['KM_PER_GALLON'] * C['FUEL_PRICE_PER_GALLON']
        e['mantenimiento'] = e['km'] * C['MAINTENANCE_USD_PER_KM']
        kmt, viajes = {}, 0
        ok = True
        for d, m in k.items():
            r = rutas.get(f"{z}_{d}")
            if not r or not all('km' in x for x in r['rutas']):
                ok = False
                break
            for x in r['rutas']:
                for t, v in x['km'].items():
                    kmt[t] = kmt.get(t, 0.0) + v * m
                viajes += x.get('v', 0) * m
        e['km_tipo'] = kmt if ok else None
        e['viajes'] = viajes if ok else None
        t = e['t'] or 1
        e['usd_t'] = e['costo'] / t
        e['km_t'] = e['km'] / t
        e['t_ruta'] = e['t'] / e['rutas'] if e['rutas'] else None
        e['usd_hab_mes'] = e['costo'] * 52 / 12 / e['habitantes'] if e['habitantes'] else None
        e['co2_t'] = e['co2'] / t if e['co2'] else None
        e['pct_rec'] = (kmt.get('recoleccion', 0) / e['km'] * 100) if ok and e['km'] else None
        e['t_viaje'] = e['t'] / viajes if ok and viajes else None
        out.append(e)
    return out


def _tarjeta_zona(e, promedio, maximo):
    """Ficha de una zona: cuándo se recoge, sus cifras de la semana y su costo frente al promedio."""
    dif = (e['usd_t'] / promedio - 1) * 100 if promedio else 0
    if abs(dif) < 3:
        clase, texto = "igual", "cerca del promedio"
    else:
        clase, texto = ("mas", f"{dif:.0f} % más que el promedio") if dif > 0 else ("menos", f"{-dif:.0f} % menos que el promedio")
    dias = "Lunes, miércoles y viernes" if e['dias'] == 'LMV' else "Martes, jueves y sábado"
    return (f'<article class="tz {e["dias"]}"><h3>Zona {e["zona"]}</h3><p class="cuando">{dias}<br>{e["horario"].replace("–", " a ")} h</p>'
            f'<p class="grande">{e["usd_t"]:.0f} <small>USD por tonelada</small></p>'
            f'<div class="regla" title="La marca es el promedio de la ciudad: {promedio:.0f} USD por tonelada">'
            f'<i style="width:{e["usd_t"] / maximo * 100:.0f}%"></i><b style="left:{promedio / maximo * 100:.0f}%"></b></div>'
            f'<p class="dif {clase}">{texto}</p>'
            f'<details class="mas cifras-zona"><summary>Ver cifras</summary>'
            f'<dl><div><dt>Basura</dt><dd>{_n(e["t"], 0)} t</dd></div><div><dt>Rutas</dt><dd>{e["rutas"]}</dd></div>'
            f'<div><dt>Recorrido</dt><dd>{_n(e["km"], 0)} km</dd></div><div><dt>Costo</dt><dd>{_n(e["costo"], 0)} USD</dd></div></dl></details></article>')


def _html_zonas(R, rutas):
    """Pestaña Zonas: indicadores de eficiencia de cada zona, con su cálculo."""
    E = estadisticas_zonas(R, rutas)
    if not E:
        return "<p class='aviso'>Faltan corridas para calcular los indicadores por zona.</p>"
    C = CONFIG
    c_cam = costo_tripulacion_jornada()
    tot = {k: sum(e[k] for e in E) for k in ('t', 'rutas', 'km', 'costo', 'tripulacion', 'diesel', 'mantenimiento')}
    hab_tot = sum(e['habitantes'] or 0 for e in E)
    usd_t_ciudad = tot['costo'] / tot['t']
    costo_t = svg_apiladas(
        [(f"Zona {e['zona']}", [e['tripulacion'] / e['t'], e['diesel'] / e['t'], e['mantenimiento'] / e['t']],
          f"<tspan font-weight='600'>{e['usd_t']:.1f} USD/t</tspan>")
         for e in E],
        [("Personal", "#5C85AD"), ("Diésel", "#C89B63"), ("Mantenimiento y reparación", "#5F8575")], "USD/t",
        ref=(usd_t_ciudad, f"ciudad: {usd_t_ciudad:.1f} USD/t"))
    con_km = all(e['km_tipo'] for e in E)
    km_t = ''
    if con_km:
        km_t = svg_apiladas(
            [(f"Zona {e['zona']}", [e['km_tipo'].get('recoleccion', 0) / e['t'],
                                    (e['km_tipo'].get('salida', 0) + e['km_tipo'].get('desde_relleno', 0)) / e['t'],
                                    e['km_tipo'].get('al_relleno', 0) / e['t'], e['km_tipo'].get('regreso', 0) / e['t']],
              f"<tspan font-weight='600'>{e['km_t']:.1f} km/t</tspan><tspan fill='#63706B'> · {e['pct_rec']:.0f} % recolectando</tspan>")
             for e in E],
            [("Recolección", "#5C85AD"), ("Hacia la zona (garaje o relleno)", "#C9D3CD"),
             ("Hacia el relleno", "#C89B63"), ("Regreso al garaje", "#E2E6E0")], "km/t")

    def n(x, dd=1):
        return _n(x, dd) if x is not None else "—"
    filas = "".join(
        f"<tr><td>{e['zona']}</td><td style='white-space:nowrap'>{e['dias']} {e['horario']}</td><td>{n(e['habitantes'], 0)}</td><td>{n(e['t'], 1)}</td>"
        f"<td>{e['rutas']}</td><td>{n(e['km'], 0)}</td><td>{n(e['costo'], 0)}</td><td><b>{n(e['usd_t'])}</b></td>"
        f"<td>{n(e['km_t'], 2)}</td><td>{n(e['t_ruta'])}</td><td>{n(e['t_viaje'])}</td><td>{n(e['pct_rec'], 0)}</td>"
        f"<td>{n(e['usd_hab_mes'], 2)}</td><td>{n(e['co2_t'])}</td></tr>" for e in E)
    viajes_tot = sum(e['viajes'] for e in E) if con_km else None
    kmrec_tot = sum(e['km_tipo'].get('recoleccion', 0) for e in E) if con_km else None
    co2_tot = sum(e['co2'] or 0 for e in E)
    filas += (f"<tr class='total'><td>Ciudad</td><td></td><td>{n(hab_tot, 0)}</td><td>{n(tot['t'], 1)}</td><td>{tot['rutas']}</td>"
              f"<td>{n(tot['km'], 0)}</td><td>{n(tot['costo'], 0)}</td><td><b>{n(usd_t_ciudad)}</b></td>"
              f"<td>{n(tot['km'] / tot['t'], 2)}</td><td>{n(tot['t'] / tot['rutas'])}</td>"
              f"<td>{n(tot['t'] / viajes_tot if viajes_tot else None)}</td>"
              f"<td>{n(kmrec_tot / tot['km'] * 100 if kmrec_tot is not None else None, 0)}</td>"
              f"<td>{n(tot['costo'] * 52 / 12 / hab_tot if hab_tot else None, 2)}</td><td>{n(co2_tot / tot['t'] if co2_tot else None)}</td></tr>")
    ecs = f"""<div class="ecs">
<div class="ec"><span class="lhs">X<sub>sem</sub></span> = X<sub>primer día</sub> + 2 × X<sub>otro día</sub><span class="dice">cada cifra de la semana de una zona (toneladas, rutas, km, costo, horas, diésel, CO2): un primer día y dos días más</span></div>
<div class="ec"><span class="lhs">Costo</span> = <i>c</i><sub>ruta</sub> × <i>R</i> + (<i>p</i> ÷ <i>r</i>) × <i>D</i> + <i>m</i> × <i>D</i><span class="dice">tripulación + diésel + mantenimiento; es la función de costo del algoritmo, sumada en la semana</span></div>
<div class="ec"><span class="lhs">USD/t</span> = Costo<sub>sem</sub> ÷ <i>T</i><sub>sem</sub><span class="dice">cuánto cuesta recoger una tonelada en la zona</span></div>
<div class="ec"><span class="lhs">km/t</span> = <i>D</i><sub>sem</sub> ÷ <i>T</i><sub>sem</sub><span class="dice">kilómetros por tonelada; sube en las zonas lejanas del relleno o con poca basura por calle</span></div>
<div class="ec"><span class="lhs">t por ruta</span> = <i>T</i><sub>sem</sub> ÷ <i>R</i><sub>sem</sub> ;  <span class="lhs">t por viaje</span> = <i>T</i><sub>sem</sub> ÷ <i>V</i><sub>sem</sub><span class="dice">cuánto recoge cada turno y cada viaje al relleno (capacidad: {C['MAX_CAPACITY']:g} t)</span></div>
<div class="ec"><span class="lhs">% recolectando</span> = <i>D</i><sup>rec</sup><sub>sem</sub> ÷ <i>D</i><sub>sem</sub> × 100<span class="dice">parte de los km que se hacen entre paradas; el resto son traslados</span></div>
<div class="ec"><span class="lhs">USD por habitante al mes</span> = Costo<sub>sem</sub> × 52 ÷ 12 ÷ <i>P</i><sub>z</sub><span class="dice">costo mensual de la recolección por cada habitante de la zona</span></div>
<div class="ec"><span class="lhs">kg CO<sub>2</sub>/t</span> = CO<sub>2,sem</sub> ÷ <i>T</i><sub>sem</sub><span class="dice">emisiones por tonelada recogida</span></div>
</div>"""
    variables = _tabla_variables([
        ("<i>T</i>", "Toneladas recogidas", "por zona y día", "Pestaña Basura: <i>B</i><sub>z</sub> × días acumulados"),
        ("<i>R</i>", "Rutas: un camión con su tripulación en un turno", "por zona y día", "Solución del algoritmo"),
        ("<i>D</i>", "Kilómetros de todas las rutas, con traslados y regreso", "por zona y día", "Simulación de cada ruta"),
        ("<i>D</i><sup>rec</sup>", "Kilómetros entre paradas (recolectando)", "por zona y día", "Simulación de cada ruta"),
        ("<i>V</i>", "Viajes al relleno", "por zona y día", "Simulación de cada ruta"),
        ("<i>c</i><sub>ruta</sub>", "Costo de la tripulación de una ruta", f"{c_cam:,.2f} USD", "Pestaña Parámetros (salarios y cargas de ley)"),
        ("<i>p</i>", "Precio del diésel", f"{C['FUEL_PRICE_PER_GALLON']:.3f} USD/gal", "ARCH, 12 de diciembre de 2026 al 11 de enero de 2027"),
        ("<i>r</i>", "Rendimiento del camión", f"{C['KM_PER_GALLON']:g} km/gal", "Chofer de la EMAC"),
        ("<i>m</i>", "Mantenimiento y reparación", f"{C['MAINTENANCE_USD_PER_KM']:.3f} USD/km", "Presupuesto 2024 de la EMAC ÷ km de recolección"),
        ("<i>P</i><sub>z</sub>", "Habitantes de la zona", "pestaña Basura", "Reparto por zona (D11)"),
        ("CO<sub>2</sub>", "Emisiones: galones × 10.21 kg", "por zona y día", "EPA (2022)"),
    ])
    aviso = ("" if con_km else "<p class='aviso'>Los km por tipo, los viajes y el % recolectando salen de las páginas de "
             "rutas: genérelas con <code>semana.py --reportes</code>.</p>")
    cara, barata = max(E, key=lambda e: e['usd_t']), min(E, key=lambda e: e['usd_t'])
    veces = cara['usd_t'] / barata['usd_t'] if barata['usd_t'] else 0
    return f"""<h2>Las 8 zonas, comparadas</h2>
<p class="destacado">La <b>zona {cara['zona']}</b> es la más cara: {cara['usd_t']:.0f} USD por tonelada{f", {veces:.1f} veces lo que cuesta" if veces >= 1.1 else ", frente a"} la <b>zona {barata['zona']}</b>, la más barata ({barata['usd_t']:.0f} USD). El promedio es {usd_t_ciudad:.0f} USD.</p>
<div class="fila-tit"><p class="nota">Cifras de una semana. La marca de cada barra es el promedio de la ciudad.</p><button type="button" class="boton" id="cifras-zonas" aria-expanded="false">Ver las cifras de todas</button></div>
<div class="tarjetas">{"".join(_tarjeta_zona(e, usd_t_ciudad, cara['usd_t']) for e in E)}</div>
<h2>Cuánto cuesta recoger una tonelada</h2>
<p class="nota"><span class="solo-experto">Costo por tonelada. </span>Cada barra se divide en lo que se paga. La línea punteada es el promedio de la ciudad.</p>
<figure>{costo_t}</figure>
{f'<h2>Cuánto se recorre por cada tonelada</h2><p class="nota">Solo la parte azul se recorre recogiendo basura; el resto son traslados.</p><figure>{km_t}</figure>' if km_t else ''}
{aviso}
<details class="tabla"><summary>Ver todos los indicadores por zona</summary>
<div class="tabla-ancha"><table class="calc"><tr><th>Zona</th><th>Días y horario</th><th>Habitantes</th><th>t/semana</th><th>Rutas</th><th>km</th><th>Costo (USD)</th><th>USD/t</th><th>km/t</th><th>t por ruta</th><th>t por viaje</th><th>% recolectando</th><th>USD por hab. al mes</th><th>kg CO<sub>2</sub>/t</th></tr>{filas}</table></div></details>
<div class="solo-experto">
<h3>Cómo se calcula</h3>
{ecs}
<h3>Qué es cada variable</h3>
{variables}
</div>"""


def llegadas_relleno(R, rutas):
    """Camiones que llegan a Pichacay en cada hora, por tipo de día: {(grupo, tipo): {hora: n}}."""
    out = {}
    for f in R['filas']:
        r = rutas.get(f"{f['zona']}_{f['dia']}")
        if not r or 'estados' not in r or not r.get('con_hora'):
            continue
        i_des = r['estados'].index('descarga')
        clave = (f['dias'], f['dia'])
        hs = out.setdefault(clave, {})
        for x in r['rutas']:
            e = x.get('e') or []
            for t, est in zip(e[::2], e[1::2]):
                if est == i_des:
                    h = int(((t + x.get('d', 0)) / 3600) // 1)
                    hs[h] = hs.get(h, 0) + 1
    return out


def svg_llegadas(ll, clave, ancho=760, alto=190):
    """Número de camiones que llegan a Pichacay en cada hora de un tipo de día. La escala
    es la misma para todos los tipos de día, para poder compararlos."""
    todas = [h for v in ll.values() for h in v]
    h0, h1 = min(todas), max(todas) + 1
    nmax = max(max(v.values()) for v in ll.values())
    v = ll.get(clave, {})
    izq, base, top = 46, alto - 40, 22
    bw = (ancho - izq - 10) / (h1 - h0)
    out = [f'<svg viewBox="0 0 {ancho} {alto}" role="img" aria-label="Número de camiones que llegan al relleno en cada hora">'
           f'<text x="0" y="12" font-size="12" fill="#63706B">Número de camiones</text>']
    paso = 1 if nmax <= 5 else 2 if nmax <= 10 else 5
    for n in range(0, nmax + 1, paso):
        y = base - n / nmax * (base - top - 14)
        out.append(f'<line x1="{izq}" x2="{ancho - 10}" y1="{y:.1f}" y2="{y:.1f}" stroke="#E5E8E3"/>'
                   f'<text x="{izq - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#63706B">{n}</text>')
    for h in range(h0, h1):
        c, x = v.get(h, 0), izq + (h - h0) * bw
        hh = c / nmax * (base - top - 14)
        if c:
            out.append(f'<rect x="{x + 3:.1f}" y="{base - hh:.1f}" width="{bw - 6:.1f}" height="{hh:.1f}" rx="2" '
                       f'fill="{COLOR[clave[0]][0]}"><title>De {h % 24:02d}:00 a {(h + 1) % 24:02d}:00: {c} '
                       f'{"camión" if c == 1 else "camiones"}</title></rect>'
                       f'<text x="{x + bw / 2:.1f}" y="{base - hh - 4:.1f}" text-anchor="middle" font-size="12" '
                       f'font-weight="600" fill="#2C3531">{c}</text>')
        out.append(f'<text x="{x + bw / 2:.1f}" y="{base + 15}" text-anchor="middle" font-size="10.5" fill="#63706B">{h % 24:02d}h</text>')
    out.append(f'<text x="{izq + (ancho - izq - 10) / 2:.1f}" y="{alto - 6}" text-anchor="middle" font-size="12" fill="#63706B">Hora de llegada</text></svg>')
    return "".join(out)


# Los cuatro días distintos de la semana: (grupo, tipo, nombre, días de basura).
TIPOS_DIA = [('LMV', 'primero', "Lunes", 3), ('MJS', 'primero', "Martes", 3),
             ('LMV', 'otro', "Miércoles y viernes", 2), ('MJS', 'otro', "Jueves y sábado", 2)]


def _selector(nombre, opciones, paneles, etiqueta):
    """Botones que muestran un panel a la vez. opciones: nombres; paneles: su HTML."""
    b = "".join(f'<button type="button" data-seg="{nombre}" data-v="{i}" aria-pressed="{"true" if i == 0 else "false"}">{_e(o)}</button>'
                for i, o in enumerate(opciones))
    p = "".join(f'<div data-pane="{nombre}" data-v="{i}"{"" if i == 0 else " hidden"}>{h}</div>' for i, h in enumerate(paneles))
    return f'<div class="seg" role="group" aria-label="{_e(etiqueta)}">{b}</div>{p}'


def _html_dia_por_dentro(R, rutas):
    """Horario de las zonas y llegadas al relleno de cada día de la semana."""
    ll = llegadas_relleno(R, rutas)
    hs = [h for r in rutas.values() if r.get('con_hora') for x in r['rutas'] if x.get('h') for h in x['h']]
    if not hs:
        return ""
    horas = (int(min(hs)), int(max(hs)) + 1)
    paneles = []
    for g, t, nombre, dias in TIPOS_DIA:
        fs = [f for f in R['filas'] if f['dias'] == g and f['dia'] == t]
        svg = svg_horario_dia(R, rutas, t, grupo=g, horas=horas)
        if not svg:
            return ""
        paneles.append(
            f'<p class="resumen-dia"><b>{nombre}</b>: {len(fs)} zonas, {sum(f["rutas"] for f in fs)} rutas y '
            f'{_n(sum(f["toneladas"] or 0 for f in fs), 0)} toneladas, la basura de {dias} días.</p>'
            f'<h3>Horario de cada zona</h3><figure>{svg}</figure>'
            + (f'<h3>Cuántos camiones llegan al relleno de Pichacay en cada hora</h3>'
               f'<figure>{svg_llegadas(ll, (g, t))}</figure>' if ll else ''))
    return ('<h2>Un día por dentro</h2><p class="nota">Elija un día. El miércoles y el viernes tienen el mismo plan, '
            'igual que el jueves y el sábado.</p>'
            + _selector("dia", [n for _, _, n, _ in TIPOS_DIA], paneles, "Día")
            + _mas("Cómo leer estos gráficos",
                   "Cada ruta sale del garaje con el tiempo justo para llegar a su primera parada cuando empieza el horario "
                   f"de su zona. Cada camión permanece {CONFIG['LANDFILL_TIME_H'] * 60:g} min en el relleno (pesaje, espera y "
                   "descarga). Si muchos llegan en la misma hora puede formarse cola, algo que el programa no calcula."))


def _mas(titulo, texto):
    """Explicación plegada: se ve solo si se quiere."""
    return f'<details class="mas"><summary>{_e(titulo)}</summary><p>{texto}</p></details>'


def _html_calendario(R):
    """La semana de un vistazo: zonas × días, con un color más fuerte donde hay más."""
    medidas = [("Toneladas", 'toneladas', 0), ("Rutas", 'rutas', 0), ("Kilómetros", 'km', 0), ("Costo (USD)", 'costo_usd', 0)]
    fila = {(f['zona'], f['dia']): f for f in R['filas']}
    zonas = sorted({f['zona'] for f in R['filas']})
    paneles = []
    for _, campo, d in medidas:
        vmax = max((f.get(campo) or 0) for f in R['filas']) or 1
        tot = {dd: 0 for dd, _, _ in DIAS_SEMANA}
        cuerpo = ""
        for z in zonas:
            celdas, suma, grupo, info = "", 0, None, None
            for dd, g, t in DIAS_SEMANA:
                f = fila.get((z, t))
                if not f or f['dias'] != g:
                    celdas += '<td class="vacia"></td>'
                    continue
                v = f.get(campo) or 0
                suma, info = suma + v, f
                tot[dd] += v
                a = 0.10 + 0.60 * v / vmax            # hasta 0.70: el texto oscuro se lee sobre todos
                rgb = "92,133,173" if g == 'LMV' else "200,155,99"
                celdas += (f'<td style="background:rgba({rgb},{a:.2f})" '
                           f'title="Zona {z}, {DIA_LARGO[dd].lower()}: basura de {3 if t == "primero" else 2} días">{_n(v, d)}</td>')
            horario = f"{info['hora_inicio']:02d}–{info['hora_fin']:02d} h" if info else ""
            cuerpo += f'<tr><th scope="row">Zona {z}<small>{horario}</small></th>{celdas}<td class="suma">{_n(suma, d)}</td></tr>'
        cab = "".join(f'<th scope="col">{DIA_LARGO[dd]}</th>' for dd, _, _ in DIAS_SEMANA)
        pie = "".join(f"<td>{_n(tot[dd], d)}</td>" for dd, _, _ in DIAS_SEMANA)
        paneles.append(f'<div class="tabla-ancha"><table class="calendario"><tr><th></th>{cab}<th scope="col">Semana</th></tr>{cuerpo}'
                       f'<tr class="pie"><th scope="row">Total</th>{pie}<td class="suma">{_n(sum(tot.values()), d)}</td></tr></table></div>')
    return ('<h2>La semana de un vistazo</h2><p class="nota">Qué zona se recoge cada día. El color más fuerte marca los valores '
            'más altos. El lunes y el martes hay más basura porque se junta la de 3 días; los demás días, la de 2.</p>'
            + _selector("medida", [m[0] for m in medidas], paneles, "Qué mostrar"))


def _html_gasto(R):
    """En qué se gasta: una barra con personal, diésel y mantenimiento."""
    s = R['semana']
    partes = [("Personal", costo_tripulacion_jornada() * s['rutas'], "#5C85AD"),
              ("Diésel", costo_combustible_km() * s['km'], "#C89B63"),
              ("Mantenimiento y reparación", CONFIG['MAINTENANCE_USD_PER_KM'] * s['km'], "#5F8575")]
    total = sum(v for _, v, _ in partes) or 1
    barra = "".join(f'<i style="width:{v / total * 100:.2f}%;background:{c}{";color:#2C3531" if n == "Diésel" else ""}">{v / total * 100:.0f} %</i>' for n, v, c in partes)
    ley = "".join(f'<li><i style="background:{c}"></i>{n}<b>{_n(v, 0)} USD</b></li>' for n, v, c in partes)
    return f'<h2>En qué se gasta</h2><div class="gasto">{barra}</div><ul class="gasto-ley">{ley}</ul>'


# ---------------------------------------------------------------------------
# Pestaña de parámetros
# ---------------------------------------------------------------------------
def _parametros(R):
    """Grupos de (parámetro, valor, cálculo o fuente)."""
    C = CONFIG
    pob_urb = POBLACION_CANTON_2022 * PROPORCION_URBANA
    B = pob_urb * GPC_URBANA_KG / 1000
    jornada = C['MAX_SHIFT_TIME'] * (1 - C['OFF_ROUTE_FRACTION'])
    tripul = C['NUM_DRIVERS_PER_TRUCK'] + C['NUM_COLLECTORS_PER_TRUCK']
    m_chofer = costo_mensual_trabajador(C['SALARY_DRIVER'])
    m_recol = costo_mensual_trabajador(C['SALARY_COLLECTOR'])
    pobl = sorted({f.get('poblacion') for f in R['filas'] if f.get('poblacion')})
    gens = [f.get('generaciones_corridas') for f in R['filas'] if f.get('generaciones_corridas')]
    gmax = max((f.get('generaciones') or 0 for f in R['filas']), default=0)
    arranque = sum(1 for f in R['filas'] if f.get('inicial'))
    sem = R['semillas']
    co2 = (f" + CO2 {C['CO2_PRICE_USD_PER_KG']:g} USD/kg" if C['CO2_PRICE_USD_PER_KG'] else "")
    return [
        ("Demanda de basura", [
            ("Población del cantón", f"{POBLACION_CANTON_2022:,} hab", "Censo de Población y Vivienda 2022 (INEC)."),
            ("Proporción urbana", f"{PROPORCION_URBANA * 100:.2f} %", "Cuenca Cómo Vamos 2025, eje de demografía."),
            ("Población urbana", f"{pob_urb:,.0f} hab", f"{POBLACION_CANTON_2022:,} × {PROPORCION_URBANA:.4f}."),
            ("Basura por habitante (GPC)", f"{GPC_URBANA_KG} kg/hab/día", "EMAC, línea base 2023 de la zona urbana."),
            ("Basura generada", f"{B:,.1f} t/día", f"{pob_urb:,.0f} hab × {GPC_URBANA_KG} kg ÷ 1,000."),
            ("Población de cada parroquia", "población urbana × (densidad × área) ÷ Σ (densidad × área)",
             "Densidades de la Dirección de Planificación (2024)."),
            *_filas_reparto(R),
            ("Paradas", f"esquinas a ≤ {FUSION_M} m", f"Las esquinas de una misma calle a {FUSION_M} m o menos por la red, en ambos sentidos, se atienden en una sola parada."),
        ]),
        ("Zonas y calendario", [
            ("Zonas", "8", "Mapa público de zonas de recolección de la EMAC, recortado al límite urbano. Cada parada toma la zona que la contiene (o la más cercana)."),
            ("Días", "LMV (zonas 1–4) · MJS (zonas 5–8)", "Descripción de cada zona en el mapa de la EMAC; la página de servicio lo confirma."),
            ("Horarios de recolección", "08–12 · 13–17 · 15–19 · 20–24", "Uno por zona en cada grupo de días; el Centro Histórico (zona 4) de 20:00 a 24:00."),
            ("Días de basura acumulada", "3 el primer día · 2 los demás", "Cada zona se recoge día por medio y el domingo no hay recolección: el lunes o martes encuentra 3 días."),
            ("Problemas de rutas por semana", "16", "8 zonas × 2 tipos de día (miércoles = viernes; jueves = sábado)."),
        ]),
        ("Vehículo y jornada", [
            ("Capacidad por viaje", f"{C['MAX_CAPACITY']:g} t", "Chofer de la EMAC: 12–12.5 t reales; el pliego de flota 2026 pide 10 t como mínimo."),
            ("Tripulación", f"1 chofer + {C['NUM_COLLECTORS_PER_TRUCK']} recolectores", "Chofer de la EMAC."),
            ("Jornada", f"{C['MAX_SHIFT_TIME']:g} h", "Gerencia de la EMAC y chofer."),
            ("Tiempo improductivo", f"{C['OFF_ROUTE_FRACTION'] * 100:g} %", "Inicio y cierre, pausas, esperas (Tchobanoglous)."),
            ("Duración máxima de una ruta", f"{jornada:.1f} h", f"{C['MAX_SHIFT_TIME']:g} h × (1 − {C['OFF_ROUTE_FRACTION']:g}); incluye traslados, descargas y regreso."),
            ("Recolección máxima por ruta", f"{C['MAX_COLLECTION_TIME']:g} h", "Horario de la zona (EMAC): de la primera a la última parada."),
            ("Permanencia en el relleno", f"{C['LANDFILL_TIME_H'] * 60:g} min por viaje", "Pesaje, espera y descarga; medido en rellenos de EE. UU.: 14–22 min."),
            ("Flota", f"{C['MAX_TRUCKS']} por horario", "Recolectores de carga posterior de la EMAC."),
            ("Camiones por día", f"mínimo con las horas; hasta {C['MAX_RUTAS_POR_CAMION']} rutas por camión", "Dos rutas comparten camión si una regresa al garaje antes de que salga la otra (decisión D5; src/camiones.py). Respaldo y cota superior: máx(mañana, tarde + noche), por los turnos del personal según el chofer."),
            ("Holgura entre rutas de un camión", f"{C['HOLGURA_CAMION_H'] * 60:g} min", "Supuesto: entregar el camión, revisarlo y cargar combustible. Solo cambia el conteo de camiones."),
        ]),
        ("Velocidades", [
            ("Recolectando", f"{C['SPEED_COLLECTING']:g} km/h", f"Entre paradas a ≤ {C['COLLECTING_THRESHOLD_KM'] * 1000:g} m; incluye las paradas para cargar. Requisito del curso; estudio de 2016 en Cuenca: 2.93–5.13 km/h."),
            ("Traslado dentro de la zona", f"{C['SPEED_DEADHEAD']:g} km/h", f"Entre paradas a más de {C['COLLECTING_THRESHOLD_KM'] * 1000:g} m: tráfico urbano."),
            ("Garaje o relleno → zona", f"{C['SPEED_EMPTY_TO_ZONE']:g} km/h", "Datos GPS de la flota de la EMAC (Orellana, 2022)."),
            ("Zona → relleno", f"{C['SPEED_FULL_TO_LANDFILL']:g} km/h", "Datos GPS de la flota de la EMAC (Orellana, 2022)."),
            ("Relleno → garaje", f"{C['SPEED_RETURN_EMPTY']:g} km/h", "Mismo corredor que hacia el relleno."),
        ]),
        ("Costos", [
            ("Diésel", f"{C['FUEL_PRICE_PER_GALLON']:.3f} USD/gal", "Precio de la ARCH del 12 de diciembre de 2026 al 11 de enero de 2027; cambia cada mes."),
            ("CO2 por galón", f"{C['CO2_KG_PER_GALLON']:g} kg", "EPA, factores de emisión para inventarios de gases de efecto invernadero (2022)."),
            ("CO por galón", f"{C['CO_KG_PER_GALLON'] * 1000:.1f} g",
             "EMEP/EEA 2023, tabla 3-5: camiones pesados diésel, 6.10 g por kg de diésel (rango 2.79–13.80) × 3.21 kg de diésel por galón."),
            ("Rendimiento", f"{C['KM_PER_GALLON']:g} km/gal", "Chofer: 35–60 gal/día para 95–120 km/día."),
            ("Combustible por km", f"{costo_combustible_km():.3f} USD/km", f"{C['FUEL_PRICE_PER_GALLON']:.3f} ÷ {C['KM_PER_GALLON']:g}."),
            ("Mantenimiento y reparación", f"{C['MAINTENANCE_USD_PER_KM']:.3f} USD/km", "EMAC 2024: mantenimiento y repuestos (1,320,414.19 USD/año) ÷ km de recolección (4,377 km/día × 312 días)."),
            ("Costo por km (c<sub>km</sub>)", f"{costo_variable_km():.3f} USD/km",
             f"{costo_combustible_km():.3f} + {C['MAINTENANCE_USD_PER_KM']:.3f}{co2}."),
            ("Salarios", f"{C['SALARY_DRIVER']:,.2f} / {C['SALARY_COLLECTOR']:,.0f} USD/mes", "Chofer: mínimo sectorial de camión pesado; recolector: salario básico 2026."),
            ("Cargas del empleador", f"{C['EMPLOYER_CHARGES_FRACTION'] * 100:.2f} %", "IESS 12.15 % + fondos de reserva 1/12 + décimo tercero 1/12 + vacaciones 1/24; más el décimo cuarto (1 SBU al año)."),
            ("Costo mensual por persona", f"{m_chofer:,.2f} / {m_recol:,.2f} USD",
             f"Salario × {1 + C['EMPLOYER_CHARGES_FRACTION']:.4f} + {C['SBU_USD']:g} ÷ 12."),
            ("Costo por ruta (c<sub>ruta</sub>)", f"{costo_tripulacion_jornada():,.2f} USD",
             f"({m_chofer:,.2f} + {C['NUM_COLLECTORS_PER_TRUCK']} × {m_recol:,.2f}) ÷ {C['WORKDAYS_PER_MONTH']:.2f} jornadas al mes: una tripulación de {tripul} en un turno."),
            ("Función de costo", "c<sub>km</sub> × km + c<sub>ruta</sub> × rutas",
             f"Más 10<sup>7</sup> USD por cada ruta sobre {C['MAX_TRUCKS']} en un horario (no ocurre)."),
        ]),
        ("Algoritmo genético", [
            ("Cromosoma", "orden de las paradas", "Un split óptimo (Prins) lo corta en rutas que cumplen capacidad, jornada y horario."),
            ("Población", ", ".join(map(str, pobl)) if pobl else str(C['POPULATION_SIZE']), "Elegida con el experimento de convergencia."),
            ("Generaciones corridas", f"{min(gens):,}–{max(gens):,}" if gens else "—",
             f"Hasta {gmax:,}; cada corrida se detiene antes si pasan 1,000 generaciones sin mejorar (--sin-mejora)."),
            ("Semillas", ", ".join(map(str, sem)), "Por cada zona y día se queda la de menor costo."),
            ("Población inicial", "Clarke & Wright, vecino más cercano y aleatorias", f"{C['CW_INDIVIDUALS']} de Clarke & Wright; {C['NN_FRACTION'] * 100:g} % de vecino más cercano. Clarke & Wright solo aporta el orden de las paradas; el split lo corta en rutas."),
            ("Arranque en caliente", f"{arranque} de {len(R['filas'])} corridas" if arranque else "no",
             "Los días que no son el primero de la semana parten también de la mejor solución del primer día de su zona: mismas paradas, menos basura."),
            ("Élite y padres", f"{C['ELITE_FRACTION'] * 100:.0f} % · {C['PARENT_POOL_FRACTION'] * 100:.0f} %", "Se conserva la mejor sexta parte; los padres salen de la mejor mitad."),
            ("Operadores", "cruce por barrio · intercambio · 2-opt", f"El cruce copia un barrio de {C['CROSSOVER_K_NEIGHBORS']} paradas cercanas; la reparación recoge las paradas por las que el camión pasa."),
        ]),
    ]


def _filas_reparto(R):
    if (R.get('repartos') or ['zona']) == ['parroquia']:
        return [("Reparto", "por parroquia, partes iguales por esquina",
                 "La basura de cada parroquia (población × GPC) se divide en partes iguales entre sus esquinas.")]
    return [("Habitantes de cada zona", "por área de las parroquias",
             "Cada parroquia reparte su población entre las zonas según el área que cae en cada una (polígonos "
             "oficiales). Pedido del ingeniero (decisión D11); coincide con la tabla común de zonas."),
            ("Reparto dentro de la zona", "partes iguales por esquina",
             "La basura de la zona (habitantes × GPC) se divide en partes iguales entre sus esquinas. No hay dato público por calle.")]


def _html_parametros(R):
    out = []
    for titulo, filas in _parametros(R):
        f = "".join(f"<tr><td>{a}</td><td class='valor'>{b}</td><td class='como'>{c}</td></tr>" for a, b, c in filas)
        out.append(f"<h2>{_e(titulo)}</h2><table class='param'><tr><th>Parámetro</th><th>Valor</th>"
                   f"<th>Cómo se obtuvo</th></tr>{f}</table>")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Pestaña Escenario (Hito 11): los parámetros como campos editables
# ---------------------------------------------------------------------------
def _num_campo(x):
    """Valor de un campo: 3 decimales (0.967, no 0.966894), sin ceros de más. Si no se
    cambia, no se envía: la corrida usa el valor exacto de config.py."""
    return f"{round(x, 3) if abs(x) >= 0.1 else x:.6g}"


# Cuánto busca el programa: (id, nombre, explicación, población, generaciones, parar sin mejora, semillas).
# «Completo» son las opciones de las corridas finales (docs/PLAN.md, Hito 5).
DETALLES = [
    ('rapido', "Rápido", "para probar; las rutas quedan más caras de lo necesario", 20, 50, 0, "1"),
    ('medio', "Medio", "para tener una buena idea del resultado", 20, 1000, 0, "1"),
    ('completo', "Completo", "para decidir; puede tardar horas", 20, 5000, 1000, "1 2 3"),
]


def _campo_escenario(clave, d, basico):
    """Fila del formulario de un parámetro editable."""
    p = EDITABLES[clave]
    esc = p['escala']
    defecto, pagina = _num_campo(d[clave] * esc), _num_campo(CONFIG[clave] * esc)
    texto = diccionario.USUARIO[clave][0] if basico else p['ayuda']
    ayuda = f'<span class="ayuda">{_e(texto)}</span>' if texto else ""
    if clave == 'MAINTENANCE_USD_PER_KM':
        ayuda += '<span class="ayuda"><a href="#ayuda">Ver qué incluye</a></span>'
    # Los ocultos no se muestran, salvo si el escenario de esta portada los cambió.
    oculta = " hidden" if clave in OCULTOS and defecto == pagina else ""
    return (f'<tr{oculta}><td><label for="e-{clave}">{_e(p["nombre"])}</label>{ayuda}</td>'
            f'<td class="campo"><input type="number" id="e-{clave}" data-clave="{clave}" data-escala="{esc:g}" '
            f'data-defecto="{defecto}" data-pagina="{pagina}" min="{p["min"]:g}" max="{p["max"]:g}" '
            f'step="{"1" if p["entero"] else "any"}" value="{defecto}" inputmode="decimal"> '
            f'<span class="uni">{_e(p["unidad"])}</span></td>'
            f'<td class="defecto">{_e(diccionario.valor(clave, d))}</td></tr>')


def _grupo_escenario(titulo, claves, d, basico):
    return (f'<h3>{_e(titulo)}</h3><table class="esc"><tr><th>Dato</th><th>Valor</th><th>Valor normal</th></tr>'
            + "".join(_campo_escenario(k, d, basico) for k in claves) + '</table>')


def _html_escenario(R):
    """Formulario del escenario: primero los datos básicos (src/escenario.BASICOS) y, en
    «Opciones avanzadas», los demás parámetros editables y las opciones del algoritmo. El
    último guion de _GUION lo envía al servidor."""
    d = por_defecto()
    par = R.get('parametros') or {}
    ya = {k for _, ks in BASICOS for k in ks}
    basicos = "".join(_grupo_escenario(t, ks, d, True) for t, ks in BASICOS)
    avanzados = "".join(_grupo_escenario(t, ks, d, False) for t, ks in
                        ((t, [p['clave'] for p in ps if p['clave'] not in ya]) for t, ps in GRUPOS_ESCENARIO) if ks)
    lim = LIMITES_CORRIDA
    zonas = "".join(f'<label class="zona"><input type="checkbox" name="esc-zona" value="{z}" checked> {z}</label>'
                    for z in range(1, 9))
    detalles = "".join(f'<option value="{i}" data-op="{pob},{gen},{sm}" data-semillas="{se}">{_e(n)}: {_e(x)}</option>'
                       for i, n, x, pob, gen, sm, se in DETALLES)
    desde_pagina = ("" if not par else
                    '<button type="button" id="esc-pagina">Partir de los valores de esta portada</button>')
    return f"""<h2>Escenario: ¿qué pasa si cambia un dato?</h2>
<ol class="pasos"><li>Cambie los datos que quiera probar.</li><li>Póngale un nombre y elija el detalle del cálculo.</li>
<li>Pulse «Calcular escenario». El plan actual no se modifica: el resultado se abre en su propia página.</li></ol>
<p class="nota"><b>La basura no se cambia aquí:</b> se calcula con la población de cada zona y la basura que genera cada habitante.<span class="solo-experto"> Tampoco las paradas (esquinas a ≤ {FUSION_M} m) ni los días acumulados. Se repiten las 16 corridas (8 zonas × 2 tipos de día) y la portada queda en <code>escenarios/&lt;nombre&gt;/</code>.</span></p>
<div id="esc-sin-servidor" class="aviso" hidden><b>Aquí no se puede calcular.</b> Esta página se abrió como un archivo suelto. Cierre esta ventana y abra el programa con <b>INICIAR.bat</b>.
<span class="solo-experto"> Desde la consola: <code>python -X utf8 iniciar.py</code>, o descargue el archivo de parámetros y córralo con <code>semana.py --parametros {ARCHIVO_ESCENARIO} --carpeta ...</code>.</span></div>
<form id="esc-form" novalidate>
<p class="esc-cuenta"><span id="esc-n"></span>
<button type="button" id="esc-defecto">Volver a los valores normales</button> {desde_pagina}</p>
{basicos}
<h3>Cálculo</h3>
<table class="esc">
<tr><td><label for="esc-nombre">Nombre del escenario</label><span class="ayuda">Letras sin tilde, números y guiones, sin espacios. Por ejemplo: diesel-caro</span></td>
<td class="campo" colspan="2"><input type="text" id="esc-nombre" maxlength="40" pattern="[A-Za-z0-9_-]{{1,40}}" spellcheck="false"></td></tr>
<tr><td>Zonas que se calculan</td><td class="campo" colspan="2">{zonas}</td></tr>
<tr><td><label for="esc-detalle">Detalle del cálculo</label><span class="ayuda">Para comparar costos con el plan actual, use «Completo».</span></td>
<td class="campo" colspan="2"><select id="esc-detalle">{detalles}<option value="propio" hidden>Personalizado (opciones avanzadas)</option></select></td></tr>
<tr><td><label for="esc-desde-actual">Empezar desde las rutas del plan actual</label><span class="ayuda">Recomendado: así el costo se puede comparar mejor con el del plan actual.</span></td>
<td class="campo" colspan="2"><input type="checkbox" id="esc-desde-actual" checked></td></tr>
</table>
<details class="detalle" id="esc-avanzadas"><summary>Opciones avanzadas</summary>
<p class="nota">Datos técnicos del cálculo. Los valores normales sirven para casi todos los casos; su explicación está en la pestaña Ayuda, vista Experto.</p>
{avanzados}
<h3>Opciones de la corrida</h3>
<table class="esc">
<tr><td><label for="esc-poblacion">Población</label></td>
<td class="campo" colspan="2"><input type="number" id="esc-poblacion" min="{lim['poblacion'][0]}" max="{lim['poblacion'][1]}" step="1" value="{CONFIG['POPULATION_SIZE']}"> individuos</td></tr>
<tr><td><label for="esc-generaciones">Generaciones</label></td>
<td class="campo" colspan="2"><input type="number" id="esc-generaciones" min="{lim['generaciones'][0]}" max="{lim['generaciones'][1]}" step="1" value="{CONFIG['GENERATIONS']}"></td></tr>
<tr><td><label for="esc-sin-mejora">Parar sin mejora</label><span class="ayuda">Generaciones seguidas sin mejorar antes de parar; 0 = correr todas.</span></td>
<td class="campo" colspan="2"><input type="number" id="esc-sin-mejora" min="{lim['sin_mejora'][0]}" max="{lim['sin_mejora'][1]}" step="1" value="0"></td></tr>
<tr><td><label for="esc-semillas">Semillas</label><span class="ayuda">Hasta {MAX_SEMILLAS}, separadas por espacios o comas. Por cada zona y día se queda la de menor costo.</span></td>
<td class="campo" colspan="2"><input type="text" id="esc-semillas" value="1" spellcheck="false"></td></tr>
<tr><td><label for="esc-paralelo">Corridas a la vez</label><span class="ayuda">Cada una carga el grafo: tantas como núcleos y memoria tenga el computador.</span></td>
<td class="campo" colspan="2"><input type="number" id="esc-paralelo" min="{lim['paralelo'][0]}" max="{lim['paralelo'][1]}" step="1" value="1"></td></tr>
</table>
<p class="esc-botones"><button type="button" id="esc-descargar">Descargar {ARCHIVO_ESCENARIO}</button></p>
</details>
<p class="esc-botones"><button type="submit" id="esc-correr" class="principal">Calcular escenario</button>
<button type="button" id="esc-detener" hidden>Detener el cálculo</button></p>
<div id="esc-msg" role="alert"></div>
</form>
<h3>Estado</h3>
<div id="esc-estado" class="tenue">—</div>
<h3>Escenarios anteriores</h3>
<div id="esc-anteriores" class="tenue">—</div>
"""


def _html_ayuda():
    """Diccionario del usuario y, en la vista Experto, también el del experto."""
    return f"""<div class="solo-usuario">{diccionario.a_html(diccionario.bloques_usuario())}
<p class="nota">¿Busca las fórmulas, las fuentes o los datos del algoritmo? Cambie a la vista <b>Experto</b>, arriba a la derecha.</p></div>
<div class="solo-experto">{diccionario.a_html(diccionario.bloques_experto())}</div>"""


# ---------------------------------------------------------------------------
# Pestaña de resultados: cifras y cómo se calcularon
# ---------------------------------------------------------------------------
def _por_zona(R, campo, d=0, unidad=""):
    """Tabla zona × (primer día, otro día, semana = primero + 2 × otro)."""
    zonas = sorted({f['zona'] for f in R['filas']})
    filas, tot = [], [0.0, 0.0, 0.0]
    for z in zonas:
        p = next((f for f in R['filas'] if f['zona'] == z and f['dia'] == 'primero'), None)
        o = next((f for f in R['filas'] if f['zona'] == z and f['dia'] == 'otro'), None)
        vp = (p or {}).get(campo)
        vo = (o or {}).get(campo)
        sem = None if vp is None or vo is None else vp + 2 * vo
        tot = [None if a is None or b is None else a + b for a, b in zip(tot, (vp, vo, sem))]
        dias = (p or o)['dias']
        filas.append(f"<tr><td>{z}</td><td>{dias}</td><td>{_n(vp, d)}</td><td>{_n(vo, d)}</td>"
                     f"<td>{_n(vp, d)} + 2 × {_n(vo, d)}</td><td><b>{_n(sem, d)}</b></td></tr>")
    filas.append(f"<tr class='total'><td>Total</td><td></td><td>{_n(tot[0], d)}</td><td>{_n(tot[1], d)}</td>"
                 f"<td></td><td><b>{_n(tot[2], d)}</b></td></tr>")
    u = f" ({unidad})" if unidad else ""
    return (f"<table class='calc pz'><tr><th>Zona</th><th>Días</th><th>Primer día{u}</th><th>Otro día{u}</th>"
            f"<th>Semana = primero + 2 × otro</th><th>Semana{u}</th></tr>{''.join(filas)}</table>")


def _camiones_tabla(R):
    horarios = sorted({f['hora_inicio'] for f in R['filas']})
    cab = "".join(f"<th>{h:02d}–{next(f['hora_fin'] for f in R['filas'] if f['hora_inicio'] == h):02d}</th>"
                  for h in horarios)
    filas, maxc = [], max((d['camiones'] or 0) for d in R['por_dia'])
    for d in R['por_dia']:
        fs = [f for f in R['filas'] if f['dias'] == d['grupo'] and f['dia'] == d['tipo']]
        rh = {f['hora_inicio']: f for f in fs}
        celdas = "".join(f"<td>{rh[h]['rutas']} <span class='tenue'>(z{rh[h]['zona']})</span></td>" if h in rh else "<td>—</td>"
                         for h in horarios)
        man = sum(f['rutas'] for f in fs if f['hora_inicio'] < 12)
        tarde = [f['rutas'] for f in sorted(fs, key=lambda f: f['hora_inicio']) if f['hora_inicio'] >= 12]
        resto = " + ".join(map(str, tarde)) + f" = {sum(tarde)}" if len(tarde) > 1 else str(sum(tarde))
        cls = " class='destaca'" if d['camiones'] == maxc else ""
        turnos = f"máx({man}, {resto})" + (f" = {d['camiones_turnos']}" if d.get('camiones_turnos') is not None else "")
        marca = "" if d.get('camiones_fuente', 'turnos') == 'horas' else " <span class='tenue'>(turnos)</span>"
        filas.append(f"<tr{cls}><td>{DIA_LARGO[d['dia']]}</td>{celdas}<td>{turnos}</td>"
                     f"<td>{_n(d.get('a_la_vez'))}</td><td><b>{_n(d['camiones'])}</b>{marca}</td></tr>")
    return (f"<table class='calc'><tr><th>Día</th>{cab}<th>Turnos: máx(mañana, tarde + noche)</th>"
            f"<th>Rutas fuera a la vez</th><th>Camiones</th></tr>{''.join(filas)}</table>")


CLASE_EXPERTO = ' class="solo-experto"'


def _archivo_grafo(carpeta):
    from src.mapa_grafo import ARCHIVO
    return ARCHIVO if os.path.exists(os.path.join(carpeta, ARCHIVO)) else None


def _html_capas_grafo(carpeta):
    """Casillas de las capas del grafo (src/mapa_grafo.py)."""
    if not _archivo_grafo(carpeta):
        return ('<div class="capas-grafo"><p class="tenue">Las calles y las paradas se dibujan si la portada se genera con el '
                'grafo (data/grafo_urbano_cuenca.graphml).</p></div>')
    casillas = [('calles', 'Calles', '<span class="raya" style="background:#5B6670"></span>'
                 '<span class="raya" style="background:#C0392B"></span>'),
                ('nodos', 'Nodos del grafo', '<span class="punto" style="background:#5B6670"></span>'),
                ('paradas', 'Paradas de recolección', '<span class="punto" style="background:#5F8575"></span>'),
                ('fusiones', 'Esquinas fusionadas en cada parada', '<span class="raya" style="background:#E67E22"></span>')]
    filas = "".join(f'<label{"" if k in ("calles", "paradas") else CLASE_EXPERTO}><input type="checkbox" data-capa="{k}"> {ic} {_e(t)}</label>'
                    for k, t, ic in casillas)
    return (f'<div class="capas-grafo">{filas}'
            '<div id="g-info" class="tenue"></div></div>')


def _selector_dia(rutas):
    if not rutas:
        return ('<span class="tenue">Las rutas de cada día aparecen aquí al generar las páginas de rutas '
                '(semana.py --reportes).</span>')
    ops = "".join(f'<option value="{d}">{DIA_LARGO[d]}</option>' for d, _, _ in DIAS_SEMANA)
    return (f'<label for="dia-rutas">Día</label> <select id="dia-rutas"><option value="">ninguno</option>{ops}</select>'
            f'<span id="info-dia" class="tenue"></span>'
            f'<span id="anim-dia" class="anim-dia" hidden><button type="button" id="ad-play">Reproducir el día</button>'
            f'<label>Velocidad <select id="ad-vel"><option value="300">×300</option><option value="1000" selected>×1000</option>'
            f'<option value="2500">×2500</option></select></label>'
            f'<input type="range" id="ad-t" min="0" max="1000" value="0" aria-label="Hora del día">'
            f'<span class="reloj" id="ad-reloj"></span><span id="ad-cont" class="cont"></span>'
            f'<span id="ad-linea" class="linea"></span><span id="ad-zonas" class="zonas-estado"></span>'
            f'<details class="mas explica"><summary>¿Por qué empieza antes de las 08:00?</summary><p>Cada ruta sale del garaje con el tiempo justo para llegar a su primera '
            f'parada al inicio del horario de su zona (tramo claro de la línea). Por eso el día empieza antes de '
            f'las 08:00 y a distinta hora cada día: depende de qué tan lejos del garaje queda la primera parada '
            f'de cada ruta.</p></details></span>')


def _cifras(R):
    """Lista de cifras: (id, número, unidad, qué es, html de cómo se calculó)."""
    C = CONFIG
    s = R['semana']
    dias = R['por_dia']
    ckm, cr = costo_variable_km(), costo_tripulacion_jornada()
    recorrido, tripulacion = ckm * s['km'], cr * s['rutas']
    cam_max = max((d['camiones'] or 0) for d in dias)
    dia_max = [DIA_LARGO[d['dia']] for d in dias if d['camiones'] == cam_max]
    pob_urb = POBLACION_CANTON_2022 * PROPORCION_URBANA
    B = pob_urb * GPC_URBANA_KG / 1000
    km_cam = [d['km'] / d['camiones'] for d in dias if d['camiones']]

    costo = f'''
<p class="formula">Costo = c<sub>km</sub> × km + c<sub>ruta</sub> × rutas</p>
<table class="cuenta">
<tr><td>Recorrido (diésel y mantenimiento)</td><td>{ckm:.3f} USD/km × {_n(s['km'], 1)} km</td><td>{_n(recorrido, 2)} USD</td><td>{recorrido / s['costo_usd'] * 100:.0f} %</td></tr>
<tr><td>Tripulación (1 chofer + {C['NUM_COLLECTORS_PER_TRUCK']} recolectores por ruta)</td><td>{cr:,.2f} USD × {s['rutas']} rutas</td><td>{_n(tripulacion, 2)} USD</td><td>{tripulacion / s['costo_usd'] * 100:.0f} %</td></tr>
<tr class="total"><td>Costo de la semana</td><td></td><td>{_n(s['costo_usd'], 2)} USD</td><td></td></tr>
<tr><td>Por tonelada</td><td>{_n(s['costo_usd'], 2)} USD ÷ {_n(s['toneladas'], 1)} t</td><td>{s['costo_usd'] / s['toneladas']:.1f} USD/t</td><td></td></tr>
</table>
<p class="nota">c<sub>km</sub> y c<sub>ruta</sub> se calculan en la pestaña Parámetros (Costos). El costo de cada zona es el del primer día más dos veces el del otro día, porque el otro día se repite (miércoles y viernes, o jueves y sábado):</p>
{_por_zona(R, 'costo_usd', 2, 'USD')}'''

    rutas = f'''
<p class="formula">Rutas de la semana = Σ zonas (rutas del primer día + 2 × rutas del otro día)</p>
<p class="nota">Una ruta es una tripulación en un turno: sale del garaje, recoge en su zona como máximo {C['MAX_COLLECTION_TIME']:g} h, descarga en Pichacay y vuelve, en {C['MAX_SHIFT_TIME'] * (1 - C['OFF_ROUTE_FRACTION']):.1f} h como máximo. El número de rutas de cada zona y día lo decide el algoritmo; nunca puede ser menor que toneladas ÷ {C['MAX_CAPACITY']:g} t.</p>
{_por_zona(R, 'rutas', 0, 'rutas')}
<p class="nota">Rutas de un viaje (techo de t ÷ capacidad: el mínimo cuando cada ruta hace {'un solo viaje' if CONFIG['MAX_VIAJES_POR_RUTA'] == 1 else 'hasta ' + str(CONFIG['MAX_VIAJES_POR_RUTA']) + ' viajes, así que es solo una referencia'}), por zona y día: {", ".join(f"z{f['zona']} {'1.º' if f['dia'] == 'primero' else 'otro'}: {f['rutas']} de {_n(f.get('rutas_min'))}" for f in R['filas'])}.</p>'''

    camiones = f'''
<p class="formula">Camiones del día = rutas − pares de rutas que pueden compartir camión</p>
<p class="nota">Un camión hace como máximo {C['MAX_RUTAS_POR_CAMION']} rutas al día, cada una con su tripulación. Dos rutas pueden ir en el mismo camión si una regresa al garaje, más {C['HOLGURA_CAMION_H'] * 60:g} min para entregarlo y revisarlo, antes de que salga la otra. Es el mínimo con las horas de la simulación: cada ruta sale del garaje con el tiempo justo para llegar a su primera parada al inicio del horario de su zona. Nunca puede ser menor que las rutas fuera del garaje a la vez. La cuenta por turnos del personal (las rutas de tarde y de noche, en turnos que se cruzan, con camiones distintos) da una cota superior. El día de más trabajo ({" y ".join(d.lower() for d in dia_max)}) usa {cam_max} de los {C['MAX_TRUCKS']} recolectores, sin contar los de reserva.</p>
{'' if R.get('camiones_con_horas', False) else '<p class="nota"><b>Aviso:</b> a algunos días les faltan las horas de salida y regreso de sus rutas; ahí se usa la cuenta por turnos (marcada).</p>'}
{_camiones_tabla(R)}'''

    km = f'''
<p class="formula">km de la semana = Σ zonas (km del primer día + 2 × km del otro día)</p>
<p class="nota">Cada ruta suma todo su recorrido: garaje → zona, recolección entre paradas, zona → relleno (y relleno → zona si hace otro viaje) y relleno → garaje. Por camión y día: {min(km_cam):.0f} a {max(km_cam):.0f} km.</p>
{_por_zona(R, 'km', 1, 'km')}'''

    t = f'''
<table class="cuenta">
<tr><td>Población urbana</td><td>{POBLACION_CANTON_2022:,} hab × {PROPORCION_URBANA * 100:.2f} %</td><td>{pob_urb:,.0f} hab</td></tr>
<tr><td>Basura generada por día</td><td>{pob_urb:,.0f} hab × {GPC_URBANA_KG} kg/hab/día</td><td>{B:,.1f} t/día</td></tr>
<tr class="total"><td>Basura de la semana</td><td>{B:,.1f} t/día × 7 días</td><td>{B * 7:,.1f} t</td></tr>
</table>
<p class="nota">Cada zona se recoge tres veces por semana: el primer día con 3 días de basura y los otros dos con 2; en total, 3 + 2 + 2 = 7 días. Así se recoge toda la basura generada en la semana, incluido el domingo. Suma de las corridas:</p>
{_por_zona(R, 'toneladas', 1, 't')}'''

    nuevas = []
    if s.get('horas') is not None:
        horas = f'''
<p class="formula">Horas de la semana = Σ zonas (horas del primer día + 2 × horas del otro día)</p>
<p class="nota">Horas en ruta de cada ruta: del garaje a la zona, la recolección, los viajes al relleno con {C['LANDFILL_TIME_H'] * 60:g} min de pesaje y descarga cada uno, y el regreso. No incluyen el {C['OFF_ROUTE_FRACTION'] * 100:g} % de tiempo improductivo del turno. De recolección: {_n(s['horas_recoleccion'], 1)} h, de la primera a la última parada de cada ruta ({s['horas_recoleccion'] / s['horas'] * 100:.0f} %). Por ruta, en promedio: {s['horas'] / s['rutas']:.1f} h.</p>
{_por_zona(R, 'horas', 1, 'h')}'''
        nuevas.append(('horas', _n(s['horas'], 0), 'h', f"en ruta ({s['horas'] / s['rutas']:.1f} h por ruta)", horas))
    if s.get('galones') is not None:
        diesel = f'''
<p class="formula">Diésel = km ÷ rendimiento</p>
<table class="cuenta">
<tr><td>Diésel de la semana</td><td>{_n(s['km'], 1)} km ÷ {C['KM_PER_GALLON']:g} km/gal</td><td>{_n(s['galones'], 0)} gal</td></tr>
<tr><td>Costo del diésel</td><td>{_n(s['galones'], 0)} gal × {C['FUEL_PRICE_PER_GALLON']:.3f} USD/gal</td><td>{_n(s['galones'] * C['FUEL_PRICE_PER_GALLON'], 2)} USD</td></tr>
</table>
{_por_zona(R, 'galones', 0, 'gal')}'''
        nuevas.append(('diesel', _n(s['galones'], 0), 'gal', "de diésel en la semana", diesel))
    if s.get('co2_kg') is not None and s.get('co_kg') is not None:
        emis = f'''
<p class="formula">Emisiones = galones × factor de emisión</p>
<table class="cuenta">
<tr><td>CO2 (dióxido de carbono)</td><td>{_n(s['galones'], 0)} gal × {C['CO2_KG_PER_GALLON']:g} kg/gal</td><td>{_n(s['co2_kg'] / 1000, 2)} t</td></tr>
<tr><td>CO (monóxido de carbono)</td><td>{_n(s['galones'], 0)} gal × {C['CO_KG_PER_GALLON'] * 1000:.1f} g/gal</td><td>{_n(s['co_kg'], 1)} kg</td></tr>
</table>
<p class="nota">CO2: EPA (2022), 10.21 kg por galón de diésel. CO: guía EMEP/EEA 2023, camiones pesados diésel, 6.10 g por kg de diésel; el rango de la guía (2.79–13.80 g/kg) da {_n(s['co_kg'] * 2.79 / 6.10, 0)}–{_n(s['co_kg'] * 13.80 / 6.10, 0)} kg en la semana. El CO depende del motor y de su mantenimiento; es una referencia, no una medición.</p>
{_por_zona(R, 'co2_kg', 0, 'kg CO2')}'''
        nuevas.append(('emisiones', _n(s['co2_kg'] / 1000, 1), 't CO2', f"y {_n(s['co_kg'], 0)} kg de CO en la semana", emis))

    return [
        ('costo', _n(s['costo_usd'], 0), 'USD', f"costo de la semana ({s['costo_usd'] / s['toneladas']:.1f} USD/t)", costo),
        ('rutas', str(s['rutas']), 'rutas', "en la semana (turnos de una tripulación)", rutas),
        ('camiones', str(cam_max), 'camiones', f"el día de más trabajo, de {C['MAX_TRUCKS']}", camiones),
        ('km', _n(s['km'], 0), 'km', "recorridos en la semana", km),
        ('toneladas', _n(s['toneladas'], 0), 't', "de basura recogida", t),
    ] + nuevas


def pagina(R, zonas, carpeta, dc=None):
    s = R['semana']
    dias = R['por_dia']
    cam_max = max((d['camiones'] or 0) for d in dias)
    km_cam = [d['km'] / d['camiones'] for d in dias if d['camiones']]
    t_ruta = [d['toneladas'] / d['rutas'] for d in dias if d['rutas']]
    pers_max = max(d['rutas'] for d in dias) * (CONFIG['NUM_COLLECTORS_PER_TRUCK'] + CONFIG['NUM_DRIVERS_PER_TRUCK'])
    sem = R['semillas']
    sub = (f"Semilla {sem[0]}" if len(sem) == 1 else f"Mejor de las semillas {', '.join(map(str, sem))}")

    barras_cam = svg_barras_h(
        [(DIA_LARGO[d['dia']], d['camiones'] or 0, None, f"{DIA_LARGO[d['dia']]}: {d['camiones']} camiones, "
          f"{d['rutas']} rutas") for d in dias], "camiones", limite=CONFIG['MAX_TRUCKS'],
        etq_limite=f"flota de {CONFIG['MAX_TRUCKS']}", d=0, alto_fila=30)
    filas_dia = "".join(
        f"<tr><td>{DIA_LARGO[d['dia']]}</td><td>{d['rutas']}</td><td>{_n(d['camiones'])}</td>"
        f"<td>{_n(d['km'], 1)}</td><td>{_n(d['toneladas'], 1)}</td><td>{_n(d.get('horas'), 1)}</td>"
        f"<td>{_n(d.get('galones'), 0)}</td><td>{_n(d.get('co2_kg'), 0)}</td><td>{_n(d.get('co_kg'), 1)}</td>"
        f"<td>{_n(d['costo_usd'], 2)}</td></tr>" for d in dias)

    def enlace(x):
        nom = nombre_reporte(x['zona'], x['dia'], x['semilla'])
        if os.path.exists(os.path.join(carpeta, nom)):
            return f'<a href="{_e(nom)}">ver rutas</a>'
        return '<span class="tenue">sin página</span>'

    filas_zona = "".join(
        f"<tr><td>{x['zona']}</td><td>{x['dias']}</td><td>{x['hora_inicio']:02d}–{x['hora_fin']:02d}</td>"
        f"<td>{'primer día' if x['dia'] == 'primero' else 'los otros dos'}</td><td>{_n(x.get('habitantes'))}</td>"
        f"<td>{_n(x['toneladas'], 1)}</td>"
        f"<td>{x['rutas']}</td><td class='solo-experto'>{_n(x.get('rutas_min'))}</td><td>{_n(x['km'], 1)}</td>"
        f"<td>{_n(x.get('horas'), 1)}</td><td>{_n(x.get('horas_recoleccion'), 1)}</td><td>{_n(x.get('galones'), 0)}</td>"
        f"<td>{_n(x['costo_usd'], 2)}</td><td>{enlace(x)}</td></tr>" for x in R['filas'])

    contraste = [
        ("Toneladas en la semana", f"{s['toneladas']:,.1f} t", "7 × 204.6 = 1,432.2 t (población urbana × GPC)"),
        ("Camiones por día", f"{min(d['camiones'] or 0 for d in dias)}–{cam_max}", f"flota de {CONFIG['MAX_TRUCKS']} recolectores de carga posterior"),
        ("Personal en el día más cargado", f"{pers_max}", "190 trabajadores de recolección"),
        ("km por camión y día", f"{min(km_cam):.0f}–{max(km_cam):.0f}", "95 (rendición de cuentas 2019) a ~120 (pliego de flota)"),
        ("Carga por ruta", f"{min(t_ruta):.1f}–{max(t_ruta):.1f} t", "12–12.5 t (lunes y martes) y 6–8 t (resto), según un chofer"),
    ]
    filas_contraste = "".join(f"<tr><td>{_e(a)}</td><td><b>{_e(b)}</b></td><td>{_e(c)}</td></tr>" for a, b, c in contraste)

    cifras = _cifras(R)
    PRINCIPALES = ('costo', 'rutas', 'camiones', 'km', 'toneladas')
    boton = lambda i, num, uni, que: (
        f'<button class="cifra" data-c="{i}" aria-expanded="false"><span class="num">{num}</span> '
        f'<span class="uni">{uni}</span><span class="que">{_e(que)}</span><span class="ver solo-experto">¿Cómo se calculó?</span></button>')
    botones = "".join(boton(*x[:4]) for x in cifras if x[0] in PRINCIPALES)
    otras = "".join(boton(*x[:4]) for x in cifras if x[0] not in PRINCIPALES)
    paneles = "".join(f'<div class="calculo solo-experto" id="c-{i}" hidden><h3>{_e(num)} {_e(uni)}: cómo se calculó</h3>{h}</div>'
                      for i, num, uni, _, h in cifras)

    rutas = rutas_semana(R, carpeta)
    datos = {'zonas': _zonas_geojson(R, zonas), 'limite': _limite_geojson(),
             'garaje': [LAT_ESTACION, LON_ESTACION], 'relleno': [LAT_RELLENO, LON_RELLENO],
             'rutas': {k: [x['l'] for x in v['rutas']] for k, v in rutas.items()},
             'anim': {k: [[x.get('d', 0), x['p'], x['e'], x['c']] for x in v['rutas'] if 'p' in x]
                      for k, v in rutas.items() if v.get('con_hora')},
             'estados': next((v['estados'] for v in rutas.values() if 'estados' in v), []),
             'calendario': {d: {'grupo': g, 'tipo': t} for d, g, t in DIAS_SEMANA},
             'grafo': _archivo_grafo(carpeta)}
    aviso = ("" if R['completo'] else
             f'<p class="aviso">Faltan corridas: {_e(", ".join(R["faltan"]))}. Las cifras están incompletas.</p>')
    if len(R.get('repartos') or []) > 1:
        aviso += ('<p class="aviso">Las corridas mezclan repartos de la basura (por zona y por parroquia): '
                  'las cifras no son comparables. Repita las corridas con un solo reparto.</p>')
    if R['semana'].get('horas') is None:
        aviso += ('<p class="aviso">Algunas corridas no guardaron las horas ni el CO (son anteriores a esta versión): '
                  'esas cifras quedan en blanco.</p>')
    par = R.get('parametros') or {}
    if par:
        sub += " · escenario"
    if R.get('parametros_distintos'):
        aviso += (f'<p class="aviso">{len(R["parametros_distintos"])} corridas se hicieron con otros parámetros que '
                  'este resumen (por ejemplo, ' + _e(R["parametros_distintos"][0]) + '): las cifras no son comparables. '
                  'Repita esas corridas o resuma con el mismo archivo de parámetros.</p>')
    aviso_par = ("" if not par else
                 '<p class="aviso">Esta portada es de un <b>escenario</b>: ' + _e(texto_cambios(par))
                 + '. Los demás valores son los de src/config.py. La columna «Cómo se obtuvo» describe el valor '
                 'por defecto.</p>')


    sub_usuario = ("Plan de lunes a sábado para las 8 zonas de la EMAC" if not par
                   else "Escenario · " + _e(texto_cambios(par)))

    cuerpo = f'''<header>
<div class="titulo"><h1>Recolección de basura domiciliaria en Cuenca: la semana</h1>
<p class="solo-experto">8 zonas de la EMAC × 2 tipos de día · algoritmo genético · {_e(sub)}</p>
<p class="solo-usuario">{sub_usuario}</p></div>
<div class="cab-der">{vista.BOTONES}
<nav class="pestanas" role="tablist">
<button role="tab" data-p="mapa">Mapa</button><button role="tab" data-p="resultados">Resultados</button><button role="tab" data-p="zonas">Zonas</button><button role="tab" data-p="escenario">Escenario</button><button role="tab" data-p="basura" class="solo-experto">Basura</button><button role="tab" data-p="parametros" class="solo-experto">Parámetros</button><button role="tab" data-p="ayuda">Ayuda</button>
</nav></div></header>

<section id="p-mapa" class="pestana">
<div id="mapa"></div>
<div id="tirador" role="separator" aria-orientation="vertical" aria-label="Ancho del panel" tabindex="0" title="Arrastre para cambiar el ancho del panel"><button type="button" id="plegar" aria-expanded="true" aria-controls="panel" title="Ocultar el panel">›</button></div>
<aside id="panel">
<div id="info"><h3>Zonas de recolección</h3>
<p class="leyenda"><span style="background:#5C85AD"></span>Lunes, miércoles y viernes<br><span style="background:#C89B63"></span>Martes, jueves y sábado<br>
<span class="punto" style="background:#2C3531"></span>Garaje <span class="punto" style="background:#A8525C"></span>Relleno de Pichacay</p>
<p class="tenue">Haga clic en una zona para ver sus datos y sus rutas.</p>
<ul class="mini"><li><b>{_n(s['costo_usd'], 0)}</b> USD por semana</li><li><b>{s['rutas']}</b> rutas</li><li><b>{cam_max}</b> camiones el día de más trabajo</li><li><b>{_n(s['toneladas'], 0)}</b> toneladas</li></ul>
<p><a href="#resultados">Ver los resultados</a></p></div>
<details class="sec" open><summary>Rutas de un día</summary><div class="dia-rutas">{_selector_dia(rutas)}</div></details>
<details class="sec"><summary>Calles y paradas</summary>{_html_capas_grafo(carpeta)}</details>
<p class="fondo"><label for="fondo">Fondo:</label> <select id="fondo"></select> <span id="aviso-fondo" class="tenue"></span></p>
</aside>
</section>

<section id="p-basura" class="pestana contenido" hidden>
{_html_basura(dc, R)}
</section>

<section id="p-parametros" class="pestana contenido" hidden>
{aviso_par}
<p class="nota">Todos los valores que usa el modelo, con su cálculo o su fuente. Las fuentes completas están en <code>docs/parametros.md</code> y en la propuesta de parámetros comunes compartida con los demás grupos.</p>
{_html_parametros(R)}
</section>

<section id="p-zonas" class="pestana contenido" hidden>
{_html_zonas(R, rutas)}
</section>

<section id="p-escenario" class="pestana contenido" hidden>
{_html_escenario(R)}
</section>

<section id="p-ayuda" class="pestana contenido" hidden>
{_html_ayuda()}
</section>

<section id="p-resultados" class="pestana contenido" hidden>
{aviso}
<p class="nota solo-experto">Haga clic en una cifra para ver cómo se calculó.</p>
<div class="cifras">{botones}</div>
{f'<details class="tabla"><summary>Horas, diésel y emisiones</summary><div class="cifras mas-cifras">{otras}</div></details>' if otras else ''}
{paneles}

{_html_gasto(R)}
{_html_calendario(R)}
{_html_dia_por_dentro(R, rutas)}

<h2>Camiones por día</h2>
<p class="nota">Camiones distintos que hacen falta cada día, frente a los {CONFIG['MAX_TRUCKS']} de la flota.</p>
<figure>{barras_cam}</figure>
<details class="tabla"><summary>Ver todas las cifras de cada día</summary>
<div class="tabla-ancha"><table class="num"><tr><th>Día</th><th>Rutas</th><th>Camiones</th><th>km</th><th>t</th><th>Horas</th><th>Diésel (gal)</th><th>CO2 (kg)</th><th>CO (kg)</th><th>Costo (USD)</th></tr>{filas_dia}</table></div>
</details>

<h2>Costo de la semana por zona</h2>
<p class="nota">Cada zona se recoge tres veces por semana. La parte oscura es el primer día, con basura de 3 días; la clara suma los otros dos, con basura de 2 días cada uno.</p>
<figure>{svg_costo_semana_zona(R)}</figure>
<p class="nota solo-experto">«Rutas de un viaje» = techo(toneladas / {CONFIG['MAX_CAPACITY']:g} t): {'el mínimo, porque cada ruta hace un solo viaje al relleno (decisión D12)' if CONFIG['MAX_VIAJES_POR_RUTA'] == 1 else 'una referencia, no un mínimo, porque una ruta puede hacer más de un viaje al relleno'}.</p>
<details class="tabla"><summary>Ver la tabla completa por zona y tipo de día</summary>
<div class="tabla-ancha"><table><tr><th>Zona</th><th>Días</th><th>Horario</th><th>Día</th><th>Habitantes</th><th>t</th><th>Rutas</th><th class="solo-experto">Rutas de un viaje</th><th>km</th><th>Horas</th><th>Horas de recolección</th><th>Diésel (gal)</th><th>Costo (USD)</th><th>Rutas en el mapa</th></tr>{filas_zona}</table></div>
</details>

<div class="solo-experto">
<h2>Contraste con datos de la EMAC</h2>
<p class="nota">Cifras que el modelo no usa como dato y sirven para comprobar que los resultados son razonables (fuentes en <code>docs/parametros.md</code>).</p>
<table class="izq"><tr><th>Indicador</th><th>Este plan</th><th>Referencia</th></tr>{filas_contraste}</table>
</div>
</section>
'''
    return (_CABEZA.replace('/*VISTA*/', vista.CSS) + cuerpo + vista.GUION + _GUION.replace("__DATOS__", json.dumps(datos, ensure_ascii=False)))


_CABEZA = '''<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Recolección de basura en Cuenca: la semana</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<style>
:root { --papel:#F5F6F3; --blanco:#FCFDFB; --tinta:#2C3531; --tenue:#63706B; --linea:#E2E6E0; --domo:#5C85AD; --domo-txt:#3F6690; --noche:#3F6690; --ocre:#C89B63; --ocre-txt:#8A6230; --verde:#5F8575; --suave:#EAF1F7; --cabeza:#EEF1EC; --cabeza-txt:#4A5752; --sombra:0 2px 8px rgba(45,58,52,.04); --alto-cab:80px; }
* { box-sizing: border-box; }
html, body { height:100%; }
select, input { color:var(--tinta); } input[type=checkbox], input[type=range] { accent-color:var(--domo-txt); }
select, input[type=number], input[type=text] { border:1px solid #C6CEC8; border-radius:6px; background:#fff; padding:4px 8px; }
body { margin:0; background:var(--papel); color:var(--tinta); font:400 16px/1.6 Inter,system-ui,sans-serif; font-variant-numeric:tabular-nums; }
a { color:var(--domo-txt); }
header { position:sticky; top:0; z-index:1000; display:flex; align-items:flex-end; justify-content:space-between; gap:16px;
  background:var(--blanco); color:var(--tinta); border-bottom:2px solid #DCE2DA; box-shadow:var(--sombra); padding:10px 24px 0; min-height:var(--alto-cab); }
header h1 { margin:0; font-size:21px; font-weight:700; line-height:1.25; } header p { margin:2px 0 10px; color:var(--tenue); font-size:13px; }
.pestanas { display:flex; gap:4px; flex-wrap:wrap; }
.pestanas button { font:600 15px Inter,sans-serif; color:var(--tenue); background:none; border:0; border-bottom:3px solid transparent;
  padding:10px 16px 12px; cursor:pointer; }
.pestanas button:hover { color:var(--tinta); background:var(--suave); border-radius:6px 6px 0 0; }
.pestanas button[aria-selected="true"] { color:var(--domo-txt); border-bottom-color:var(--domo); }
.pestanas button:focus-visible { outline:2px solid var(--domo); outline-offset:-3px; }
/* Mapa a pantalla completa */
#p-mapa { display:grid; grid-template-columns:minmax(0,1fr) 14px var(--panel,340px); height:calc(100vh - var(--alto-cab)); }
#p-mapa[hidden] { display:none; }
#mapa { height:100%; background:#EEF1EC; }
#p-mapa.plegado { grid-template-columns:minmax(0,1fr) 14px 0; } #p-mapa.plegado #panel { visibility:hidden; padding:0; }
#tirador { background:var(--suave); border-left:1px solid var(--linea); border-right:1px solid var(--linea); cursor:col-resize; display:flex; align-items:center; justify-content:center; touch-action:none; position:relative; z-index:900; }
#tirador:hover, #tirador.activo, #tirador:focus-visible { background:#D8E5F0; outline:none; } .plegado #tirador { cursor:default; }
#plegar { position:absolute; width:24px; height:44px; padding:0; border:1px solid var(--linea); border-radius:5px; background:var(--blanco); color:var(--domo-txt); font:800 18px/1 sans-serif; cursor:pointer; } .plegado #plegar { right:0; }
#panel { container-type:inline-size; background:var(--blanco); padding:16px; font-size:14px; overflow:auto; display:flex; flex-direction:column; gap:12px; }
#panel > * { flex:none; }
.sec { border:1px solid var(--linea); border-radius:6px; background:var(--papel); } .sec > summary { cursor:pointer; font-weight:700; padding:9px 12px; } .sec > :not(summary) { padding:2px 12px 12px; }
.mini { list-style:none; margin:10px 0; padding:0; display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); gap:6px; } .mini li { background:var(--suave); border-radius:6px; padding:8px 10px; font-size:12.5px; line-height:1.3; color:var(--tenue); } .mini b { display:block; font-size:19px; color:var(--noche); }
#volver-zonas { font:600 13px Inter,sans-serif; color:var(--domo-txt); background:var(--suave); border:0; border-radius:6px; padding:6px 10px; margin-bottom:10px; cursor:pointer; } #volver-zonas:hover { background:#D8E5F0; }
.muestra { display:inline-block; width:16px; height:16px; border-radius:6px; margin-right:8px; vertical-align:-2px; }
.tipos { display:grid; grid-template-columns:1fr; gap:10px; } @container (min-width:480px) { .tipos { grid-template-columns:1fr 1fr; } }
.tipo { border:1px solid var(--linea); border-radius:6px; padding:10px 12px; } .tipo h4 { margin:0; font-size:15px; } #info .tipo p { margin:0 0 6px; font-size:12.5px; }
.tipo dl, .tz dl { margin:0; display:grid; grid-template-columns:repeat(auto-fit,minmax(96px,1fr)); gap:6px 10px; } .tipo dt, .tz dt { font-size:12px; color:var(--tenue); } .tipo dd, .tz dd { margin:0; font-weight:700; }
.ver-rutas { display:inline-block; margin-top:10px; background:var(--domo-txt); color:#fff; text-decoration:none; font-weight:600; font-size:13px; padding:6px 12px; border-radius:6px; } .ver-rutas:hover { background:var(--noche); }
details.mas { font-size:13px; color:var(--tenue); margin:8px 0; } details.mas > summary { cursor:pointer; color:var(--domo-txt); font-weight:600; } details.mas p { margin:6px 0; max-width:80ch; }
#info h3 { margin:0 0 6px; font-size:19px; } #info p { margin:6px 0; } #info p.linea { margin:10px 0 0; }
.leyenda span { display:inline-block; width:12px; height:12px; margin-right:6px; vertical-align:-1px; }
.leyenda .punto { border-radius:50%; margin-left:0; } .leyenda .punto + .punto, .leyenda span.punto:nth-of-type(4) { margin-left:12px; }
.semana { margin:0; border-top:1px solid var(--linea); padding-top:12px; color:var(--tenue); }
.dia-rutas { margin:0 0 12px; }
.dia-rutas select { font:inherit; margin-left:4px; }
.dia-rutas #info-dia { display:block; font-size:13px; margin-top:4px; }
.anim-dia { display:grid; grid-template-columns:auto 1fr; gap:6px 10px; align-items:center; margin-top:10px; font-size:13px; }
.anim-dia[hidden] { display:none; }
.anim-dia #ad-play { grid-column:1 / -1; font:600 13px Inter,sans-serif; padding:6px 10px; background:var(--domo-txt); color:#fff; border:0; border-radius:6px; cursor:pointer; }
.anim-dia input[type=range] { grid-column:1 / -1; width:100%; }
.anim-dia .reloj { font-size:28px; font-weight:700; font-variant-numeric:tabular-nums; }
.anim-dia .cont { color:var(--tenue); line-height:1.4; grid-column:1 / -1; }
.anim-dia .linea { grid-column:1 / -1; } .anim-dia .linea svg { width:100%; display:block; cursor:pointer; }
.anim-dia .zonas-estado { grid-column:1 / -1; display:flex; flex-direction:column; gap:3px; }
.anim-dia .zonas-estado span { display:flex; align-items:center; gap:6px; }
.anim-dia .zonas-estado i { width:10px; height:10px; border-radius:2px; flex:none; }
.anim-dia .zonas-estado b { font-weight:600; min-width:52px; }
.anim-dia .explica { grid-column:1 / -1; font-size:12px; line-height:1.4; }
.tabla-ancha { overflow-x:auto; }
.fondo { margin:auto 0 0; color:var(--tenue); }
.capas-grafo h3 { margin:0 0 6px; }
.leaflet-grafo-pane, .leaflet-grafo-pane canvas, .leaflet-paradas-pane, .leaflet-paradas-pane svg { pointer-events:none; }
.capas-grafo label { display:block; margin:3px 0; cursor:pointer; }
.capas-grafo .raya { display:inline-block; width:14px; height:3px; vertical-align:3px; margin-right:2px; }
.capas-grafo .punto { display:inline-block; width:9px; height:9px; border-radius:50%; vertical-align:0; margin-right:2px; }
.capas-grafo #g-info { font-size:13px; margin:6px 0 0; }
.capas-grafo .clases { font-size:13px; color:var(--tenue); margin:4px 0 0 20px; }
.capas-grafo .clases i { display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:5px; }
.num-zona { font:700 15px Inter,sans-serif; color:#2C3531; text-shadow:0 0 3px #fff, 0 0 3px #fff; text-align:center; }
.leaflet-interactive:focus { outline:none; }
/* Pestañas de texto */
.contenido { max-width:1100px; margin:0 auto; padding:8px 24px 48px; }
.contenido figure { background:var(--blanco); border:1px solid var(--linea); border-radius:10px; box-shadow:var(--sombra); padding:14px 16px; }
table.num td { text-align:right; } table.num td:first-child { text-align:left; } table.num th:not(:first-child) { text-align:right; }
.seg { display:inline-flex; flex-wrap:wrap; gap:4px; background:#EEF1EC; border-radius:10px; padding:4px; margin:4px 0 12px; }
.seg button { font:600 14px Inter,sans-serif; border:0; border-radius:6px; padding:7px 14px; background:none; color:var(--noche); cursor:pointer; } .seg button:hover { background:rgba(255,255,255,.6); } .seg button[aria-pressed="true"] { background:var(--noche); color:#fff; }
.resumen-dia, .destacado { background:var(--suave); border-radius:10px; padding:12px 16px; margin:0 0 8px; } .destacado { font-size:17px; margin:12px 0; }
table.calendario { border-collapse:separate; border-spacing:3px; background:none; min-width:680px; table-layout:fixed; } table.calendario th, table.calendario td { border:0; border-radius:5px; text-align:center !important; vertical-align:middle; padding:8px 6px; }
table.calendario th[scope=row] { text-align:left !important; background:none; color:var(--tinta); } table.calendario small { display:block; font-weight:400; font-size:12px; color:var(--tenue); } table.calendario td { font-weight:600; font-size:15px; } table.calendario td.vacia { background:rgba(255,255,255,.55); } table.calendario .suma { background:var(--blanco); font-weight:700; } table.calendario .pie td { background:var(--blanco); }
.gasto { display:flex; height:44px; border-radius:10px; overflow:hidden; } .gasto i { font-style:normal; font:700 19px "Plus Jakarta Sans",Inter,sans-serif; color:#fff; display:flex; align-items:center; justify-content:center; min-width:0; }
.gasto-ley { list-style:none; margin:10px 0 0; padding:0; display:flex; flex-wrap:wrap; gap:8px 28px; font-size:14px; } .gasto-ley i { display:inline-block; width:12px; height:12px; border-radius:6px; margin-right:7px; vertical-align:-1px; } .gasto-ley b { margin-left:8px; }
.tarjetas { align-items:start; display:grid; grid-template-columns:repeat(auto-fill,minmax(230px,1fr)); gap:12px; } .tz { background:var(--blanco); border:1px solid var(--linea); border-top:3px solid var(--domo); border-radius:10px; box-shadow:var(--sombra); padding:14px 16px; } .tz.MJS { border-top-color:var(--ocre); }
.contenido .tz h3 { margin:0; } .tz .cuando { margin:2px 0 8px; font-size:13px; color:var(--tenue); line-height:1.4; } .tz .grande { margin:0; font-size:26px; font-weight:700; line-height:1.1; } .tz .grande small { font-size:13px; font-weight:400; color:var(--tenue); }
.tz .dif { display:inline-block; margin:6px 0 10px; font-size:12.5px; font-weight:600; border-radius:12px; padding:2px 10px; } .dif.mas { background:#F7E9E8; color:#8C4A52; } .dif.menos { background:#E6EFEA; color:#3F6354; } .dif.igual { background:var(--suave); color:var(--noche); } .tz dl { grid-template-columns:1fr 1fr; padding-top:6px; }
.tz .regla { position:relative; height:6px; border-radius:6px; background:var(--cabeza); margin:10px 0 12px; } .tz .regla i { position:absolute; left:0; top:0; bottom:0; border-radius:6px; background:var(--domo); } .tz.MJS .regla i { background:var(--ocre); } .tz .regla b { position:absolute; top:-3px; bottom:-3px; width:2px; background:var(--tinta); }
.tz details.mas { margin:0; border-top:1px solid var(--linea); padding-top:8px; }
.fila-tit { display:flex; flex-wrap:wrap; gap:8px 16px; align-items:center; justify-content:space-between; margin:0 0 10px; } .fila-tit .nota { margin:0; }
.boton { font:600 13px Inter,sans-serif; color:var(--domo-txt); background:var(--blanco); border:1px solid var(--linea); border-radius:6px; padding:6px 12px; cursor:pointer; } .boton:hover { background:var(--suave); }
.indice-ayuda { display:flex; flex-wrap:wrap; gap:8px; margin:20px 0 0; } .indice-ayuda a { background:var(--blanco); border:1px solid var(--linea); border-radius:16px; padding:5px 14px; text-decoration:none; font-weight:600; font-size:14px; } a.fuente { display:block; margin-top:3px; }
h2 { font-size:21px; font-weight:700; margin:44px 0 10px; color:var(--tinta); padding-top:18px; border-top:2px solid #DCE2DA; line-height:1.25; scroll-margin-top:calc(var(--alto-cab) + 12px); } .contenido > h2:first-child, .contenido > div > h2:first-child, .contenido > div > .indice-ayuda + h2 { border-top:0; padding-top:0; margin-top:28px; } h3 { font-size:18px; margin:0 0 8px; }
table { border-collapse:collapse; width:100%; font-size:14px; background:var(--blanco); font-variant-numeric:tabular-nums; }
th, td { border-bottom:1px solid #E5E8E3; padding:8px 10px; text-align:left; vertical-align:top; }
th { font-weight:600; color:var(--cabeza-txt); background:var(--cabeza); }
.param tr:nth-child(even) td { background:#F8FAF7; }
td:nth-child(n+3) { text-align:right; } .izq td, .param td { text-align:left !important; }
.param { table-layout:fixed; } .param th:nth-child(1) { width:25%; } .param th:nth-child(2) { width:25%; } .param td:first-child { font-weight:600; } .param td.como { color:var(--tenue); }
.tenue, .nota { color:var(--tenue); } .nota { font-size:14px; max-width:80ch; }
.aviso { background:#FAF3E8; border-left:3px solid var(--ocre); padding:8px 12px; }
.cifras { display:grid; grid-template-columns:repeat(auto-fill, minmax(190px,1fr)); gap:10px; padding-top:14px; }
.cifra { display:flex; flex-direction:column; align-items:flex-start; text-align:left; font:inherit; color:inherit; background:var(--blanco); border:1px solid var(--linea); border-radius:10px; box-shadow:var(--sombra); padding:14px 16px; cursor:pointer; }
.cifras.mas-cifras { padding-top:8px; } .mas-cifras .num { font-size:26px; }
.cifra:hover { border-color:var(--domo); }
.cifra[aria-expanded="true"] { border-color:var(--domo); box-shadow:inset 0 -3px 0 var(--domo); }
.cifra .num { font-size:36px; font-weight:700; line-height:1; letter-spacing:-0.02em; }
.cifra:first-child .num { color:var(--domo-txt); } .cifra .uni { font-size:16px; font-weight:600; }
.cifra .que { display:block; font-size:13px; color:var(--tenue); margin-top:6px; line-height:1.35; }
.cifra .ver { display:block; font-size:13px; color:var(--domo-txt); font-weight:600; margin-top:8px; }
.calculo { scroll-margin-top:calc(var(--alto-cab) + 12px); background:var(--blanco); border:1px solid var(--domo); border-top-width:3px; padding:16px 18px; margin-top:10px; }
.ecs { display:flex; flex-direction:column; gap:8px; }
table.vars td, table.vars th { text-align:left !important; } table.vars td.sim { white-space:nowrap; font-weight:600; } table.vars td.como { color:var(--tenue); font-size:13px; }
table.vars td.valor { white-space:nowrap; }
details.detalle { margin:28px 0 8px; border-top:1px solid var(--linea); padding-top:10px; }
details.detalle > summary { cursor:pointer; font-weight:600; font-size:17px; padding:6px 0; }
.svg-hab { width:100%; display:block; } .svg-apil { width:100%; display:block; }
.leyenda-ap { display:flex; flex-wrap:wrap; gap:4px 16px; font-size:13px; color:var(--tenue); margin:4px 0 0 70px; }
.leyenda-ap i { display:inline-block; width:11px; height:11px; margin-right:6px; vertical-align:-1px; }
details.tabla > summary { cursor:pointer; color:var(--domo-txt); margin:8px 0; }
.contenido h3 { margin-top:28px; } .contenido figure { margin:12px 0 8px; }
.ec { background:var(--blanco); border:1px solid var(--linea); border-left:3px solid var(--domo); padding:10px 14px; font-size:16px; }
.ec .lhs { font-weight:700; } .ec .dice { display:block; font-size:13px; color:var(--tenue); margin-top:2px; }
.selector { display:inline-block; font-weight:600; margin-bottom:10px; } .selector select { font:inherit; padding:4px 8px; margin-left:6px; }
.bloque-par { background:var(--blanco); border:1px solid var(--linea); padding:14px 16px; }
table.calc.pzonas td.partes { text-align:left; font-size:13px; color:var(--tenue); } table.calc.pzonas td:nth-child(2) { text-align:left; }
.formula { font-size:17px; font-weight:600; margin:0 0 10px; }
table.cuenta { width:auto; min-width:60%; } table.cuenta td:nth-child(2) { color:var(--tenue); }
table.calc td:not(:first-child) { text-align:right; } table.calc.pz td:nth-child(2) { text-align:left; }
table.calc.pz td:nth-child(5) { color:var(--tenue); }
tr.total td { border-top:2px solid var(--tinta); font-weight:600; }
tr.destaca td { background:#EAF1F7; }
figure { margin:0; } figure svg { width:100%; height:auto; } svg .lbl { font-size:13px; fill:var(--tinta); } svg .val { font-size:12px; fill:var(--tinta); }
svg .ref { stroke:var(--ocre); stroke-width:2; stroke-dasharray:4 3; } svg .tick { font-size:12px; fill:var(--ocre-txt); }
/*VISTA*/
.cab-der { display:flex; flex-direction:column; align-items:flex-end; gap:2px; } .cab-der .vista { margin-bottom:2px; }
body:not(.experto) .cifra { cursor:default; } 
/* Pestaña Ayuda */
table.dicc td:first-child { font-weight:600; } table.dicc.c4 { table-layout:fixed; }
table.dicc.c4 th:nth-child(1) { width:21%; } table.dicc.c4 th:nth-child(2) { width:35%; } table.dicc.c4 th:nth-child(3) { width:15%; }
table.dicc.c2 th:first-child, table.dicc.c3 th:first-child { width:24%; } table.dicc tr:nth-child(even) td { background:#F8FAF7; } table.dicc { margin-bottom:12px; }
table.dicc.c6 { font-size:13px; min-width:960px; }
/* Pestaña Escenario */
.pasos { margin:0 0 8px; padding-left:20px; max-width:80ch; }
.barra-av { height:10px; background:var(--linea); border-radius:5px; overflow:hidden; max-width:480px; margin:8px 0; } .barra-av i { display:block; height:100%; background:var(--domo); }
table.esc { table-layout:fixed; margin-bottom:8px; } table.esc th:nth-child(1) { width:46%; } table.esc th:nth-child(2) { width:30%; }
table.esc td { text-align:left !important; vertical-align:middle; }
table.esc td .ayuda { display:block; font-size:12.5px; color:var(--tenue); }
table.esc td.campo input[type=number] { width:120px; font:inherit; padding:3px 6px; text-align:right; }
table.esc td.campo input[type=text] { width:260px; max-width:100%; font:inherit; padding:3px 6px; }
table.esc td.defecto { color:var(--tenue); }
table.esc tr.cambiado td { background:#EAF1F7; } table.esc tr.cambiado td.campo input { border:2px solid var(--domo); font-weight:600; }
label.zona { margin-right:12px; white-space:nowrap; }
.esc-cuenta { display:flex; flex-wrap:wrap; gap:8px 14px; align-items:center; font-weight:600; }
.esc-botones { display:flex; flex-wrap:wrap; gap:10px; margin-top:18px; }
#p-escenario button { font:600 14px Inter,sans-serif; padding:7px 14px; border:1px solid var(--linea); background:var(--blanco); color:var(--tinta); border-radius:6px; cursor:pointer; }
#p-escenario button.principal { background:var(--domo-txt); border-color:var(--domo-txt); color:#fff; }
#p-escenario button:disabled { opacity:.5; cursor:not-allowed; }
#esc-msg ul { margin:8px 0; color:#A8525C; }
#esc-estado pre { background:var(--blanco); border:1px solid var(--linea); padding:10px 12px; font-size:12px; max-height:320px; overflow:auto; white-space:pre-wrap; color:var(--tinta); }
#esc-estado .ok { color:#3F6354; font-weight:600; } #esc-estado .mal { color:#A8525C; font-weight:600; }
#esc-anteriores li { margin:4px 0; }
@media (max-width: 900px) {
  header { flex-direction:column; align-items:flex-start; } :root { --alto-cab:120px; }
  #p-mapa, #p-mapa.plegado { grid-template-columns:1fr; grid-template-rows:65vh auto; height:auto; } #tirador { display:none; }
  .cab-der { align-items:flex-start; }
}
</style></head><body>
'''

_GUION = '''<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script src="clave_carto.js"></script>
<script>
const D = __DATOS__;
// ---- Pestañas (la dirección guarda la pestaña: #mapa, #basura, #parametros, #resultados, #zonas, #ayuda, #escenario) ----
const PEST = ['mapa', 'basura', 'parametros', 'resultados', 'zonas', 'ayuda', 'escenario'];
const SOLO_EXPERTO = ['basura', 'parametros'];
// ---- Selector de parroquia ----
const selPar = document.getElementById('sel-par');
function verPar() { document.querySelectorAll('.bloque-par').forEach(b => { b.hidden = b.dataset.p !== selPar.value; }); }
if (selPar) { selPar.addEventListener('change', verPar); verPar(); }
function mostrar(p) {
  if (!PEST.includes(p) || (SOLO_EXPERTO.includes(p) && !esExperto())) p = 'mapa';
  PEST.forEach(k => { document.getElementById('p-' + k).hidden = k !== p; });
  document.querySelectorAll('.pestanas button').forEach(b => b.setAttribute('aria-selected', b.dataset.p === p));
  if (p === 'mapa' && window.mapa) setTimeout(() => { mapa.invalidateSize(); if (!window.mapaAjustado && window.ajustarMapa) ajustarMapa(); }, 0);
}
document.querySelectorAll('.pestanas button').forEach(b => b.addEventListener('click', () => { location.hash = b.dataset.p; }));
window.addEventListener('hashchange', () => mostrar(location.hash.slice(1)));
document.addEventListener('vista', () => mostrar(location.hash.slice(1)));
// ---- Botones que cambian de panel (día, medida) e índice de la Ayuda ----
document.querySelectorAll('.seg button').forEach(b => b.addEventListener('click', () => {
  document.querySelectorAll(`.seg button[data-seg="${b.dataset.seg}"]`).forEach(x => x.setAttribute('aria-pressed', x === b));
  document.querySelectorAll(`[data-pane="${b.dataset.seg}"]`).forEach(x => { x.hidden = x.dataset.v !== b.dataset.v; });
}));
document.querySelectorAll('[data-ir-a]').forEach(a => a.addEventListener('click', e => { e.preventDefault();
  a.closest('.solo-usuario, .solo-experto').querySelector(`[data-seccion="${a.dataset.irA}"]`).scrollIntoView({ behavior: 'smooth' }); }));
const todasZ = document.getElementById('cifras-zonas');
if (todasZ) todasZ.addEventListener('click', () => {
  const abrir = todasZ.getAttribute('aria-expanded') !== 'true';
  document.querySelectorAll('.cifras-zona').forEach(d => { d.open = abrir; });
  todasZ.setAttribute('aria-expanded', abrir); todasZ.textContent = abrir ? 'Ocultar las cifras' : 'Ver las cifras de todas';
});
// ---- Cifras: cada una abre su cálculo ----
document.querySelectorAll('.cifra').forEach(b => b.addEventListener('click', () => {
  if (!esExperto()) return;
  const abierto = b.getAttribute('aria-expanded') === 'true';
  document.querySelectorAll('.cifra').forEach(x => x.setAttribute('aria-expanded', 'false'));
  document.querySelectorAll('.calculo').forEach(x => { x.hidden = true; });
  if (!abierto) { b.setAttribute('aria-expanded', 'true'); document.getElementById('c-' + b.dataset.c).hidden = false; }
}));
// ---- Mapa ----
window.mapa = L.map('mapa', { zoomSnap: 0.5 }).setView([-2.90, -78.99], 13);   // vista inicial antes de agregar capas
// Fondos: OpenStreetMap necesita abrir la página desde un servidor (semana.py --servir);
// CARTO necesita una clave (semana.py --carto-key). Esri funciona siempre.
const FONDOS = [
  { id: 'osm', nombre: 'OpenStreetMap', servidor: true, url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    o: { attribution: '&copy; colaboradores de OpenStreetMap', maxZoom: 19 } },
  { id: 'esri', nombre: 'Gris claro (Esri)', url: 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}',
    o: { attribution: 'Esri, HERE, Garmin, &copy; colaboradores de OpenStreetMap', maxNativeZoom: 16, maxZoom: 19 } },
  { id: 'voyager', nombre: 'CARTO Voyager', carto: true, url: 'https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=',
    o: { attribution: '&copy; colaboradores de OpenStreetMap &copy; CARTO', maxZoom: 19 } },
];
const servida = location.protocol.startsWith('http'), clave = window.CARTO_KEY || '';
const usable = f => (!f.servidor || servida) && (!f.carto || clave);
let fondo = null;
function ponerFondo(id) {
  if (fondo) mapa.removeLayer(fondo);
  const f = FONDOS.find(k => k.id === id); let errores = 0;
  document.getElementById('aviso-fondo').textContent = '';
  fondo = L.tileLayer(f.carto ? f.url + encodeURIComponent(clave) : f.url, f.o)
    .on('tileerror', () => { if (++errores > 3) document.getElementById('aviso-fondo').textContent = 'Este fondo no carga; pruebe otro.'; })
    .addTo(mapa);
  fondo.bringToBack();
}
const sel = document.getElementById('fondo');
sel.innerHTML = FONDOS.map(f => `<option value="${f.id}" ${usable(f) ? '' : 'disabled'}>${f.nombre}` +
  (usable(f) ? '' : (f.servidor ? ' (abrir con --servir)' : ' (requiere clave)')) + '</option>').join('');
sel.value = FONDOS.find(usable).id;
sel.addEventListener('change', () => ponerFondo(sel.value));
ponerFondo(sel.value);
if (D.limite) L.geoJSON(D.limite, { style: { color: '#2C3531', weight: 1.2, opacity: .5, fill: false }, interactive: false }).addTo(mapa);
const fmt = (x, d) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
function ficha(p) {
  const fila = (d, et, nota) => p[d] ? `<div class="tipo"><h4>${et}</h4><p class="tenue">${nota}</p><dl>` +
     `<div><dt>Basura</dt><dd>${fmt(p[d].t,1)} t</dd></div><div><dt>Rutas</dt><dd>${p[d].rutas}</dd></div>` +
     `<div><dt>Costo</dt><dd>${fmt(p[d].costo,0)} USD</dd></div></dl><details class="mas"><summary>Más datos</summary><dl><div><dt>Recorrido</dt><dd>${fmt(p[d].km,0)} km</dd></div>` +
     (p[d].horas != null ? `<div><dt>Horas en ruta</dt><dd>${fmt(p[d].horas,1)} h</dd></div><div><dt>Diésel</dt><dd>${fmt(p[d].gal,0)} gal</dd></div>` : '') +
     `</dl></details><a class="ver-rutas" href="${p[d].reporte}">Ver estas rutas</a></div>` : '';
  const lmv = p.dias === 'LMV';
  return `<button type="button" id="volver-zonas">‹ Todas las zonas</button>` +
    `<h3><i class="muestra" style="background:${p.color}"></i>Zona ${p.zona}</h3><p>${lmv ? 'Lunes, miércoles y viernes' : 'Martes, jueves y sábado'}, de ${p.horario.replace('–', ' a ')} h.` +
    (p.habitantes ? `<br>${fmt(p.habitantes, 0)} habitantes` : '') + `</p><div class="tipos">` +
    fila('primero', lmv ? 'Lunes' : 'Martes', 'Basura de 3 días') +
    fila('otro', lmv ? 'Miércoles y viernes' : 'Jueves y sábado', 'Basura de 2 días; cifras de cada día') + '</div>';
}
// Aspecto de las zonas: siempre sale de aquí, según la zona elegida, el día y las capas
// encendidas. Así, al quitar una capa las zonas vuelven a su color.
let zonaSel = null;
function estiloZona(f) {
  const p = f.properties, dia = (document.getElementById('dia-rutas') || {}).value, cal = dia ? D.calendario[dia] : null;
  const capas = !!document.querySelector('.capas-grafo input:checked'), sel = zonaSel === p.zona, tenue = cal || capas;
  return { fillColor: p.color, fillOpacity: cal ? (p.dias === cal.grupo ? .16 : .05) : capas ? .3 : sel ? .85 : .7,
           color: sel ? '#2C3531' : tenue ? p.color : '#fff', weight: sel ? 4 : tenue ? 2.5 : 2 };
}
function pintarZonas() { capa.setStyle(estiloZona); capa.eachLayer(l => { if (l.feature.properties.zona === zonaSel) l.bringToFront(); }); }
const infoZonas = document.getElementById('info').innerHTML;
function elegirZona(p) {
  zonaSel = p && p.zona !== zonaSel ? p.zona : null;          // otro clic en la misma zona la suelta
  const info = document.getElementById('info');
  info.innerHTML = zonaSel ? ficha(p) : infoZonas;
  const v = document.getElementById('volver-zonas'); if (v) v.addEventListener('click', () => elegirZona(null));
  document.getElementById('panel').scrollTop = 0;
  pintarZonas();
}
const capa = L.geoJSON(D.zonas, {
  style: estiloZona,
  onEachFeature: (f, l) => {
    l.bindTooltip('Zona ' + f.properties.zona + ' · ' + f.properties.dias + ' ' + f.properties.horario, { sticky: true });
    l.on('click', ev => { L.DomEvent.stopPropagation(ev); elegirZona(f.properties); });
  }
}).addTo(mapa);
mapa.on('click', () => { if (zonaSel) elegirZona(null); });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && zonaSel) elegirZona(null); });
D.zonas.features.forEach(f => L.marker(f.properties.centro, { interactive: false,
  icon: L.divIcon({ className: 'num-zona', html: String(f.properties.zona), iconSize: [20, 20] }) }).addTo(mapa));
// ---- Rutas de un día (de los .rutas.json de cada página de rutas) ----
function decod(c) { const o = []; let x = 0, y = 0; for (let i = 0; i < c.length; i += 2) { x += c[i]; y += c[i + 1]; o.push([y / 1e5, x / 1e5]); } return o; }
let capaRutas = null;
const selDia = document.getElementById('dia-rutas');
if (selDia) selDia.addEventListener('change', () => {
  if (capaRutas) { mapa.removeLayer(capaRutas); capaRutas = null; }
  const d = selDia.value, info = document.getElementById('info-dia');
  pintarZonas();
  if (!d) { info.textContent = ''; return; }
  const cal = D.calendario[d]; let n = 0, zs = [];
  capaRutas = L.layerGroup();
  D.zonas.features.forEach(f => {
    const p = f.properties;
    if (p.dias !== cal.grupo) return;
    const rs = D.rutas[p.zona + '_' + cal.tipo] || [];
    zs.push(p.zona); n += rs.length;
    rs.forEach(ls => ls.forEach(l => L.polyline(decod(l), { color: p.color, weight: 1.6, opacity: .9, interactive: false }).addTo(capaRutas)));
  });
  capaRutas.addTo(mapa);
  info.textContent = `${n} rutas en las zonas ${zs.join(', ')} (${cal.tipo === 'primero' ? '3 días de basura' : '2 días de basura'}). Solo se dibuja el tramo en que recogen basura.`;
});

// ---- Animación de un día: todas las rutas se mueven con un reloj común ----
function decodPista(c, d) { const o = []; let x = 0, y = 0, t = 0;
  for (let i = 0; i < c.length; i += 3) { x += c[i]; y += c[i + 1]; t += c[i + 2]; o.push([y / 1e5, x / 1e5, t + d]); } return o; }
function paresT(a, d) { const o = []; for (let i = 0; i < a.length; i += 2) o.push([a[i] + d, a[i + 1]]); return o; }
function ultimo(arr, t) { let lo = 0, hi = arr.length - 1; if (!arr.length || arr[0][0] > t) return -1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (arr[m][0] <= t) lo = m; else hi = m - 1; } return lo; }
function ultimoP(p, t) { let lo = 0, hi = p.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (p[m][2] <= t) lo = m; else hi = m - 1; } return lo; }
const hhmm = s => { let m = Math.round(s / 60) % 1440; if (m < 0) m += 1440; return String(Math.floor(m / 60)).padStart(2, '0') + ':' + String(m % 60).padStart(2, '0'); };
const lienzoDia = L.canvas({ padding: 0.3 });
let AD = null;
function prepararDia(d) {
  if (AD) { cancelAnimationFrame(AD.raf); mapa.removeLayer(AD.capa); }
  AD = null;
  const panel = document.getElementById('anim-dia');
  const cal = D.calendario[d];
  const rs = [];
  D.zonas.features.forEach(f => { const p = f.properties; if (p.dias !== cal.grupo) return;
    (D.anim[p.zona + '_' + cal.tipo] || []).forEach(([des, pi, e, c]) => {
      const pts = decodPista(pi, des), car = paresT(c, des), acum = []; let a = 0, prev = 0;
      car.forEach(([t, kg]) => { if (kg > prev) a += kg - prev; prev = kg; acum.push([t, a]); });
      rs.push({ zona: p.zona, color: p.color, pts, est: paresT(e, des), acum, ini: pts[0][2], fin: pts[pts.length - 1][2] }); }); });
  if (!rs.length) { panel.hidden = true; return; }
  panel.hidden = false;
  const capa = L.layerGroup().addTo(mapa);
  rs.forEach(r => { r.estela = L.polyline([], { color: r.color, weight: 2.4, opacity: .95, renderer: lienzoDia, interactive: false }).addTo(capa);
    r.m = L.circleMarker(r.pts[0], { radius: 4.5, color: '#fff', weight: 1.5, fillColor: r.color, fillOpacity: 1, renderer: lienzoDia, interactive: false });
    r.k = -1; });
  const t0 = Math.min(...rs.map(r => r.ini)), t1 = Math.max(...rs.map(r => r.fin));
  // Una fila por zona del día: de la primera salida al último regreso, y su ventana.
  const zs = [];
  D.zonas.features.forEach(f => { const p = f.properties; if (p.dias !== cal.grupo) return;
    const mias = rs.filter(r => r.zona === p.zona); if (!mias.length) return;
    zs.push({ zona: p.zona, color: p.color, hi: p.hi * 3600, hf: p.hf * 3600, horario: p.horario, n: mias.length,
      ini: Math.min(...mias.map(r => r.ini)), fin: Math.max(...mias.map(r => r.fin)), rs: mias }); });
  zs.sort((a, b) => a.hi - b.hi);
  const h0 = Math.floor(t0 / 3600), h1 = Math.ceil(t1 / 3600), W = 300, izq = 46, fila = 16, alto = zs.length * fila + 18;
  const X = t => izq + (t / 3600 - h0) / (h1 - h0) * (W - izq - 4);
  let svg = `<svg viewBox="0 0 ${W} ${alto}" id="ad-svg" role="img" aria-label="Horario de las zonas del día">`;
  for (let h = h0; h <= h1; h += 2) svg += `<line x1="${X(h * 3600)}" x2="${X(h * 3600)}" y1="0" y2="${zs.length * fila}" stroke="#E2E6E0"/>` +
    `<text x="${X(h * 3600)}" y="${zs.length * fila + 12}" font-size="9" text-anchor="middle" fill="#63706B">${String(h % 24).padStart(2, '0')}h</text>`;
  zs.forEach((z, k) => { const y = k * fila;
    svg += `<text x="0" y="${y + 11}" font-size="10" fill="#2C3531">Zona ${z.zona}</text>` +
      `<rect x="${X(z.ini)}" y="${y + 3}" width="${X(z.fin) - X(z.ini)}" height="${fila - 6}" fill="${z.color}" opacity=".3"><title>Zona ${z.zona}: primera salida ${hhmm(z.ini)}, último regreso ${hhmm(z.fin)}</title></rect>` +
      `<rect x="${X(z.hi)}" y="${y + 3}" width="${X(z.hf) - X(z.hi)}" height="${fila - 6}" fill="${z.color}"><title>Zona ${z.zona}: horario de recolección ${z.horario} h</title></rect>`; });
  svg += `<line id="ad-cursor" x1="0" x2="0" y1="0" y2="${zs.length * fila}" stroke="#2C3531" stroke-width="1.5"/></svg>`;
  document.getElementById('ad-linea').innerHTML = svg;
  AD = { rs, capa, t0, t1, t: t0, play: false, raf: 0, previo: 0, zs, X, W };
  document.getElementById('ad-svg').addEventListener('click', ev => {
    const b = ev.currentTarget.getBoundingClientRect(), x = (ev.clientX - b.left) / b.width * AD.W;
    const t = (x - izq) / (W - izq - 4) * (h1 - h0) * 3600 + h0 * 3600;
    AD.t = Math.max(AD.t0, Math.min(AD.t1, t)); dibujarDia(); });
  document.getElementById('ad-play').textContent = 'Reproducir el día';
  dibujarDia();
}
function dibujarDia() {
  const A = AD, t = A.t, iDes = D.estados.indexOf('descarga');
  let calle = 0, relleno = 0, kg = 0;
  A.rs.forEach(r => {
    if (t < r.ini) { if (r.k >= 0) { r.estela.setLatLngs([]); r.k = -1; } if (A.capa.hasLayer(r.m)) A.capa.removeLayer(r.m); return; }
    const i = ultimoP(r.pts, t);
    if (i < r.k) { r.estela.setLatLngs(r.pts.slice(0, i + 1).map(q => [q[0], q[1]])); r.k = i; }
    while (r.k < i) { r.k++; r.estela.addLatLng([r.pts[r.k][0], r.pts[r.k][1]]); }
    const a = r.pts[i], b = r.pts[Math.min(i + 1, r.pts.length - 1)];
    const u = b[2] > a[2] ? Math.min(1, (t - a[2]) / (b[2] - a[2])) : 0;
    r.m.setLatLng([a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u]);
    const enRuta = t < r.fin;
    if (enRuta && !A.capa.hasLayer(r.m)) A.capa.addLayer(r.m); if (!enRuta && A.capa.hasLayer(r.m)) A.capa.removeLayer(r.m);
    if (enRuta) { calle++; const e = ultimo(r.est, t); if (e >= 0 && r.est[e][1] === iDes) relleno++; }
    const j = ultimo(r.acum, t); if (j >= 0) kg += r.acum[j][1];
  });
  document.getElementById('ad-reloj').textContent = hhmm(t);
  const cur = document.getElementById('ad-cursor'); if (cur) { const x = A.X(t); cur.setAttribute('x1', x); cur.setAttribute('x2', x); }
  document.getElementById('ad-zonas').innerHTML = A.zs.map(z => {
    const fuera = z.rs.filter(r => t >= r.ini && t < r.fin).length;
    let txt;
    if (t < z.ini) txt = `aún no sale (empieza ${hhmm(z.ini)})`;
    else if (t >= z.fin) txt = 'terminó: todas las rutas en el garaje';
    else if (t < z.hi) txt = `${fuera} en camino; recolecta desde las ${hhmm(z.hi)}`;
    else if (t < z.hf) { const iRec = D.estados.indexOf('recoleccion');
      const rec = z.rs.filter(r => { const e = ultimo(r.est, t); return t < r.fin && e >= 0 && r.est[e][1] === iRec; }).length;
      txt = rec ? `${rec} recolectando` + (fuera - rec ? `, ${fuera - rec} en el relleno o en camino` : '')
                : `terminó de recolectar; ${fuera} al relleno o de regreso`; }
    else txt = `terminó de recolectar; ${fuera} al relleno o de regreso`;
    return `<span><i style="background:${z.color}"></i><b>Zona ${z.zona}</b>${txt}</span>`; }).join('');
  document.getElementById('ad-cont').innerHTML = `${calle} rutas trabajando · ${relleno} descargando en Pichacay<br>${fmt(kg / 1000, 1)} t recogidas`;
  document.getElementById('ad-t').value = Math.round((t - A.t0) / (A.t1 - A.t0) * 1000);
}
function pasoDia(ahora) {
  const A = AD; if (!A || !A.play) return;
  const dt = A.previo ? (ahora - A.previo) / 1000 : 0; A.previo = ahora;
  A.t = Math.min(A.t1, A.t + dt * +document.getElementById('ad-vel').value);
  dibujarDia();
  if (A.t >= A.t1) { A.play = false; document.getElementById('ad-play').textContent = 'Reproducir de nuevo'; return; }
  A.raf = requestAnimationFrame(pasoDia);
}
if (selDia) {
  document.getElementById('ad-play').addEventListener('click', e => {
    if (!AD) return;
    if (AD.play) { AD.play = false; e.target.textContent = 'Seguir'; return; }
    if (AD.t >= AD.t1) AD.t = AD.t0;
    AD.play = true; AD.previo = 0; e.target.textContent = 'Pausa'; AD.raf = requestAnimationFrame(pasoDia);
  });
  document.getElementById('ad-t').addEventListener('input', e => { if (!AD) return;
    AD.t = AD.t0 + (AD.t1 - AD.t0) * e.target.value / 1000; dibujarDia(); });
  selDia.addEventListener('change', () => {
    if (!selDia.value) { if (AD) { cancelAnimationFrame(AD.raf); mapa.removeLayer(AD.capa); AD = null; }
      document.getElementById('anim-dia').hidden = true; return; }
    prepararDia(selDia.value);
    if (capaRutas) capaRutas.eachLayer(l => l.setStyle({ opacity: AD ? .3 : .9 }));
  });
}
// ---- Capas del grafo (src/mapa_grafo.py): se cargan de grafo_mapa.js al encender una ----
(function () {
  const cajas = [...document.querySelectorAll('.capas-grafo input[data-capa]')];
  if (!cajas.length || !D.grafo) return;
  const info = document.getElementById('g-info');
  cajas.forEach(c => { c.checked = false; });      // algunos navegadores recuerdan las casillas al recargar
  // Calles, nodos y fusiones: lienzo que no recibe el ratón (las zonas siguen respondiendo).
  // Paradas: SVG en un panel encima, solo los círculos reciben el ratón (su ficha).
  [['grafo', 405], ['paradas', 420]].forEach(([n, z]) => { mapa.createPane(n); mapa.getPane(n).style.zIndex = z; });
  const lienzo = L.canvas({ padding: 0.3, pane: 'grafo' }), svgP = L.svg({ pane: 'paradas' }), capas = {};
  const COLOR_NODO = { esquina: '#3D4852', fin_calle: '#8E44AD', paso: '#95A5A6', punto_propio: '#2980B9',
                       transito: '#D35400', estacion: '#2C3531', relleno: '#A8525C' };
  const lim = (x, a, b) => Math.max(a, Math.min(b, x));
  const radio = () => lim((mapa.getZoom() - 12) * 0.6, 1, 3);                  // nodos
  const radioP = kg => lim((mapa.getZoom() - 11) * 0.9, 1.2, 7) * lim(Math.sqrt(kg / 30), 0.7, 1.6);   // paradas
  const ORDEN = ['calles', 'nodos', 'fusiones'];                                // de abajo hacia arriba en el lienzo
  const alFrente = l => l.eachLayer ? l.eachLayer(alFrente) : l.bringToFront();
  function ordenar() { ORDEN.forEach(k => { if (capas[k] && mapa.hasLayer(capas[k])) alFrente(capas[k]); }); }
  let cargando = null;
  function cargar() {
    if (window.GRAFO) return Promise.resolve(window.GRAFO);
    if (!cargando) cargando = new Promise((ok, mal) => {
      info.textContent = 'Cargando…';
      const s = document.createElement('script'); s.src = D.grafo;
      s.onload = () => window.GRAFO ? ok(window.GRAFO) : mal(); s.onerror = mal;
      document.head.appendChild(s);
    });
    return cargando;
  }
  const P = (c) => { const o = []; let x = 0, y = 0; for (let i = 0; i < c.length; i += 2) { x += c[i]; y += c[i + 1]; o.push([y / 1e5, x / 1e5]); } return o; };
  const construir = {
    calles: g => L.layerGroup([
      L.polyline(g.calles.doble.map(decod), { renderer: lienzo, color: '#5B6670', weight: 1, opacity: .75, interactive: false }),
      L.polyline(g.calles.un_sentido.map(decod), { renderer: lienzo, color: '#C0392B', weight: 1.2, opacity: .8, interactive: false })]),
    nodos: g => { const grupo = L.layerGroup();
      g.clases.forEach(([c]) => P(g.nodos[c]).forEach(ll => L.circleMarker(ll, { renderer: lienzo, radius: radio(),
        stroke: false, fillColor: COLOR_NODO[c] || '#333', fillOpacity: .85, interactive: false, clase: c }).addTo(grupo)));
      return grupo; },
    paradas: g => { const grupo = L.layerGroup();
      g.paradas.forEach(([x, y, z, kg, ne, np]) => L.circleMarker([y, x], { renderer: svgP, pane: 'paradas',
        radius: radioP(kg), color: '#fff', weight: .8, fillColor: '#5F8575', fillOpacity: .9, kg })
        .bindTooltip(`<b>Parada de la zona ${z}</b><br>${fmt(kg, 1)} kg por día de basura` +
          `<br>${fmt(kg * 3, 0)} kg el primer día de la semana · ${fmt(kg * 2, 0)} kg los otros` +
          `<br>${ne === 1 ? '1 esquina' : ne + ' esquinas cercanas'}<span class="solo-experto"> · ${np} nodos del grafo atendidos</span>`)
        .addTo(grupo));
      return grupo; },
    fusiones: g => L.polyline(g.fusiones.map(([a, b, c, d]) => [[b, a], [d, c]]),
      { renderer: lienzo, color: '#E67E22', weight: 2, opacity: .9, interactive: false }),
  };
  function resumen(g) {
    const n = g.paradas.length, z = {};
    g.paradas.forEach(p => { z[p[2]] = (z[p[2]] || 0) + 1; });
    const leyenda = g.clases.map(([c, t, k]) => `<i style="background:${COLOR_NODO[c] || '#333'}"></i>${t}: ${fmt(k, 0)}`).join('<br>');
    info.innerHTML = `<p>${fmt(n, 0)} paradas y ${fmt(g.grafo.calles, 0)} tramos de calle. En <span style="color:#C0392B">rojo</span>, las calles de un solo sentido. ` +
      `Acerque el mapa y pase el ratón por una parada para ver su basura.</p><details class="mas solo-experto"><summary>Detalle del grafo</summary><p>` +
      `Grafo: ${fmt(g.grafo.nodos, 0)} nodos y ${fmt(g.grafo.aristas, 0)} aristas dirigidas ` +
      `(${fmt(g.grafo.calles, 0)} tramos de calle; <span style="color:#C0392B">rojo</span>: un solo sentido).<br>` +
      `${fmt(n, 0)} paradas, cada una compactada dentro de su zona (fusión ≤ ${g.fusion_m} m en la misma calle): ` +
      Object.keys(z).map(k => `zona ${k}: ${fmt(z[k], 0)}`).join(', ') + '.' +
      `</p><div class="clases">${leyenda}</div></details>`;
  }
  cajas.forEach(cj => cj.addEventListener('change', async () => {
    const k = cj.dataset.capa;
    pintarZonas();
    if (!cj.checked) { if (capas[k]) mapa.removeLayer(capas[k]); return; }
    try {
      const g = await cargar();
      if (!cj.checked) return;                    // la quitaron mientras cargaba
      if (!capas[k]) capas[k] = construir[k](g);
      capas[k].addTo(mapa); ordenar(); resumen(g);
    } catch (e) { cj.checked = false; pintarZonas(); info.textContent = 'No se pudo cargar ' + D.grafo + ' (debe estar junto a esta página).'; }
  }));
  mapa.on('zoomend', () => {
    if (capas.nodos) capas.nodos.eachLayer(l => l.setRadius(radio()));
    if (capas.paradas) capas.paradas.eachLayer(l => l.setRadius(radioP(l.options.kg)));
  });
})();
L.circleMarker(D.garaje, { radius: 8, color: '#fff', weight: 3, fillColor: '#2C3531', fillOpacity: 1 }).bindTooltip('Garaje (Planta de Operaciones)', { permanent: true, direction: 'right' }).addTo(mapa);
L.circleMarker(D.relleno, { radius: 8, color: '#fff', weight: 3, fillColor: '#A8525C', fillOpacity: 1 }).bindTooltip('Relleno de Pichacay', { permanent: true, direction: 'right' }).addTo(mapa);
// El mapa se ajusta a las zonas cuando se ve por primera vez (si la página se abre en
// otra pestaña, el contenedor está oculto y no tiene tamaño).
window.ajustarMapa = () => { const el = document.getElementById('mapa');
  if (!el.offsetWidth) return; mapa.invalidateSize();
  mapa.fitBounds(capa.getBounds().extend(D.relleno), { padding: [10, 10] }); window.mapaAjustado = true; };
// ---- Panel: ancho ajustable (arrastrando o con las flechas) y plegable ----
(function () {
  const sec = document.getElementById('p-mapa'), tir = document.getElementById('tirador'), bot = document.getElementById('plegar');
  const leer = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const guardar = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* sin almacenamiento */ } };
  const maximo = () => Math.max(260, Math.min(760, innerWidth * .6));
  let ancho = +leer('vrp-panel') || 340, pide = 0;
  function poner(w, fin) {
    ancho = Math.round(Math.max(260, Math.min(maximo(), w)));
    sec.style.setProperty('--panel', ancho + 'px');
    if (!pide) pide = requestAnimationFrame(() => { pide = 0; mapa.invalidateSize({ pan: false }); });
    if (fin) guardar('vrp-panel', ancho);
  }
  function plegar(si) {
    sec.classList.toggle('plegado', si); bot.textContent = si ? '‹' : '›'; bot.title = si ? 'Mostrar el panel' : 'Ocultar el panel';
    bot.setAttribute('aria-expanded', !si); mapa.invalidateSize({ pan: false });
  }
  bot.addEventListener('click', () => plegar(!sec.classList.contains('plegado')));
  bot.addEventListener('pointerdown', e => e.stopPropagation());
  tir.addEventListener('pointerdown', e => {
    if (sec.classList.contains('plegado')) return;
    e.preventDefault(); tir.setPointerCapture(e.pointerId); tir.classList.add('activo');
    const mover = ev => poner(sec.getBoundingClientRect().right - ev.clientX - tir.offsetWidth / 2);
    const soltar = () => { tir.classList.remove('activo'); tir.removeEventListener('pointermove', mover); poner(ancho, true); };
    tir.addEventListener('pointermove', mover); tir.addEventListener('pointerup', soltar, { once: true }); tir.addEventListener('pointercancel', soltar, { once: true });
  });
  tir.addEventListener('keydown', e => { if (e.target !== tir) return;
    if (e.key === 'ArrowLeft') poner(ancho + 20, true); else if (e.key === 'ArrowRight') poner(ancho - 20, true); });
  tir.addEventListener('dblclick', e => { if (e.target === tir) poner(340, true); });
  addEventListener('resize', () => poner(ancho));
  poner(ancho);
})();
mostrar(location.hash.slice(1));
ajustarMapa();
</script>
<script>
// ---- Escenario (Hito 11): parámetros editables y corrida en el servidor local ----
// Guion aparte del del mapa: funciona aunque Leaflet no cargue.
(function () {
  const raiz = document.getElementById('p-escenario');
  if (!raiz) return;
  const $ = id => document.getElementById(id);
  const campos = [...raiz.querySelectorAll('input[data-clave]')];
  const num = x => Number(String(x).trim().replace(',', '.'));
  const distinto = i => i.value.trim() !== '' && num(i.value) !== num(i.dataset.defecto);
  const etiqueta = i => raiz.querySelector(`label[for="${i.id}"]`).textContent;
  function marcar() {
    let n = 0;
    campos.forEach(i => { const c = distinto(i); i.closest('tr').classList.toggle('cambiado', c); if (c) n++; });
    const av = $('esc-avanzadas').querySelectorAll('tr.cambiado').length;
    $('esc-n').textContent = n ? n + (n === 1 ? ' dato cambiado' : ' datos cambiados') + (av ? ` (${av} en opciones avanzadas)` : '')
                               : 'Todos los datos con su valor normal';
  }
  campos.forEach(i => i.addEventListener('input', marcar));
  $('esc-defecto').addEventListener('click', () => { campos.forEach(i => { i.value = i.dataset.defecto; }); marcar(); });
  if ($('esc-pagina')) $('esc-pagina').addEventListener('click', () => { campos.forEach(i => { i.value = i.dataset.pagina; }); marcar(); });
  marcar();
  const nombre = $('esc-nombre');
  const dos = n => String(n).padStart(2, '0'), t = new Date();
  nombre.value = `escenario-${t.getFullYear()}${dos(t.getMonth() + 1)}${dos(t.getDate())}-${dos(t.getHours())}${dos(t.getMinutes())}`;

  // Detalle del cálculo: llena las opciones de la corrida; si se cambian a mano, queda «Personalizado».
  const detalle = $('esc-detalle');
  const OPS = ['esc-poblacion', 'esc-generaciones', 'esc-sin-mejora'];
  const elegida = () => [...detalle.options].find(o => o.dataset.op && o.dataset.op === OPS.map(k => $(k).value.trim()).join(',') &&
    o.dataset.semillas === $('esc-semillas').value.trim().split(/[\\s,;]+/).join(' '));
  detalle.addEventListener('change', () => {
    const o = detalle.selectedOptions[0]; if (!o.dataset.op) return;
    o.dataset.op.split(',').forEach((v, i) => { $(OPS[i]).value = v; }); $('esc-semillas').value = o.dataset.semillas;
  });
  const verDetalle = () => { const o = elegida(); detalle.value = o ? o.value : 'propio'; };
  [...OPS, 'esc-semillas'].forEach(k => $(k).addEventListener('input', verDetalle));
  verDetalle();

  // Solo se envían los campos que cambian, en las unidades de src/config.py: los demás
  // conservan el valor exacto de config.py.
  function parametros(errores) {
    const out = {};
    campos.forEach(i => {
      if (i.value.trim() === '' || !Number.isFinite(num(i.value))) { errores.push(`${etiqueta(i)}: escriba un número.`); return; }
      const v = num(i.value);
      if (v < num(i.min) || v > num(i.max) || (i.step === '1' && !Number.isInteger(v))) {
        errores.push(`${etiqueta(i)}: entre ${i.min} y ${i.max}` + (i.step === '1' ? ', entero.' : '.')); return;
      }
      if (distinto(i)) out[i.dataset.clave] = v / Number(i.dataset.escala);
    });
    return out;
  }
  function pedido() {
    const errores = [];
    const par = parametros(errores);
    const semillas = $('esc-semillas').value.split(/[\\s,;]+/).filter(Boolean).map(num);
    const zonas = [...raiz.querySelectorAll('input[name="esc-zona"]:checked')].map(z => Number(z.value));
    if (!/^[A-Za-z0-9_-]{1,40}$/.test(nombre.value)) errores.push('Nombre: de 1 a 40 letras sin tilde, números, - o _.');
    if (!semillas.length || semillas.some(x => !Number.isInteger(x))) errores.push('Semillas: números enteros separados por espacios o comas.');
    if (!zonas.length) errores.push('Zonas: elija al menos una.');
    const corrida = { semillas, zonas, desde_actual: $('esc-desde-actual').checked };
    [['esc-poblacion', 'poblacion'], ['esc-generaciones', 'generaciones'], ['esc-sin-mejora', 'sin_mejora'],
     ['esc-paralelo', 'paralelo']].forEach(([id, k]) => {
      const i = $(id), v = num(i.value);
      if (i.value.trim() === '' || !Number.isInteger(v) || v < num(i.min) || v > num(i.max))
        errores.push(`${etiqueta(i)}: un entero entre ${i.min} y ${i.max}.`);
      corrida[k] = v;
    });
    return { errores, cuerpo: { nombre: nombre.value, parametros: par, corrida } };
  }
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  function mensaje(errores) {
    $('esc-msg').innerHTML = errores.length ? '<ul>' + errores.map(e => `<li>${esc(e)}</li>`).join('') + '</ul>' : '';
  }

  // Descargar el archivo de parámetros (sirve también sin servidor: semana.py --parametros).
  $('esc-descargar').addEventListener('click', () => {
    const errores = []; const par = parametros(errores);
    mensaje(errores); if (errores.length) return;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify({ parametros: par }, null, 2)], { type: 'application/json' }));
    a.download = 'parametros.json'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });

  // ---- Servidor local (src/servidor.py) ----
  let sondeo = null;
  function sinServidor() {
    $('esc-sin-servidor').hidden = false; $('esc-correr').disabled = true;
    $('esc-estado').textContent = 'Sin servidor.'; $('esc-anteriores').textContent = 'Sin servidor.';
  }
  function pintar(r) {
    const e = $('esc-estado'); const corriendo = r.estado === 'corriendo';
    $('esc-correr').disabled = corriendo; $('esc-detener').hidden = !corriendo;
    if (r.estado === 'libre') e.innerHTML = 'No hay ningún cálculo en curso.';
    else {
      const min = r.minutos != null ? ` · ${r.minutos.toFixed(1)} min` : '';
      const cab = { corriendo: `Calculando «${esc(r.nombre)}»${min}…`,
        terminado: `<span class="ok">Terminó «${esc(r.nombre)}»${min}.</span>` +
          (r.pagina ? ` <a href="/${esc(r.pagina)}">Ver el resultado</a>` : ' No se encontró su resultado: revise el detalle técnico.'),
        fallo: `<span class="mal">No se pudo calcular «${esc(r.nombre)}»${min}.</span> Muestre el detalle técnico a la persona encargada del programa.`,
        detenido: `<span class="mal">Se detuvo «${esc(r.nombre)}»${min}.</span>` }[r.estado];
      const abierto = !!(e.querySelector('details') || {}).open;      // no cerrar el detalle en cada consulta
      const av = corriendo && r.total ? `<div class="barra-av"><i style="width:${(r.hechas / r.total * 100).toFixed(0)}%"></i></div>` +
        `<p>${r.hechas} de ${r.total} cálculos terminados. Puede seguir usando las otras pestañas; no cierre la ventana negra del programa.</p>` : '';
      e.innerHTML = `<p>${cab}</p>${av}` + (r.registro ? `<details${abierto ? ' open' : ''}><summary>Detalle técnico</summary><pre>${esc(r.registro)}</pre></details>` : '');
    }
    const ant = r.anteriores || [];
    $('esc-anteriores').innerHTML = ant.length ? '<ul>' + ant.map(x => `<li><b>${esc(x.nombre)}</b>` +
      (x.creado ? ` <span class="tenue">(${esc(x.creado.replace('T', ' '))})</span>` : '') +
      ` — ${esc(x.cambios || 'valores normales')}` +
      (x.pagina ? ` · <a href="/${esc(x.pagina)}">ver</a>` : ' · <span class="tenue">sin resultado</span>') + '</li>').join('') + '</ul>'
      : 'Todavía no hay escenarios.';
    clearTimeout(sondeo);
    if (corriendo) sondeo = setTimeout(consultar, 3000);
  }
  async function api(ruta, cuerpo) {
    const o = cuerpo === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) };
    const r = await fetch('/api/' + ruta, o);
    let datos = {}; try { datos = await r.json(); } catch (e) { /* respuesta sin JSON */ }
    if (!r.ok) throw Object.assign(new Error('api'), { estado: r.status, errores: datos.errores || [`Error ${r.status}`] });
    return datos;
  }
  async function consultar() {
    try { pintar(await api('estado')); } catch (e) { if (e.estado === 404 || !e.estado) sinServidor(); }
  }
  $('esc-form').addEventListener('submit', async ev => {
    ev.preventDefault();
    const p = pedido(); mensaje(p.errores); if (p.errores.length) return;
    const n = Object.keys(p.cuerpo.parametros).length, c = p.cuerpo.corrida;
    if (!confirm(`¿Calcular «${p.cuerpo.nombre}»?\\n\\nDatos cambiados: ${n}\\nZonas: ${c.zonas.join(', ')}\\nDetalle: ${detalle.selectedOptions[0].textContent}`)) return;
    try { pintar(await api('correr', p.cuerpo)); }
    catch (e) { mensaje(e.errores || ['No se pudo contactar al servidor.']); }
  });
  $('esc-detener').addEventListener('click', async () => {
    try { pintar(await api('detener', {})); } catch (e) { mensaje(e.errores || ['No se pudo contactar al servidor.']); }
  });
  if (location.protocol.startsWith('http')) consultar(); else sinServidor();
})();
</script>
</body></html>
'''


def generar(R, carpeta="resultados", zonas=None):
    from src.zonas import cargar_zonas
    Z = zonas if zonas is not None else cargar_zonas()
    sem = R['semillas']
    nombre = (f"semana_seed{sem[0]}.html" if len(sem) == 1 else "semana_seeds" + "-".join(map(str, sem)) + ".html")
    ruta = os.path.join(carpeta, nombre)
    G = _cargar_grafo()
    dc = _demanda_para_pagina(Z, reparto_de(R), G)
    _capas_grafo(carpeta, G, Z, reparto_de(R))
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(pagina(R, Z, carpeta, dc=dc))
    return ruta


def _cargar_grafo():
    if not os.path.exists(CONFIG['GRAFO_ZONA_PATH']):
        return None
    import osmnx as ox
    print("[portada] Cargando el grafo...")
    return ox.load_graphml(CONFIG['GRAFO_ZONA_PATH'])


def _capas_grafo(carpeta, G, Z, reparto):
    """Escribe grafo_mapa.js (capas del grafo del mapa) si falta o cambió el grafo o el reparto."""
    from src import mapa_grafo
    if G is None or mapa_grafo.vigente(carpeta, reparto):
        return
    print("[portada] Preparando las capas del grafo para el mapa (calles, nodos y paradas)...")
    try:
        ruta, d = mapa_grafo.escribir(carpeta, G, Z, reparto)
        print(f"  {ruta}: {d['grafo']['calles']:,} calles, {d['grafo']['nodos']:,} nodos, "
              f"{len(d['paradas']):,} paradas")
    except Exception as e:                            # la portada sale igual, sin esas capas
        print(f"[portada] Sin capas del grafo: {e}")


def reparto_de(R):
    """Reparto de las corridas del resumen; si no hay o están mezcladas, el de config.py."""
    rep = R.get('repartos') or []
    return rep[0] if len(rep) == 1 else CONFIG['REPARTO']


def _demanda_para_pagina(Z, reparto="parroquia", G=None):
    """Basura para la pestaña Basura, con el reparto de las corridas; con el grafo si se da."""
    import geopandas as gpd
    try:
        limite = gpd.read_file(CONFIG['POLIGONO_ZONA_PATH'])
    except Exception as e:                            # sin límite no hay pestaña
        print(f"[portada] Sin basura por parroquia: {e}")
        return None
    if G is not None:
        print("[portada] Calculando la basura por parroquia y por zona con el grafo...")
    return demanda_ciudad(limite, Z, G, reparto)
