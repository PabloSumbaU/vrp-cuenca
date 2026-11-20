"""
src/convergencia.py
====================
Análisis de convergencia del algoritmo genético (Hito 5, docs/PLAN.md).

Cada corrida de main.py guarda en su JSON el historial de la mejor solución por
generación: [generación, aptitud, rutas, km]. Con una sola corrida larga se sabe
cuánto habría dado con menos generaciones (el valor del historial en esa
generación), así que basta con corridas largas para varias poblaciones y semillas.

  leer_corridas(carpetas)   una fila por JSON de corrida (zona*_seed*.json).
  resumen(filas, cortes)    costo en cada corte de generaciones, mejora sobre la
                            población inicial, última generación con mejora y
                            variación entre semillas.
  tabla_md(...)             el resumen en Markdown.
"""

import glob
import json
import os
import statistics

CORTES = (0, 50, 100, 250, 500, 1000, 2000)


def _valor_en(historial, gen):
    """Aptitud de la mejor solución al terminar la generación `gen` (o la última)."""
    previo = None
    for g, f, *_ in historial:
        if g > gen:
            break
        previo = f
    return previo


def leer_corridas(carpetas):
    filas = []
    for carpeta in carpetas:
        for p in sorted(glob.glob(os.path.join(carpeta, "zona*_seed*.json"))):
            with open(p, encoding="utf-8") as f:
                c = json.load(f)
            h = c.get('historial') or []
            if not h:
                continue
            ultima_mejora = max((g for (g, f, *_), (_, f0, *_) in zip(h[1:], h[:-1]) if f < f0 - 1e-9),
                                default=0)
            filas.append({
                'carpeta': os.path.basename(os.path.normpath(carpeta)), 'archivo': os.path.basename(p),
                'zona': c.get('zona'), 'dia': c.get('dia'), 'semilla': c.get('semilla'),
                'poblacion': c.get('poblacion'), 'generaciones': c.get('generaciones'),
                'minutos': c.get('minutos'), 'inicial': h[0][1], 'final': h[-1][1],
                'rutas_inicial': h[0][2], 'rutas_final': h[-1][2],
                'km_inicial': h[0][3], 'km_final': h[-1][3],
                'ultima_mejora': ultima_mejora, 'historial': h,
            })
    return filas


def resumen(filas, cortes=CORTES):
    """Agrupa por (zona, día, población, generaciones): promedio y rango entre semillas."""
    grupos = {}
    for f in filas:
        grupos.setdefault((f['zona'], f['dia'], f['poblacion'], f['generaciones']), []).append(f)
    out = []
    for (zona, dia, pob, _), fs in sorted(grupos.items(),
                                          key=lambda kv: (str(kv[0][0]), str(kv[0][1]), kv[0][2] or 0,
                                                          kv[0][3] or 0)):
        gmax = min(f['generaciones'] or 0 for f in fs)
        en_corte = {}
        for g in cortes:
            if g > gmax:
                continue
            vals = [_valor_en(f['historial'], g) for f in fs]
            en_corte[g] = statistics.mean(vals)
        finales = [f['final'] for f in fs]
        out.append({
            'zona': zona, 'dia': dia, 'poblacion': pob, 'semillas': len(fs), 'generaciones': gmax,
            'minutos': statistics.mean(f['minutos'] or 0 for f in fs),
            'inicial': statistics.mean(f['inicial'] for f in fs),
            'final': statistics.mean(finales),
            'final_min': min(finales), 'final_max': max(finales),
            'variacion_pct': (max(finales) - min(finales)) / statistics.mean(finales) * 100,
            'mejora_pct': (1 - statistics.mean(finales) / statistics.mean(f['inicial'] for f in fs)) * 100,
            'rutas_final': statistics.mean(f['rutas_final'] for f in fs),
            'ultima_mejora': max(f['ultima_mejora'] for f in fs),
            'en_corte': en_corte,
        })
    return out


def tabla_md(res, cortes=CORTES):
    L = ["# Convergencia del algoritmo genético", "",
         "Costo (USD) de la mejor solución, promedio entre semillas. La columna de cada número de",
         "generaciones sale del historial de las corridas largas.", ""]
    cs = [g for g in cortes if any(g in r['en_corte'] for r in res)]
    L.append("| Zona | Día | Población | Semillas | " + " | ".join(f"gen {g}" for g in cs)
             + " | Final | Mejora sobre la inicial | Rango entre semillas | Última mejora (gen) | Rutas | Minutos |")
    L.append("|" + "---|" * (4 + len(cs) + 6))
    for r in res:
        celdas = [f"{r['en_corte'][g]:,.0f}" if g in r['en_corte'] else "—" for g in cs]
        L.append(f"| {r['zona']} | {r['dia']} | {r['poblacion']} | {r['semillas']} | " + " | ".join(celdas)
                 + f" | {r['final']:,.0f} (gen {r['generaciones']}) | {r['mejora_pct']:.1f} % | {r['variacion_pct']:.1f} % | {r['ultima_mejora']} | "
                   f"{r['rutas_final']:.1f} | {r['minutos']:.1f} |")
    L.append("")
    return "\n".join(L)
