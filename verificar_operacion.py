"""
verificar_operacion.py
=======================
Revisa los resultados de una semana contra las reglas del modelo, sin repetir
corridas (Hito 10; src/verificacion.py):

  1. rutas con más de un viaje al relleno;
  2. camiones por día con las horas de cada ruta, frente a la fórmula del resumen;
  3. rutas que regresan al garaje después de medianoche;
  4. costo de la semana con otros costos de mantenimiento (docs/propuesta_mantenimiento.md).

Necesita los .rutas.json de las páginas de rutas. Si no están:
    python -X utf8 semana.py --solo-resumen --semillas 1 2 3 --carpeta resultados/final_2175 --reportes

Uso:
    python -X utf8 verificar_operacion.py --carpeta resultados/final_2175 --semillas 1 2 3

Escribe <carpeta>/verificacion.md y lo muestra en la consola.
"""

import argparse
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.semana import resumir
from src.pagina_semana import rutas_semana
from src.verificacion import informe_md

# Costos de mantenimiento para la sensibilidad (USD/km); docs/propuesta_mantenimiento.md.
MANTENIMIENTO = [0.454 / 1.609344,  # valor anterior (0.282 USD/km)
                 0.45 / 1.609344,   # NREL (2022), recolector diésel clase 8: 0.45 USD/mi
                 0.888,             # EMAC, presupuesto 2021 / km de 2019
                 1.44]              # EMAC 2024, solo km urbanos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--carpeta", default="resultados/final_2175")
    ap.add_argument("--semillas", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--holguras", type=float, nargs="+", default=[0, 30],
                    help="Minutos entre regresar al garaje y volver a salir")
    ap.add_argument("--mantenimiento", type=float, nargs="+", default=MANTENIMIENTO,
                    help="Costos de mantenimiento (USD/km) para la sensibilidad")
    a = ap.parse_args()
    R = resumir(a.carpeta, a.semillas)
    if R['faltan']:
        print(f"[verificar] Faltan corridas: {', '.join(R['faltan'])}")
    rutas = rutas_semana(R, a.carpeta)
    md = informe_md(R, rutas, holguras=[h / 60 for h in a.holguras], valores_mant=a.mantenimiento)
    salida = os.path.join(a.carpeta, "verificacion.md")
    with open(salida, "w", encoding="utf-8") as f:
        f.write(md)
    print(md)
    print(f"\n[verificar] Guardado en {salida}")


if __name__ == "__main__":
    main()
