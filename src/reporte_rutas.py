"""
src/reporte_rutas.py
=====================
Reporte HTML de una corrida: mapa con el recorrido de cada camión, resumen de la
solución (lo mismo que imprime la consola) y una pestaña con el modelo y el
algoritmo genético (función de aptitud, parámetros, operadores y fuentes).

main.py lo genera al terminar (resultados/reporte_rutas_seed<N>.html). Para una
corrida ya guardada, se reconstruye la instancia con los mismos argumentos y se
dibuja el plan del JSON, sin volver a optimizar:

    python -X utf8 src\\reporte_rutas.py --plan resultados\\mejor_solucion_seed42.json
    python -X utf8 src\\reporte_rutas.py --plan resultados\\mejor_solucion_seed42.json --servir
    python -X utf8 src\\reporte_rutas.py --plan resultados\\mejor_solucion_seed42.json --solo-servir --carto-key CLAVE

La simulación de cada camión es la de src/simulacion.py (la misma que usan
src/metrics.py y los demás reportes), y el costo sale de src/costos.py.
"""
import argparse
import html
import json
import math
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import vista
from src.config import CONFIG
from src import costos
from src.parametros_demanda import GPC_URBANA_KG
from src.simulacion import simular_camion, TIPOS, jornada_efectiva_h, servicio_h

ETQ_CORTA = {'salida': 'Garaje → zona', 'recoleccion': 'Recolección', 'al_relleno': 'Zona → relleno',
             'desde_relleno': 'Relleno → zona', 'regreso': 'Relleno → garaje'}
NOMBRE_TIPO = {
    'salida': 'Garaje → primera parada (vacío)',
    'recoleccion': 'Entre paradas (recolección)',
    'al_relleno': 'Última parada → relleno (lleno)',
    'desde_relleno': 'Relleno → zona (vacío)',
    'regreso': 'Relleno → garaje (vacío)',
}


# ---------------------------------------------------------------------------
# Geometría de los caminos
# ---------------------------------------------------------------------------
def _xy(G, n):
    return (G.nodes[n]['x'], G.nodes[n]['y'])


def _coords_arista(G, u, v):
    datos = G.get_edge_data(u, v) or {}
    if not datos:
        return [_xy(G, u), _xy(G, v)]
    d = min(datos.values(), key=lambda a: a.get('length', math.inf))
    geom = d.get('geometry')
    if geom is None:
        return [_xy(G, u), _xy(G, v)]
    if isinstance(geom, str):
        from shapely import wkt
        geom = wkt.loads(geom)
    cs = list(geom.coords)
    (xu, yu), (xv, yv) = _xy(G, u), _xy(G, v)
    if math.hypot(cs[0][0] - xu, cs[0][1] - yu) > math.hypot(cs[0][0] - xv, cs[0][1] - yv):
        cs.reverse()
    return cs


def coords_camino(G, nodos):
    """Coordenadas (lon, lat) del camino por las calles, con la forma de cada arista."""
    if not nodos:
        return []
    cs = [_xy(G, nodos[0])]
    for u, v in zip(nodos, nodos[1:]):
        cs.extend(_coords_arista(G, u, v)[1:])
    return cs


def _codificar(cs, tol=1e-5):
    """Simplifica (~1 m) y codifica como enteros (1e-5 grados) con diferencias."""
    if len(cs) > 2:
        from shapely.geometry import LineString
        cs = list(LineString(cs).simplify(tol, preserve_topology=False).coords)
    out, px, py = [], 0, 0
    for x, y in cs:
        ix, iy = round(x * 1e5), round(y * 1e5)
        out += [ix - px, iy - py]
        px, py = ix, iy
    return out


def _decodificar(cod):
    """Inverso de _codificar: lista de (lon, lat)."""
    out, x, y = [], 0, 0
    for i in range(0, len(cod), 2):
        x += cod[i]
        y += cod[i + 1]
        out.append((x / 1e5, y / 1e5))
    return out


# Estados de una ruta en la animación (índices de la pista).
ESTADOS = TIPOS + ['descarga', 'fin']
TOL_PISTA = {'recoleccion': 6e-5}        # ~6 m; los traslados, ~20 m
TOL_PISTA_TRASLADO = 2e-4


def pista_ruta(vrp, ruta, sim=None):
    """Recorrido de una ruta en el tiempo, para animarlo.

    Devuelve (pista, estados, cargas), con el tiempo en segundos desde la salida del
    garaje (como la simulación):
      pista    [x, y, t] por las calles: cada tramo con su forma, el tiempo repartido
               según la distancia; en cada parada y en el relleno, el camión se queda
               el tiempo de servicio o de descarga.
      estados  [t, i]: desde t, la ruta está en ESTADOS[i].
      cargas   [t, kg]: carga del camión desde t (sube en cada parada, 0 al descargar).
    """
    sim = sim or simular_camion(vrp, ruta)
    G, r = vrp.city_graph, vrp.landfill
    nodos = G.nodes
    pista, estados, cargas = [], [], []
    fin_prev, carga = 0.0, 0.0
    for tipo, _, a, b, _, llegada in sim['tramos']:
        inicio = fin_prev
        estados.append((inicio, ESTADOS.index(tipo)))
        cs = coords_camino(G, vrp.get_path(a, b))
        if len(cs) > 2:
            from shapely.geometry import LineString
            cs = list(LineString(cs).simplify(TOL_PISTA.get(tipo, TOL_PISTA_TRASLADO),
                                              preserve_topology=False).coords)
        largos = [0.0]
        for (x1, y1), (x2, y2) in zip(cs, cs[1:]):
            largos.append(largos[-1] + math.hypot(x2 - x1, (y2 - y1)))
        tot = largos[-1] or 1.0
        for (x, y), l in zip(cs, largos):
            pista.append((x, y, inicio + (llegada - inicio) * l / tot))
        if b == r:
            estados.append((llegada, ESTADOS.index('descarga')))
            fin_prev = llegada + CONFIG['LANDFILL_TIME_H']
            carga = 0.0
            cargas.append((fin_prev, 0.0))
        elif b == vrp.garage:
            fin_prev = llegada
        else:
            q = nodos[b].get('demand', 0.0)
            carga += q * 1000.0
            cargas.append((llegada, carga))
            fin_prev = llegada + servicio_h(q)
        pista.append((cs[-1][0], cs[-1][1], fin_prev))
    estados.append((fin_prev, ESTADOS.index('fin')))
    return pista, estados, cargas


def codificar_pista(pista):
    """[x, y, t] -> enteros con diferencias: 1e-5 grados y segundos."""
    out, px, py, pt = [], 0, 0, 0
    for x, y, t in pista:
        ix, iy, it = round(x * 1e5), round(y * 1e5), round(t * 3600)
        out += [ix - px, iy - py, it - pt]
        px, py, pt = ix, iy, it
    return out


def _seg(pares):
    """[(t_h, v)] -> [t_s, v, ...] (enteros)."""
    return [int(round(x)) for t, v in pares for x in (t * 3600, v)]


def nombre_rutas_json(salida_html):
    """Archivo liviano con las rutas para la portada de la semana, junto al HTML."""
    return salida_html[:-5] + ".rutas.json" if salida_html.endswith(".html") else salida_html + ".rutas.json"


def exportar_rutas(D, salida_html):
    """Escribe las líneas de recolección de cada ruta (simplificadas a ~6 m) y su
    horario, para dibujar las rutas de un día en la portada (src/pagina_semana.py)."""
    rec = TIPOS.index('recoleccion')
    cor = D['corrida']
    rutas = []
    for c in D['camiones']:
        ts = tiempos_ruta(c, desfase_h(D, c))
        des = desfase_h(D, c)
        rutas.append({'id': c['id'], 'h': [round(ts[0][1], 3), round(ts[-1][2], 3)] if ts else None,
                      'l': [_codificar(_decodificar(l[2]), tol=6e-5) for l in c['lineas'] if l[0] == rec],
                      'd': round(des * 3600) if des is not None else 0,
                      'p': c['pista'], 'e': c['estados'], 'c': c['cargas'],
                      'km': {t: round(v, 3) for t, v in c['km'].items()}, 'kg': round(c['kg'], 1),
                      'v': len(c['viajes']), 'costo': round(c['costo'], 2)})
    ruta = nombre_rutas_json(salida_html)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({'zona': cor.get('zona'), 'dia': cor.get('dia'), 'semilla': cor.get('semilla'),
                   'estados': ESTADOS,
                   'con_hora': bool(D['camiones']) and desfase_h(D, D['camiones'][0]) is not None,
                   'rutas': rutas}, f, separators=(',', ':'))
    return ruta


# ---------------------------------------------------------------------------
# Datos del reporte
# ---------------------------------------------------------------------------
def _cifras_camion(tramos):
    km = {t: 0.0 for t in TIPOS}
    for tipo, _, _, _, d, _ in tramos:
        km[tipo] += d
    km['total'] = sum(km[t] for t in TIPOS)
    return km


def datos_reporte(vrp, rutas, corrida):
    """Todo lo que la página necesita, ya calculado (dict serializable)."""
    G, r = vrp.city_graph, vrp.landfill
    c_km = costos.costo_variable_km()
    c_cam = costos.costo_tripulacion_jornada()
    camiones = []
    for k, ruta in enumerate(rutas, 1):
        sim = simular_camion(vrp, ruta)
        tramos, paradas, viajes = sim['tramos'], sim['paradas'], sim['viajes']
        km = _cifras_camion(tramos)
        # Polilíneas: por viaje, la ida (vacío), la recolección (paradas seguidas) y la
        # ida al relleno; al final, el regreso al garaje.
        lineas, actual = [], None
        for tipo, nv, a, b, _, _ in tramos:
            grupo = 'recoleccion' if tipo == 'recoleccion' else tipo
            camino = vrp.get_path(a, b)
            if actual and actual[0] == grupo and actual[1] == nv:
                actual[2].extend(camino[1:])
            else:
                actual = [grupo, nv, list(camino)]
                lineas.append(actual)
        horas = sim['horas']
        regreso = tramos[-1][5] - (viajes[-1]['fin_h'] if viajes else 0.0) if tramos else 0.0
        pista, estados, cargas = pista_ruta(vrp, ruta, sim)
        camiones.append(dict(
            pista=codificar_pista(pista), estados=_seg(estados), cargas=_seg(cargas),
            id=k, clientes=len(paradas), kg=sum(p[1] for p in paradas), horas=horas,
            horas_regreso=regreso,
            km=km,
            costo=km['total'] * c_km + c_cam,
            primera_h=round(paradas[0][3], 4) if paradas else 0.0,
            viajes=[dict(clientes=v['clientes'], kg=round(v['kg'], 1), km=round(v['km'], 3),
                         inicio_h=round(v['inicio_h'], 4), fin_h=round(v['fin_h'], 4),
                         rec_inicio_h=round(v.get('rec_inicio_h', v['inicio_h']), 4),
                         rec_fin_h=round(v.get('rec_fin_h', v['inicio_h']), 4)) for v in viajes],
            paradas=[[round(G.nodes[n]['x'], 6), round(G.nodes[n]['y'], 6), round(kg, 1), nv,
                      round(tl, 4)] for n, kg, nv, tl in paradas],
            lineas=[[TIPOS.index(t), nv, _codificar(coords_camino(G, nodos))]
                    for t, nv, nodos in lineas if len(nodos) > 1]))

    km_total = sum(c['km']['total'] for c in camiones)
    eventos = (corrida.get('desglose') or {}).get('eventos_deadheading') or 0
    des = costos.desglose(km_total, len(camiones), eventos)
    guardado = (corrida.get('desglose') or {}).get('costo_usd')
    return dict(
        camiones=camiones, desglose=des, costo_guardado=guardado,
        garaje=list(_xy(G, vrp.garage)), relleno=list(_xy(G, r)),
        km_garaje_relleno=vrp.get_dist_km(vrp.garage, r),
        clientes=len(vrp.customers), nodos_grafo=G.number_of_nodes(),
        kg_total=sum(c['kg'] for c in camiones),
        c_km=c_km, c_cam=c_cam, corrida=corrida)


# ---------------------------------------------------------------------------
# Formato
# ---------------------------------------------------------------------------
def _n(x, d=0):
    return f"{x:,.{d}f}"


def _h(x):
    h, m = divmod(round(x * 60), 60)
    return f"{h} h {m:02d} min"


def _e(s):
    return html.escape(str(s))


def desfase_h(D, c):
    """Horas que se suman al tiempo de la simulación (desde la salida del garaje) para
    tener la hora del día. Supuesto: cada ruta llega a su primera parada al inicio del
    horario de la zona. None sin zona (ciudad entera): se muestran duraciones."""
    zi = D.get('zona_info')
    if not zi or not zi.get('hora_fin'):
        return None
    return zi['hora_inicio'] - c['primera_h']


def _reloj(h):
    """Hora del día hh:mm; pasada la medianoche se marca con +1."""
    m = round(h * 60)
    dia, m = divmod(m, 24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}" + (" (+1)" if dia > 0 else "")


def tiempos_ruta(c, des):
    """Tramos de la jornada de una ruta en horas del día (o desde la salida si des es
    None): [(tipo, desde, hasta)], con tipo traslado, recoleccion, relleno o regreso."""
    d = des or 0.0
    out = []
    for v in c['viajes']:
        out.append(('traslado', v['inicio_h'] + d, v['rec_inicio_h'] + d))
        out.append(('recoleccion', v['rec_inicio_h'] + d, v['rec_fin_h'] + d))
        out.append(('relleno', v['rec_fin_h'] + d, v['fin_h'] + d))
    fin = c['viajes'][-1]['fin_h'] if c['viajes'] else 0.0
    out.append(('regreso', fin + d, c['horas'] + d))
    return [t for t in out if t[2] > t[1]]


def horas_recoleccion(c):
    """De la llegada al primer cliente al fin del último (incluye los viajes al relleno
    intermedios), como simulacion.simular_camion."""
    vs = [v for v in c['viajes'] if v['rec_fin_h'] > v['rec_inicio_h']]
    return vs[-1]['rec_fin_h'] - vs[0]['rec_inicio_h'] if vs else 0.0


COLOR_TRAMO = {'traslado': '#C9D3CD', 'recoleccion': '#5C85AD', 'relleno': '#C89B63', 'regreso': '#E2E6E0'}
NOMBRE_TRAMO = {'traslado': 'Traslado a la zona', 'recoleccion': 'Recolección',
                'relleno': 'Al relleno y descarga', 'regreso': 'Regreso al garaje'}


