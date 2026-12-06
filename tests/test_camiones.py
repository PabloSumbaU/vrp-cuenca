"""
tests/test_camiones.py
=======================
Validación, sin conexión, del conteo de camiones con las horas (src/camiones.py y su
uso en src/semana.py; Hito 10).

  1. Rutas compatibles y máximo de rutas fuera del garaje a la vez.
  2. El mínimo por emparejamiento coincide con la fuerza bruta en instancias al azar.
  3. En el resumen de la semana: horas del JSON de la corrida, del .rutas.json o, si
     faltan, la fórmula por turnos con aviso.

    python -X utf8 tests/test_camiones.py
"""
import json
import os
import random
import sys
import tempfile
from functools import lru_cache
sys.path.insert(0, os.getcwd())

from src.camiones import camiones_minimos, compatibles, max_a_la_vez
from src.config import CONFIG
from src import semana
from src.reporte_rutas import nombre_rutas_json
from src.zonas import cargar_zonas

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


# ---------------------------------------------------------------------------
print("1. Compatibles y rutas a la vez")
check("regresar y salir a la misma hora: compatibles sin holgura, no con 30 min",
      compatibles((7, 13), (13, 19), 0.0) and not compatibles((7, 13), (13, 19), 0.5))
check("compatibles en cualquier orden", compatibles((14, 20), (7, 13), 0.5))
check("rutas a la vez: cruce, encadenadas y con holgura",
      max_a_la_vez([(7, 13), (12, 18)]) == 2 and max_a_la_vez([(7, 13), (13, 19)]) == 1
      and max_a_la_vez([(7, 13), (13.25, 19)], 0.5) == 2)
check("un camión por ruta con max_rutas = 1", camiones_minimos([(7, 9), (10, 12)], 0.0, 1) == (2, []))
check("devuelve los pares que comparten camión", camiones_minimos([(14, 20), (7, 13)], 0.5) == (1, [(1, 0)]))
try:
    camiones_minimos([(7, 9)], 0.0, 3)
    check("rechaza más de 2 rutas por camión", False)
except ValueError:
    check("rechaza más de 2 rutas por camión", True)

# ---------------------------------------------------------------------------
print("\n2. Mínimo exacto frente a la fuerza bruta")


def fuerza_bruta(iv, h):
    """Mínimo de grupos de 1 o 2 rutas compatibles que cubren todas (recursivo)."""
    n = len(iv)

    @lru_cache(None)
    def f(resto):
        if not resto:
            return 0
        i, otros = resto[0], resto[1:]
        mejor = 1 + f(otros)
        for k, j in enumerate(otros):
            if compatibles(iv[i], iv[j], h):
                mejor = min(mejor, 1 + f(otros[:k] + otros[k + 1:]))
        return mejor
    return f(tuple(range(n)))


rng = random.Random(7)
iguales, cota, pares_ok, n_casos = True, True, True, 0
for _ in range(300):
    n = rng.randint(1, 9)
    iv = []
    for _ in range(n):
        s = rng.choice([7.3, 12.4, 14.2, 19.6]) + rng.uniform(-0.3, 0.4)
        iv.append((round(s, 2), round(s + rng.uniform(4.5, 6.8), 2)))
    for h in (0.0, 0.5):
        c, pares = camiones_minimos(iv, h)
        n_casos += 1
        iguales &= c == fuerza_bruta(iv, h)
        cota &= c >= max_a_la_vez(iv, h)
        usados = [x for p in pares for x in p]
        pares_ok &= (len(usados) == len(set(usados)) and all(compatibles(iv[i], iv[j], h) for i, j in pares))
check(f"igual a la fuerza bruta en {n_casos} casos al azar (horarios de la EMAC)", iguales)
check("nunca menos que las rutas fuera del garaje a la vez", cota)
check("los pares son rutas compatibles y cada ruta va en un solo camión", pares_ok)

# ---------------------------------------------------------------------------
print("\n3. En el resumen de la semana")
Z = cargar_zonas()
tmp = tempfile.mkdtemp()


