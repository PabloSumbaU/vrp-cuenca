"""
tests/test_intercambio.py
==========================
Validación, sin conexión, de la interfaz para pasar rutas de un algoritmo a otro
(Hito 12; src/intercambio.py, importar_resultados.py, main.py --inicial).

  1. Formato común: escribir y leer; también corridas de main.py y secuencias de C&W.
  2. Traducción de nodos a las paradas de esta instancia (mapa de compactación).
  3. importar_resultados.py: la carpeta del script de C&W al formato común.
  4. main.py --inicial con un plan cuyos nodos no son paradas (grafo sintético): se
     traducen, el plan se evalúa en la generación 0 y el resultado no es peor.
  5. Comparación por zona y día (importar_resultados.py --comparar).

    python -X utf8 tests/test_intercambio.py
"""
import json
import os
import subprocess
import sys
import tempfile
sys.path.insert(0, os.getcwd())

from src import intercambio as ic
import importar_resultados as imp

OK = []


def check(nombre, cond, detalle=""):
    """El detalle solo se muestra si la prueba falla."""
    OK.append(bool(cond))
    print(f"  [{'OK' if cond else 'FALLA'}] {nombre}" + (f" -- {detalle}" if detalle and not cond else ""))


tmp = tempfile.mkdtemp()

# ---------------------------------------------------------------------------
print("1. Formato común")
p = ic.escribir(os.path.join(tmp, "a", ic.nombre_archivo(3, "otro")), [[1, 2], ["3"]], zona=3, dia="otro",
                grupo="G", resumen={'rutas': 2})
plan = ic.leer(p)
check("escribir y leer: nombre, formato, metadatos y nodos como texto",
      os.path.basename(p) == "zona3_otro.json" and plan['formato'] == ic.FORMATO and plan['zona'] == 3
      and plan['dia'] == "otro" and plan['grupo'] == "G" and plan['rutas'] == [["1", "2"], ["3"]])
corrida = os.path.join(tmp, "zona1_primero_seed1.json")
with open(corrida, "w", encoding="utf-8") as f:
    json.dump({'fitness': 10.0, 'rutas': [["5", "6"], ["7"]]}, f)
check("lee el JSON de una corrida de main.py", ic.leer(corrida)['rutas'] == [["5", "6"], ["7"]])
sec = os.path.join(tmp, "Z4_primero_secuencias.json")
with open(sec, "w", encoding="utf-8") as f:
    json.dump({"10": ["c"], "2": ["b"], "1": ["a", "a2"]}, f)
plan = ic.leer(sec)
check("lee las secuencias de C&W, en orden numérico de ruta, con zona y día del nombre",
      plan['rutas'] == [["a", "a2"], ["b"], ["c"]] and plan['zona'] == 4 and plan['dia'] == "primero")
malo = os.path.join(tmp, "malo.json")
with open(malo, "w", encoding="utf-8") as f:
    json.dump({'fitness': 1}, f)
try:
    ic.leer(malo)
    check("rechaza un archivo sin rutas", False)
except ValueError:
    check("rechaza un archivo sin rutas", True)

# ---------------------------------------------------------------------------
print("\n2. Traducción a las paradas de esta instancia")
clientes = [101, 102, 103, 104]
mapa = {201: 102, 202: 999, 101: 101}
tour, info = ic.traducir([["101", "201", "102", "202"], ["103", "300"]], clientes, mapa)
check("orden del plan, nodos traducidos a su parada, repetidos y ajenos fuera, faltantes al final",
      tour == [101, 102, 103, 104] and info == {'nodos': 6, 'directos': 2, 'traducidos': 1, 'repetidos': 1,
                                                'sin_parada': 2, 'faltan': 1}, f"{tour} {info}")
check("sin mapa, solo los nodos que ya son clientes",
      ic.traducir([["201", "103"]], clientes)[0] == [103, 101, 102, 104])
check("el texto del resumen nombra lo que pasó",
      "3 de 4 paradas" in ic.texto_info(info, clientes) and "1 al final" in ic.texto_info(info, clientes))

# ---------------------------------------------------------------------------
print("\n3. importar_resultados.py: carpeta del script de C&W")
cw = os.path.join(tmp, "Resultados_X")
os.makedirs(cw)
for z, dia, rutas in ((1, "primero", {"1": ["11", "12"], "2": ["-1", "13"]}), (1, "otro", {"1": ["11", "12", "13"]})):
    with open(os.path.join(cw, f"Z{z}_{dia}_secuencias.json"), "w", encoding="utf-8") as f:
        json.dump(rutas, f)
with open(os.path.join(cw, "resumen_zona_dia_tipo.csv"), "w", encoding="utf-8-sig") as f:
    f.write("Zona,Días,Horario,Día tipo,Basura (t),Rutas,Km,Costo (USD)\n"
            "1,LMV,08-12,primero,78.56,2,345.8,1955.53\n1,LMV,08-12,otro,52.37,1,274.5,1456.63\n")
with open(os.path.join(cw, "parametros_utilizados.json"), "w", encoding="utf-8") as f:
    json.dump({'precio_diesel_usd_galon': 3.019, 'mantenimiento_usd_km': 0.967, 'otro': 1}, f)