def svg_horario(D, ancho=760, alto_fila=22):
    """Jornada de cada ruta en el tiempo: traslado, recolección, relleno y regreso, sobre
    la ventana de recolección de la zona."""
    cams = D['camiones']
    if not cams:
        return ''
    zi = D.get('zona_info')
    filas = [(c, tiempos_ruta(c, desfase_h(D, c))) for c in cams]
    t0 = min(t[0][1] for _, t in filas if t)
    t1 = max(t[-1][2] for _, t in filas if t)
    ventana = (zi['hora_inicio'], zi['hora_fin']) if desfase_h(D, cams[0]) is not None else None
    if ventana:
        t0, t1 = min(t0, ventana[0]), max(t1, ventana[1])
    h0 = int(t0)
    h1 = int(t1) + (1 if t1 > int(t1) else 0)
    izq, top = 70, 26
    w = ancho - izq - 16
    alto_g = len(filas) * alto_fila
    alto = top + alto_g + 30

    def x(h):
        return izq + (h - h0) / (h1 - h0) * w

    hora = _reloj if ventana else _h
    out = [f'<svg viewBox="0 0 {ancho} {alto}" role="img" aria-label="Horario de cada ruta" class="svg-horario">']
    if ventana:
        out.append(f'<rect x="{x(ventana[0]):.1f}" y="{top - 6}" width="{x(ventana[1]) - x(ventana[0]):.1f}" '
                   f'height="{alto_g + 6}" fill="#E8EEF7"/>'
                   f'<text x="{(x(ventana[0]) + x(ventana[1])) / 2:.1f}" y="{top - 11}" text-anchor="middle" '
                   f'class="etq">ventana de recolección {ventana[0]:02d}:00–{ventana[1] % 24:02d}:00</text>')
    paso = 1 if h1 - h0 <= 14 else 2
    for h in range(h0, h1 + 1, paso):
        etq = f"{h % 24:02d}:00" if ventana else f"{h} h"
        out.append(f'<line x1="{x(h):.1f}" x2="{x(h):.1f}" y1="{top - 6}" y2="{top + alto_g}" '
                   f'stroke="#E2E6E0" stroke-width="1"/>'
                   f'<text x="{x(h):.1f}" y="{top + alto_g + 16}" text-anchor="middle" class="eje">{etq}</text>')
    for i, (c, ts) in enumerate(filas):
        y = top + i * alto_fila
        out.append(f'<text x="{izq - 8}" y="{y + alto_fila / 2 + 4:.1f}" text-anchor="end" class="etq">Ruta {c["id"]}</text>')
        for tipo, a, b in ts:
            out.append(f'<rect x="{x(a):.1f}" y="{y + 4}" width="{max(x(b) - x(a), 1):.1f}" height="{alto_fila - 8}" '
                       f'fill="{COLOR_TRAMO[tipo]}"><title>Ruta {c["id"]}: {NOMBRE_TRAMO[tipo]}, '
                       f'{hora(a)} a {hora(b)}</title></rect>')
    out.append('</svg>')
    ley = "".join(f'<span><i class="sw" style="background:{COLOR_TRAMO[k]}"></i>{v}</span>'
                  for k, v in NOMBRE_TRAMO.items())
    return "".join(out) + f'<div class="leyenda-h">{ley}</div>'



# ---------------------------------------------------------------------------
# Fuentes
# ---------------------------------------------------------------------------
FUENTES = [
    ("diesel", "Primicias (2026). Precios de las gasolinas extra, ecopaís y diésel premium desde el 12 de "
               "diciembre de 2026 (comunicado de la ARCH): diésel premium a 3.019 USD/gal hasta el 11 de enero "
               "de 2027.",
     "https://www.primicias.ec/economia/precio-gasolina-extra-ecopais-diesel-diciembre2026-enero2027-ecuador-139276/"),
    ("simpson", "Simpson, K. (2006). Ideal Idle Idea. Waste360 (recolectores de Abilene, Texas: 1.9 a "
                "2.4 mi/gal).", None),
    ("emac2024", "EMAC EP (2024). Informe ejecutivo, proforma presupuestaria 2024: mantenimiento y "
                 "reparación de vehículos (53/73.04.05) 802,554.54 USD y repuestos y accesorios "
                 "(53/73.08.13) 517,859.65 USD.",
     "https://emac.gob.ec/wp-content/uploads/2025/02/1.-INFORME-EJECUTIVO-PROFORMA-PRESUPUESTARIA-2024.pdf"),
    ("rdc2024", "EMAC EP (2025). Rendición de cuentas 2024: 2,946 km diarios de recolección en el área "
                "urbana y 1,431 en la rural.",
     "https://emac.gob.ec/wp-content/uploads/2025/06/RDC_2024_edicion_1_BCalidad.pdf"),
    ("epa", "U.S. EPA (2022). Emission Factors for Greenhouse Gas Inventories, tabla 2: diésel, "
            "10.21 kg CO2 por galón.",
     "https://www.epa.gov/system/files/documents/2022-04/ghg_emission_factors_hub.pdf"),
    ("emep", "EEA (2024). EMEP/EEA air pollutant emission inventory guidebook 2023, cap. 1.A.3.b.i–iv, "
             "tablas 3-5 y 3-12: camiones pesados diésel, 6.10 g de CO por kg de diésel (rango 2.79–13.80).",
     "https://www.eea.europa.eu/publications/emep-eea-guidebook-2023/part-b-sectoral-guidance-chapters/1-energy/1-a-combustion/1-a-3-b-i"),
    ("trabajo", "Código del Trabajo del Ecuador e IESS: aporte patronal (11.15 % IESS + 0.5 % IECE + "
                "0.5 % SECAP), fondos de reserva, décimo tercero, décimo cuarto y vacaciones.", None),
    ("sbu", "Salario básico unificado 2026: 482 USD (Ministerio del Trabajo; El Universo, 2025).", None),
    ("heredado", "Programa heredado: velocidades, tiempos de parada, rendimiento, salarios, "
                 "tripulación y parámetros del algoritmo genético.", None),
    ("flota", "EMAC EP. Servicio de recolección: flota de 28 recolectores de carga posterior.",
     "https://emac.gob.ec/"),
    ("prins", "Prins, C. (2004). A simple and effective evolutionary algorithm for the vehicle routing "
              "problem. Computers & Operations Research, 31(12), 1985-2002.",
     "https://doi.org/10.1016/S0305-0548(03)00158-8"),
    ("cw", "Clarke, G. y Wright, J. W. (1964). Scheduling of vehicles from a central depot to a number "
           "of delivery points. Operations Research, 12(4), 568-581.",
     "https://doi.org/10.1287/opre.12.4.568"),
    ("dijkstra", "Dijkstra, E. W. (1959). A note on two problems in connexion with graphs. Numerische "
                 "Mathematik, 1, 269-271.", "https://doi.org/10.1007/BF01386390"),
    ("golden", "Golden, B. L. y Wong, R. T. (1981). Capacitated arc routing problems. Networks, 11(3), "
               "305-315.", "https://doi.org/10.1002/net.3230110305"),
    ("osmnx", "Boeing, G. (2017). OSMnx: New methods for acquiring, constructing, analyzing, and "
              "visualizing complex street networks. Computers, Environment and Urban Systems, 65, "
              "126-139.", "https://doi.org/10.1016/j.compenvurbsys.2017.05.004"),
    ("osm", "OpenStreetMap, colaboradores. Red vial (licencia ODbL).", "https://www.openstreetmap.org/copyright"),
    ("censo", "INEC (2022). Censo de Población y Vivienda: cantón Cuenca, 596,101 habitantes.",
     "https://www.censoecuador.gob.ec/"),
    ("emac_gpc", "EMAC EP. Servicio de recolección: generación per cápita urbana de 0.566 kg/hab/día (2023).",
     "https://emac.gob.ec/servicio-de-recoleccion-de-desechos-y-residuos-solidos/"),
    ("cvc", "Universidad del Azuay (2025). Cuenca Cómo Vamos 2025, eje 1 Demografía: 60.64 % de la "
            "población en las parroquias urbanas; densidad por parroquia (GAD Municipal, 2024).", None),
    ("orellana", "Orellana Capelo, P. I. (2022). Localización de una estación de transferencia de residuos "
                 "sólidos para el cantón Cuenca. Universidad de Cuenca (GPS de la EMAC, 2020-2021).", None),
    ("estudio2016", "Análisis de rutas de recolección de residuos sólidos domiciliarios en el cantón Cuenca "
                    "(2016): velocidad de recolección de 2.93 a 5.13 km/h, promedio 3.88.", None),
    ("chofer", "Entrevista a un chofer de la EMAC (cuestionario de un grupo anterior del curso): "
               "tripulación, carga, turnos, consumo y velocidades.", None),
    ("pliego", "EMAC EP (2026). Documento de licitación LPB-EMAC-AFD-001-2026, renovación de flota, "
               "sección VII.", "https://emac.gob.ec/wp-content/uploads/2026/01/Documento-de-Licitacion-Pliego-enero-28-2026-signed.pdf"),
    ("jaunich", "Jaunich, M. K. et al. (2016). Characterization of municipal solid waste collection "
                "operations. Resources, Conservation and Recycling, 114, 92-102: 14 a 22 min en el relleno.",
     "https://econpapers.repec.org/RePEc:eee:recore:v:114:y:2016:i:c:p:92-102"),
    ("tchob", "Tchobanoglous, G., Theisen, H. y Vigil, S. (1993). Integrated Solid Waste Management. "
              "McGraw-Hill, cap. 8: factor fuera de ruta de 15 %.", None),
    ("salarios", "Ministerio del Trabajo: salario mínimo sectorial de chofer de camión pesado C1 "
                 "(722.44 USD) y salario básico unificado 2026 (482 USD).", None),
    ("zonas", "EMAC EP. Mapa de zonas de recolección.", "https://emac.gob.ec/mapa-zonas-de-recoleccion/"),
    ("docs", "Documentación del proyecto: docs/02_demanda.md, docs/04_algoritmo.md, "
             "docs/05_costos.md y docs/parametros.md.", None),
]
_NUM_FUENTE = {k: i + 1 for i, (k, _, _) in enumerate(FUENTES)}


def _ref(*claves):
    return " ".join(f'<a class="cita" href="#f-{k}" data-ir="fuentes">[{_NUM_FUENTE[k]}]</a>' for k in claves)


def _lista_fuentes():
    filas = []
    for k, texto, url in FUENTES:
        enlace = f' <a href="{_e(url)}" target="_blank" rel="noopener">{_e(url)}</a>' if url else ""
        filas.append(f'<li id="f-{k}">{_e(texto)}{enlace}</li>')
    return '<ol class="fuentes">' + "".join(filas) + '</ol>'


# ---------------------------------------------------------------------------
# Gráficos SVG (estáticos, con tooltip nativo en cada marca)
# ---------------------------------------------------------------------------
COLORES = ['#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#e87ba4', '#008300', '#6250d6', '#e34948']
TRAZOS = ['', '9 5', '2 5', '10 4 2 4']     # 1-8 continuo, 9-16 guiones, 17-24 puntos, 25+ mixto


def color_camion(k):
    return COLORES[(k - 1) % len(COLORES)]


