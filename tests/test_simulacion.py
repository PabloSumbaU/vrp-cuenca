"""
tests/test_simulacion.py
=========================
Validación, sin conexión, de la simulación única del camión (src/simulacion.py):

  1. Las reglas de velocidad por tipo de tramo.
  2. simular_camion da los mismos km, horas y cargas por viaje que un simulador
     independiente escrito aquí, también con otros valores de los parámetros.
  3. Los reportes salen de ella: metrics.calculate_detailed_route_metrics y el JSON
     de exporters coinciden con la simulación.

    python -X utf8 tests\\test_simulacion.py
"""
import json
import os
import sys
import tempfile
sys.path.append(".")

from tests.grafo_sintetico import construir
from src.config import CONFIG
from src.demanda import calcular_demanda
from src.compactacion import compactar_esquinas
from src.vrp_problem import VRPSystem
from src.simulacion import simular_camion, velocidad, servicio_h
from src.metrics import calculate_detailed_route_metrics
from src.exporters import export_routes_to_json

OK = []


class con_config:
    def __init__(self, **c):
        self.c = c

    def __enter__(self):
        self.prev = {k: CONFIG[k] for k in self.c}
        CONFIG.update(self.c)

    def __exit__(self, *a):
        CONFIG.update(self.prev)


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


s = construir()
G = s['G']
dem, st = calcular_demanda(G, s['limite'], verbose=False)
_, kg, _ = compactar_esquinas(G, dem, st['mapa_punto'], verbose=False)
vrp = VRPSystem(G, list(kg), kg, s['garaje'], s['relleno'])
g, l = vrp.garage, vrp.landfill
dist = vrp.get_dist_km
qd = {c: G.nodes[c]['demand'] for c in vrp.customers}


def independiente(ruta):
    """(km, horas, cargas por viaje): reglas escritas a mano, sin src/simulacion.py."""
    km = t = carga = 0.0
    cargas = []
    actual = g
    t_lf = CONFIG['LANDFILL_TIME_H']
    t0 = t_fin = None
    for n in ruta:
        d = dist(actual, n)
        km += d
        if n == l:
            t += d / CONFIG['SPEED_FULL_TO_LANDFILL'] + t_lf
            cargas.append(carga)
            carga, actual = 0.0, l
            continue
        if actual in (g, l):
            v = CONFIG['SPEED_EMPTY_TO_ZONE']
        else:
            v = (CONFIG['SPEED_COLLECTING'] if d <= CONFIG['COLLECTING_THRESHOLD_KM']
                 else CONFIG['SPEED_DEADHEAD'])
        t += d / v
        if t0 is None:
            t0 = t
        t += (CONFIG['STOP_TIME_SEC'] + CONFIG['SERVICE_SEC_PER_KG'] * qd[n] * 1000) / 3600
        t_fin = t
        carga += qd[n]
        actual = n
    if ruta and ruta[-1] != l:
        d = dist(actual, l)
        km += d
        t += d / CONFIG['SPEED_FULL_TO_LANDFILL'] + t_lf
        cargas.append(carga)
    d = dist(l, g)
    rec = (t_fin - t0) if t0 is not None else 0.0
    return km + d, t + d / CONFIG['SPEED_RETURN_EMPTY'], cargas, rec


def con_descargas(clientes, cap_t):
    ruta, carga = [], 0.0
    for c in clientes:
        if carga and carga + qd[c] > cap_t:
            ruta.append(l)
            carga = 0.0
        ruta.append(c)
        carga += qd[c]
    return ruta


orden = sorted(vrp.customers, key=lambda n: (round(G.nodes[n]['y'], 3), G.nodes[n]['x']))
rutas = [con_descargas(orden[i::8], 3.0) for i in range(8)]
rutas.append(con_descargas(orden[:40], 3.0) + [l])          # termina con una descarga
rutas.append(orden[100:101])                                # un solo cliente

