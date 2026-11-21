"""
src/pagina_semana.py
=====================
Portada de la semana: una página HTML que reúne las 16 corridas por zona y tipo de
día (src/semana.py) para presentarlas.

  - Mapa de las 8 zonas de la EMAC (recortadas al límite urbano), con sus días,
    horario, toneladas, rutas y costo; garaje y relleno.
  - La semana en cifras, por día (camiones frente a la flota) y por zona.
  - Contraste con las cifras de referencia (docs/parametros.md).
  - El modelo en breve, y un enlace a la página de rutas de cada zona y día
    (reporte_rutas_zona<Z>_<dia>_seed<S>.html, de la semilla elegida).

La genera semana.py junto al resumen en Markdown.
"""

import html
import json
import os

from src.config import CONFIG
from src.parametros_demanda import GPC_URBANA_KG
from src.recorte import LON_ESTACION, LAT_ESTACION, LON_RELLENO, LAT_RELLENO
from src.reporte_rutas import svg_barras_h, _limite_geojson

COLOR = {'LMV': ['#2F5DA8', '#4F7BC4', '#7A9DD6', '#1F3F78'],
         'MJS': ['#C08A22', '#D7A443', '#E6C27A', '#8C6418']}
DIA_LARGO = {'L': 'Lunes', 'M': 'Martes', 'X': 'Miércoles', 'J': 'Jueves', 'V': 'Viernes', 'S': 'Sábado'}


def _e(x):
    return html.escape(str(x))


def _n(x, d=0):
    return "—" if x is None else f"{x:,.{d}f}"


def nombre_reporte(zona, dia, semilla):
    return f"reporte_rutas_zona{zona}_{dia}_seed{semilla}.html"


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
                 'color': COLOR[z['dias']][orden % 4], 'centro': [round(c.y, 5), round(c.x, 5)]}
        for d, x in f.items():
            if x:
                props[d] = {'t': round(x['toneladas'] or 0, 1), 'rutas': x['rutas'],
                            'costo': round(x['costo_usd'] or 0, 2), 'km': round(x['km'] or 0, 1),
                            'reporte': nombre_reporte(x['zona'], d, x['semilla'])}
        feats.append({'type': 'Feature', 'properties': props,
                      'geometry': json.loads(gpd.GeoSeries([z.geometry]).to_json())['features'][0]['geometry']})
    return {'type': 'FeatureCollection', 'features': feats}


