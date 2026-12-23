"""
iniciar.py
===========
Abre el programa en el navegador, para usarlo sin escribir comandos (Hito 15). En
Windows basta con hacer doble clic en INICIAR.bat, que llama a este archivo.

    python -X utf8 iniciar.py                               # el plan más reciente de resultados/
    python -X utf8 iniciar.py --carpeta resultados/cw_grupo
    python -X utf8 iniciar.py --actualizar                  # rehace la portada y las 16 páginas de rutas

Sin --carpeta usa resultados/cw_grupo (los resultados finales) y, si no está, la
carpeta de resultados/ con la corrida más reciente. Si la portada es anterior al código
o a las corridas, la rehace antes de abrirla. No repite ningún cálculo de rutas.
"""
import argparse
import glob
import os
import re
import subprocess
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
FINAL = os.path.join("resultados", "cw_grupo")
CORRIDA = re.compile(r"^zona(\d)_(primero|otro)_seed(\d+)\.json$")


def corridas(carpeta):
    """[(ruta, semilla)] de las corridas por zona de la carpeta."""
    if not os.path.isdir(carpeta):
        return []
    return [(os.path.join(carpeta, n), int(m.group(3)))
            for n in sorted(os.listdir(carpeta)) if (m := CORRIDA.match(n))]


def elegir_carpeta(base="resultados", final=FINAL):
    """La de los resultados finales o, si no está, la de la corrida más reciente."""
    if corridas(final):
        return final
    con = [c for c in [base, *glob.glob(os.path.join(base, "*"))] if corridas(c)]
    return max(con, key=lambda c: max(os.path.getmtime(r) for r, _ in corridas(c)), default=None)


def al_dia(portada, carpeta):
    """True si la portada existe y es posterior a las corridas y al código que la arma."""
    if not os.path.exists(portada):
        return False
    fuentes = [r for r, _ in corridas(carpeta)] + glob.glob(os.path.join("src", "*.py"))
    parametros = os.path.join(carpeta, "parametros.json")
    if os.path.exists(parametros):
        fuentes.append(parametros)
    return os.path.getmtime(portada) >= max(map(os.path.getmtime, fuentes))


def main():
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Abre el plan de recolección en el navegador")
    ap.add_argument("--carpeta", default=None, help="Carpeta de los resultados")
    ap.add_argument("--actualizar", action="store_true",
                    help="Rehacer la portada y las páginas de rutas (tarda varios minutos)")
    ap.add_argument("--puerto", type=int, default=8000)
    a = ap.parse_args()
    carpeta = os.path.abspath(a.carpeta) if a.carpeta else None
    os.chdir(RAIZ)
    carpeta = carpeta or elegir_carpeta()
    lista = corridas(carpeta) if carpeta else []
    if not lista:
        print("\n  No se encontró ningún plan de recolección.")
        print("  Copie la carpeta de resultados (cw_grupo) dentro de «resultados» y vuelva a intentarlo.")
        return 1
    semillas = sorted({s for _, s in lista})
    from src.servidor import nombre_portada, servir
    portada = nombre_portada(semillas)
    if a.actualizar or not al_dia(os.path.join(carpeta, portada), carpeta):
        print("\n  Preparando el plan. Puede tardar unos minutos...")
        cmd = [sys.executable, "-X", "utf8", "semana.py", "--solo-resumen", "--carpeta", carpeta,
               "--semillas", *map(str, semillas)]
        if a.actualizar:
            cmd.append("--reportes")
        if subprocess.run(cmd).returncode != 0:
            print("\n  No se pudo preparar el plan. Muestre este mensaje a la persona encargada del programa.")
            return 1
    if not os.path.exists("data/grafo_urbano_cuenca.graphml"):
        print("\n  Aviso: falta el mapa de calles (data/grafo_urbano_cuenca.graphml).")
        print("  Puede ver el plan, pero no calcular escenarios.")
    print("\n  El programa se abre en el navegador. No cierre esta ventana mientras lo usa.")
    servir(os.path.abspath(carpeta), portada, a.puerto, escenarios=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
