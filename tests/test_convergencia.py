"""
tests/test_convergencia.py
===========================
Validación, sin conexión y en segundos, del resumen de convergencia
(src/convergencia.py) con historiales inventados.

    python -X utf8 tests\\test_convergencia.py
"""
import json
import os
import sys
import tempfile
sys.path.insert(0, os.getcwd())

from src.convergencia import leer_corridas, resumen, tabla_md, _valor_en

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle else ""))


h1 = [[0, 1000.0, 10, 500.0], [1, 900.0, 9, 480.0], [2, 900.0, 9, 480.0], [60, 800.0, 8, 450.0],
      [99, 800.0, 8, 450.0]]
h2 = [[0, 1100.0, 10, 520.0], [40, 850.0, 9, 470.0], [99, 850.0, 9, 470.0]]
carpeta = os.path.join(tempfile.mkdtemp(), "conv_p20_g100")
os.makedirs(carpeta)
for s, h in ((1, h1), (2, h2)):
    with open(os.path.join(carpeta, f"zona3_primero_seed{s}.json"), "w", encoding="utf-8") as f:
        json.dump({'zona': 3, 'dia': 'primero', 'semilla': s, 'poblacion': 20, 'generaciones': 100,
                   'minutos': 2.0, 'historial': h}, f)

check("valor en una generación: el último registrado hasta ella",
      _valor_en(h1, 0) == 1000 and _valor_en(h1, 50) == 900 and _valor_en(h1, 100) == 800)
filas = leer_corridas([carpeta])
check("una fila por corrida, con la última generación que mejoró",
      len(filas) == 2 and sorted(f['ultima_mejora'] for f in filas) == [40, 60])
r = resumen(filas)[0]
check("promedio entre semillas en cada corte", r['en_corte'][0] == 1050 and r['en_corte'][50] == 875
      and r['en_corte'][100] == 825 and 250 not in r['en_corte'])
check("mejora sobre la inicial y rango entre semillas",
      abs(r['mejora_pct'] - (1 - 825 / 1050) * 100) < 1e-9 and abs(r['variacion_pct'] - 50 / 825 * 100) < 1e-9)
check("la tabla en Markdown se genera", "| 3 | primero | 20 | 2 |" in tabla_md([r]))

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
