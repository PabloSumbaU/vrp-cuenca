"""
semana.py
==========
Corre las 16 instancias de la semana (8 zonas de la EMAC x 2 tipos de día) con
main.py y arma el resumen (src/semana.py, docs/propuesta_zonas.md).

    python -X utf8 semana.py --population 20 --generations 50 --seed 42
    python -X utf8 semana.py --solo-resumen --seed 42
    python -X utf8 semana.py --solo-resumen --semillas 1 2 3 --carpeta resultados/final --servir
    python -X utf8 semana.py --zonas 1 2 --dias primero
    python -X utf8 semana.py --population 20 --generations 5000 --sin-mejora 1000 --semillas 1 2 3
    python -X utf8 semana.py --reparto parroquia --carpeta resultados/parroquia ...

Cada corrida es un proceso de main.py; su resultado queda en
resultados/zonaZ_D_seedN.json (y su reporte HTML, salvo con --sin-reporte). Las
corridas que ya existen no se repiten, salvo con --rehacer. El resumen queda en
resultados/semana_seedN.md y .json, y la portada para presentar en
resultados/semana_seedN.html (con --reportes, también se regeneran las páginas de
rutas de cada zona y día). Con --semillas, cada zona y día se corre con
cada semilla y el resumen toma la de menor costo (semana_seeds1-2-3.md).

Con --paralelo N corren N corridas a la vez (cada una en su proceso; mismos
resultados). Primero todos los días 'primero' y después los 'otro'.

Arranque en caliente: el día 'otro' de cada zona recibe con --inicial la mejor
solución del primer día de esa zona que haya en la carpeta (--sin-arranque lo
apaga). Para repetir solo los días 'otro':
    python -X utf8 semana.py --dias otro --rehacer --semillas 1 2 3 --carpeta resultados/zona_cw ...
"""

import argparse
import os
import subprocess
import sys
import time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.semana import resumir, guardar, ruta_resultado, tabla_md
from src.pagina_semana import generar as generar_pagina, nombre_reporte


def correr(trabajos, paralelo, carpeta):
    """Ejecuta los trabajos [(etiqueta, comando, nombre del registro)].

    paralelo <= 1: uno tras otro, con la salida en la consola (como antes).
    paralelo > 1: varios procesos a la vez; la salida de cada uno va a
    <carpeta>/registros/<nombre>.log y en la consola solo se informa cuándo termina.
    Cada corrida es independiente (su propia semilla), así que el resultado es el
    mismo que en serie.
    """
    if not trabajos:
        return
    if paralelo <= 1:
        for etq, cmd, _ in trabajos:
            print(f"\n[semana] {etq}: {' '.join(cmd[3:])}")
            r = subprocess.run(cmd)
            if r.returncode != 0:
                print(f"[semana] Falló: {etq} (código {r.returncode}).")
        return
    from concurrent.futures import ThreadPoolExecutor, as_completed
    regs = os.path.join(carpeta, "registros")
    os.makedirs(regs, exist_ok=True)
    print(f"\n[semana] {len(trabajos)} trabajos, {paralelo} a la vez; salida en {regs}")

    def uno(t):
        etq, cmd, nombre = t
        t1 = time.time()
        with open(os.path.join(regs, nombre + ".log"), "w", encoding="utf-8") as f:
            r = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT)
        return etq, r.returncode, (time.time() - t1) / 60, nombre

    hechos = 0
    with ThreadPoolExecutor(max_workers=paralelo) as ex:
        for fut in as_completed([ex.submit(uno, t) for t in trabajos]):
            etq, cod, mins, nombre = fut.result()
            hechos += 1
            estado = "listo" if cod == 0 else f"FALLÓ (código {cod}; ver registros/{nombre}.log)"
            print(f"[semana] {hechos}/{len(trabajos)} {etq}: {estado}, {mins:.1f} min")


def mejor_primero(carpeta, zona, semillas):
    """JSON de menor costo del primer día de la zona, entre las semillas; None si no hay.

    Arranque en caliente del día 'otro' (docs/04_algoritmo.md): las paradas son las
    mismas y hay menos basura, así que esas rutas también sirven el otro día.
    """
    import json
    mejor = None
    for s in semillas:
        ruta = ruta_resultado(carpeta, zona, 'primero', s)
        if os.path.exists(ruta):
            with open(ruta, encoding="utf-8") as f:
                fit = json.load(f).get('fitness', float('inf'))
            if mejor is None or fit < mejor[0]:
                mejor = (fit, ruta)
    return mejor[1] if mejor else None


