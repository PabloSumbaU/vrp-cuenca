"""
tests/test_evaluar_plan.py
===========================
Pruebas, sin conexión, de src/evaluar_plan.py (plan de rutas evaluado con otra
demanda). Arma un plan simple con la demanda equitativa y lo evalúa.

    python -X utf8 tests\\test_evaluar_plan.py
"""
import sys
sys.path.insert(0, ".")

from src.config import CONFIG
from src.evaluar_plan import _viajes, _ajustar, evaluar, demanda_de_clientes
from tests.grafo_sintetico import construir

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


print("\n1. Viajes y descarga ajustada")
R = 'R'
check("una ruta se parte en viajes en cada visita al relleno",
      _viajes(['a', 'b', R, 'c', R, 'd'], R) == [['a', 'b'], ['c'], ['d']])
kg = {'a': 5000, 'b': 5000, 'c': 5000, 'd': 1000}
check("ajustada: descarga cuando la siguiente parada no cabe (12 t)",
      _ajustar(['a', 'b', 'c', 'd'], R, kg, 12000) == ['a', 'b', R, 'c', 'd'])
check("ajustada: ignora las descargas del plan y vuelve a decidirlas",
      _ajustar(['a', R, 'b', 'c'], R, kg, 12000) == ['a', 'b', R, 'c'])

print("\n2. Plan hecho con la demanda equitativa")
s = construir()
G, limite, pois = s['G'], s['limite'], s['pois']
kg_eq = demanda_de_clientes(G, limite, pois, 'equitativo', 80.0)
relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
orden = sorted(kg_eq, key=lambda n: (round(G.nodes[n]['y'], 3), G.nodes[n]['x']))
# 8 camiones con una porción de la ciudad cada uno; descargas según la demanda equitativa.
trozos = [orden[i::8] for i in range(8)]
rutas = [_ajustar(t, relleno, kg_eq, CONFIG['MAX_CAPACITY'] * 1000) for t in trozos]
plan = {'reparto': 'equitativo', 'semilla': 0, 'rutas': [[str(n) for n in r] for r in rutas]}
ctl = evaluar(G, limite, pois, plan, real='equitativo', verbose=False)
check("control: con su propia demanda, ningún viaje pasa de 12 t ni hay viajes extra",
      ctl['tal_cual']['viajes_sobrecargados'] == 0 and ctl['ajustado']['viajes_extra'] == 0)
s = construir()
res = evaluar(s['G'], s['limite'], s['pois'], plan, real='modelo', verbose=False)
check("con la basura del modelo, la carga total del plan no cambia",
      abs(sum(sum(c['carga_real_kg']) for c in res['camiones'])
          - sum(sum(c['carga_plan_kg']) for c in res['camiones'])) < 1.0)
kg_mod = demanda_de_clientes(construir()['G'], limite, pois, 'modelo', 80.0)
aj = [_ajustar(r, relleno, kg_mod, CONFIG['MAX_CAPACITY'] * 1000) for r in rutas]
check("operación ajustada: mismas paradas y ningún viaje pasa de 12 t",
      sorted(n for r in aj for n in r if n != relleno) == sorted(kg_mod)
      and all(sum(kg_mod[n] for n in v) <= CONFIG['MAX_CAPACITY'] * 1000 + 1e-6
              for r in aj for v in _viajes(r, relleno)))
plan_mal = dict(plan, rutas=plan['rutas'][1:])
try:
    s = construir()
    evaluar(s['G'], s['limite'], s['pois'], plan_mal, real='modelo', verbose=False)
    ok_err = False
except RuntimeError:
    ok_err = True
check("avisa si el plan no tiene los mismos clientes que la demanda", ok_err)

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