sal = os.path.join(tmp, "entrada")
escritos = imp.importar_cw(cw, sal)
p1 = ic.leer(os.path.join(sal, "zona1_primero.json"))
check("un archivo por zona y día", sorted(map(os.path.basename, escritos)) == ["zona1_otro.json", "zona1_primero.json"])
check("rutas sin nodos virtuales, resumen y parámetros del grupo",
      p1['rutas'] == [["11", "12"], ["13"]] and p1['resumen'] == {'rutas': 2, 'km': 345.8, 'costo_usd': 1955.53,
                                                                  'toneladas': 78.56}
      and p1['parametros'] == {'precio_diesel_usd_galon': 3.019, 'mantenimiento_usd_km': 0.967}
      and p1['grafo'] == imp.GRAFO_COMUN and p1['algoritmo'].startswith("Clarke"), str(p1))

# ---------------------------------------------------------------------------
print("\n4. main.py --inicial con un plan de otro algoritmo (grafo sintético)")
entorno = {k: v for k, v in os.environ.items() if k != "VRP_PARAMETROS"}
humo = [sys.executable, "-X", "utf8", os.path.join("tests", "humo_main_sintetico.py"), "--zona", "1",
        "--sin-reporte", "--generations", "3"]
c1 = os.path.join(tmp, "c1")
r = subprocess.run(humo + ["--carpeta", c1], capture_output=True, text=True, cwd=os.getcwd(), env=entorno)
base = os.path.join(c1, "zona1_primero_seed3.json")
ok1 = r.returncode == 0 and os.path.exists(base)
check("corrida base", ok1, r.stderr[-500:])
if ok1:
    # Plan "de otro grupo": las mismas rutas, pero cada parada nombrada por otro nodo del
    # grafo que en nuestra compactación cae en ella (otro representante).
    codigo = (
        "import os, sys, json, tempfile; sys.path.insert(0, os.getcwd()); import osmnx as ox\n"
        "from tests.grafo_sintetico import construir; from src.config import CONFIG\n"
        "s = construir(); g = os.path.join(tempfile.mkdtemp(), 'g.graphml'); ox.save_graphml(s['G'], g)\n"
        "CONFIG['GRAFO_ZONA_PATH'] = g; import main\n"
        "sys.argv = ['main.py', '--zona', '1']; a = main.parse_args()\n"
        "G, cl, dem, mapa, st = main.preparar_instancia(a)\n"
        "otros = {}\n"
        "for o, p in mapa.items():\n"
        "    if o != p: otros.setdefault(str(p), str(o))\n"
        "print(json.dumps(otros))\n")
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", codigo], capture_output=True, text=True,
                       cwd=os.getcwd(), env=entorno)
    otros = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {}
    rutas_base = json.load(open(base, encoding="utf-8"))['rutas']
    rutas_otro = [[otros.get(x, x) for x in ruta] for ruta in rutas_base]
    n_cambiados = sum(1 for ruta in rutas_base for x in ruta if x in otros)
    plan = ic.escribir(os.path.join(tmp, "plan", "zona1_primero.json"), rutas_otro, zona=1, dia="primero")
    check("el plan de prueba nombra paradas por otros nodos", n_cambiados > 0, r.stderr[-500:])
    c2 = os.path.join(tmp, "c2")
    r = subprocess.run(humo + ["--carpeta", c2, "--inicial", plan, base], capture_output=True, text=True,
                       cwd=os.getcwd(), env=entorno)
    res = os.path.join(c2, "zona1_primero_seed3.json")
    ok2 = r.returncode == 0 and os.path.exists(res)
    c = json.load(open(res, encoding="utf-8")) if ok2 else {}
    ini = {e['archivo']: e for e in c.get('iniciales') or []}
    check("acepta dos planes iniciales y los nombra", ok2 and c.get('inicial') == "zona1_primero.json, zona1_primero_seed3.json"
          and len(ini) == 2, r.stdout[-400:] + r.stderr[-600:])
    e = ini.get("zona1_primero.json", {})
    check("los nodos que no son paradas se traducen y no falta ninguna parada",
          e.get('traducidos', 0) >= n_cambiados and e.get('faltan') == 0 and e.get('sin_parada') == 0, str(e))
    check("cada plan se evalúa en este modelo (generación 0)",
          all(x.get('aptitud', 0) > 0 and x.get('camiones', 0) > 0 for x in ini.values()))
    check("el resultado no es peor que el mejor plan inicial (élite)",
          ok2 and c['fitness'] <= min(x['aptitud'] for x in ini.values()) + 0.005)  # aptitud guardada con 2 decimales
    check("la consola informa la traducción", "Plan inicial zona1_primero.json:" in r.stdout and "traducidas" in r.stdout)

    # -----------------------------------------------------------------------
    print("\n5. Comparación por zona y día")
    entrada = os.path.join(tmp, "plan")
    ic.escribir(os.path.join(entrada, "zona1_primero.json"), rutas_otro, zona=1, dia="primero",
                resumen={'rutas': 9, 'costo_usd': 999.0})
    md = imp.comparar(entrada, c2, c1, [3])
    texto = open(md, encoding="utf-8").read()
    check("tabla con el plan reportado, en este modelo, desde el plan y la base",
          f"| 1 | primero | 9 | 999.00 | {e['camiones']} | {e['aptitud']:,.2f} | {c['camiones']} | {c['fitness']:,.2f} |" in texto
          and "Faltan zonas" in texto, texto[:900])

print(f"\n{'TODO OK' if all(OK) else 'HAY FALLAS'}: {sum(OK)}/{len(OK)} pruebas")
sys.exit(0 if all(OK) else 1)
