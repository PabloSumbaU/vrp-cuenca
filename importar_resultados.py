"""
importar_resultados.py
=======================
Convierte la salida de otro algoritmo al formato común de rutas (src/intercambio.py,
docs/10_interfaz_resultados.md), un archivo por zona y tipo de día, para usarla como
punto de partida del algoritmo genético (Hito 12).

Hoy lee la carpeta `Resultados_<fecha>` del script de Clarke & Wright del otro grupo
(`Clarke_Wright_CodigoFuente_solo_CW.py`):
  - `Z<Z>_<tipo>_secuencias.json`: las rutas, como listas ordenadas de nodos;
  - `resumen_zona_dia_tipo.csv`: rutas, km, toneladas y costo por zona y día;
  - `parametros_utilizados.json`: los parámetros con que corrió.

    python -X utf8 importar_resultados.py "C:/.../C&W/Resultados_20261219_215844" --salida resultados/cw_grupo/entrada
    python -X utf8 semana.py --inicial-de resultados/cw_grupo/entrada --carpeta resultados/cw_grupo --population 20 --generations 5000 --sin-mejora 1000 --semillas 1 2 3 --paralelo 3 --reportes
    python -X utf8 importar_resultados.py --comparar resultados/cw_grupo/entrada --carpeta resultados/cw_grupo --base resultados/final_2175 --semillas 1 2 3

Con --comparar no convierte: escribe `comparacion_cw.md` en --carpeta, con el plan del
otro algoritmo tal como lo reportó, ese plan evaluado en este modelo (generación 0 de
las corridas de --carpeta) y el resultado final de --carpeta y de --base.
"""
import argparse
import csv
import glob
import json
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.intercambio import ARCHIVO_CW, escribir, leer, nombre_archivo