def escribir(con_horario=True, sin_horario_zona=None):
    for _, z in Z.iterrows():
        zz, h0 = int(z['zona']), int(z['hora_inicio'])
        for dia in ('primero', 'otro'):
            c = {'camiones': 3, 'fitness': 500.0, 'toneladas': 30.0, 'dias_acumulados': 3.0,
                 'reparto': 'zona', 'desglose': {'km': 100.0, 'costo_usd': 500.0}, 'horas': {'total': 18.0}}
            if con_horario and zz != sin_horario_zona:
                c['horas']['horario'] = [[h0 - 0.75, h0 + 5.25]] * 3
            with open(semana.ruta_resultado(tmp, zz, dia, 1), "w", encoding="utf-8") as f:
                json.dump(c, f)


escribir()
R = semana.resumir(tmp, 1, zonas=Z)
L = next(d for d in R['por_dia'] if d['dia'] == 'L')
# Lunes: 08-12 (07:15-13:15), 13-17 (12:15-18:15), 15-19 (14:15-20:15), 20-24 (19:15-01:15),
# 3 rutas cada uno. Con 30 min: la mañana alcanza 15-19 (sale 14:15) y 13-17 alcanza
# 20-24 (sale 19:15): 6 camiones. Fórmula por turnos: máx(3, 9) = 9.
check("con horas en el JSON: camiones por horas, turnos como cota",
      L['camiones'] == 6 and L['camiones_turnos'] == 9 and L['camiones_fuente'] == 'horas'
      and L['a_la_vez'] == 6 and R['camiones_con_horas'])
check("el resumen muestra las dos cifras y el supuesto", "| L | LMV | 12 | 6 | 9 | sí |" in semana.tabla_md(R)
      and "inicio del horario" in semana.tabla_md(R) and "Aviso" not in semana.tabla_md(R))

escribir(sin_horario_zona=3)
R2 = semana.resumir(tmp, 1, zonas=Z)
L2 = next(d for d in R2['por_dia'] if d['dia'] == 'L')
M2 = next(d for d in R2['por_dia'] if d['dia'] == 'M')
md2 = semana.tabla_md(R2)
check("si a una zona del día le faltan horas: fórmula por turnos, marcada y con aviso",
      L2['camiones'] == 9 and L2['camiones_fuente'] == 'turnos' and M2['camiones_fuente'] == 'horas'
      and "| L | LMV | 12 | 9 (turnos) |" in md2 and "**Aviso:**" in md2 and not R2['camiones_con_horas'])

# Corridas anteriores: sin horario en el JSON, pero con la página de rutas.
for dia in ('primero', 'otro'):
    with open(os.path.join(tmp, nombre_rutas_json(f"reporte_rutas_zona3_{dia}_seed1.html")), "w",
              encoding="utf-8") as f:
        json.dump({'con_hora': True, 'rutas': [{'h': [14.25, 20.25]}] * 3}, f)
R3 = semana.resumir(tmp, 1, zonas=Z)
L3 = next(d for d in R3['por_dia'] if d['dia'] == 'L')
f3 = next(f for f in R3['filas'] if f['zona'] == 3 and f['dia'] == 'primero')
f1 = next(f for f in R3['filas'] if f['zona'] == 1 and f['dia'] == 'primero')
check("sin horas en el JSON, las lee del .rutas.json",
      f3['fuente_horario'] == 'pagina' and f1['fuente_horario'] == 'corrida' and L3['camiones'] == 6
      and L3['camiones_fuente'] == 'horas')
h0 = CONFIG['HOLGURA_CAMION_H']
CONFIG['HOLGURA_CAMION_H'] = 2.0
R4 = semana.resumir(tmp, 1, zonas=Z)
CONFIG['HOLGURA_CAMION_H'] = h0
L4 = next(d for d in R4['por_dia'] if d['dia'] == 'L')
# Con 2 h: la mañana (regresa 13:15) ya no alcanza 15-19 (sale 14:15), sí 20-24 (19:15);
# 13-17 (regresa 18:15) ya no alcanza 20-24. Quedan 3 pares: 12 - 3 = 9.
check("con más holgura, más camiones (2 h: 9 el lunes)", L4['camiones'] == 9 and R4['holgura_camion_h'] == 2.0)

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