def pagina(R, zonas, carpeta):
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
        f"<tr><td>{DIA_LARGO[d['dia']]}</td><td>{d['grupo']}</td><td>{d['rutas']}</td><td>{_n(d['camiones'])}</td>"
        f"<td>{_n(d['km'], 1)}</td><td>{_n(d['toneladas'], 1)}</td><td>{_n(d['costo_usd'], 2)}</td></tr>" for d in dias)

    def enlace(x):
        nom = nombre_reporte(x['zona'], x['dia'], x['semilla'])
        if os.path.exists(os.path.join(carpeta, nom)):
            return f'<a href="{_e(nom)}">ver rutas</a>'
        return '<span class="tenue">sin página</span>'

    filas_zona = "".join(
        f"<tr><td>{x['zona']}</td><td>{x['dias']}</td><td>{x['hora_inicio']:02d}–{x['hora_fin']:02d}</td>"
        f"<td>{'primero (×3)' if x['dia'] == 'primero' else 'otro (×2)'}</td><td>{_n(x['toneladas'], 1)}</td>"
        f"<td>{x['rutas']}</td><td>{_n(x.get('rutas_min'))}</td><td>{_n(x['km'], 1)}</td>"
        f"<td>{_n(x['costo_usd'], 2)}</td><td>{enlace(x)}</td></tr>" for x in R['filas'])

    contraste = [
        ("Toneladas en la semana", f"{s['toneladas']:,.1f} t", "7 × 204.6 = 1,432.2 t (población urbana × GPC)"),
        ("Camiones por día", f"{min(d['camiones'] or 0 for d in dias)}–{cam_max}", f"flota de {CONFIG['MAX_TRUCKS']} recolectores de carga posterior"),
        ("Personal en el día más cargado", f"{pers_max}", "190 trabajadores de recolección"),
        ("km por camión y día", f"{min(km_cam):.0f}–{max(km_cam):.0f}", "95 (rendición de cuentas 2019) a ~120 (pliego de flota)"),
        ("Carga por ruta", f"{min(t_ruta):.1f}–{max(t_ruta):.1f} t", "12–12.5 t (lunes y martes) y 6–8 t (resto), según un chofer"),
    ]
    filas_contraste = "".join(f"<tr><td>{_e(a)}</td><td><b>{_e(b)}</b></td><td>{_e(c)}</td></tr>" for a, b, c in contraste)
    datos = {'zonas': _zonas_geojson(R, zonas), 'limite': _limite_geojson(),
             'garaje': [LAT_ESTACION, LON_ESTACION], 'relleno': [LAT_RELLENO, LON_RELLENO]}
    aviso = ("" if R['completo'] else
             f'<p class="aviso">Faltan corridas: {_e(", ".join(R["faltan"]))}. Las cifras están incompletas.</p>')

    return f'''<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Recolección de basura en Cuenca: la semana</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;600;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<style>
:root {{ --papel:#F5F7F8; --blanco:#FFFFFF; --tinta:#1C2B36; --tenue:#5B6B76; --linea:#D5DDE2; --domo:#2F5DA8; --ocre:#C08A22; }}
* {{ box-sizing: border-box; }}
body {{ margin:0; background:var(--papel); color:var(--tinta); font:400 16px/1.6 "Public Sans",system-ui,sans-serif; font-variant-numeric:tabular-nums; }}
a {{ color:var(--domo); }}
header {{ background:var(--blanco); border-bottom:1px solid var(--linea); padding:16px 24px; }}
header h1 {{ margin:0; font-size:24px; font-weight:800; }} header p {{ margin:2px 0 0; color:var(--tenue); font-size:14px; }}
main {{ max-width:1100px; margin:0 auto; padding:24px; }}
h2 {{ font-size:26px; font-weight:800; margin:40px 0 12px; }} h3 {{ font-size:19px; margin:28px 0 8px; }}
.cifras {{ display:flex; flex-wrap:wrap; gap:8px 44px; border-top:3px solid var(--tinta); padding-top:16px; }}
.cifra .num {{ font-size:44px; font-weight:800; line-height:1; letter-spacing:-0.02em; }}
.cifra:first-child .num {{ color:var(--domo); }} .cifra .uni {{ font-size:18px; font-weight:600; }}
.cifra .que {{ display:block; font-size:14px; color:var(--tenue); margin-top:4px; }}
.mapa-caja {{ display:grid; grid-template-columns:minmax(0,1fr) 300px; gap:16px; }}
#mapa {{ height:560px; border:1px solid var(--linea); background:#E9EEF1; }}
#info {{ background:var(--blanco); border:1px solid var(--linea); padding:14px; font-size:14px; }}
#info h3 {{ margin:0 0 6px; }}
table {{ border-collapse:collapse; width:100%; font-size:14px; background:var(--blanco); }}
th, td {{ border-bottom:1px solid var(--linea); padding:6px 8px; text-align:left; }}
th {{ font-weight:600; color:var(--tenue); }}
td:nth-child(n+3) {{ text-align:right; }} .izq td {{ text-align:left !important; }}
.tenue, .nota {{ color:var(--tenue); }} .nota {{ font-size:14px; max-width:80ch; }}
.aviso {{ background:#FBF3E2; border-left:3px solid var(--ocre); padding:8px 12px; }}
.leyenda span {{ display:inline-block; width:12px; height:12px; margin:0 4px 0 12px; vertical-align:-1px; }}
figure {{ margin:0; }} figure svg {{ width:100%; height:auto; }} svg .lbl {{ font-size:13px; fill:var(--tinta); }} svg .val {{ font-size:12px; fill:var(--tinta); }}
svg .ref {{ stroke:var(--ocre); stroke-width:2; stroke-dasharray:4 3; }} svg .tick {{ font-size:12px; fill:var(--ocre); }}
ul {{ max-width:80ch; }}
.leaflet-interactive:focus {{ outline:none; }}
.num-zona {{ font:800 15px "Public Sans",sans-serif; color:#1C2B36; text-shadow:0 0 3px #fff, 0 0 3px #fff; text-align:center; }}
#info p.linea {{ margin:6px 0 0; }}
@media (max-width: 800px) {{ .mapa-caja {{ grid-template-columns:1fr; }} }}
</style></head><body>
<header><h1>Recolección de basura domiciliaria en Cuenca: la semana</h1>
<p>8 zonas de la EMAC × 2 tipos de día · algoritmo genético · {_e(sub)}</p></header>
<main>
{aviso}
<div class="cifras">
<div class="cifra"><span class="num">{_n(s['costo_usd'], 0)}</span> <span class="uni">USD</span><span class="que">costo de la semana ({s['costo_usd'] / s['toneladas']:.1f} USD/t)</span></div>
<div class="cifra"><span class="num">{s['rutas']}</span> <span class="uni">rutas</span><span class="que">en la semana (turnos de una tripulación)</span></div>
<div class="cifra"><span class="num">{cam_max}</span> <span class="uni">camiones</span><span class="que">el día de más trabajo, de {CONFIG['MAX_TRUCKS']}</span></div>
<div class="cifra"><span class="num">{_n(s['km'], 0)}</span> <span class="uni">km</span><span class="que">recorridos en la semana</span></div>
<div class="cifra"><span class="num">{_n(s['toneladas'], 0)}</span> <span class="uni">t</span><span class="que">de basura recogida</span></div>
</div>

<h2>Zonas de recolección</h2>
<p class="leyenda">Las 8 zonas de la EMAC, recortadas al límite urbano. <span style="background:#2F5DA8"></span>Lunes, miércoles y viernes <span style="background:#C08A22"></span>Martes, jueves y sábado. Haga clic en una zona.</p>
<p class="nota"><label for="fondo">Fondo del mapa:</label> <select id="fondo"></select> <span id="aviso-fondo" class="tenue"></span></p>
<div class="mapa-caja"><div id="mapa"></div><div id="info"><h3>Zona</h3><p class="tenue">Haga clic en una zona para ver sus toneladas, rutas y costo, y abrir sus rutas.</p></div></div>

<h2>Por día</h2>
<p class="nota">Camiones del día = el mayor entre las rutas de la mañana (08–12) y las de la tarde y la noche (13–17, 15–19 y 20–24): un camión hace un turno de mañana y uno de tarde o de noche.</p>
<figure>{barras_cam}</figure>
<table><tr><th>Día</th><th>Grupo</th><th>Rutas</th><th>Camiones</th><th>km</th><th>t</th><th>Costo (USD)</th></tr>{filas_dia}</table>

<h2>Por zona y tipo de día</h2>
<p class="nota">Primer día de la semana (lunes o martes): 3 días de basura acumulada; otros días: 2. «Mín.» es el mínimo de rutas por capacidad (toneladas / {CONFIG['MAX_CAPACITY']:g} t). La semana cuenta el día «otro» dos veces.</p>
<table><tr><th>Zona</th><th>Días</th><th>Horario</th><th>Día</th><th>t</th><th>Rutas</th><th>Mín.</th><th>km</th><th>Costo (USD)</th><th>Rutas en el mapa</th></tr>{filas_zona}</table>

<h2>Contraste con datos de la EMAC</h2>
<p class="nota">Cifras que el modelo no usa como dato y sirven para comprobar que los resultados son razonables (fuentes en docs/parametros.md).</p>
<table class="izq"><tr><th>Indicador</th><th>Modelo</th><th>Referencia</th></tr>{filas_contraste}</table>

<h2>El modelo en breve</h2>
<ul>
<li><b>Basura:</b> población de cada parroquia × {GPC_URBANA_KG} kg/hab/día (EMAC); 204.6 t/día en la zona urbana. La basura de cada calle se asigna a sus esquinas, en partes iguales dentro de cada parroquia, y las esquinas cercanas de una misma calle se agrupan en una parada.</li>
<li><b>Zonas y días:</b> mapa público de la EMAC. Cada zona y tipo de día es un problema de rutas aparte; el camión puede usar todas las calles.</li>
<li><b>Ruta:</b> una tripulación (1 chofer + {CONFIG['NUM_COLLECTORS_PER_TRUCK']} recolectores) en un turno de {CONFIG['MAX_SHIFT_TIME']:g} h, con {CONFIG['OFF_ROUTE_FRACTION'] * 100:g} % de tiempo improductivo y como máximo {CONFIG['MAX_COLLECTION_TIME']:g} h de recolección; {CONFIG['MAX_CAPACITY']:g} t por viaje; {CONFIG['LANDFILL_TIME_H'] * 60:g} min en el relleno de Pichacay.</li>
<li><b>Velocidades:</b> {CONFIG['SPEED_COLLECTING']:g} km/h recolectando; {CONFIG['SPEED_EMPTY_TO_ZONE']:g} km/h hacia la zona; {CONFIG['SPEED_FULL_TO_LANDFILL']:g} km/h hacia el relleno.</li>
<li><b>Costo:</b> combustible y mantenimiento por km más la tripulación por ruta.</li>
<li><b>Algoritmo genético:</b> cromosoma = orden de las paradas; un corte óptimo (split) lo divide en rutas; la reparación adelanta los clientes por los que el camión pasa. Población inicial con Clarke &amp; Wright y vecino más cercano.</li>
</ul>
<p class="nota">La explicación completa, con fórmulas, parámetros y fuentes, está en la pestaña «Modelo y algoritmo» de cualquier página de rutas.</p>
</main>
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script src="clave_carto.js"></script>
<script>
const D = {json.dumps(datos, ensure_ascii=False)};
const mapa = L.map('mapa', {{ zoomSnap: 0.5 }}).setView([-2.90, -78.99], 13);   // vista inicial antes de agregar capas
// Fondos: OpenStreetMap necesita abrir la página desde un servidor (semana.py --servir);
// CARTO necesita una clave (semana.py --carto-key). Esri funciona siempre.
const FONDOS = [
  {{ id: 'osm', nombre: 'OpenStreetMap', servidor: true, url: 'https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',
    o: {{ attribution: '&copy; colaboradores de OpenStreetMap', maxZoom: 19 }} }},
  {{ id: 'esri', nombre: 'Gris claro (Esri)', url: 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}',
    o: {{ attribution: 'Esri, HERE, Garmin, &copy; colaboradores de OpenStreetMap', maxNativeZoom: 16, maxZoom: 19 }} }},
  {{ id: 'voyager', nombre: 'CARTO Voyager', carto: true, url: 'https://basemaps.cartocdn.com/rastertiles/voyager/{{z}}/{{x}}/{{y}}{{r}}.png?key=',
    o: {{ attribution: '&copy; colaboradores de OpenStreetMap &copy; CARTO', maxZoom: 19 }} }},
];
const servida = location.protocol.startsWith('http'), clave = window.CARTO_KEY || '';
const usable = f => (!f.servidor || servida) && (!f.carto || clave);
let fondo = null;
function ponerFondo(id) {{
  if (fondo) mapa.removeLayer(fondo);
  const f = FONDOS.find(k => k.id === id); let errores = 0;
  document.getElementById('aviso-fondo').textContent = '';
  fondo = L.tileLayer(f.carto ? f.url + encodeURIComponent(clave) : f.url, f.o)
    .on('tileerror', () => {{ if (++errores > 3) document.getElementById('aviso-fondo').textContent = 'Este fondo no carga; pruebe otro.'; }})
    .addTo(mapa);
  fondo.bringToBack();
}}
const sel = document.getElementById('fondo');
sel.innerHTML = FONDOS.map(f => `<option value="${{f.id}}" ${{usable(f) ? '' : 'disabled'}}>${{f.nombre}}` +
  (usable(f) ? '' : (f.servidor ? ' (abrir con --servir)' : ' (requiere clave)')) + '</option>').join('');
sel.value = FONDOS.find(usable).id;
sel.addEventListener('change', () => ponerFondo(sel.value));
ponerFondo(sel.value);
if (D.limite) L.geoJSON(D.limite, {{ style: {{ color: '#1C2B36', weight: 1.2, opacity: .5, fill: false }}, interactive: false }}).addTo(mapa);
const fmt = (x, d) => x.toLocaleString('en-US', {{ minimumFractionDigits: d, maximumFractionDigits: d }});
function ficha(p) {{
  const fila = (d, et) => p[d] ? `<p class="linea"><b>${{et}}</b><br>${{fmt(p[d].t,1)}} t · ${{p[d].rutas}} rutas · ` +
     `${{fmt(p[d].km,0)}} km · ${{fmt(p[d].costo,0)}} USD<br><a href="${{p[d].reporte}}">Ver las rutas en el mapa</a></p>` : '';
  return `<h3>Zona ${{p.zona}}</h3><p>${{p.dias === 'LMV' ? 'Lunes, miércoles y viernes' : 'Martes, jueves y sábado'}}, de ${{p.horario}} h.</p>` +
    fila('primero', 'Primer día de la semana (3 días de basura)') + fila('otro', 'Otros días (2 días de basura)');
}}
const capa = L.geoJSON(D.zonas, {{
  style: f => ({{ color: '#fff', weight: 2, fillColor: f.properties.color, fillOpacity: .55 }}),
  onEachFeature: (f, l) => {{
    l.bindTooltip('Zona ' + f.properties.zona + ' · ' + f.properties.dias + ' ' + f.properties.horario, {{ sticky: true }});
    l.on('click', () => {{ document.getElementById('info').innerHTML = ficha(f.properties);
      capa.setStyle(g => ({{ weight: g === f ? 4 : 2, color: g === f ? '#1C2B36' : '#fff' }})); }});
  }}
}}).addTo(mapa);
D.zonas.features.forEach(f => L.marker(f.properties.centro, {{ interactive: false,
  icon: L.divIcon({{ className: 'num-zona', html: String(f.properties.zona), iconSize: [20, 20] }}) }}).addTo(mapa));
L.circleMarker(D.garaje, {{ radius: 8, color: '#fff', weight: 3, fillColor: '#1C2B36', fillOpacity: 1 }}).bindTooltip('Garaje (Planta de Operaciones)', {{ permanent: true, direction: 'right' }}).addTo(mapa);
L.circleMarker(D.relleno, {{ radius: 8, color: '#fff', weight: 3, fillColor: '#A8455A', fillOpacity: 1 }}).bindTooltip('Relleno de Pichacay', {{ permanent: true, direction: 'right' }}).addTo(mapa);
mapa.fitBounds(capa.getBounds().extend(D.relleno), {{ padding: [10, 10] }});
</script>
</body></html>
'''


def generar(R, carpeta="resultados", zonas=None):
    from src.zonas import cargar_zonas
    Z = zonas if zonas is not None else cargar_zonas()
    sem = R['semillas']
    nombre = (f"semana_seed{sem[0]}.html" if len(sem) == 1 else "semana_seeds" + "-".join(map(str, sem)) + ".html")
    ruta = os.path.join(carpeta, nombre)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(pagina(R, Z, carpeta))
    return ruta