GRAFO_COMUN = {'nodos': 10652, 'aristas': 23048}


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def leer_resumen_cw(carpeta):
    """{(zona, dia): {'rutas', 'km', 'costo_usd', 'toneladas'}} de resumen_zona_dia_tipo.csv."""
    ruta = os.path.join(carpeta, "resumen_zona_dia_tipo.csv")
    if not os.path.exists(ruta):
        return {}
    out = {}
    with open(ruta, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            try:
                clave = (int(float(r['Zona'])), r['Día tipo'].strip())
            except (KeyError, ValueError):
                continue
            out[clave] = {'rutas': int(float(r['Rutas'])), 'km': _num(r.get('Km')),
                          'costo_usd': _num(r.get('Costo (USD)')), 'toneladas': _num(r.get('Basura (t)'))}
    return out


def importar_cw(carpeta, salida, grupo="Grupo Clarke & Wright",
                algoritmo="Clarke & Wright + mejora entre rutas"):
    """Convierte la carpeta Resultados_<fecha> del script de C&W. Devuelve los archivos escritos."""
    resumen = leer_resumen_cw(carpeta)
    par_ruta = os.path.join(carpeta, "parametros_utilizados.json")
    parametros = None
    if os.path.exists(par_ruta):
        with open(par_ruta, encoding="utf-8") as f:
            p = json.load(f)
        parametros = {k: p[k] for k in ('precio_diesel_usd_galon', 'mantenimiento_usd_km', 'costo_variable_usd_km',
                                         'costo_tripulacion_usd_ruta', 'capacidad_kg', 'turno_max_h',
                                         'recoleccion_max_h', 'umbral_compactacion_m') if k in p}
    escritos = []
    for ruta in sorted(glob.glob(os.path.join(carpeta, "Z*_secuencias.json"))):
        m = ARCHIVO_CW.match(os.path.basename(ruta))
        if not m:
            continue
        zona, dia = int(m.group(1)), m.group(2)
        plan = leer(ruta)
        virtuales = sum(1 for r in plan['rutas'] for x in r if x.startswith('-'))
        rutas = [[x for x in r if not x.startswith('-')] for r in plan['rutas']]
        destino = escribir(os.path.join(salida, nombre_archivo(zona, dia)), rutas, zona=zona, dia=dia,
                           grupo=grupo, algoritmo=algoritmo, grafo=GRAFO_COMUN, parametros=parametros,
                           resumen=resumen.get((zona, dia)))
        res = resumen.get((zona, dia)) or {}
        print(f"  zona {zona} {dia:7s}: {len(rutas):3d} rutas, {sum(map(len, rutas)):5d} paradas"
              + (f", {res['km']:.1f} km, {res['costo_usd']:,.2f} USD" if res else "")
              + (f" ({virtuales} nodos virtuales omitidos)" if virtuales else "") + f" -> {destino}")
        escritos.append(destino)
    if not escritos:
        raise SystemExit(f"No hay archivos Z<zona>_<tipo>_secuencias.json en {carpeta}.")
    if len(escritos) < 16:
        print(f"  Aviso: {len(escritos)} de 16 zonas y días.")
    return escritos


def comparar(entrada, carpeta, base, semillas):
    """Tabla por zona y día: plan importado (reportado y en este modelo), resultado con
    ese plan como punto de partida y resultado de base. Escribe comparacion_cw.md."""
    from src.semana import ruta_resultado

    def mejor(carp, z, dia):
        cs = []
        for s in semillas:
            r = ruta_resultado(carp, z, dia, s)
            if os.path.exists(r):
                with open(r, encoding="utf-8") as f:
                    cs.append(json.load(f))
        return min(cs, key=lambda c: c['fitness']) if cs else None

    filas, tot = [], {k: 0.0 for k in ('rep', 'gen0', 'fin', 'base')}
    completo = True
    for z in range(1, 9):
        for dia in ('primero', 'otro'):
            veces = 1 if dia == 'primero' else 2
            ruta_plan = os.path.join(entrada, nombre_archivo(z, dia))
            plan = leer(ruta_plan) if os.path.exists(ruta_plan) else {}
            rep = (plan.get('resumen') or {})
            c, b = mejor(carpeta, z, dia), mejor(base, z, dia)
            g0 = None
            if c:
                for e in c.get('iniciales') or []:
                    if e.get('archivo') == nombre_archivo(z, dia):
                        g0 = e
            fila = (z, dia, rep.get('rutas'), rep.get('costo_usd'), g0 and g0['camiones'], g0 and g0['aptitud'],
                    c and c['camiones'], c and c['fitness'], b and b['camiones'], b and b['fitness'])
            filas.append(fila)
            for k, v in zip(('rep', 'gen0', 'fin', 'base'), (fila[3], fila[5], fila[7], fila[9])):
                if v is None:
                    completo = False
                else:
                    tot[k] += veces * v

    def f(x, d=0):
        return "—" if x is None else (f"{x:,.{d}f}")

    L = ["# Rutas de Clarke & Wright del otro grupo como punto de partida", "",
         f"Planes: `{entrada}`. Corridas con esos planes: `{carpeta}`. Base: `{base}`. "
         f"Semillas: {', '.join(map(str, semillas))} (la mejor de cada zona y día).", "",
         "| Zona | Día | C&W: rutas | C&W: USD (reportado) | C&W en este modelo: rutas | USD | "
         "Desde C&W + genético: rutas | USD | Base: rutas | USD |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for z, dia, r1, c1, r2, c2, r3, c3, r4, c4 in filas:
        L.append(f"| {z} | {dia} | {f(r1)} | {f(c1, 2)} | {f(r2)} | {f(c2, 2)} | {f(r3)} | {f(c3, 2)} "
                 f"| {f(r4)} | {f(c4, 2)} |")
    L += ["", "Semana (primer día + 2 × otro día):", "",
          f"- C&W del otro grupo, como lo reportó: {f(tot['rep'], 2)} USD",
          f"- C&W en este modelo (su orden, cortado por nuestro split, con nuestra basura): {f(tot['gen0'], 2)} USD",
          f"- Genético arrancando desde su C&W: {f(tot['fin'], 2)} USD",
          f"- Base (nuestro genético, sin sus planes): {f(tot['base'], 2)} USD", ""]
    if not completo:
        L += ["**Faltan zonas o días** en alguna columna: los totales no son comparables.", ""]
    L += ["Notas: la basura por zona del otro grupo difiere de la nuestra (reparto propio por "
          "parroquia); la de la semana es la misma (1,432.2 t). «En este modelo» usa nuestra basura, "
          "nuestra compactación y nuestras restricciones.", ""]
    ruta = os.path.join(carpeta, "comparacion_cw.md")
    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    print("\n".join(L))
    print(f"\n[importar] Comparación guardada en {ruta}")
    return ruta


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("origen", nargs="?", help="Carpeta Resultados_<fecha> del script de C&W")
    ap.add_argument("--salida", default="resultados/cw_grupo/entrada",
                    help="Carpeta de los planes en el formato común")
    ap.add_argument("--grupo", default="Grupo Clarke & Wright")
    ap.add_argument("--algoritmo", default="Clarke & Wright + mejora entre rutas")
    ap.add_argument("--comparar", metavar="ENTRADA", default=None,
                    help="Comparar en vez de convertir: carpeta de los planes importados")
    ap.add_argument("--carpeta", default="resultados/cw_grupo", help="Con --comparar: corridas con los planes")
    ap.add_argument("--base", default="resultados/final_2175", help="Con --comparar: corridas sin los planes")
    ap.add_argument("--semillas", type=int, nargs="+", default=[1, 2, 3])
    a = ap.parse_args()
    if a.comparar:
        comparar(a.comparar, a.carpeta, a.base, a.semillas)
        return
    if not a.origen:
        ap.error("falta la carpeta Resultados_<fecha> (o use --comparar)")
    print(f"[importar] {a.origen} -> {a.salida}")
    importar_cw(a.origen, a.salida, a.grupo, a.algoritmo)


if __name__ == "__main__":
    main()
