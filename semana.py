"""
semana.py
==========
Corre las 16 instancias de la semana (8 zonas de la EMAC x 2 tipos de día) con
main.py y arma el resumen (src/semana.py, docs/propuesta_zonas.md).

    python -X utf8 semana.py --population 20 --generations 50 --seed 42
    python -X utf8 semana.py --solo-resumen --seed 42
    python -X utf8 semana.py --zonas 1 2 --dias primero

Cada corrida es un proceso de main.py; su resultado queda en
resultados/zonaZ_D_seedN.json (y su reporte HTML, salvo con --sin-reporte). Las
corridas que ya existen no se repiten, salvo con --rehacer. El resumen queda en
resultados/semana_seedN.md y .json.
"""

import argparse
import os
import subprocess
import sys
import time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.semana import resumir, guardar, ruta_resultado, tabla_md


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
    ap.add_argument("--zonas", type=int, nargs="+", default=list(range(1, 9)))
    ap.add_argument("--dias", nargs="+", choices=["primero", "otro"], default=["primero", "otro"])
    ap.add_argument("--rehacer", action="store_true", help="Repetir las corridas que ya existen")
    ap.add_argument("--sin-reporte", action="store_true", help="No generar el HTML de cada corrida")
    ap.add_argument("--solo-resumen", action="store_true", help="No correr nada: solo resumir")
    ap.add_argument("--carpeta", default="resultados", help="Carpeta de los resultados")
    a = ap.parse_args()

    if not a.solo_resumen:
        t0 = time.time()
        for z in a.zonas:
            for d in a.dias:
                destino = ruta_resultado(a.carpeta, z, d, a.seed)
                if os.path.exists(destino) and not a.rehacer:
                    print(f"[semana] zona {z}, día {d}: ya existe {destino}")
                    continue
                cmd = [sys.executable, "-X", "utf8", "main.py", "--zona", str(z), "--dia", d,
                       "--seed", str(a.seed), "--carpeta", a.carpeta]
                if a.population:
                    cmd += ["--population", str(a.population)]
                if a.generations:
                    cmd += ["--generations", str(a.generations)]
                if a.sin_reporte:
                    cmd.append("--sin-reporte")
                print(f"\n[semana] zona {z}, día {d}: {' '.join(cmd[3:])}")
                r = subprocess.run(cmd)
                if r.returncode != 0:
                    print(f"[semana] La corrida de la zona {z}, día {d} falló (código {r.returncode}).")
        print(f"\n[semana] Corridas terminadas en {(time.time() - t0) / 60:.1f} min")

    R = resumir(a.carpeta, a.seed)
    os.makedirs(a.carpeta, exist_ok=True)
    md = guardar(R, a.carpeta)
    print("\n" + tabla_md(R))
    print(f"[semana] Resumen guardado en {md}")


if __name__ == "__main__":
    main()
