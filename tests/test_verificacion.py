"""
tests/test_verificacion.py
===========================
Validación, sin conexión, de la verificación de la operación (src/verificacion.py,
verificar_operacion.py; Hito 10).

  1. Asignación de rutas a camiones con las horas: casos hechos a mano.
  2. Una semana ficticia (corridas y .rutas.json con horas conocidas): viajes por ruta,
     camiones por día, rutas después de medianoche y costo con otro mantenimiento.
  3. El informe en Markdown y el aviso cuando faltan .rutas.json.

    python -X utf8 tests/test_verificacion.py
"""
import json
import os
import sys
import tempfile
sys.path.insert(0, os.getcwd())

from src.config import CONFIG
from src import semana
from src import verificacion as ver
from src.pagina_semana import nombre_reporte, rutas_semana
from src.reporte_rutas import nombre_rutas_json
from src.zonas import cargar_zonas

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


# ---------------------------------------------------------------------------
print("1. Rutas y camiones con las horas")
a = ver.asignar_camiones
check("rutas que no se cruzan: un camión", a([(7, 13), (14, 20)]) == (1, 1))
check("rutas que se cruzan: un camión por ruta", a([(7, 13.5), (12, 18), (14, 20.5)]) == (2, 2))
check("hasta 2 rutas por camión aunque haya tiempo para una tercera",
      a([(7, 10), (11, 14), (15, 18)]) == (2, 1))
check("la holgura impide salir justo al regresar", a([(7, 13), (13.25, 19)], holgura_h=0.5) == (2, 2)
      and a([(7, 13), (13.25, 19)], holgura_h=0.0) == (1, 1))
check("regresar y salir a la misma hora no cuenta como cruce", a([(7, 13), (13, 19)]) == (1, 1))
check("sin rutas: ningún camión", a([]) == (0, 0))
# Caso en que una asignación por orden de salida no da el mínimo: la ruta A (6-9)
# puede ir con C (9.5-15) o con D (12.75-18); B (7-12.5) solo con D. El mínimo empareja
# A-C y B-D: 2 camiones.
check("da el mínimo exacto (emparejamiento)",
      a([(6, 9), (7, 12.5), (12.75, 18), (9.5, 15)], max_rutas=2) == (2, 2))
check("con 30 min de holgura nunca da menos camiones que sin holgura",
      all(a(iv, 0.0)[0] <= a(iv, 0.5)[0] for iv in ([(7, 13), (13.25, 19), (12, 18), (19.5, 25)],
                                                    [(7.7, 13), (12.8, 18.2), (14.2, 21.1), (19.7, 25.1)])))

# ---------------------------------------------------------------------------
print("\n2. Semana ficticia")
Z = cargar_zonas()
tmp = tempfile.mkdtemp()
# Cada zona: 3 rutas. Horas: llegada a la primera parada al inicio del horario;
# 45 min de traslado; la ruta dura 6 h. La zona 1 (primer día) tiene una ruta de 2 viajes.
for _, z in Z.iterrows():
    zz, h0 = int(z['zona']), int(z['hora_inicio'])
    for dia, k in (('primero', 3.0), ('otro', 2.0)):
        with open(semana.ruta_resultado(tmp, zz, dia, 1), "w", encoding="utf-8") as f:
            json.dump({'camiones': 3, 'fitness': 500.0, 'toneladas': 10.0 * k, 'dias_acumulados': k,
                       'reparto': 'zona', 'desglose': {'km': 100.0, 'costo_usd': 500.0}}, f)
        rs = [{'id': i + 1, 'h': [h0 - 0.75, h0 - 0.75 + 6.0], 'v': 1, 'kg': 9000.0} for i in range(3)]
        if zz == 1 and dia == 'primero':
            rs[0].update(v=2, kg=15000.0)
        with open(os.path.join(tmp, nombre_rutas_json(nombre_reporte(zz, dia, 1))), "w", encoding="utf-8") as f:
            json.dump({'zona': zz, 'dia': dia, 'con_hora': True, 'rutas': rs}, f)
