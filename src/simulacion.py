"""
src/simulacion.py
==================
Reglas de tiempo y distancia de un camión, en un solo lugar (docs/04_algoritmo.md,
sección 1).

  velocidad(...)       velocidad de un tramo según de dónde sale y a dónde va.
  servicio_h(q)        tiempo de servicio de una parada con q toneladas.
  resumen_horas(...)   horas de todas las rutas de una solución (JSON y resumen).
  jornada_efectiva_h() horas disponibles por ruta: MAX_SHIFT_TIME x (1 - OFF_ROUTE_FRACTION).
  LANDFILL_TIME_H      (config) se suma en cada llegada al relleno.
  simular_camion(...)  recorrido completo de un camión, tramo por tramo: es la
                       referencia que usan los reportes (consola, HTML, JSON).

La reparación (operators_genetic.repair_chromosome) usa velocidad() y servicio_h()
para decidir de dónde sale cada camión. El split (src/split.py) está compilado con
numba y no puede llamar a estas funciones: aplica las mismas reglas y
tests/test_split.py comprueba que da los mismos km y horas que simular_camion.

Recorrido de un camión (una "jornada"):

    garaje -> clientes -> (relleno -> clientes)* -> relleno -> garaje

En la ruta solo se escriben los clientes y las descargas intermedias (el nodo del
relleno); el viaje final al relleno y el regreso al garaje se agregan aquí.

Una ruta es factible si
  horas <= jornada_efectiva_h()                       (turno),
  horas_recoleccion <= MAX_COLLECTION_TIME            (ventana de la zona),
  carga de cada viaje <= MAX_CAPACITY, y
  viajes al relleno <= MAX_VIAJES_POR_RUTA            (decisión D12),
donde horas_recoleccion va de la llegada al primer cliente al fin del último
(incluye las descargas intermedias).
"""

from src.config import CONFIG

# Tipos de tramo
SALIDA = 'salida'                  # garaje -> primer cliente (vacío)
DESDE_RELLENO = 'desde_relleno'    # relleno -> primer cliente del viaje (vacío)
RECOLECCION = 'recoleccion'        # entre clientes
AL_RELLENO = 'al_relleno'          # último cliente del viaje -> relleno (lleno)
REGRESO = 'regreso'                # relleno -> garaje (vacío)
TIPOS = [SALIDA, RECOLECCION, AL_RELLENO, DESDE_RELLENO, REGRESO]   # este orden lo usa la página


def velocidad(origen, destino, dist_km, garaje, relleno):
    """km/h del tramo de `origen` a `destino` (dist_km de largo)."""
    if destino == garaje:
        return CONFIG['SPEED_RETURN_EMPTY']
    if origen == garaje or origen == relleno:
        return CONFIG['SPEED_EMPTY_TO_ZONE']
    if destino == relleno:
        return CONFIG['SPEED_FULL_TO_LANDFILL']
    return (CONFIG['SPEED_COLLECTING'] if dist_km <= CONFIG['COLLECTING_THRESHOLD_KM']
            else CONFIG['SPEED_DEADHEAD'])


def servicio_h(demanda_t):
    """Horas de servicio en una parada con `demanda_t` toneladas."""
    return (CONFIG['STOP_TIME_SEC'] + CONFIG['SERVICE_SEC_PER_KG'] * demanda_t * 1000.0) / 3600.0


def jornada_efectiva_h():
    """Horas de una ruta descontado el tiempo improductivo."""
    return CONFIG['MAX_SHIFT_TIME'] * (1.0 - CONFIG['OFF_ROUTE_FRACTION'])


def factible(sim):
    """True si la ruta simulada cabe en la jornada, en la ventana, en la capacidad y
    en los viajes al relleno permitidos."""
    return (sim['horas'] <= jornada_efectiva_h() + 1e-9
            and sim['horas_recoleccion'] <= CONFIG['MAX_COLLECTION_TIME'] + 1e-9
            and sim['carga_max_t'] <= CONFIG['MAX_CAPACITY'] + 1e-9
            and len(sim['viajes']) <= CONFIG['MAX_VIAJES_POR_RUTA'])


def tipo_tramo(origen, destino, garaje, relleno):
    if origen == garaje:
        return SALIDA
    if origen == relleno:
        return REGRESO if destino == garaje else DESDE_RELLENO
    return AL_RELLENO if destino == relleno else RECOLECCION