print("\n1. Reglas de velocidad")
c1, c2 = orden[0], orden[1]
check("garaje -> cliente: vacío", velocidad(g, c1, 5.0, g, l) == CONFIG['SPEED_EMPTY_TO_ZONE'])
check("relleno -> cliente: vacío", velocidad(l, c1, 5.0, g, l) == CONFIG['SPEED_EMPTY_TO_ZONE'])
check("cliente -> relleno: lleno", velocidad(c1, l, 5.0, g, l) == CONFIG['SPEED_FULL_TO_LANDFILL'])
check("relleno -> garaje: regreso", velocidad(l, g, 5.0, g, l) == CONFIG['SPEED_RETURN_EMPTY'])
check("entre clientes cercanos: recolección; lejanos: traslado",
      velocidad(c1, c2, 0.1, g, l) == CONFIG['SPEED_COLLECTING']
      and velocidad(c1, c2, 1.0, g, l) == CONFIG['SPEED_DEADHEAD'])
with con_config(STOP_TIME_SEC=10.0, SERVICE_SEC_PER_KG=0.122):
    check("servicio: t0 + σ × kg (con 10 s y 0.122 s/kg)", abs(servicio_h(0.1) - (10 + 12.2) / 3600) < 1e-12)
check("servicio con los parámetros actuales: 0 (incluido en la velocidad)", servicio_h(0.1) == 0.0)

print("\n2. Igual a un simulador independiente")
for etiqueta, cambios in [("parámetros actuales", {}),
                          ("otros parámetros", dict(SPEED_COLLECTING=10.0, SPEED_EMPTY_TO_ZONE=50.0,
                                                    SPEED_FULL_TO_LANDFILL=40.0, SPEED_RETURN_EMPTY=45.0,
                                                    SPEED_DEADHEAD=30.0, LANDFILL_TIME_H=0.1,
                                                    COLLECTING_THRESHOLD_KM=0.6, SERVICE_SEC_PER_KG=0.3,
                                                    STOP_TIME_SEC=20.0))]:
    prev = {k: CONFIG[k] for k in cambios}
    CONFIG.update(cambios)
    dif = 0.0
    cargas_ok = True
    for r in rutas:
        sim = simular_camion(vrp, r)
        km, h, cargas, rec = independiente(r)
        dif = max(dif, abs(sim['km'] - km), abs(sim['horas'] - h), abs(sim['horas_recoleccion'] - rec))
        cargas_ok &= len(cargas) == len(sim['viajes']) and all(
            abs(a - v['carga_t']) < 1e-9 for a, v in zip(cargas, sim['viajes']))
    CONFIG.update(prev)
    check(f"{etiqueta}: km, horas, horas de recolección y cargas por viaje iguales", dif < 1e-9 and cargas_ok,
          f"{len(rutas)} rutas, dif. máx. {dif:.1e}")
sim = simular_camion(vrp, rutas[0])
check("km por sección suman el total",
      abs(sim['km_vacio'] + sim['km_recoleccion'] + sim['km_al_relleno'] + sim['km_regreso'] - sim['km']) < 1e-9)
check("la suma de los viajes más el regreso da los km del camión",
      abs(sum(v['km'] for v in sim['viajes']) + sim['tramos'][-1][4] - sim['km']) < 1e-9)
check("una ruta vacía no sale del garaje", simular_camion(vrp, [])['km'] == 0.0)
check("tiempo en el relleno: LANDFILL_TIME_H por viaje",
      abs(sim['horas_relleno'] - len(sim['viajes']) * CONFIG['LANDFILL_TIME_H']) < 1e-12)

print("\n3. Los reportes salen de la simulación")
dif = 0.0
for r in rutas:
    sim = simular_camion(vrp, r)
    m = calculate_detailed_route_metrics(vrp, r)
    dif = max(dif, abs(m['total_distance'] - sim['km']), abs(m['total_time'] - sim['horas']),
              abs(m['total_load'] - sim['carga_t']))
check("metrics.calculate_detailed_route_metrics = simulación", dif == 0.0)
ruta_json = os.path.join(tempfile.mkdtemp(), "rutas.json")
export_routes_to_json(vrp, rutas, filename=ruta_json)
datos = json.load(open(ruta_json, encoding="utf-8"))['rutas_por_vehiculo']
ok_json = all(
    abs(sum(v['distancia_km'] for v in datos[f"camion_{i}"]['viajes']) - simular_camion(vrp, r)['km']) < 0.01 * len(r)
    and len(datos[f"camion_{i}"]['viajes']) == len(simular_camion(vrp, r)['viajes']) + 1
    for i, r in enumerate(rutas, 1))
check("JSON de exporters: mismos viajes y km por camión", ok_json)

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