R = semana.resumir(tmp, 1, zonas=Z)
rutas = rutas_semana(R, tmp)
check("lee los 16 .rutas.json", len(rutas) == 16)

V = ver.viajes_por_ruta(R, rutas)
v1 = next(v for v in V if v['zona'] == 1 and v['dia'] == 'primero')
check("encuentra la ruta de 2 viajes y su carga",
      sum(v['varios_viajes'] for v in V) == 1 and v1['viajes'] == 4 and v1['carga_t_varios'] == [15.0])

C = {c['dia']: c for c in ver.camiones_por_horas(R, rutas, holguras=(0.0, 0.5))}
lun = C['L']
# Lunes (LMV): 08-12 sale 07:15 y vuelve 13:15; 13-17 sale 12:15 (se cruza con la mañana);
# 15-19 sale 14:15 y vuelve 20:15; 20-24 sale 19:15 (se cruza con 15-19, no con 13-17,
# que vuelve 18:15). Fórmula: máx(3, 9) = 9. Por horas: a las 14:15 están fuera 13-17 y
# 15-19 (6); la mañana sirve para 15-19 y 13-17 para 20-24: 6 camiones.
check("fórmula actual igual a src/semana.py", lun['formula'] == 9 and lun['rutas'] == 12)
check("por horas: 6 camiones el lunes (sin holgura)", lun['por_horas'][0.0] == (6, 6), str(lun['por_horas'][0.0]))
# Con 30 min: la mañana (vuelve 13:15) llega a 15-19 (sale 14:15); 13-17 vuelve 18:15 y
# 20-24 sale 19:15. Siguen 6.
check("por horas con 30 min de holgura: 6", lun['por_horas'][0.5] == (6, 6), str(lun['por_horas'][0.5]))
check("todos los días tienen cifra por horas", all(c['por_horas'][0.0][0] is not None for c in C.values()))

F = ver.fuera_de_horario(R, rutas)
f4 = next(x for x in F if x['zona'] == 4 and x['dia'] == 'primero')
f1 = next(x for x in F if x['zona'] == 1 and x['dia'] == 'primero')
check("las rutas de 20-24 regresan después de medianoche (01:15)",
      f4['despues_de_limite'] == 3 and abs(f4['ultimo_regreso'] - 25.25) < 1e-9 and f1['despues_de_limite'] == 0)

km = ver.km_semana(R)
check("km de la semana = primer día + 2 × otro", abs(km - 8 * (100 + 2 * 100)) < 1e-9)
M = ver.mantenimiento(R, [CONFIG['MAINTENANCE_USD_PER_KM'], 1.0])
check("con el mismo mantenimiento, el costo no cambia", abs(M[0][2]) < 1e-9 and abs(M[0][1] - R['semana']['costo_usd']) < 1e-9)
check("con 1 USD/km: diferencia = (1 − base) × km",
      abs(M[1][2] - (1.0 - CONFIG['MAINTENANCE_USD_PER_KM']) * km) < 1e-6)

# ---------------------------------------------------------------------------
print("\n3. Informe")
md = ver.informe_md(R, rutas, holguras=(0.0, 0.5), valores_mant=[1.0])
check("tiene las cuatro secciones", all(s in md for s in ("## 1.", "## 2.", "## 3.", "## 4.")))
check("muestra fórmula y horas del lunes", "| L | LMV | 12 | 9 | 6 (6) | 6 (6) |" in md)
check("muestra la hora pasada la medianoche", "01:15 (+1)" in md)
os.remove(os.path.join(tmp, nombre_rutas_json(nombre_reporte(3, 'otro', 1))))
rutas2 = rutas_semana(R, tmp)
md2 = ver.informe_md(R, rutas2)
C2 = {c['dia']: c for c in ver.camiones_por_horas(R, rutas2)}
check("si falta un .rutas.json, se avisa y ese día queda sin cifra por horas",
      "Faltan 1 archivos" in md2 and C2['X']['por_horas'][0.0] == (None, None)
      and C2['L']['por_horas'][0.0][0] == 6)

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
