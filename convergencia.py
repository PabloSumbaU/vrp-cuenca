"""
convergencia.py
================
Experimento de convergencia del algoritmo genético (Hito 5, docs/PLAN.md): corre
main.py en algunas zonas con varias poblaciones y semillas, con muchas
generaciones, y resume cómo baja el costo.

    # Una corrida de prueba, para medir el tiempo:
    python -X utf8 convergencia.py --zonas 3 --poblaciones 60 --generaciones 1000 --semillas 1

    # El experimento completo:
    python -X utf8 convergencia.py --zonas 1 3 --poblaciones 20 60 --generaciones 1000 --semillas 1 2 3

    # Solo el resumen de lo que ya está corrido:
    python -X utf8 convergencia.py --solo-resumen

Cada configuración guarda sus corridas en resultados/conv_p<P>_g<G>/ (sin reporte
HTML). Las que ya existen no se repiten. El resumen queda en
resultados/convergencia.md.
"""

import argparse
import glob
import os
import subprocess
import sys
import time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.convergencia import leer_corridas, resumen, tabla_md


def main():
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Convergencia del algoritmo genético")
    ap.add_argument("--zonas", type=int, nargs="+", default=[1, 3])
    ap.add_argument("--dias", nargs="+", choices=["primero", "otro"], default=["primero"])
    ap.add_argument("--poblaciones", type=int, nargs="+", default=[20, 60])
    ap.add_argument("--generaciones", type=int, default=1000)
    ap.add_argument("--semillas", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--solo-resumen", action="store_true")
    a = ap.parse_args()

    if not a.solo_resumen:
        t0 = time.time()
        for p in a.poblaciones:
            carpeta = os.path.join("resultados", f"conv_p{p}_g{a.generaciones}")
            for z in a.zonas:
                for d in a.dias:
                    for s in a.semillas:
                        destino = os.path.join(carpeta, f"zona{z}_{d}_seed{s}.json")
                        if os.path.exists(destino):
                            print(f"[convergencia] ya existe {destino}")
                            continue
                        cmd = [sys.executable, "-X", "utf8", "main.py", "--zona", str(z), "--dia", d,
                               "--seed", str(s), "--population", str(p),
                               "--generations", str(a.generaciones), "--carpeta", carpeta,
                               "--sin-reporte"]
                        print(f"\n[convergencia] {' '.join(cmd[3:])}")
                        r = subprocess.run(cmd)
                        if r.returncode != 0:
                            print(f"[convergencia] falló (código {r.returncode})")
        print(f"\n[convergencia] Corridas terminadas en {(time.time() - t0) / 60:.1f} min")

    carpetas = sorted(glob.glob(os.path.join("resultados", "conv_p*_g*")))
    filas = leer_corridas(carpetas)
    if not filas:
        print("[convergencia] No hay corridas en resultados/conv_p*_g*/")
        return
    md = tabla_md(resumen(filas))
    with open(os.path.join("resultados", "convergencia.md"), "w", encoding="utf-8") as f:
        f.write(md)
    print("\n" + md)
    print("[convergencia] Resumen guardado en resultados/convergencia.md")


if __name__ == "__main__":
    main()
