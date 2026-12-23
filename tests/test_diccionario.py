"""
tests/test_diccionario.py
==========================
Validación, sin conexión, del Hito 15: diccionarios, vistas Usuario y Experto, inicio
sin comandos y escenarios que parten del plan actual.

    python -X utf8 tests/test_diccionario.py
"""
import json
import os
import re
import sys
import tempfile
sys.path.insert(0, os.getcwd())

import iniciar
from src import diccionario as dic, escenario, semana, servidor
from src import pagina_semana as ps, reporte_rutas as rr
from src.config import CONFIG
from src.zonas import cargar_zonas

OK = []


def check(nombre, cond, detalle=""):
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle and not cond else ""))


print("1. Diccionarios")
basicos = [k for _, ks in escenario.BASICOS for k in ks]
check("cada dato básico es editable, no se repite y tiene explicación para el usuario",
      len(set(basicos)) == len(basicos) and set(basicos) == set(dic.USUARIO) <= set(escenario.EDITABLES))
check("cada parámetro editable tiene su entrada en el diccionario del experto",
      set(dic.EXPERTO) == set(escenario.EDITABLES), str(set(dic.EXPERTO) ^ set(escenario.EDITABLES)))
for ruta, texto in dic.documentos().items():
    with open(ruta, encoding="utf-8") as f:
        check(f"{ruta} está al día (python -m src.diccionario)", f.read() == texto)
JERGA = r"(?i)split|cromosoma|semilla|\bD\d{1,2}\b|config\.py|docs/|generaciones|Clarke|techo\(|[A-Z]+_[A-Z]+"
usuario = json.dumps(dic.bloques_usuario(), ensure_ascii=False)
check("el diccionario del usuario no usa términos del algoritmo", not re.search(JERGA, usuario),
      str(re.findall(JERGA, usuario)))
monto = sum(float(m.split()[0].replace(",", "")) for _, m, _ in dic.MANT_INCLUYE)
check("lo que incluye el mantenimiento suma el valor de config.py",
      abs(monto / (4377 * 312) - CONFIG['MAINTENANCE_USD_PER_KM']) < 1e-9)

print("\n2. Portada: vistas y formulario")
tmp = tempfile.mkdtemp()
Z = cargar_zonas()
for z in range(1, 9):
    for dia in ('primero', 'otro'):
        for s, costo in ((1, 500.0), (2, 450.0)):
            with open(semana.ruta_resultado(tmp, z, dia, s), "w", encoding="utf-8") as f:
                json.dump({'camiones': 3, 'fitness': costo, 'toneladas': 30.0, 'dias_acumulados': 3.0, 'reparto': 'zona',
                           'semilla': s, 'rutas': [["1", "2"]], 'parametros': {},
                           'desglose': {'km': 100.0, 'costo_usd': costo, 'galones': 40.0, 'co2_kg': 400.0, 'co_kg': 1.0}}, f)
R = semana.resumir(tmp, [1, 2], zonas=Z)
pag = ps.pagina(R, Z, tmp)
check("la portada abre en la vista Usuario y tiene el botón de Experto",
      '<body>' in pag and 'data-vista="experto"' in pag and "function ponerVista" in pag)
check("Basura y Parámetros siguen en la página, solo para la vista Experto",
      all(re.search(rf'data-p="{k}" class="solo-experto"', pag) and f'id="p-{k}"' in pag for k in ('basura', 'parametros')))
form = ps._html_escenario(R)
antes, despues = form.split('id="esc-avanzadas"')
check("los datos básicos van primero y los demás en «Opciones avanzadas»",
      re.findall(r'data-clave="(\w+)"', antes) == basicos
      and set(re.findall(r'data-clave="(\w+)"', despues)) == set(escenario.EDITABLES) - set(basicos))
check("los tiempos por parada están ocultos",
      all(f'<tr hidden><td><label for="e-{k}">' in form for k in escenario.OCULTOS) and form.count("<tr hidden>") == 2)
CONFIG['STOP_TIME_SEC'] = 10.0
try:
    check("salvo en la portada de un escenario que los cambió", ps._html_escenario(R).count("<tr hidden>") == 1)
finally:
    CONFIG['STOP_TIME_SEC'] = 0.0
check("ninguna página dice que el mantenimiento incluye las llantas",
      "llantas" not in pag.split('id="p-ayuda"')[0] and "y llantas" not in open(rr.__file__, encoding="utf-8").read())

print("\n3. Escenario desde el plan actual y avance")
dest = os.path.join(tmp, "ini")
n = servidor.preparar_iniciales(tmp, dest, [1, 3])
with open(os.path.join(dest, "zona3_otro.json"), encoding="utf-8") as f:
    check("copia la corrida de menor costo de cada zona y día",
          n == 4 and len(os.listdir(dest)) == 4 and json.load(f)['fitness'] == 450.0)
corrida = {'poblacion': 20, 'generaciones': 50, 'sin_mejora': 0, 'semillas': [1], 'zonas': [1], 'paralelo': 1}
cr = servidor.Corredor(tmp)
check("la opción es explícita: solo con desde_actual se pasa --inicial-de",
      "--inicial-de" in cr.comando(os.path.join(tmp, "e1"), "p.json", servidor.validar_corrida(dict(corrida, desde_actual=True))[0])
      and "--inicial-de" not in cr.comando(os.path.join(tmp, "e2"), "p.json", servidor.validar_corrida(corrida)[0]))
reg = os.path.join(tmp, "r.log")


def hechas(texto):
    with open(reg, "w", encoding="utf-8") as f:
        f.write(texto)
    return servidor.contar_hechas(reg)


serie = "[semana] zona 1, día primero, semilla 1: main.py --zona 1\n...\n[semana] zona 1, día otro, semilla 1: main.py --zona 1\n"
check("avance en serie y en paralelo",
      hechas(serie) == 1 and hechas(serie + "[semana] Corridas terminadas en 1.0 min\n") == 2
      and hechas("[semana] 1/4 zona 1, día primero, semilla 1: listo, 0.2 min\n") == 1 and hechas("") == 0)

print("\n4. iniciar.py")
base = os.path.join(tmp, "base")
vieja, nueva = os.path.join(base, "vieja"), os.path.join(base, "nueva")
for i, c in enumerate((vieja, nueva)):
    os.makedirs(c)
    r = os.path.join(c, "zona1_primero_seed1.json")
    open(r, "w").close()
    os.utime(r, (1000 + i, 1000 + i))
check("sin los resultados finales, elige la corrida más reciente",
      iniciar.elegir_carpeta(base, os.path.join(base, "no_existe")) == nueva)
check("los resultados finales tienen prioridad", iniciar.elegir_carpeta(base, vieja) == vieja)
portada = os.path.join(nueva, "semana_seed1.html")
falta = iniciar.al_dia(portada, nueva)
open(portada, "w").close()
nueva_ok = iniciar.al_dia(portada, nueva)
os.utime(portada, (500, 500))
check("rehace la portada si falta o es anterior a las corridas o al código",
      not falta and nueva_ok and not iniciar.al_dia(portada, nueva))

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