def simular_camion(vrp, ruta):
    """Recorre la ruta de un camión tramo por tramo.

    Devuelve un dict con:
      tramos   [tipo, n_viaje, desde, hasta, km, hora_llegada]; el regreso al garaje
               tiene n_viaje = 0.
      paradas  [nodo, kg, n_viaje, hora_llegada].
      viajes   un dict por viaje al relleno: clientes, kg, carga_t, km, horas
               (duración, desde la salida hasta llegar al relleno), inicio_h, fin_h,
               rec_inicio_h y rec_fin_h (llegada al primer cliente y fin del último).
      km, horas, carga_t, carga_max_t, clientes
      horas_recoleccion  de la llegada al primer cliente al fin del último
      horas_relleno      tiempo en el relleno (LANDFILL_TIME_H por viaje)
      km_vacio  garaje o relleno -> primer cliente de cada viaje
      km_recoleccion, km_al_relleno, km_regreso
    Una ruta vacía no sale del garaje: todo en 0.
    """
    g, r = vrp.garage, vrp.landfill
    nodos = vrp.city_graph.nodes
    tramos, paradas, viajes = [], [], []
    s = dict(km=0.0, horas=0.0, carga_t=0.0, carga_max_t=0.0, clientes=0,
             km_vacio=0.0, km_recoleccion=0.0, km_al_relleno=0.0, km_regreso=0.0,
             horas_recoleccion=0.0, horas_relleno=0.0)
    t_lf = CONFIG['LANDFILL_TIME_H']
    primera_llegada = None
    acumulador = {SALIDA: 'km_vacio', DESDE_RELLENO: 'km_vacio', RECOLECCION: 'km_recoleccion',
                  AL_RELLENO: 'km_al_relleno', REGRESO: 'km_regreso'}
    viaje = dict(clientes=0, kg=0.0, carga_t=0.0, km=0.0, horas=0.0, inicio_h=0.0)
    n_viaje, carga_viaje = 1, 0.0
    cur = g

    def tramo(a, b, n):
        d = vrp.get_dist_km(a, b)
        tipo = tipo_tramo(a, b, g, r)
        dt = d / velocidad(a, b, d, g, r)
        s['km'] += d
        s['horas'] += dt
        s[acumulador[tipo]] += d
        tramos.append([tipo, n, a, b, d, s['horas']])
        return d, dt

    def en_relleno():
        s['horas'] += t_lf
        s['horas_relleno'] += t_lf
        viaje['horas'] += t_lf

    def cerrar_viaje():
        nonlocal viaje, n_viaje, carga_viaje
        viaje['fin_h'] = s['horas']
        viajes.append(viaje)
        n_viaje += 1
        carga_viaje = 0.0
        viaje = dict(clientes=0, kg=0.0, carga_t=0.0, km=0.0, horas=0.0, inicio_h=s['horas'])

    for n in ruta:
        d, dt = tramo(cur, n, n_viaje)
        viaje['km'] += d
        viaje['horas'] += dt
        if n == r:
            en_relleno()
            cerrar_viaje()
        else:
            q = nodos[n].get('demand', 0.0)
            llegada = s['horas']
            if primera_llegada is None:
                primera_llegada = llegada
            sv = servicio_h(q)
            if viaje.get('rec_inicio_h') is None:
                viaje['rec_inicio_h'] = llegada
            s['horas'] += sv
            viaje['rec_fin_h'] = s['horas']
            s['horas_recoleccion'] = s['horas'] - primera_llegada
            viaje['horas'] += sv
            paradas.append([n, q * 1000.0, n_viaje, llegada])
            viaje['clientes'] += 1
            viaje['kg'] += q * 1000.0
            viaje['carga_t'] += q
            s['clientes'] += 1
            s['carga_t'] += q
            carga_viaje += q
            s['carga_max_t'] = max(s['carga_max_t'], carga_viaje)
        cur = n
    if ruta and ruta[-1] != r:
        d, dt = tramo(cur, r, n_viaje)
        viaje['km'] += d
        viaje['horas'] += dt
        en_relleno()
        cerrar_viaje()
    if ruta:
        tramo(r, g, 0)
    s.update(tramos=tramos, paradas=paradas, viajes=viajes)
    return s


def resumen_horas(vrp, rutas, hora_inicio=None):
    """Horas de una solución, sumadas sobre sus rutas (src/semana.py las suma por día).

      total        horas en ruta: del garaje al regreso, con el tiempo en el relleno
      recoleccion  de la llegada al primer cliente al fin del último, por ruta
      relleno      tiempo en el relleno (pesaje, espera y descarga)
      max_ruta     la ruta más larga (debe caber en jornada_efectiva_h())
      por_ruta     [horas, horas_recoleccion] de cada ruta
      viajes       viajes al relleno de cada ruta
      horario      con hora_inicio (el horario de la zona): [salida, regreso] de cada
                   ruta en horas del día (pasada la medianoche, > 24). Supuesto de
                   presentación, el mismo de src/reporte_rutas.desfase_h: cada ruta
                   llega a su primera parada a la hora_inicio. Lo usa el conteo de
                   camiones con las horas (src/verificacion.py).
    """
    sims = [simular_camion(vrp, r) for r in rutas]
    R = {'total': sum(x['horas'] for x in sims),
         'recoleccion': sum(x['horas_recoleccion'] for x in sims),
         'relleno': sum(x['horas_relleno'] for x in sims),
         'max_ruta': max((x['horas'] for x in sims), default=0.0),
         'por_ruta': [[round(x['horas'], 4), round(x['horas_recoleccion'], 4)] for x in sims],
         'viajes': [len(x['viajes']) for x in sims]}
    if hora_inicio is not None:
        R['horario'] = []
        for x in sims:
            if not x['viajes']:
                continue
            salida = hora_inicio - x['viajes'][0]['rec_inicio_h']
            R['horario'].append([round(salida, 4), round(salida + x['horas'], 4)])
    return R