def trazo_camion(k):
    return TRAZOS[((k - 1) // len(COLORES)) % len(TRAZOS)]


def svg_barras_h(filas, unidad, limite=None, etq_limite="", d=1, ancho=760, alto_fila=26, color=None):
    """Barras horizontales: filas = [(etiqueta, valor, color o None, tooltip)]."""
    x0, x1 = 120, ancho - 90
    vmax = max([v for _, v, _, _ in filas] + ([limite] if limite else [])) * 1.08 or 1
    esc = lambda v: x0 + (x1 - x0) * v / vmax
    h = len(filas) * alto_fila + 34
    out = [f'<svg viewBox="0 0 {ancho} {h}" role="img" aria-label="{_e(etq_limite or unidad)}">']
    for i, (etq, v, col, tip) in enumerate(filas):
        y = 6 + i * alto_fila
        out.append(f'<g><title>{_e(tip)}</title>'
                   f'<text x="{x0 - 10}" y="{y + 15}" class="lbl" text-anchor="end">{_e(etq)}</text>'
                   f'<rect x="{x0}" y="{y + 3}" width="{max(esc(v) - x0, 1):.1f}" height="{alto_fila - 9}" '
                   f'rx="2" fill="{col or color or "var(--domo)"}"/>'
                   f'<text x="{esc(v) + 6:.1f}" y="{y + 15}" class="val">{_n(v, d)} {unidad}</text></g>')
    if limite:
        xl = esc(limite)
        out.append(f'<line x1="{xl:.1f}" x2="{xl:.1f}" y1="2" y2="{h - 26}" class="ref"/>'
                   f'<text x="{xl:.1f}" y="{h - 10}" class="tick" text-anchor="middle">{_e(etq_limite)}</text>')
    out.append('</svg>')
    return "\n".join(out)


def svg_viajes(camiones, cap_kg, ancho=760):
    """Carga de cada viaje frente a la capacidad, agrupada por ruta."""
    filas = [(c['id'], j + 1, v['kg']) for c in camiones for j, v in enumerate(c['viajes'])]
    x0, x1, af = 120, ancho - 90, 18
    vmax = max([f[2] for f in filas] + [cap_kg]) * 1.08
    esc = lambda v: x0 + (x1 - x0) * v / vmax
    y, out, prev = 4, [], None
    for cid, j, kg in filas:
        if cid != prev and prev is not None:
            y += 8
        out.append(f'<g><title>Ruta {cid}, viaje {j}: {_n(kg)} kg ({kg / cap_kg * 100:.0f} % de la capacidad)</title>'
                   f'<text x="{x0 - 10}" y="{y + 13}" class="lbl" text-anchor="end">'
                   f'{"Ruta " + str(cid) + ", " if cid != prev else ""}viaje {j}</text>'
                   f'<rect x="{x0}" y="{y + 2}" width="{max(esc(kg) - x0, 1):.1f}" height="{af - 5}" rx="2" '
                   f'fill="{color_camion(cid)}"/>'
                   f'<text x="{esc(kg) + 6:.1f}" y="{y + 13}" class="val">{kg / 1000:.2f} t</text></g>')
        prev = cid
        y += af
    xl = esc(cap_kg)
    out.append(f'<line x1="{xl:.1f}" x2="{xl:.1f}" y1="0" y2="{y + 2}" class="ref"/>'
               f'<text x="{xl:.1f}" y="{y + 18}" class="tick" text-anchor="middle">capacidad {cap_kg / 1000:.0f} t</text>')
    return (f'<svg viewBox="0 0 {ancho} {y + 26}" role="img" aria-label="Carga de cada viaje frente a la capacidad">'
            + "\n".join(out) + '</svg>')


def svg_convergencia(hist, unidad, ancho=760, alto=260):
    """Mejor aptitud por generación."""
    if len(hist) < 2:
        return ''
    paso = max(1, len(hist) // 300)
    pts = hist[::paso] + ([hist[-1]] if (len(hist) - 1) % paso else [])
    x0, x1, y0, y1 = 70, ancho - 20, alto - 34, 14
    gmax = max(h[0] for h in hist) or 1
    vmin, vmax = min(h[1] for h in hist), max(h[1] for h in hist)
    if vmax - vmin < 1e-9:
        vmax = vmin + 1
    pad = (vmax - vmin) * 0.08
    vmin, vmax = vmin - pad, vmax + pad
    X = lambda g: x0 + (x1 - x0) * g / gmax
    Y = lambda v: y0 - (y0 - y1) * (v - vmin) / (vmax - vmin)
    out = [f'<svg viewBox="0 0 {ancho} {alto}" role="img" aria-label="Mejor aptitud por generación">']
    for k in range(5):
        v = vmin + (vmax - vmin) * k / 4
        out.append(f'<line x1="{x0}" x2="{x1}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>'
                   f'<text x="{x0 - 8}" y="{Y(v) + 4:.1f}" class="tick" text-anchor="end">{_n(v)}</text>')
    for k in range(6):
        g = round(gmax * k / 5)
        out.append(f'<text x="{X(g):.1f}" y="{alto - 14}" class="tick" text-anchor="middle">{g}</text>')
    out.append(f'<text x="{(x0 + x1) / 2}" y="{alto - 1}" class="tick" text-anchor="middle">generación</text>')
    out.append('<polyline fill="none" stroke="var(--domo)" stroke-width="2" points="'
               + " ".join(f"{X(h[0]):.1f},{Y(h[1]):.1f}" for h in pts) + '"/>')
    for h in pts:
        out.append(f'<circle cx="{X(h[0]):.1f}" cy="{Y(h[1]):.1f}" r="6" fill="transparent">'
                   f'<title>Generación {h[0]}: {_n(h[1], 2)} {unidad}, {h[2]} rutas, {_n(h[3], 1)} km</title></circle>')
    out.append('</svg>')
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Bloques de la página
# ---------------------------------------------------------------------------
def _cifra(num, uni, que):
    return f'<div class="valor"><span class="num">{num}</span> <span class="uni">{uni}</span><span class="que">{que}</span></div>'


def _ec(izq, formula, reemplazo="", desc=""):
    return (f'<div class="ec"><span class="izq">{izq}</span><span>=</span><span class="der">{formula}'
            + (f'<span class="desc">{desc}</span>' if desc else '') + '</span></div>'
            + (f'<div class="ec rem"><span class="izq"></span><span>=</span><span class="der">{reemplazo}</span></div>'
               if reemplazo else ''))


def _tabla_vars(filas):
    """filas = [(símbolo, significado, valor, fuente_html)]"""
    cuerpo = "".join(f'<tr><td class="sim">{s}</td><td>{q}</td><td class="v">{v}</td><td>{f}</td></tr>'
                     for s, q, v, f in filas)
    return ('<table class="vars"><thead><tr><th>Símbolo</th><th>Qué es</th><th>Valor</th><th>Fuente</th>'
            '</tr></thead><tbody>' + cuerpo + '</tbody></table>')


def panel_resumen(D):
    des, cor, cams = D['desglose'], D['corrida'], D['camiones']
    n = len(cams)
    viajes = sum(len(c['viajes']) for c in cams)
    horas = [c['horas'] for c in cams]
    km_sec = {t: sum(c['km'][t] for c in cams) for t in TIPOS}
    km_tot = des['km']
    improd = (km_tot - km_sec['recoleccion']) / km_tot * 100 if km_tot else 0
    cap = CONFIG['MAX_CAPACITY'] * 1000
    jornada = jornada_efectiva_h()
    unidad = "USD"
    cob = cor.get('cobertura') or {}
    aviso = ''
    if D['costo_guardado'] is not None and abs(D['costo_guardado'] - des['costo_usd']) > 0.5:
        aviso = (f'<p class="aviso">El costo guardado por main.py ({_n(D["costo_guardado"], 2)} USD) no coincide '
                 f'con el de esta página ({_n(des["costo_usd"], 2)} USD): los parámetros de costo de '
                 f'src/config.py cambiaron después de la corrida.</p>')
    texto_cob = ('Completa' if cob.get('completa') else f"Faltan {cob.get('faltantes')} puntos") if cob else 'sin dato'

    filas_cam = "".join(
        f'<tr><td><i class="sw linea" style="background:{color_camion(c["id"])}"></i>{c["id"]}</td>'
        f'<td>{c["clientes"]:,}</td><td>{len(c["viajes"])}</td><td>{c["kg"] / 1000:.2f}</td>'
        f'<td>{c["km"]["recoleccion"]:.1f}</td><td>{c["km"]["total"] - c["km"]["recoleccion"]:.1f}</td>'
        f'<td>{c["km"]["total"]:.1f}</td><td>{_h(c["horas"])}</td>'
        f'<td>{c["km"]["total"] / CONFIG["KM_PER_GALLON"]:.1f}</td><td>{_n(c["costo"], 2)}</td></tr>'
        for c in cams)
    fila_tot = (f'<tr class="suma"><td>Total</td><td>{sum(c["clientes"] for c in cams):,}</td><td>{viajes}</td>'
                f'<td>{D["kg_total"] / 1000:,.2f}</td><td>{_n(km_sec["recoleccion"], 1)}</td>'
                f'<td>{_n(km_tot - km_sec["recoleccion"], 1)}</td><td>{_n(km_tot, 1)}</td><td>{_h(sum(horas))}</td>'
                f'<td>{des["galones"]:.1f}</td><td>{_n(des["costo_usd"], 2)}</td></tr>')

    horario = svg_horario(D)
    rec_max = max((horas_recoleccion(c) for c in cams), default=0.0)
    con_hora = bool(cams) and desfase_h(D, cams[0]) is not None
    km_barras = svg_barras_h(
        [(ETQ_CORTA[t], km_sec[t], None,
          f"{NOMBRE_TIPO[t]}: {_n(km_sec[t], 1)} km ({km_sec[t] / km_tot * 100:.1f} %)") for t in TIPOS],
        "km", d=1, alto_fila=30)
    conv = svg_convergencia(cor.get('historial') or [], unidad)
    hist = cor.get('historial') or []
    if hist:
        mejora = (hist[0][1] - hist[-1][1]) / hist[0][1] * 100 if hist[0][1] else 0
        bloque_conv = (f'<h3>Convergencia del algoritmo</h3><p>La mejor solución pasó de {_n(hist[0][1], 2)} a '
                       f'{_n(hist[-1][1], 2)} {unidad} en {len(hist)} generaciones ({mejora:.1f} % menos).</p>'
                       f'<figure class="grafico">{conv}</figure>')
    else:
        bloque_conv = ('<h3>Convergencia del algoritmo</h3><p class="nota">Esta corrida se guardó antes de que '
                       'main.py registrara el historial por generación. Las corridas nuevas lo incluyen.</p>')

    params = [
        ('Semilla', cor.get('semilla')), ('Población', cor.get('poblacion')),
        ('Generaciones', cor.get('generaciones') or (cor.get('generacion', -1) + 1)),
        ('Zona', f"{cor['zona']} (día {cor.get('dia')})" if cor.get('zona') is not None else 'ciudad entera'),
        ('Reparación', cor.get('reparar', 'si')), ('Días acumulados', f"{cor.get('dias_acumulados', 1.0):g}"),
        ('Fusión de esquinas', f"{cor.get('fusion_m', 80.0):g} m"),
        ('Reparto de la basura', {'zona': 'por zona (D11)', 'parroquia': 'por parroquia'}.get(
            cor.get('reparto', 'parroquia'), cor.get('reparto'))),
        ('Arranque', f"desde {cor['inicial']}" if cor.get('inicial') else 'sin solución previa'),
        ('Tiempo de la corrida', f"{cor['minutos']:.1f} min" if cor.get('minutos') else 'sin dato'),
    ]
    tabla_params = "".join(f'<tr><td>{_e(a)}</td><td>{_e(b)}</td></tr>' for a, b in params)

    return f'''
<h2>Resumen de las rutas</h2>
{aviso}
<div class="ficha"><div class="valores">
{_cifra(_n(des['costo_usd'], 2), 'USD', 'costo del día en esta zona' if D.get('zona_info') else 'costo de la jornada')}
{_cifra(n, 'rutas', f"camiones a la vez en este horario, de {CONFIG['MAX_TRUCKS']}" if D.get('zona_info') else f"de {CONFIG['MAX_TRUCKS']} camiones disponibles")}
{_cifra(_n(km_tot, 1), 'km', 'recorridos por la flota')}
{_cifra(_n(D['kg_total'] / 1000, 2), 't', 'de basura recolectada')}
</div></div>
<dl class="embudo">
<div><dt>Paradas</dt><dd>{D['clientes']:,}</dd></div>
<div><dt>Viajes al relleno</dt><dd>{viajes}</dd></div>
<div><dt>Ruta más larga</dt><dd>{_h(max(horas) if horas else 0)} <small>de {jornada:.1f} h</small></dd></div>
<div><dt>Recolección más larga</dt><dd>{_h(rec_max)} <small>de {CONFIG['MAX_COLLECTION_TIME']:g} h</small></dd></div>
</dl>
<details class="pliegue"{"" if not cob or cob.get("completa") else " open"}><summary>Diésel, emisiones, traslados y cobertura</summary><dl class="embudo">
<div><dt>Diésel</dt><dd>{_n(des['galones'], 1)} gal</dd></div>
<div><dt>Emisiones</dt><dd>{des['co2_kg'] / 1000:.2f} t CO<sub>2</sub> · {_n(des.get('co_kg') or 0, 2)} kg CO</dd></div>
<div><dt>km de traslado</dt><dd>{improd:.1f} %</dd></div>
<div><dt>Cobertura</dt><dd>{texto_cob}</dd></div>
</dl></details>

<h3>Costo de la operación</h3>
<div class="ficha solo-experto"><div class="ecs">
{_ec('Costo', '<i>c</i><sub>km</sub> × <i>D</i> + <i>c</i><sub>cam</sub> × <i>C</i>',
     f"{D['c_km']:.4f} × {_n(km_tot, 2)} + {_n(D['c_cam'], 2)} × {n} = <b>{_n(des['costo_usd'], 2)} USD</b>",
     'D: km de la flota; C: rutas (una tripulación en un turno). Detalle en la pestaña Modelo.')}
</div></div>
<table class="compacta texto2">
<tr><th>Componente</th><th>Cálculo</th><th>USD</th><th>%</th></tr>
<tr><td>Diésel</td><td>{_n(des['galones'], 1)} gal × {CONFIG['FUEL_PRICE_PER_GALLON']:.3f} USD/gal</td><td>{_n(des['combustible_usd'], 2)}</td><td>{des['combustible_usd'] / des['costo_usd'] * 100:.1f}</td></tr>
<tr><td>Mantenimiento y reparación</td><td>{_n(km_tot, 1)} km × {CONFIG['MAINTENANCE_USD_PER_KM']:.3f} USD/km</td><td>{_n(des['mantenimiento_usd'], 2)}</td><td>{des['mantenimiento_usd'] / des['costo_usd'] * 100:.1f}</td></tr>
<tr><td>Tripulación</td><td>{n} rutas × {_n(D['c_cam'], 2)} USD</td><td>{_n(des['tripulacion_usd'], 2)}</td><td>{des['tripulacion_usd'] / des['costo_usd'] * 100:.1f}</td></tr>
{f"<tr><td>Carbono</td><td></td><td>{_n(des['carbono_usd'], 2)}</td><td></td></tr>" if des['carbono_usd'] else ''}
<tr class="suma"><td>Total</td><td></td><td>{_n(des['costo_usd'], 2)}</td><td>100</td></tr>
</table>
<p class="nota solo-experto">Eventos de deadheading (pasar por un cliente aún no visitado): {des['eventos_deadheading'] or 0}. No tienen costo propio: el camión recoge al pasar y el recorrido extra ya está en los km.</p>

<h3>Kilómetros por sección</h3>
<p>Solo {100 - improd:.1f} % de los km se recorren entre paradas. El resto son traslados: del garaje a la zona, a Pichacay ({_n(D['km_garaje_relleno'], 2)} km del garaje) y de vuelta.</p>
<figure class="grafico">{km_barras}</figure>

<h3>Horario de cada ruta</h3>
<p>{("Supuesto: cada ruta llega a su primera parada al inicio del horario de la zona. La recolección (azul) debe caber en las " + f"{CONFIG['MAX_COLLECTION_TIME']:g} h de la ventana, y la jornada completa en {jornada:.1f} h.") if con_hora else f"Horas desde la salida del garaje. La jornada completa debe caber en {jornada:.1f} h."}</p>
<figure class="grafico">{horario}</figure>

<h3>Carga de cada viaje</h3>
<figure class="grafico">{svg_viajes(cams, cap)}</figure>

<h3>Detalle por ruta</h3>
<details class="pliegue"><summary>Ver la tabla de las {n} rutas</summary>
<div class="tabla-ancha"><table class="compacta">
<tr><th>Ruta</th><th>Paradas</th><th>Viajes</th><th>Carga (t)</th><th>km recolección</th><th>km traslados</th><th>km total</th><th>Duración</th><th>Diésel (gal)</th><th>Costo (USD)</th></tr>
{filas_cam}{fila_tot}
</table></div>
<p class="nota">Costo por ruta: sus km × {D['c_km']:.3f} USD/km + {_n(D['c_cam'], 2)} USD de tripulación.</p>
</details>

<div class="solo-experto">
{bloque_conv}

<h3>Parámetros de la corrida</h3>
<table class="compacta param"><tbody>{tabla_params}</tbody></table>
</div>
'''


def panel_viajes(D):
    filas = []
    c_km = D['c_km']
    con_hora = bool(D['camiones']) and desfase_h(D, D['camiones'][0]) is not None
    hora = _reloj if con_hora else _h
    for c in D['camiones']:
        d = desfase_h(D, c) or 0.0
        for j, v in enumerate(c['viajes'], 1):
            origen = 'Garaje' if j == 1 else 'Relleno'
            filas.append(f'<tr><td>{c["id"]}</td><td>{j}</td><td>{origen}</td><td>{hora(v["inicio_h"] + d)}</td>'
                         f'<td>{hora(v["rec_inicio_h"] + d)}–{hora(v["rec_fin_h"] + d)}</td><td>{hora(v["fin_h"] + d)}</td>'
                         f'<td>{v["clientes"]:,}</td><td>{_n(v["kg"])}</td><td>{v["km"]:.1f}</td>'
                         f'<td>{v["km"] / CONFIG["KM_PER_GALLON"]:.1f}</td><td>{v["km"] * c_km:.2f}</td></tr>')
        kr = c['km']['regreso']
        sale = hora(c['viajes'][-1]['fin_h'] + d) if c['viajes'] else '—'
        filas.append(f'<tr class="fin"><td>{c["id"]}</td><td>Regreso</td><td>Relleno</td><td>{sale}</td><td>—</td>'
                     f'<td>{hora(c["horas"] + d)} <small>en el garaje</small></td><td>—</td><td>—</td><td>{kr:.1f}</td>'
                     f'<td>{kr / CONFIG["KM_PER_GALLON"]:.1f}</td><td>{kr * c_km:.2f}</td></tr>')
    if con_hora:
        nota = (f"Horas del día, con el supuesto de que cada ruta llega a su primera parada al inicio del "
                f"horario de la zona. «Descarga»: hora en que termina en Pichacay ({CONFIG['LANDFILL_TIME_H'] * 60:g} min "
                f"de pesaje, espera y descarga).")
    else:
        nota = "Horas desde que la ruta sale del garaje."
    return f'''
<h2>Viajes de cada ruta</h2>
<p>Una ruta es un camión con su tripulación en un turno. Un viaje va del garaje (o del relleno) a sus paradas y termina al descargar en Pichacay.</p>
<div class="tabla-ancha"><table class="compacta viajes">
<tr><th>Ruta</th><th>Viaje</th><th>Sale de</th><th>Sale</th><th>Recolección</th><th>Descarga</th><th>Paradas</th><th>Carga (kg)</th><th>km</th><th>Diésel (gal)</th><th>Diésel y mant. (USD)</th></tr>
{"".join(filas)}
</table></div>
<p class="nota">{nota} La jornada completa debe caber en {jornada_efectiva_h():.1f} h (turno de {CONFIG['MAX_SHIFT_TIME']:g} h menos el tiempo improductivo).</p>
'''


def panel_modelo(D):
    C = CONFIG
    cor = D['corrida']
    n = len(D['camiones'])
    km = D['desglose']['km']
    c_comb = costos.costo_combustible_km()
    phi = C['EMPLOYER_CHARGES_FRACTION']
    w_r = costos.costo_mensual_trabajador(C['SALARY_COLLECTOR'])
    w_c = costos.costo_mensual_trabajador(C['SALARY_DRIVER'])
    e_km = costos.emisiones_kg_km()
    pob = cor.get('poblacion') or C['POPULATION_SIZE']
    n_cw = min(C['CW_INDIVIDUALS'], pob)
    n_nn = int(pob * C['NN_FRACTION'])
    n_al = max(0, pob - n_cw - n_nn)
    n_el = max(1, round(C['ELITE_FRACTION'] * pob))
    n_pa = max(2, round(C['PARENT_POOL_FRACTION'] * pob))
    kg_tot = D['kg_total']

    indice = [('m-problema', 'El problema'), ('m-instancia', 'Datos de la instancia'),
              ('m-aptitud', 'Función de aptitud'), ('m-km', 'Costo por kilómetro'),
              ('m-trip', 'Costo de tripulación'), ('m-co2', 'Emisiones'), ('m-tiempo', 'Tiempo y restricciones'),
              ('m-demanda', 'Demanda'), ('m-repr', 'Cromosoma y decodificación'),
              ('m-inicial', 'Población inicial'), ('m-reparar', 'Reparación'),
              ('m-ops', 'Selección, cruce y mutación'), ('m-ciclo', 'Ciclo del algoritmo'),
              ('m-param', 'Parámetros del algoritmo'), ('m-supuestos', 'Supuestos por confirmar')]
    nav = "".join(f'<li><a href="#{a}">{t}</a></li>' for a, t in indice)

    return f'''
<div class="modelo">
<nav class="indice" aria-label="Secciones del modelo"><ol>{nav}</ol></nav>
<div class="cuerpo">
<h2>Modelo y algoritmo genético</h2>
<p class="entrada">Qué se optimiza, con qué datos y cómo lo busca el algoritmo. Los valores son los de <code>src/config.py</code> al generar esta página.</p>

<section id="m-problema">
<h3>El problema</h3>
<p>Es un problema de ruteo de vehículos con capacidad (CVRP). Una <b>ruta</b> es un camión con su tripulación en un turno: sale del garaje, recoge basura en sus paradas, va a descargar al relleno de Pichacay y regresa al garaje. {('Hace un solo viaje al relleno por turno, como el chofer de la EMAC ' + _ref('chofer') + ' y la regla común de los grupos.') if C['MAX_VIAJES_POR_RUTA'] == 1 else f"Puede hacer hasta {C['MAX_VIAJES_POR_RUTA']} viajes al relleno: si se llena y le queda tiempo en la ventana, descarga y vuelve a la zona."}</p>
<ul>
<li>Cada parada se atiende una sola vez y por una sola ruta.</li>
<li>Ningún viaje lleva más de <i>Q</i> = {C['MAX_CAPACITY']:g} t, y cada ruta hace como mucho <i>V</i> = {C['MAX_VIAJES_POR_RUTA']} {'viaje' if C['MAX_VIAJES_POR_RUTA'] == 1 else 'viajes'} al relleno.</li>
<li>Ninguna ruta (un turno) dura más de <i>H</i> = {C['MAX_SHIFT_TIME']:g} h × (1 − {C['OFF_ROUTE_FRACTION']:g}) = {jornada_efectiva_h():.2f} h, contando el regreso al garaje.</li>
<li>La recolección de cada ruta cabe en <i>H</i><sub>rec</sub> = {C['MAX_COLLECTION_TIME']:g} h (una ventana de la EMAC).</li>
<li>Como mucho <i>C</i><sub>máx</sub> = {C['MAX_TRUCKS']} rutas a la vez en un horario, que es la flota de recolectores {_ref('flota')}. Un camión puede hacer dos rutas al día si una regresa al garaje antes de que salga la otra; la portada de la semana cuenta los camiones de cada día con las horas de salida y regreso de cada ruta.</li>
<li>Objetivo: el menor costo del día en USD.</li>
</ul>
<p>La ciudad se divide en las 8 zonas de recolección de la EMAC, cada una con sus días (LMV o MJS) y un horario de 4 h {_ref('zonas')}. Cada zona y tipo de día es un problema aparte: el primer día de la semana (lunes o martes) junta 3 días de basura y los otros, 2. El camión puede usar todas las calles; solo cambian las paradas. Esta página es: <b>{_e(texto_zona(D.get('zona_info'), cor))}</b>.</p>
<p class="nota">Como el camión recoge las calles por las que pasa, el problema real se parece a un ruteo por arcos {_ref('golden')}. Aquí se modela por nodos: la basura de cada calle se lleva a sus esquinas y las esquinas cercanas se agrupan en paradas.</p>
</section>

<section id="m-instancia">
<h3>Datos de la instancia</h3>
<table class="compacta texto2">
<tr><td>Grafo vial (OSM, zona urbana oficial) {_ref('osm', 'osmnx')}</td><td>{D['nodos_grafo']:,} nodos</td></tr>
<tr><td>Paradas del camión (clientes, tras compactar)</td><td>{D['clientes']:,}</td></tr>
<tr><td>Zona</td><td>{_e(texto_zona(D.get('zona_info'), cor))}</td></tr>
<tr><td>Basura que recoge esta corrida</td><td>{kg_tot / 1000:,.2f} t ({cor.get('dias_acumulados', 1.0):g} día(s) acumulado(s))</td></tr>
<tr><td>Garaje → relleno</td><td>{D['km_garaje_relleno']:.2f} km</td></tr>
<tr><td>Distancias entre puntos</td><td>camino más corto por la red, con Dijkstra {_ref('dijkstra')}</td></tr>
</table>
</section>

<section id="m-aptitud">
<h3>Función de aptitud</h3>
<p>La aptitud es el costo en dólares del día en la zona; el algoritmo la minimiza. Cada ruta es una jornada con su tripulación {_ref('docs')}.</p>
<div class="ficha"><div class="ecs">
{_ec('<i>F</i>', '<i>c</i><sub>km</sub> × <i>D</i> + <i>c</i><sub>cam</sub> × <i>C</i> + <i>γ</i> × máx(0, <i>C</i> − <i>C</i><sub>máx</sub>)',
     f"{D['c_km']:.4f} × {_n(km, 2)} + {_n(D['c_cam'], 2)} × {n} + 10<sup>7</sup> × máx(0, {n} − {C['MAX_TRUCKS']}) = <b>{_n(D['desglose']['costo_usd'] + (C['PENALTY_FLEET_EXCESS'] * max(0, n - C['MAX_TRUCKS'])), 2)} USD</b>",
     'costo de la jornada en USD; abajo, con los números de esta solución')}
</div></div>
{_tabla_vars([
    ('<i>F</i>', 'Aptitud de una solución (a minimizar)', 'USD', ''),
    ('<i>D</i>', 'Kilómetros de toda la flota: salidas del garaje, recolección, viajes al relleno y regreso al garaje', f"{_n(km, 1)} km", 'simulación'),
    ('<i>C</i>', 'Rutas (jornadas de una tripulación)', str(n), 'simulación'),
    ('<i>c</i><sub>km</sub>', 'Costo por km: diésel y mantenimiento', f"{D['c_km']:.4f} USD/km", 'sección siguiente'),
    ('<i>c</i><sub>cam</sub>', 'Costo de la tripulación de una ruta (una jornada)', f"{_n(D['c_cam'], 2)} USD", 'más abajo'),
    ('<i>C</i><sub>máx</sub>', 'Flota disponible', str(C['MAX_TRUCKS']), _ref('flota')),
    ('<i>γ</i>', 'Penalización por cada ruta sobre la flota: es tan grande que el algoritmo siempre prefiere soluciones dentro de las 28 unidades', '10<sup>7</sup> USD', 'decisión de modelo'),
])}
<p class="nota">Una ruta más cuesta lo mismo que {D['c_cam'] / D['c_km']:.0f} km. Así el algoritmo compara directamente agregar una ruta con los km que ahorra.
Pasar por una parada aún no visitada (deadheading) no tiene costo propio: el camión recoge al pasar, y el recorrido extra ya se paga en km.</p>
</section>

<section id="m-km">
<h3>Costo por kilómetro</h3>
<div class="ficha"><div class="ecs">
{_ec('<i>c</i><sub>km</sub>', '<i>p</i> / <i>r</i> + <i>m</i>' + (' + <i>e</i> × <i>p</i><sub>CO2</sub>' if C['CO2_PRICE_USD_PER_KG'] else ''),
     f"{C['FUEL_PRICE_PER_GALLON']:.3f} / {C['KM_PER_GALLON']:g} + {C['MAINTENANCE_USD_PER_KM']:.4f} = {c_comb:.4f} + {C['MAINTENANCE_USD_PER_KM']:.4f} = <b>{D['c_km']:.4f} USD/km</b>")}
</div></div>
{_tabla_vars([
    ('<i>p</i>', 'Precio del diésel Premium automotor', f"{C['FUEL_PRICE_PER_GALLON']:.3f} USD/gal", _ref('diesel') + ' <span class="conf alta">Alta; cambia cada mes</span>'),
    ('<i>r</i>', 'Rendimiento del camión', f"{C['KM_PER_GALLON']:g} km/gal", _ref('chofer', 'pliego') + ' <span class="conf media">Media: en EE. UU. se midió 3.1 a 3.9 km/gal</span> ' + _ref('simpson')),
    ('<i>m</i>', 'Mantenimiento y reparación: presupuesto de mantenimiento ÷ km de recolección al año', f"{C['MAINTENANCE_USD_PER_KM']:.4f} USD/km", _ref('emac2024', 'rdc2024') + ' <span class="conf media">Media: presupuesto de toda la flota</span>'),
    ('<i>p</i> / <i>r</i>', 'Diésel por km', f"{c_comb:.4f} USD/km", ''),
])}
<p class="nota">El precio del diésel cambia cada mes: <code>FUEL_PRICE_PER_GALLON</code> se revisa antes de cada corrida que se vaya a presentar.</p>
</section>

<section id="m-trip">
<h3>Costo de tripulación por jornada</h3>
<div class="ficha"><div class="ecs">
{_ec('<i>W</i>(<i>S</i>)', '<i>S</i> × (1 + <i>φ</i>) + SBU / 12', '', 'costo mensual de un trabajador para el empleador')}
{_ec('<i>c</i><sub>cam</sub>', '(<i>n</i><sub>r</sub> × <i>W</i>(<i>S</i><sub>r</sub>) + <i>n</i><sub>c</sub> × <i>W</i>(<i>S</i><sub>c</sub>)) / <i>J</i>',
     f"({C['NUM_COLLECTORS_PER_TRUCK']} × {_n(w_r, 2)} + {C['NUM_DRIVERS_PER_TRUCK']} × {_n(w_c, 2)}) / {C['WORKDAYS_PER_MONTH']:.2f} = <b>{_n(D['c_cam'], 2)} USD</b>")}
</div></div>
{_tabla_vars([
    ('<i>n</i><sub>r</sub>, <i>n</i><sub>c</sub>', 'Recolectores y conductores por camión', f"{C['NUM_COLLECTORS_PER_TRUCK']} y {C['NUM_DRIVERS_PER_TRUCK']}", _ref('chofer')),
    ('<i>S</i><sub>r</sub>, <i>S</i><sub>c</sub>', 'Salario mensual del recolector y del conductor', f"{C['SALARY_COLLECTOR']:g} y {C['SALARY_DRIVER']:g} USD", _ref('salarios') + ' <span class="conf media">Pisos legales: la EMAC puede pagar más</span>'),
    ('<i>φ</i>', 'Cargas de ley: aporte patronal 12.15 % + fondos de reserva 1/12 + décimo tercero 1/12 + vacaciones 1/24', f"{phi * 100:.2f} %", _ref('trabajo')),
    ('SBU', 'Salario básico unificado (décimo cuarto: un SBU al año)', f"{C['SBU_USD']:g} USD", _ref('sbu')),
    ('<i>W</i>(<i>S</i><sub>r</sub>), <i>W</i>(<i>S</i><sub>c</sub>)', 'Costo mensual de un recolector y de un conductor', f"{_n(w_r, 2)} y {_n(w_c, 2)} USD", ''),
    ('<i>J</i>', 'Jornadas de 8 h al mes por persona: 5 por semana × 52 / 12', f"{C['WORKDAYS_PER_MONTH']:.2f}", ''),
])}
</section>

<section id="m-co2">
<h3>Emisiones</h3>
<div class="ficha"><div class="ecs">
{_ec('CO<sub>2</sub>', '<i>D</i> × <i>f</i> / <i>r</i>', f"{_n(km, 1)} × {C['CO2_KG_PER_GALLON']:g} / {C['KM_PER_GALLON']:g} = <b>{_n(D['desglose']['co2_kg'] / 1000, 2)} t</b>")}
{_ec('CO', '<i>D</i> × <i>f</i><sub>CO</sub> / <i>r</i>', f"{_n(km, 1)} × {C['CO_KG_PER_GALLON'] * 1000:.1f} g / {C['KM_PER_GALLON']:g} = <b>{_n(D['desglose'].get('co_kg') or 0, 2)} kg</b>", 'monóxido de carbono; solo se reporta')}
</div></div>
{_tabla_vars([('<i>f</i>', 'CO<sub>2</sub> por galón de diésel', f"{C['CO2_KG_PER_GALLON']:g} kg/gal", _ref('epa')),
              ('<i>f</i> / <i>r</i>', 'CO<sub>2</sub> por km', f"{e_km:.3f} kg/km", ''),
              ('<i>f</i><sub>CO</sub>', 'CO por galón: 6.10 g por kg de diésel (camiones pesados) × 3.21 kg de diésel por galón',
               f"{C['CO_KG_PER_GALLON'] * 1000:.1f} g/gal", _ref('emep') + ' <span class="conf baja">Baja: la guía da de 2.79 a 13.80 g/kg; depende del motor</span>')])}
<p class="nota">Las emisiones son proporcionales al diésel, así que minimizar el costo ya las minimiza. Se pueden ponderar aparte con un precio del carbono (<code>CO2_PRICE_USD_PER_KG</code>, hoy {C['CO2_PRICE_USD_PER_KG']:g}).</p>
</section>

<section id="m-tiempo">
<h3>Tiempo y restricciones</h3>
<div class="ficha"><div class="ecs">
{_ec('<i>t</i>(<i>u</i>, <i>v</i>)', '<i>d</i>(<i>u</i>, <i>v</i>) / <i>v</i>', '', 'tiempo de un tramo: distancia por la red entre la velocidad que corresponde')}
{_ec('<i>s</i><sub>i</sub>', '<i>t</i><sub>0</sub> + <i>σ</i> × <i>q</i><sub>i</sub>', f"{C['STOP_TIME_SEC']:g} s + {C['SERVICE_SEC_PER_KG']:g} s/kg × <i>q</i><sub>i</sub>", 'tiempo de servicio de una parada con q kg; una parada de 100 kg tarda ' + f"{C['STOP_TIME_SEC'] + C['SERVICE_SEC_PER_KG'] * 100:.1f} s")}
{_ec('Ruta', 'Σ <i>t</i>(<i>u</i>, <i>v</i>) + Σ <i>s</i><sub>i</sub> + <i>t</i><sub>rell</sub> × viajes ≤ <i>H</i> × (1 − <i>w</i>)', '', 'incluye las descargas en el relleno y el regreso al garaje')}
{_ec('Recolección', 'fin de la última parada − llegada a la primera ≤ <i>H</i><sub>rec</sub>', '', 'con más de un viaje, incluye las descargas intermedias')}
{_ec('Viajes', 'viajes al relleno ≤ <i>V</i>', f"{C['MAX_VIAJES_POR_RUTA']}", 'decisión D12: un viaje por turno')}
</div></div>
{_tabla_vars([
    ('<i>v</i><sub>vacío</sub>', 'Velocidad del garaje o del relleno a la zona', f"{C['SPEED_EMPTY_TO_ZONE']:g} km/h", _ref('orellana')),
    ('<i>v</i><sub>rec</sub>', 'Velocidad de recolección, con las paradas (a ≤ <i>δ</i>)', f"{C['SPEED_COLLECTING']:g} km/h", _ref('estudio2016', 'chofer')),
    ('<i>v</i><sub>tras</sub>', 'Velocidad entre paradas lejanas (a más de <i>δ</i>)', f"{C['SPEED_DEADHEAD']:g} km/h", _ref('orellana')),
    ('<i>v</i><sub>lleno</sub>', 'Velocidad hacia el relleno', f"{C['SPEED_FULL_TO_LANDFILL']:g} km/h", _ref('orellana')),
    ('<i>v</i><sub>regreso</sub>', 'Velocidad del relleno al garaje', f"{C['SPEED_RETURN_EMPTY']:g} km/h", _ref('orellana') + ' <span class="conf media">Sin dato propio: mismo corredor</span>'),
    ('<i>δ</i>', 'Distancia máxima para ir a velocidad de recolección', f"{C['COLLECTING_THRESHOLD_KM'] * 1000:g} m", _ref('heredado')),
    ('<i>t</i><sub>0</sub>, <i>σ</i>', 'Tiempo fijo por parada; tiempo por kg', f"{C['STOP_TIME_SEC']:g} s; {C['SERVICE_SEC_PER_KG']:g} s/kg", 'Incluidos en <i>v</i><sub>rec</sub>'),
    ('<i>t</i><sub>rell</sub>', 'Tiempo en el relleno por viaje (pesaje, cola y descarga)', f"{C['LANDFILL_TIME_H'] * 60:g} min", _ref('jaunich')),
    ('<i>Q</i>', 'Capacidad por viaje', f"{C['MAX_CAPACITY']:g} t", _ref('chofer', 'pliego')),
    ('<i>H</i>', 'Turno; tiempo improductivo', f"{C['MAX_SHIFT_TIME']:g} h; {C['OFF_ROUTE_FRACTION'] * 100:g} %", _ref('chofer', 'tchob')),
    ('<i>H</i><sub>rec</sub>', 'Recolección máxima por ruta (ventana)', f"{C['MAX_COLLECTION_TIME']:g} h", _ref('emac_gpc')),
])}
<p class="nota">Dentro de un viaje, el camión va al relleno cuando la siguiente parada ya no le cabe. Las horas del día de las pestañas Resumen y Viajes suponen que cada ruta llega a su primera parada al inicio del horario de la zona; el modelo solo exige que la recolección dure como mucho {C['MAX_COLLECTION_TIME']:g} h.</p>
</section>

<section id="m-demanda">
<h3>Demanda</h3>
{_demanda_html(cor, kg_tot, D['clientes'])}
</section>

<section id="m-repr">
<h3>Cromosoma y decodificación</h3>
<p>Un individuo es una permutación de todas las paradas (un "recorrido gigante"): dice en qué orden se atienden, no qué camión atiende a cada una. La decodificación lo corta en rutas y viajes {_ref('prins')}.</p>
<p>Con el <b>split</b>, el corte es óptimo para esa permutación: una programación dinámica prueba todas las formas de partirla en jornadas consecutivas que respetan la capacidad, la jornada efectiva de {jornada_efectiva_h():.2f} h y la recolección de {C['MAX_COLLECTION_TIME']:g} h, y elige la más barata.</p>
<div class="ficha"><div class="ecs">
{_ec('<i>V</i>[0]', '0')}
{_ec('<i>V</i>[<i>j</i>]', 'mín<sub><i>i</i> &lt; <i>j</i></sub> { <i>V</i>[<i>i</i>] + <i>c</i><sub>km</sub> × km(<i>i</i>, <i>j</i>) + <i>c</i><sub>cam</sub> }', '', 'si la jornada que atiende las paradas i a j−1 cabe en H; V[n] es el costo mínimo')}
</div></div>
<p class="nota">km(<i>i</i>, <i>j</i>) es el recorrido de esa jornada: garaje, paradas con sus descargas, relleno y garaje.</p>
</section>

<section id="m-inicial">
<h3>Población inicial</h3>
<p>De {pob} individuos: {n_cw} de Clarke y Wright, {n_nn} de vecino más cercano y {n_al} al azar{" (uno de ellos se reemplaza por la solución del primer día: ver abajo)" if cor.get('inicial') else ""}.</p>
<div class="ficha"><div class="ecs">
{_ec('<i>a</i><sub>ij</sub>', '<i>d</i>(<i>g</i>, <i>i</i>) + <i>d</i>(<i>j</i>, <i>g</i>) − <i>d</i>(<i>i</i>, <i>j</i>)', '', 'ahorro de Clarke y Wright: km que se ahorran al atender j justo después de i en vez de con dos salidas del garaje g')}
</div></div>
<ul>
<li><b>Clarke y Wright</b> {_ref('cw')}: une rutas en orden de mayor ahorro mientras quepan en el camión. La primera es determinista; las demás saltan cada unión con probabilidad {C['CW_RANDOMNESS']:g} para dar variedad.</li>
<li><b>Vecino más cercano</b>: desde el garaje, elige al azar entre el {C['NN_RANDOMNESS'] * 100:g} % de paradas pendientes más cercanas.</li>
<li><b>Al azar</b>: una permutación cualquiera, para diversidad.</li>
<li><b>Arranque en caliente</b> (días que no son el primero de la semana): la mejor solución del primer día de la zona entra como un individuo más. Las paradas son las mismas y hay menos basura, así que esas rutas también sirven, y el día no puede costar más que el primero. {f"Esta corrida partió de <code>{_e(cor['inicial'])}</code>." if cor.get('inicial') else "Esta corrida no partió de una solución previa."}</li>
</ul>
<p class="nota">Clarke y Wright solo aporta el orden de las paradas: la decodificación vuelve a cortar ese orden en rutas que respetan la capacidad y las {C['MAX_COLLECTION_TIME']:g} h.</p>
</section>

<section id="m-reparar">
<h3>Reparación: recoger al pasar</h3>
<p>Antes de evaluar cada individuo, si el camino hacia la siguiente parada pasa por paradas aún pendientes, se las adelanta en el cromosoma siempre que quepan en la carga y en la jornada de esa ruta. Así el orden imita lo que hace un camión real. {"Activada en esta corrida." if cor.get('reparar', 'si') == 'si' else "Desactivada en esta corrida."}</p>
</section>

<section id="m-ops">
<h3>Selección, cruce y mutación</h3>
<ul>
<li><b>Elitismo</b>: los {n_el} mejores pasan sin cambios a la siguiente generación ({C['ELITE_FRACTION'] * 100:.0f} % de la población).</li>
<li><b>Selección</b>: cada padre se elige al azar entre los {n_pa} mejores ({C['PARENT_POOL_FRACTION'] * 100:.0f} % de la población).</li>
<li><b>Cruce por subrecorridos cercanos</b>: se toma una parada al azar y sus {C['CROSSOVER_K_NEIGHBORS']} paradas más cercanas; el hijo las conserva en las posiciones del padre 1 y completa el resto en el orden del padre 2.</li>
<li><b>Mutación</b>, con probabilidad {C['MUTATION_PROBABILITY']:g}, una de dos al 50 %: <i>intercambio cercano</i> (cambia una parada con una de sus 15 más cercanas) o <i>inversión 2-opt</i> (invierte un tramo del cromosoma solo si acorta el recorrido).</li>
</ul>
</section>

<section id="m-ciclo">
<h3>Ciclo del algoritmo</h3>
<ol class="pasos">
<li>Crear la población inicial.</li>
<li>Reparar y evaluar cada individuo (decodificación y aptitud); guardar la mejor solución.</li>
<li>Ordenar por aptitud; la nueva población empieza con la élite.</li>
<li>Completarla con hijos: dos padres, cruce y mutación.</li>
<li>Repetir desde 2 hasta {cor.get('generaciones') or C['GENERATIONS']} generaciones{f", o antes si pasan {cor['sin_mejora']} sin mejorar la mejor solución" if cor.get('sin_mejora') else ""}; cada {C['CHECKPOINT_EVERY']} se guarda la mejor solución en <code>resultados/</code>.{f" Esta corrida terminó en la generación {cor.get('generacion', 0) + 1}." if cor.get('generacion') is not None else ""}</li>
<li>Verificar que la mejor solución cubra todos los puntos originales.</li>
</ol>
</section>

<section id="m-param">
<h3>Parámetros del algoritmo</h3>
<table class="compacta texto2">
<tr><th>Parámetro</th><th>Valor</th><th>Fuente</th></tr>
<tr><td>Población</td><td>{pob}</td><td>argumento --population</td></tr>
<tr><td>Generaciones</td><td>hasta {cor.get('generaciones') or C['GENERATIONS']}{f"; corrió {cor.get('generacion', 0) + 1}" if cor.get('generacion') is not None else ""}</td><td>argumento --generations</td></tr>
<tr><td>Parada sin mejora</td><td>{cor.get('sin_mejora') or "no"}</td><td>argumento --sin-mejora: generaciones sin mejorar antes de parar</td></tr>
<tr><td>Semilla</td><td>{cor.get('semilla')}</td><td>argumento --seed: misma semilla, mismo resultado</td></tr>
<tr><td>Élite</td><td>{n_el} ({C['ELITE_FRACTION'] * 100:.0f} %)</td><td>{_ref('heredado')}</td></tr>
<tr><td>Grupo de padres</td><td>{n_pa} ({C['PARENT_POOL_FRACTION'] * 100:.0f} %)</td><td>{_ref('heredado')}</td></tr>
<tr><td>Probabilidad de mutación</td><td>{C['MUTATION_PROBABILITY']:g}</td><td>{_ref('heredado')} (el código heredado mutaba siempre)</td></tr>
<tr><td>Vecinos en el cruce</td><td>{C['CROSSOVER_K_NEIGHBORS']}</td><td>{_ref('heredado')}</td></tr>
<tr><td>Individuos de Clarke y Wright; azar</td><td>{C['CW_INDIVIDUALS']}; {C['CW_RANDOMNESS']:g}</td><td>{_ref('heredado')}</td></tr>
<tr><td>Fracción de vecino más cercano; azar</td><td>{C['NN_FRACTION']:g}; {C['NN_RANDOMNESS']:g}</td><td>{_ref('heredado')}</td></tr>
</table>
</section>

<section id="m-supuestos">
<h3>Supuestos por confirmar</h3>
<ul>
<li>Rendimiento ({C['KM_PER_GALLON']:g} km/gal), mantenimiento ({C['MAINTENANCE_USD_PER_KM']:.3f} USD/km) y salarios (pisos legales): sin datos públicos de la EMAC.</li>
<li>Tiempo en el relleno ({C['LANDFILL_TIME_H'] * 60:g} min por viaje): medido en otros rellenos, no en Pichacay.</li>
<li>La velocidad de recolección ({C['SPEED_COLLECTING']:g} km/h) incluye las paradas.</li>
<li>Solo basura domiciliaria urbana: no incluye mercados, grandes generadores, barrido ni la zona rural.</li>
<li>No se incluye el costo fijo del vehículo (depreciación, seguro) ni horas extra.</li>
<li>Las descargas ocurren al llenarse el camión; el split no elige el mejor lugar para descargar.</li>
<li>Reparto de la basura por zona (D11): los habitantes de cada parroquia se reparten entre las zonas por área, como si la densidad fuera uniforme dentro de la parroquia. Comparado con WorldPop, sobrestima la zona 7 y subestima la 1 (docs/02_demanda.md).</li>
<li>La hora de cada evento supone que cada ruta empieza a recoger al inicio del horario de la zona.</li>
<li>CO: factor europeo para camiones pesados, no medido en la flota de la EMAC.</li>
</ul>
</section>
</div></div>
'''


# ---------------------------------------------------------------------------
# Página
# ---------------------------------------------------------------------------
PESTANAS = [('mapa', 'Mapa de rutas'), ('resumen', 'Resumen'), ('viajes', 'Viajes'),
            ('modelo', 'Modelo y algoritmo'), ('fuentes', 'Fuentes')]


SOLO_EXPERTO = ' class="solo-experto"'


def pagina(D):
    cor = D['corrida']
    des = D['desglose']
    n = len(D['camiones'])
    titulo = (f"{texto_zona(D.get('zona_info'), cor)}: "
              f"{n} rutas, {_n(des['km'], 1)} km, {_n(des['costo_usd'], 2)} USD")
    tabs = "".join(f'<button role="tab" id="t-{k}" aria-controls="p-{k}" aria-selected="false" tabindex="-1"'
                   f'{SOLO_EXPERTO if k in ("modelo", "fuentes") else ""}>{t}</button>'
                   for k, t in PESTANAS)
    datos_js = dict(
        camiones=[dict(id=c['id'], color=color_camion(c['id']), trazo=trazo_camion(c['id']),
                       clientes=c['clientes'], kg=round(c['kg'], 1), horas=round(c['horas'], 4),
                       desfase=desfase_h(D, c), pista=c['pista'], estados=c['estados'], cargas=c['cargas'],
                       km={t: round(v, 3) for t, v in c['km'].items()}, costo=round(c['costo'], 2), viajes=c['viajes'], paradas=c['paradas'],
                       lineas=c['lineas']) for c in D['camiones']],
        garaje=D['garaje'], relleno=D['relleno'], tipos=TIPOS, nombre_tipo=NOMBRE_TIPO, estados=ESTADOS,
        cap_kg=CONFIG['MAX_CAPACITY'] * 1000, jornada=round(jornada_efectiva_h(), 2),
        c_km=D['c_km'], c_cam=D['c_cam'], km_gal=CONFIG['KM_PER_GALLON'], limite=D.get('limite'))
    cuerpo = f'''
<header class="barra">
<div class="titulo"><h1>Rutas de recolección</h1><p>{_e(titulo)}<span class="solo-experto"> · semilla {_e(cor.get('semilla'))}</span></p>{vista.BOTONES}</div>
<nav class="pestanas" role="tablist" aria-label="Secciones">{tabs}</nav>
</header>
<main>
<section class="panel panel-mapa" id="p-mapa" role="tabpanel" aria-labelledby="t-mapa" hidden>
<aside class="lateral">
<dl class="cifras">
<div><dt>Costo</dt><dd>{_n(des['costo_usd'], 0)} USD</dd></div>
<div><dt>Rutas</dt><dd>{n} de {CONFIG['MAX_TRUCKS']}</dd></div>
<div><dt>Distancia</dt><dd>{_n(des['km'], 0)} km</dd></div>
<div><dt>Basura</dt><dd>{D['kg_total'] / 1000:,.1f} t</dd></div>
</dl>
<div class="grupo"><h3>Rutas</h3>
<div class="botones"><button type="button" id="todos">Mostrar todos</button><button type="button" id="ninguno">Ocultar todos</button></div>
<ul class="lista-cam" id="lista-cam"></ul>
<p class="nota-p">1 a 8: línea continua; 9 a 16: guiones; 17 a 24: puntos.</p>
</div>
<div class="grupo"><h3>Capas</h3>
<label class="capa"><input type="checkbox" id="c-traslados" checked><i class="sw linea" style="background:#63706B"></i>Traslados (garaje y relleno)</label>
<label class="capa"><input type="checkbox" id="c-paradas" checked><i class="sw" style="background:#63706B"></i>Paradas</label>
<label class="capa"><input type="checkbox" id="c-limite" checked><i class="sw linea" style="background:#2C3531"></i>Límite urbano</label>
</div>
<fieldset class="fondos"><legend>Fondo del mapa</legend><div id="fondos"></div>
<p class="aviso" id="aviso-fondo" hidden>Este fondo no carga. Pruebe otro, o abra la página con --servir.</p></fieldset>
<form class="clave" id="clave-form"><label for="clave-carto">Clave de CARTO (opcional)</label>
<div><input id="clave-carto" autocomplete="off" placeholder="pegue su clave"><button type="submit">Guardar</button></div>
<small>Queda solo en este navegador.</small></form>
</aside>
<div class="zona-mapa"><div id="mapa" class="mapa-grande" tabindex="0" aria-label="Mapa de rutas"></div>
<div class="info" id="info" aria-live="polite"><h4>Cómo leer el mapa</h4>
<p>Cada color es una ruta: un camión con su tripulación en este turno. Elija una en la lista o haga clic en su recorrido para ver sus viajes, su carga y su jornada, y para reproducir su recorrido con su horario.</p>
<p class="vacio">Clic en una parada: su orden, su basura y la hora de llegada.</p></div></div>
</section>
<section class="panel" id="p-resumen" role="tabpanel" aria-labelledby="t-resumen" hidden>{panel_resumen(D)}</section>
<section class="panel" id="p-viajes" role="tabpanel" aria-labelledby="t-viajes" hidden>{panel_viajes(D)}</section>
<section class="panel panel-modelo" id="p-modelo" role="tabpanel" aria-labelledby="t-modelo" hidden>{panel_modelo(D)}</section>
<section class="panel" id="p-fuentes" role="tabpanel" aria-labelledby="t-fuentes" hidden>
<h2>Fuentes</h2>{_lista_fuentes()}</section>
</main>'''
    return (PLANTILLA.replace('__CUERPO__', cuerpo + vista.GUION).replace('/*VISTA*/', vista.CSS + '.titulo .vista { margin-left:auto; }')
            .replace('__DATOS__', json.dumps(datos_js, ensure_ascii=False, separators=(',', ':'))))


PLANTILLA = r"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rutas de recolección</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<style>
:root {
  --papel: #F5F6F3; --blanco: #FCFDFB; --tinta: #2C3531; --tenue: #63706B; --linea: #E2E6E0;
  --domo: #5C85AD; --domo-txt: #3F6690; --ocre: #C89B63; --excl: #A8525C; --fondo-mapa: #EEF1EC; --alto-barra: 104px;
}
/*VISTA*/
* { box-sizing: border-box; }
body { margin: 0; background: var(--papel); color: var(--tinta);
  font: 400 16px/1.6 Inter, system-ui, sans-serif; font-variant-numeric: tabular-nums; }
a { color: var(--domo-txt); }
:focus-visible { outline: 3px solid var(--ocre); outline-offset: 2px; }
.barra { position: sticky; top: 0; z-index: 1100; background: var(--blanco); color: var(--tinta); border-bottom: 2px solid #DCE2DA; box-shadow: 0 2px 8px rgba(45,58,52,.04); }
.titulo { display: flex; gap: 16px; align-items: baseline; flex-wrap: wrap; padding: 12px 24px 4px; }
.titulo h1 { font-size: 22px; font-weight: 700; letter-spacing: -0.01em; margin: 0; }
.titulo p { margin: 0; color: var(--tenue); font-size: 14px; }
.pestanas { display: flex; gap: 2px; padding: 0 16px; overflow-x: auto; }
.pestanas button { font: 600 14px Inter, sans-serif; color: var(--tenue); background: none;
  border: 0; border-bottom: 3px solid transparent; padding: 10px 10px 9px; cursor: pointer; white-space: nowrap; }
.pestanas button:hover { color: var(--tinta); }
.pestanas button[aria-selected="true"] { color: var(--domo-txt); border-bottom-color: var(--domo); }
.panel { max-width: 940px; margin: 0 auto; padding: 32px 24px 64px; }
.panel[hidden] { display: none; }
.panel > p, .panel > ul { max-width: 72ch; }
h2 { font-size: 28px; line-height: 1.2; font-weight: 700; letter-spacing: -0.01em; margin: 0 0 16px; }
h3 { font-size: 19px; margin: 34px 0 8px; }
.entrada { font-size: 18px; max-width: 70ch; }
.nota { color: var(--tenue); font-size: 15px; max-width: 72ch; }
.aviso { background: #FAF3E8; border-left: 3px solid var(--ocre); padding: 8px 12px; font-size: 15px; max-width: 72ch; }
.ficha { margin: 4px 0 14px; padding: 18px 0 6px; border-top: 2px solid #DCE2DA; }
.valores { display: flex; flex-wrap: wrap; gap: 8px 44px; }
.valor .num { font-size: 46px; line-height: 1; font-weight: 700; letter-spacing: -0.02em; }
.valor:first-child .num { color: var(--domo-txt); }
.valor .uni { font-size: 18px; font-weight: 600; }
.valor .que { display: block; font-size: 14px; color: var(--tenue); margin-top: 4px; }
.ecs { display: grid; grid-template-columns: max-content max-content minmax(0, 1fr); gap: 6px 10px;
  font-size: 18px; line-height: 1.45; align-items: baseline; }
.ec { display: contents; }
.ec .izq { text-align: right; font-weight: 600; }
.ec.rem .der { color: var(--domo-txt); }
.ec.rem .der b { color: var(--tinta); }
.ec .desc { display: block; font-size: 13px; line-height: 1.35; color: var(--tenue); margin-top: 2px; }
.ec + .ec:not(.rem) > * { padding-top: 10px; }
.embudo { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); margin: 18px 0 8px; border-top: 1px solid var(--linea); }
.embudo div { padding: 10px 16px 6px 0; }
.embudo dt { font-size: 14px; color: var(--tenue); }
.embudo dd { margin: 2px 0 0; font-size: 22px; font-weight: 700; }
table { border-collapse: collapse; width: 100%; font-size: 15px; margin: 12px 0; }
th, td { text-align: right; padding: 6px 10px; border-bottom: 1px solid var(--linea); vertical-align: top; }
th:first-child, td:first-child { text-align: left; }
th { font-weight: 600; color: #4A5752; background: #EEF1EC; border-bottom: 1px solid var(--linea); }
td { background: var(--blanco); }
.grafico { background: var(--blanco); border: 1px solid var(--linea); border-radius: 10px; box-shadow: 0 2px 8px rgba(45,58,52,.04); padding: 14px 16px; }
details.pliegue { margin: 14px 0; } details.pliegue > summary { cursor: pointer; color: var(--domo-txt); font-weight: 600; }
tr:nth-child(even) td { background: #F8FAF7; }
tr.suma td { font-weight: 700; border-top: 2px solid var(--tinta); }
tr.fin td { color: var(--tenue); border-bottom: 2px solid var(--linea); }
.texto2 td:nth-child(2), .texto2 th:nth-child(2) { text-align: left; }
td { white-space: nowrap; } td:first-child, table.vars td, .texto2 td:nth-child(2) { white-space: normal; }
.viajes td:nth-child(2), .viajes td:nth-child(3), .viajes th:nth-child(2), .viajes th:nth-child(3) { text-align: left; }
.param td:last-child { text-align: left; font-weight: 600; }
table.vars { font-size: 14.5px; }
table.vars td, table.vars th { text-align: left; }
table.vars td.sim { width: 6.5em; font-weight: 600; white-space: nowrap; }
table.vars td.v { white-space: nowrap; font-weight: 600; }
.conf { display: block; width: fit-content; max-width: 100%; font-size: 12.5px; line-height: 1.4; padding: 1px 6px; border-radius: 3px; margin-top: 3px; }
table.vars th:last-child { width: 30%; }
.conf.alta { background: #E6EFEA; } .conf.media { background: #FAF3E8; } .conf.baja { background: #F7E9E8; }
.tabla-ancha { overflow-x: auto; }
.cita { text-decoration: none; font-size: 14px; }
.fuentes { font-size: 15px; padding-left: 24px; }
.fuentes li { margin-bottom: 8px; scroll-margin-top: calc(var(--alto-barra) + 12px); }
.fuentes a { word-break: break-all; }
figure.grafico { margin: 14px 0 20px; }
figure.grafico svg { width: 100%; display: block; }
.svg-horario .etq { font-size: 12px; fill: #2C3531; }
.svg-horario .eje { font-size: 11px; fill: #63706B; }
.leyenda-h { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 13px; color: #63706B; margin-top: 6px; }
.leyenda-h .sw { border-radius: 2px; }
svg .lbl { font: 400 13px Inter, sans-serif; fill: var(--tinta); }
svg .val { font: 600 13px Inter, sans-serif; fill: var(--tinta); }
svg .tick { font: 400 11px Inter, sans-serif; fill: var(--tenue); }
svg .grid { stroke: var(--linea); }
svg .ref { stroke: var(--tinta); stroke-dasharray: 4 3; stroke-width: 1.5; }
.pasos { padding-left: 22px; }
.panel-modelo { max-width: 1180px; }
.modelo { display: grid; grid-template-columns: 220px minmax(0, 1fr); gap: 40px; }
.indice { position: sticky; top: calc(var(--alto-barra) + 24px); align-self: start; font-size: 14px; }
.indice ol { list-style: none; padding: 0; margin: 0; border-left: 2px solid var(--linea); }
.indice a { display: block; padding: 4px 0 4px 14px; color: var(--tenue); text-decoration: none; }
.indice a:hover { color: var(--domo-txt); }
.cuerpo section { scroll-margin-top: calc(var(--alto-barra) + 16px); }
.cuerpo > section > p, .cuerpo > section > ul { max-width: 72ch; }
.panel-mapa { max-width: none; padding: 0; display: grid; grid-template-columns: 330px 1fr;
  height: calc(100vh - var(--alto-barra)); }
.lateral { overflow-y: auto; background: var(--blanco); border-right: 1px solid var(--linea); padding: 16px; font-size: 14px; }
.zona-mapa { position: relative; min-height: 0; }
.mapa-grande { height: 100%; background: var(--fondo-mapa); }
.cifras { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 12px; margin: 0 0 12px;
  padding-bottom: 12px; border-bottom: 1px solid var(--linea); }
.cifras dt { font-size: 12px; color: var(--tenue); }
.cifras dd { margin: 0; font-size: 21px; font-weight: 700; }
.grupo { margin: 0 0 12px; }
.grupo h3 { font-size: 13px; font-weight: 600; color: var(--tenue); margin: 10px 0 6px; }
.botones { display: flex; gap: 6px; margin-bottom: 6px; }
.botones button, .reproducir { font: 600 13px Inter, sans-serif; border: 1px solid var(--linea); background: var(--blanco);
  border-radius: 6px; padding: 4px 10px; cursor: pointer; color: var(--tinta); }
.botones button:hover { border-color: var(--tenue); }
.lista-cam { list-style: none; margin: 0; padding: 0; }
.lista-cam li { display: flex; align-items: center; gap: 8px; border-top: 1px solid var(--linea); padding: 5px 0; }
.lista-cam input { margin: 0; accent-color: var(--domo); }
.lista-cam button { flex: 1; display: flex; justify-content: space-between; gap: 8px; text-align: left; font: inherit;
  background: none; border: 0; padding: 2px 0; cursor: pointer; color: var(--tinta); }
.lista-cam button:hover b { color: var(--domo-txt); }
.lista-cam li.activo { background: #EAF1F7; }
.lista-cam small { color: var(--tenue); white-space: nowrap; }
.lista-cam svg { flex: none; }
.nota-p { font-size: 12px; color: var(--tenue); margin: 6px 0 0; }
.capa { display: flex; align-items: center; gap: 8px; padding: 3px 0; cursor: pointer; }
.capa input { margin: 0; accent-color: var(--domo); }
.sw { display: inline-block; width: 12px; height: 12px; border-radius: 50%; flex: none; margin-right: 6px; vertical-align: -1px; }
.sw.linea { border-radius: 2px; height: 4px; width: 16px; vertical-align: 3px; }
.fondos { border: 0; padding: 0; margin: 12px 0; }
.fondos legend { font-size: 13px; font-weight: 600; color: var(--tenue); padding: 0; margin-bottom: 4px; }
.fondos label { display: block; padding: 2px 0; cursor: pointer; }
.fondos small { color: var(--tenue); }
.clave { margin: 8px 0 4px; }
.clave label { font-size: 13px; font-weight: 600; color: var(--tenue); }
.clave div { display: flex; gap: 6px; margin: 3px 0; }
.clave input { flex: 1; min-width: 0; font: inherit; padding: 4px 6px; border: 1px solid var(--linea); border-radius: 4px; }
.clave button { font: 600 13px Inter, sans-serif; border: 0; border-radius: 4px; background: var(--domo-txt); color: #fff; padding: 4px 10px; cursor: pointer; }
.clave small { display: block; font-size: 12px; color: var(--tenue); }
.info { position: absolute; z-index: 1000; top: 12px; right: 12px; width: 390px; max-height: calc(100% - 60px);
  overflow-y: auto; background: rgba(255,255,255,.97); border: 1px solid var(--linea); border-radius: 6px;
  padding: 10px 12px; font-size: 14px; box-shadow: 0 2px 8px rgba(28,43,54,.12); }
.info .cerrar { float: right; border: 0; background: none; font-size: 20px; line-height: 1; cursor: pointer; color: var(--tenue); }
.info h4 { margin: 0 0 4px; font-size: 16px; }
.info dl { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: 3px 10px; margin: 6px 0; }
.info dt { color: var(--tenue); } .info dd { margin: 0; text-align: right; font-weight: 600; }
.info table { font-size: 12.5px; margin: 6px 0; }
.info th, .info td { padding: 3px 4px; }
.vacio { color: var(--tenue); }
.barra-j { position: relative; height: 18px; background: #EEF1EC; border-radius: 3px; margin: 6px 0 2px; overflow: hidden; }
.barra-j span { position: absolute; top: 0; bottom: 0; }
.barra-j i { position: absolute; top: -2px; bottom: -2px; width: 2px; background: var(--tinta); }
.reproducir { margin: 6px 0; background: var(--domo-txt); color: #fff; border-color: var(--domo-txt); }
.reproducir:hover { background: #34567A; }
.anim { display: grid; grid-template-columns: auto 1fr; gap: 4px 10px; align-items: center; margin-top: 6px; font-size: 13px; }
.anim:empty { display: none; }
.anim .reloj { font: 700 26px Inter, sans-serif; font-variant-numeric: tabular-nums; grid-row: span 2; }
.anim .carga { grid-column: 1 / -1; height: 8px; background: var(--linea); border-radius: 4px; overflow: hidden; }
.anim .carga i { display: block; height: 100%; width: 0; background: #C89B63; }
.anim .ctl { grid-column: 1 / -1; display: flex; gap: 10px; align-items: center; }
.anim .ctl button, .anim .ctl select { font: inherit; }
.leaflet-container { font: 400 13px/1.4 Inter, sans-serif; }
@media (max-width: 860px) {
  .modelo { grid-template-columns: minmax(0, 1fr); }
  .indice { position: static; }
}
@media (max-width: 760px) {
  .titulo { padding: 10px 16px 2px; } .titulo h1 { font-size: 18px; }
  .panel { padding: 24px 16px 48px; }
  .panel-mapa { display: flex; flex-direction: column-reverse; height: auto; }
  .zona-mapa, .mapa-grande { height: 62vh; }
  .info { left: 8px; right: 8px; width: auto; top: auto; bottom: 28px; max-height: 45%; }
  .lateral { border-right: 0; border-top: 1px solid var(--linea); }
  .embudo { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .valor .num { font-size: 34px; }
  .ecs { font-size: 15px; }
  table { font-size: 13px; } th, td { padding: 5px 6px; }
}
@media (prefers-reduced-motion: reduce) { * { scroll-behavior: auto !important; } }
</style>
</head>
<body>
__CUERPO__
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script src="clave_carto.js"></script>
<script>
const D = __DATOS__;
const fmt = (x, d = 1) => Number(x).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const hm = h => { const m = Math.round(h * 60); return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')} min`; };
const reloj = h => { let m = Math.round(h * 60); const d = Math.floor(m / 1440); m -= d * 1440;
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}` + (d > 0 ? ' (+1)' : ''); };
const TINTA = '#2C3531';

// ---------- Pestañas ----------
const tabs = [...document.querySelectorAll('[role="tab"]')];
const enVista = t => esExperto() || !t.classList.contains('solo-experto');
let mapa = null;
function mostrar(id, enfocar) {
  const pedida = document.getElementById('t-' + id);
  if (pedida && !enVista(pedida)) id = 'mapa';
  tabs.forEach(t => { const on = t.id === 't-' + id;
    t.setAttribute('aria-selected', on); t.tabIndex = on ? 0 : -1;
    document.getElementById(t.getAttribute('aria-controls')).hidden = !on;
    if (on && enfocar) t.focus(); });
  if (id === 'mapa') { iniciarMapa(); setTimeout(() => mapa.invalidateSize(), 0); }
  if (location.hash !== '#' + id) history.replaceState(null, '', '#' + id);
}
document.addEventListener('vista', () => { const t = tabs.find(x => x.getAttribute('aria-selected') === 'true'); if (t) mostrar(t.id.slice(2)); });
tabs.forEach(t => {
  t.addEventListener('click', () => { mostrar(t.id.slice(2)); window.scrollTo(0, 0); });
  t.addEventListener('keydown', e => {
    const vis = tabs.filter(enVista), i = vis.indexOf(t);
    const j = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : null;
    if (j === null) return;
    e.preventDefault(); mostrar(vis[(j + vis.length) % vis.length].id.slice(2), true);
  });
});
document.querySelectorAll('[data-ir]').forEach(a => a.addEventListener('click', e => {
  e.preventDefault(); mostrar(a.dataset.ir);
  const destino = document.querySelector(a.getAttribute('href'));
  if (destino) setTimeout(() => destino.scrollIntoView(), 0);
}));

// ---------- Geometría ----------
function decodificar(arr) {
  const out = []; let x = 0, y = 0;
  for (let i = 0; i < arr.length; i += 2) { x += arr[i]; y += arr[i + 1]; out.push([y / 1e5, x / 1e5]); }
  return out;
}
D.camiones.forEach(c => c.lineas.forEach(l => { l.pts = decodificar(l[2]); }));
const ES_TRASLADO = t => D.tipos[t] !== 'recoleccion';

// ---------- Mapa ----------
let lienzo, capaLimite, capaEsp, info, AYUDA, enfocado = null, anim = null;
const capas = {};   // id camión -> { rec, tras, par }
const visible = new Set(D.camiones.map(c => c.id));
function estiloLinea(c, traslado) {
  const atenuar = enfocado !== null && enfocado !== c.id;
  return { renderer: lienzo, color: c.color, weight: traslado ? 1.6 : (enfocado === c.id ? 4.5 : 3),
    opacity: atenuar ? 0.12 : (traslado ? 0.55 : 0.9), dashArray: traslado ? '4 6' : (c.trazo || null) };
}
function crearCapas(c) {
  const rec = L.layerGroup(), tras = L.layerGroup(), par = L.layerGroup();
  c.lineas.forEach(l => { const t = ES_TRASLADO(l[0]);
    L.polyline(l.pts, estiloLinea(c, t)).on('click', () => enfocar(c.id)).addTo(t ? tras : rec); });
  c.paradas.forEach((p, i) => L.circleMarker([p[1], p[0]], { renderer: lienzo, radius: 3, stroke: true, color: '#fff',
    weight: 1, fillColor: c.color, fillOpacity: 0.95 }).on('click', () => clicParada(c, i)).addTo(par));
  capas[c.id] = { rec, tras, par };
}
function restyle() {
  D.camiones.forEach(c => { const k = capas[c.id]; if (!k) return;
    k.rec.eachLayer(l => l.setStyle(estiloLinea(c, false)));
    k.tras.eachLayer(l => l.setStyle(estiloLinea(c, true)));
    const atenuar = enfocado !== null && enfocado !== c.id;
    k.par.eachLayer(l => l.setStyle({ fillOpacity: atenuar ? 0.1 : 0.95, opacity: atenuar ? 0.1 : 1 }));
    if (enfocado === c.id) { k.rec.eachLayer(l => l.bringToFront()); k.par.eachLayer(l => l.bringToFront()); }
  });
}
function actualizarVisibles() {
  const tras = document.getElementById('c-traslados').checked, par = document.getElementById('c-paradas').checked;
  D.camiones.forEach(c => { const k = capas[c.id]; const on = visible.has(c.id);
    [[k.rec, on], [k.tras, on && tras], [k.par, on && par]].forEach(([g, v]) => {
      if (v && !mapa.hasLayer(g)) g.addTo(mapa); if (!v && mapa.hasLayer(g)) mapa.removeLayer(g); });
    const cb = document.getElementById('v-' + c.id); if (cb) cb.checked = on; });
}
function muestraLinea(c) {
  return `<svg width="22" height="10" aria-hidden="true"><line x1="1" y1="5" x2="21" y2="5" stroke="${c.color}" stroke-width="3" ${c.trazo ? `stroke-dasharray="${c.trazo.split(' ').map(v => v / 2).join(' ')}"` : ''}/></svg>`;
}
function listaCamiones() {
  document.getElementById('lista-cam').innerHTML = D.camiones.map(c =>
    `<li id="li-${c.id}"><input type="checkbox" id="v-${c.id}" checked aria-label="Mostrar la ruta ${c.id}">${muestraLinea(c)}` +
    `<button type="button" data-cam="${c.id}"><b>Ruta ${c.id}</b><small>${c.viajes.length} viaje${c.viajes.length > 1 ? 's' : ''}, ${fmt(c.kg / 1000, 1)} t, ${hm(c.horas)}</small></button></li>`).join('');
  D.camiones.forEach(c => {
    document.getElementById('v-' + c.id).addEventListener('change', e => {
      if (e.target.checked) visible.add(c.id); else visible.delete(c.id); actualizarVisibles(); });
  });
  document.querySelectorAll('[data-cam]').forEach(b => b.addEventListener('click', () => enfocar(+b.dataset.cam)));
}
function limitesCamion(c) {
  const b = L.latLngBounds([]); c.lineas.forEach(l => { if (!ES_TRASLADO(l[0])) l.pts.forEach(p => b.extend(p)); });
  c.paradas.forEach(p => b.extend([p[1], p[0]]));
  return b;
}
function verInfo(h) { info.innerHTML = '<button type="button" class="cerrar" aria-label="Cerrar" onclick="desenfocar()">×</button>' + h; }
function filas(pares) { return '<dl>' + pares.map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join('') + '</dl>'; }
function enfocar(id) {
  pararAnim();
  const c = D.camiones.find(k => k.id === id); enfocado = id;
  if (!visible.has(id)) { visible.add(id); actualizarVisibles(); }
  document.querySelectorAll('.lista-cam li').forEach(li => li.classList.toggle('activo', li.id === 'li-' + id));
  restyle();
  const ancho = window.innerWidth > 760;
  mapa.fitBounds(limitesCamion(c), { paddingTopLeft: [30, 30], paddingBottomRight: [ancho ? 420 : 30, ancho ? 30 : 260], maxZoom: 16 });
  const kmRec = c.km.recoleccion, kmTot = c.km.total;
  const anchoJ = Math.min(100, c.horas / D.jornada * 100);
  const hv = h => c.desfase === null ? hm(h) : reloj(h + c.desfase);
  const filasV = c.viajes.map((v, j) => `<tr><td>${j + 1}</td><td>${v.clientes}</td><td>${fmt(v.kg, 0)}</td>` +
    `<td>${fmt(v.kg / D.cap_kg * 100, 0)} %</td><td>${fmt(v.km, 1)}</td><td>${hv(v.rec_inicio_h)}–${hv(v.rec_fin_h)}</td></tr>`).join('');
  verInfo(`<h4>${muestraLinea(c)} Ruta ${c.id}</h4>` + filas([
    ['Paradas', c.clientes.toLocaleString('en-US')], ['Basura', fmt(c.kg / 1000, 2) + ' t'],
    ['Distancia', `${fmt(kmTot, 1)} km <small>(${fmt(kmRec, 1)} recolectando)</small>`],
    ['Jornada', c.desfase === null ? hm(c.horas) : `${hv(0)} a ${hv(c.horas)} <small>(${hm(c.horas)})</small>`],
    ['Diésel', fmt(kmTot / D.km_gal, 1) + ' gal'],
    ['Costo', `${fmt(c.costo, 2)} USD`]]) +
    `<div class="barra-j" title="Jornada: ${hm(c.horas)} de ${D.jornada} h"><span style="left:0;width:${anchoJ}%;background:${c.color}"></span><i style="left:calc(100% - 2px)"></i></div>` +
    `<p class="vacio" style="font-size:12px;margin:0">Jornada usada: ${fmt(c.horas / D.jornada * 100, 0)} % de ${D.jornada} h</p>` +
    `<table><thead><tr><th>Viaje</th><th>Paradas</th><th>kg</th><th>Cap.</th><th>km</th><th>Recolección</th></tr></thead><tbody>${filasV}</tbody></table>` +
    `<p style="font-size:12px" class="vacio">Costo: ${fmt(kmTot, 1)} km × ${fmt(D.c_km, 3)} USD/km + ${fmt(D.c_cam, 2)} USD de tripulación.</p>` +
    `<button type="button" class="reproducir" id="btn-anim">Reproducir el recorrido con su horario</button><div id="estado-anim" class="anim"></div>`);
  document.getElementById('btn-anim').addEventListener('click', () => reproducir(c));
}
function desenfocar() { pararAnim(); enfocado = null; restyle(); info.innerHTML = AYUDA;
  document.querySelectorAll('.lista-cam li').forEach(li => li.classList.remove('activo')); }
function clicParada(c, i) {
  const p = c.paradas[i];
  if (enfocado !== c.id) enfocar(c.id);
  L.popup({ maxWidth: 260 }).setLatLng([p[1], p[0]]).setContent(
    `<b>Ruta ${c.id}, parada ${i + 1} de ${c.paradas.length}</b><br>Viaje ${p[3]}<br>${fmt(p[2], 1)} kg<br>` +
    (c.desfase === null ? `Llega a las ${hm(p[4])} de jornada` : `Llega a las ${reloj(p[4] + c.desfase)}`)).openOn(mapa);
}
// Animación: la ruta recorre las calles con el tiempo de la simulación, con reloj y carga.
const TEXTO_ESTADO = { salida: 'Del garaje a la zona', recoleccion: 'Recolectando', al_relleno: 'Hacia el relleno',
  desde_relleno: 'Del relleno a la zona', regreso: 'Regreso al garaje', descarga: 'Descargando en Pichacay', fin: 'En el garaje' };
function decodPista(c) { const o = []; let x = 0, y = 0, t = 0;
  for (let i = 0; i < c.length; i += 3) { x += c[i]; y += c[i + 1]; t += c[i + 2]; o.push([y / 1e5, x / 1e5, t]); } return o; }
function pares(a) { const o = []; for (let i = 0; i < a.length; i += 2) o.push([a[i], a[i + 1]]); return o; }
function buscar(arr, t, k) { let lo = 0, hi = arr.length - 1;   // último índice con arr[i][k] <= t
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (arr[m][k] <= t) lo = m; else hi = m - 1; } return lo; }
function posicion(p, t) { const i = buscar(p, t, 2), a = p[i], b = p[Math.min(i + 1, p.length - 1)];
  const u = b[2] > a[2] ? Math.min(1, Math.max(0, (t - a[2]) / (b[2] - a[2]))) : 0;
  return [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, i]; }
const relojTxt = s => reloj(s / 3600);
function pararAnim() { if (anim) { cancelAnimationFrame(anim.raf); mapa.removeLayer(anim.m); if (anim.estela) mapa.removeLayer(anim.estela); anim = null; } }
function reproducir(c) {
  pararAnim();
  const p = decodPista(c.pista), est = pares(c.estados), car = pares(c.cargas);
  const t1 = p[p.length - 1][2], des = c.desfase === null ? null : c.desfase * 3600;
  const reducido = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const m = L.circleMarker(p[0], { radius: 8, color: '#fff', weight: 3, fillColor: TINTA, fillOpacity: 1 }).addTo(mapa);
  const estela = L.polyline([p[0]], { color: TINTA, weight: 3, opacity: .7, interactive: false }).addTo(mapa);
  const caja = document.getElementById('estado-anim');
  let vel = Math.max(60, t1 / 40), t = 0, previo = performance.now(), pausa = false, ultimo = 0;
  caja.innerHTML = `<span class="reloj" id="a-reloj"></span><span id="a-estado"></span>
    <span class="carga"><i id="a-carga"></i></span><span id="a-kg" class="vacio"></span>
    <span class="ctl"><button type="button" id="a-pausa">Pausa</button>
    <label>Velocidad <select id="a-vel"><option value="auto">toda la ruta en 40 s</option><option value="60">×60</option><option value="300">×300</option><option value="900">×900</option></select></label></span>`;
  document.getElementById('a-pausa').onclick = e => { pausa = !pausa; e.target.textContent = pausa ? 'Seguir' : 'Pausa'; };
  document.getElementById('a-vel').onchange = e => { vel = e.target.value === 'auto' ? Math.max(60, t1 / 40) : +e.target.value; };
  anim = { m, estela, raf: 0 };
  const paso = ahora => {
    const dt = (ahora - previo) / 1000; previo = ahora;
    if (!pausa) t = reducido ? t1 : Math.min(t1, t + dt * vel);
    const [la, lo, i] = posicion(p, t); m.setLatLng([la, lo]);
    while (ultimo < i) { ultimo++; estela.addLatLng([p[ultimo][0], p[ultimo][1]]); }
    const e = D.estados[est[buscar(est, t, 0)][1]], kg = car.length && t >= car[0][0] ? car[buscar(car, t, 0)][1] : 0;
    document.getElementById('a-reloj').textContent = des === null ? hm(t / 3600) : relojTxt(t + des);
    document.getElementById('a-estado').textContent = TEXTO_ESTADO[e];
    document.getElementById('a-carga').style.width = Math.min(100, kg / D.cap_kg * 100) + '%';
    document.getElementById('a-kg').textContent = `${fmt(kg / 1000, 1)} de ${fmt(D.cap_kg / 1000, 0)} t`;
    if (t < t1) anim.raf = requestAnimationFrame(paso);
  };
  anim.raf = requestAnimationFrame(paso);
}
const FONDOS = [
  { id: 'esri', nombre: 'Gris claro (Esri)', url: 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}',
    o: { attribution: 'Esri, HERE, Garmin, &copy; colaboradores de OpenStreetMap', maxNativeZoom: 16, maxZoom: 20 } },
  { id: 'osm', nombre: 'OpenStreetMap', servidor: true, url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    o: { attribution: '&copy; colaboradores de OpenStreetMap', maxNativeZoom: 19, maxZoom: 20 } },
  { id: 'voyager', nombre: 'CARTO Voyager', carto: true, url: 'https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=',
    o: { attribution: '&copy; colaboradores de OpenStreetMap &copy; CARTO', maxZoom: 20 } },
  { id: 'carto', nombre: 'CARTO claro', carto: true, url: 'https://basemaps.cartocdn.com/rastertiles/light_all/{z}/{x}/{y}{r}.png?key=',
    o: { attribution: '&copy; colaboradores de OpenStreetMap &copy; CARTO', maxZoom: 20 } },
  { id: 'ninguno', nombre: 'Sin fondo' },
];
let fondo = null, claveManual = null;
function claveCarto() {
  if (claveManual !== null) return claveManual;
  try { const k = localStorage.getItem('carto_key'); if (k) return k; } catch (e) {}
  return window.CARTO_KEY || '';
}
function listaFondos() {
  const hay = !!claveCarto(), archivo = location.protocol === 'file:';
  const inicio = hay ? 'carto' : 'esri';
  document.getElementById('fondos').innerHTML = FONDOS.map(f => {
    const falta = f.carto && !hay ? 'requiere clave de CARTO' : (f.servidor && archivo ? 'requiere --servir' : '');
    return `<label><input type="radio" name="fondo" value="${f.id}" ${f.id === inicio ? 'checked' : ''} ${f.carto && !hay ? 'disabled' : ''}> ${f.nombre}` +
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
  fondo = L.tileLayer(f.carto ? f.url + encodeURIComponent(claveCarto()) : f.url, f.o)
    .on('tileerror', () => { if (++errores > 3) document.getElementById('aviso-fondo').hidden = false; }).addTo(mapa);
  fondo.bringToBack();
}
function iniciarMapa() {
  if (mapa) return;
  mapa = L.map('mapa', { preferCanvas: true, zoomSnap: 0.5 });
  lienzo = L.canvas({ padding: 0.3, tolerance: 6 });
  info = document.getElementById('info'); AYUDA = info.innerHTML;
  if (D.limite) capaLimite = L.geoJSON(D.limite, { style: { color: TINTA, weight: 1.2, opacity: .5, fill: false }, interactive: false }).addTo(mapa);
  D.camiones.forEach(crearCapas);
  capaEsp = L.layerGroup([
    L.circleMarker([D.garaje[1], D.garaje[0]], { radius: 9, color: '#fff', weight: 3, fillColor: TINTA, fillOpacity: 1 }).bindTooltip('Garaje', { permanent: true, direction: 'right' }),
    L.circleMarker([D.relleno[1], D.relleno[0]], { radius: 9, color: '#fff', weight: 3, fillColor: '#A8525C', fillOpacity: 1 }).bindTooltip('Relleno de Pichacay', { permanent: true, direction: 'right' }),
  ]).addTo(mapa);
  actualizarVisibles();
  const b = L.latLngBounds([]); D.camiones.forEach(c => b.extend(limitesCamion(c)));
  if (capaLimite) b.extend(capaLimite.getBounds());
  mapa.fitBounds(b, { padding: [16, 16] });
  listaFondos(); listaCamiones();
  document.getElementById('clave-form').addEventListener('submit', e => {
    e.preventDefault(); const k = document.getElementById('clave-carto').value.trim();
    try { if (k) localStorage.setItem('carto_key', k); else localStorage.removeItem('carto_key'); } catch (err) {}
    claveManual = k; listaFondos(); });
  ['c-traslados', 'c-paradas'].forEach(id => document.getElementById(id).addEventListener('change', actualizarVisibles));
  document.getElementById('c-limite').addEventListener('change', e => { if (!capaLimite) return;
    if (e.target.checked) capaLimite.addTo(mapa); else mapa.removeLayer(capaLimite); });
  document.getElementById('todos').addEventListener('click', () => { D.camiones.forEach(c => visible.add(c.id)); actualizarVisibles(); });
  document.getElementById('ninguno').addEventListener('click', () => { visible.clear(); desenfocar(); actualizarVisibles(); });
}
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
# Generar
# ---------------------------------------------------------------------------
def _limite_geojson():
    try:
        import geopandas as gpd
        lim = gpd.read_file(CONFIG['POLIGONO_ZONA_PATH']).to_crs("EPSG:4326")
        lim['geometry'] = lim.geometry.simplify(0.00005)
        return json.loads(lim[['geometry']].to_json())
    except Exception:
        return None


def _zona_info(corrida):
    """Días y horario de la zona de la corrida (None para la ciudad entera)."""
    if corrida.get('zona') is None:
        return None
    try:
        from src.zonas import cargar_zonas, info_zona
        return info_zona(cargar_zonas(), int(corrida['zona']))
    except Exception:                       # sin el archivo de zonas, solo el número
        return {'zona': int(corrida['zona']), 'dias': '?', 'hora_inicio': 0, 'hora_fin': 0}


def texto_zona(zi, corrida):
    if not zi:
        return 'Ciudad entera'
    dia = {'primero': 'primer día de la semana', 'otro': 'otro día'}.get(corrida.get('dia'), corrida.get('dia'))
    return (f"Zona {zi['zona']} ({zi['dias']}, {zi['hora_inicio']:02d}–{zi['hora_fin']:02d} h), {dia}")


def generar(vrp, rutas, corrida, salida, verbose=True):
    """Escribe el reporte HTML de las rutas en `salida`."""
    D = datos_reporte(vrp, rutas, corrida)
    D['limite'] = _limite_geojson()
    D['zona_info'] = _zona_info(corrida)
    os.makedirs(os.path.dirname(salida) or ".", exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        f.write(pagina(D))
    exportar_rutas(D, salida)
    if verbose:
        print(f"\n  Reporte HTML: {salida} ({os.path.getsize(salida) / 1e6:.1f} MB)")
    return D



def _demanda_html(cor, kg_tot, n_paradas):
    """Explicación de la demanda según el reparto de la corrida (docs/02_demanda.md)."""
    pie = (f"Esta corrida: {kg_tot / 1000:,.2f} t en {n_paradas:,} paradas, con "
           f"{cor.get('dias_acumulados', 1.0):g} día(s) acumulado(s). El cálculo está en docs/02_demanda.md.")
    if cor.get('reparto', 'parroquia') == 'zona':
        return f"""<p>Reparto por zona: los habitantes de cada parroquia se reparten entre las zonas de la EMAC según el área de la parroquia que cae en cada una; la basura de la zona es sus habitantes por la generación per cápita de la EMAC, {GPC_URBANA_KG} kg/hab/día {_ref('censo', 'cvc', 'emac_gpc')}, y se reparte en partes iguales entre sus esquinas. Los grandes generadores tienen un servicio aparte.</p>
<div class="ficha"><div class="ecs">
{_ec('<i>P</i><sub>z</sub>', 'Σ<sub>p</sub> <i>P</i><sub>p</sub> × <i>A</i>(p ∩ z) / <i>A</i>(p ∩ zonas)', '', 'P<sub>p</sub>: población de la parroquia (censo 2022, repartido por densidad × área); A: área')}
{_ec('<i>B</i><sub>A</sub>', '<i>P</i><sub>z</sub> × GPC / <i>Q</i><sub>z</sub> × días', '', 'Q: esquinas de la zona; días: días de basura que recoge cada visita')}
</div></div>
<p>La zona de cada esquina es la del polígono de la EMAC que la contiene (o la más cercana). {pie}</p>"""
    return f"""<p>Reparto por parroquia: la basura domiciliaria de cada parroquia es su población por la generación per cápita de la EMAC, {GPC_URBANA_KG} kg/hab/día {_ref('censo', 'cvc', 'emac_gpc')}, y se reparte en partes iguales entre sus esquinas. Los grandes generadores tienen un servicio aparte.</p>
<div class="ficha"><div class="ecs">
{_ec('<i>B</i><sub>p</sub>', '<i>P</i><sub>p</sub> × GPC', '', 'P: población de la parroquia (censo 2022, repartido por densidad × área)')}
{_ec('<i>B</i><sub>A</sub>', '<i>B</i><sub>p</sub> / <i>Q</i><sub>p</sub> × días', '', 'Q: esquinas de la parroquia; días: días de basura que recoge cada visita')}
</div></div>
<p>La zona de cada esquina es la del polígono de la EMAC que la contiene (o la más cercana): decide cuándo se recoge, no cuánta basura hay. {pie}</p>"""

def nombre_html(ruta_plan):
    """reporte_rutas_<...>.html junto al JSON de la corrida."""
    base = os.path.basename(ruta_plan).replace(".json", ".html")
    base = (base.replace("mejor_solucion", "reporte_rutas") if base.startswith("mejor_solucion")
            else "reporte_rutas_" + base)
    return os.path.join(os.path.dirname(ruta_plan) or ".", base)


def reconstruir(plan):
    """Reconstruye la instancia de una corrida guardada (mismos argumentos de main.py)
    y devuelve (vrp, rutas, mapa_compactacion)."""
    import main as programa
    from src.vrp_problem import VRPSystem
    args = argparse.Namespace(fusion_m=plan.get('fusion_m', 80.0),
                              dias_acumulados=plan.get('dias_acumulados', 1.0),
                              zona=plan.get('zona'), dia=plan.get('dia'),
                              # Las corridas anteriores a D11 no guardaban el reparto: eran por parroquia.
                              reparto=plan.get('reparto', 'parroquia'))
    programa.completar_args(args)
    G, clientes, demandas, mapa, _ = programa.preparar_instancia(args)
    garaje = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
    relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
    vrp = VRPSystem(G, clientes, demandas, garaje, relleno)
    por_str = {str(n): n for n in G.nodes}
    faltan = [x for r in plan['rutas'] for x in r if x not in por_str]
    if faltan:
        raise RuntimeError(f"{len(faltan)} paradas del plan no están en el grafo: ¿es el mismo grafo?")
    rutas = [[por_str[x] for x in r] for r in plan['rutas']]
    en_plan = {n for r in rutas for n in r if n != relleno}
    if en_plan != set(clientes):
        raise RuntimeError(
            f"El plan no tiene las mismas paradas que la instancia reconstruida "
            f"({len(set(clientes) - en_plan)} faltan, {len(en_plan - set(clientes))} sobran). ¿Se corrió "
            f"main.py con el mismo grafo y la misma --fusion-m?")
    return vrp, rutas, mapa


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Reporte HTML de las rutas de una corrida guardada")
    ap.add_argument("--plan", default=os.path.join("resultados", "mejor_solucion_seed42.json"),
                    help="JSON guardado por main.py en resultados/")
    ap.add_argument("--salida", default=None,
                    help="Archivo HTML (por defecto, junto al plan: reporte_rutas_...html)")
    ap.add_argument("--servir", action="store_true",
                    help="Abrir el reporte en el navegador desde un servidor local")
    ap.add_argument("--solo-servir", action="store_true",
                    help="No volver a calcular: solo abrir el reporte ya generado")
    ap.add_argument("--puerto", type=int, default=8000,
                    help="Puerto del servidor local (otro número para abrir dos reportes a la vez)")
    ap.add_argument("--carto-key", default=os.environ.get("CARTO_API_KEY"),
                    help="Clave de los mapas base de CARTO (o variable de entorno CARTO_API_KEY). "
                         "Se guarda en clave_carto.js junto al reporte, no en el repositorio")
    a = ap.parse_args()
    salida = a.salida or nombre_html(a.plan)
    if not (a.solo_servir and os.path.exists(salida)):
        if a.solo_servir:
            print(f"  No existe {salida}: se genera ahora.")
        with open(a.plan, encoding="utf-8") as f:
            plan = json.load(f)
        vrp, rutas, mapa = reconstruir(plan)
        from src.compactacion import validar_cobertura
        completa, faltantes = validar_cobertura(rutas, mapa, vrp.city_graph)
        plan['cobertura'] = {'completa': completa, 'faltantes': len(faltantes), 'puntos': len(mapa)}
        generar(vrp, rutas, plan, salida)
    if a.carto_key:
        from src.servidor import guardar_clave_carto
        guardar_clave_carto(os.path.dirname(os.path.abspath(salida)), a.carto_key)
    if a.servir or a.solo_servir:
        from src.servidor import servir
        servir(os.path.dirname(os.path.abspath(salida)), os.path.basename(salida), a.puerto)