def main():
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Las 16 corridas de la semana y su resumen")
    ap.add_argument("--population", type=int, default=None)
    ap.add_argument("--generations", type=int, default=None)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--semillas", type=int, nargs="+", default=None,
                    help="Varias semillas por zona y día; el resumen toma la de menor costo")
    ap.add_argument("--sin-mejora", type=int, default=0,
                    help="Pasa a main.py: parar tras tantas generaciones sin mejorar")
    ap.add_argument("--reparto", choices=["zona", "parroquia"], default=None,
                    help="Pasa a main.py el reparto de la basura (por defecto, el de src/config.py)")
    ap.add_argument("--zonas", type=int, nargs="+", default=list(range(1, 9)))
    ap.add_argument("--dias", nargs="+", choices=["primero", "otro"], default=["primero", "otro"])
    ap.add_argument("--sin-arranque", action="store_true",
                    help="No arrancar el día 'otro' desde la mejor solución del primer día")
    ap.add_argument("--rehacer", action="store_true", help="Repetir las corridas que ya existen")
    ap.add_argument("--sin-reporte", action="store_true", help="No generar el HTML de cada corrida")
    ap.add_argument("--solo-resumen", action="store_true", help="No correr nada: solo resumir")
    ap.add_argument("--carpeta", default="resultados", help="Carpeta de los resultados")
    ap.add_argument("--servir", action="store_true",
                    help="Abrir la portada desde un servidor local (permite el fondo de OpenStreetMap)")
    ap.add_argument("--puerto", type=int, default=8000)
    ap.add_argument("--carto-key", default=os.environ.get("CARTO_API_KEY"),
                    help="Clave de CARTO para sus fondos (se guarda en clave_carto.js en la carpeta)")
    ap.add_argument("--paralelo", type=int, default=1,
                    help="Corridas (y páginas de rutas) a la vez, cada una en su proceso. Cada proceso "
                         "carga el grafo: use tantos como núcleos y memoria tenga (por ejemplo 3 o 4). "
                         "Los resultados son los mismos; la salida de cada corrida va a "
                         "<carpeta>/registros/")
    ap.add_argument("--reportes", action="store_true",
                    help="Regenerar la página de rutas de la semilla elegida de cada zona y día")
    a = ap.parse_args()

    semillas = a.semillas or [a.seed]
    if not a.solo_resumen:
        t0 = time.time()
        # Primero los días 'primero' y después los 'otro': el arranque en caliente del
        # día 'otro' necesita la mejor solución del primer día de su zona.
        for fase in [d for d in ('primero', 'otro') if d in a.dias]:
            trabajos = []
            for z, sem in [(z, s) for z in a.zonas for s in semillas]:
                destino = ruta_resultado(a.carpeta, z, fase, sem)
                if os.path.exists(destino) and not a.rehacer:
                    print(f"[semana] zona {z}, día {fase}, semilla {sem}: ya existe {destino}")
                    continue
                cmd = [sys.executable, "-X", "utf8", "main.py", "--zona", str(z), "--dia", fase,
                       "--seed", str(sem), "--carpeta", a.carpeta]
                if a.sin_mejora:
                    cmd += ["--sin-mejora", str(a.sin_mejora)]
                if a.reparto:
                    cmd += ["--reparto", a.reparto]
                if a.population:
                    cmd += ["--population", str(a.population)]
                if a.generations:
                    cmd += ["--generations", str(a.generations)]
                if a.sin_reporte:
                    cmd.append("--sin-reporte")
                if fase == 'otro' and not a.sin_arranque:
                    ini = mejor_primero(a.carpeta, z, semillas)
                    if ini:
                        cmd += ["--inicial", ini]
                    else:
                        print(f"[semana] zona {z}: no hay corridas del primer día en {a.carpeta}; "
                              f"el día 'otro' arranca sin solución previa")
                trabajos.append((f"zona {z}, día {fase}, semilla {sem}", cmd,
                                 f"zona{z}_{fase}_seed{sem}"))
            correr(trabajos, a.paralelo, a.carpeta)
        print(f"\n[semana] Corridas terminadas en {(time.time() - t0) / 60:.1f} min")

    R = resumir(a.carpeta, semillas)
    os.makedirs(a.carpeta, exist_ok=True)
    md = guardar(R, a.carpeta)
    if a.reportes:
        trabajos = []
        for f in R['filas']:
            plan = ruta_resultado(a.carpeta, f['zona'], f['dia'], f['semilla'])
            trabajos.append((f"página de rutas: zona {f['zona']}, día {f['dia']}, semilla {f['semilla']}",
                             [sys.executable, "-X", "utf8", os.path.join("src", "reporte_rutas.py"),
                              "--plan", plan, "--salida",
                              os.path.join(a.carpeta, nombre_reporte(f['zona'], f['dia'], f['semilla']))],
                             f"reporte_zona{f['zona']}_{f['dia']}_seed{f['semilla']}"))
        correr(trabajos, a.paralelo, a.carpeta)
    pagina = generar_pagina(R, a.carpeta)
    print("\n" + tabla_md(R))
    print(f"[semana] Resumen guardado en {md}")
    print(f"[semana] Portada de la semana: {pagina}")
    if a.carto_key:
        from src.servidor import guardar_clave_carto
        guardar_clave_carto(a.carpeta, a.carto_key)
    if a.servir:
        from src.servidor import servir
        servir(os.path.abspath(a.carpeta), os.path.basename(pagina), a.puerto)


if __name__ == "__main__":
    main()
