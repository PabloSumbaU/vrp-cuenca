"""
src/semana.py
==============
Resumen de la semana a partir de las 16 corridas por zona y tipo de día
(docs/propuesta_zonas.md, sección 3).

Cada corrida de main.py --zona Z --dia D guarda resultados/zonaZ_D_seedN.json con
sus rutas, km, toneladas y costo. Aquí se combinan:

  - Calendario: el grupo LMV recoge el lunes (día 'primero', 3 días acumulados) y
    el miércoles y el viernes ('otro', 2 días); el grupo MJS, el martes, el jueves
    y el sábado.
  - Camiones por día: un camión hace un turno de mañana (horario 08-12) y uno de
    tarde o de noche. Los turnos de tarde (13:00-21:30) y de noche (15:00-24:00)
    se cruzan, así que las rutas de 13-17, 15-19 y 20-24 necesitan camiones
    distintos:
        camiones = máx(rutas de la mañana, rutas de 13-17 + 15-19 + 20-24)
    Debe ser <= MAX_TRUCKS.
  - Costo de la semana: por zona, día 'primero' + 2 x día 'otro'.
  - Con varias semillas, para cada zona y día se toma la corrida de menor costo.
  - Mínimo de rutas por capacidad: techo(toneladas / MAX_CAPACITY). Sirve para ver
    qué tan cerca está la solución de lo mínimo posible.
"""

import json
import math
import os

from src.config import CONFIG
from src.zonas import cargar_zonas, CALENDARIO

DIAS_SEMANA = ['L', 'M', 'X', 'J', 'V', 'S']


def ruta_resultado(carpeta, zona, dia, seed):
    return os.path.join(carpeta, f"zona{zona}_{dia}_seed{seed}.json")


def camiones_del_dia(rutas_por_horario):
    """rutas_por_horario: {hora_inicio: rutas}. Mañana = horario que empieza a las 8."""
    manana = sum(r for h, r in rutas_por_horario.items() if h < 12)
    resto = sum(r for h, r in rutas_por_horario.items() if h >= 12)
    return max(manana, resto)


def resumir(carpeta="resultados", semillas=(42,), zonas=None):
    """Lee las corridas y arma el resumen. Con varias semillas, se queda con la de menor
    costo de cada zona y día. Devuelve un dict; 'faltan' lista las zonas y días sin
    ninguna corrida."""
    if isinstance(semillas, int):
        semillas = (semillas,)
    Z = zonas if zonas is not None else cargar_zonas()
    filas, faltan = [], []
    for _, z in Z.iterrows():
        for dia in ('primero', 'otro'):
            corridas = []
            for sem in semillas:
                p = ruta_resultado(carpeta, int(z['zona']), dia, sem)
                if os.path.exists(p):
                    with open(p, encoding="utf-8") as f:
                        corridas.append((json.load(f), sem))
            if not corridas:
                faltan.append(f"zona {int(z['zona'])}, día {dia}")
                continue
            c, sem = min(corridas, key=lambda x: x[0]['fitness'])
            d = c.get('desglose') or {}
            t = c.get('toneladas')
            filas.append({'zona': int(z['zona']), 'dias': z['dias'], 'dia': dia,
                          'hora_inicio': int(z['hora_inicio']), 'hora_fin': int(z['hora_fin']),
                          'rutas': c['camiones'], 'km': d.get('km'), 'toneladas': t,
                          'rutas_min': math.ceil(t / CONFIG['MAX_CAPACITY'] - 1e-9) if t else None,
                          'semilla': sem, 'n_semillas': len(corridas),
                          'costo_usd': d.get('costo_usd'), 'aptitud': c['fitness'],
                          'generaciones': c.get('generaciones'), 'poblacion': c.get('poblacion')})
    por_dia = []
    for dia_sem in DIAS_SEMANA:
        grupo = next(g for g, cal in CALENDARIO.items() if any(dia_sem in v for v in cal.values()))
        tipo = next(t for t, v in CALENDARIO[grupo].items() if dia_sem in v)
        fs = [f for f in filas if f['dias'] == grupo and f['dia'] == tipo]
        completo = len(fs) == int((Z['dias'] == grupo).sum())
        rutas_h = {}
        for f in fs:
            rutas_h[f['hora_inicio']] = rutas_h.get(f['hora_inicio'], 0) + f['rutas']
        cam = camiones_del_dia(rutas_h) if fs else None
        por_dia.append({'dia': dia_sem, 'grupo': grupo, 'tipo': tipo, 'completo': completo,
                        'rutas': sum(f['rutas'] for f in fs),
                        'camiones': cam,
                        'dentro_de_flota': cam is not None and cam <= CONFIG['MAX_TRUCKS'],
                        'km': sum(f['km'] or 0 for f in fs),
                        'toneladas': sum(f['toneladas'] or 0 for f in fs),
                        'costo_usd': sum(f['costo_usd'] or 0 for f in fs)})
    semana = {k: sum(d[k] for d in por_dia) for k in ('rutas', 'km', 'toneladas', 'costo_usd')}
    return {'semillas': list(semillas), 'filas': filas, 'por_dia': por_dia, 'semana': semana,
            'completo': not faltan, 'faltan': faltan, 'max_trucks': CONFIG['MAX_TRUCKS']}


def _n(x, d=0):
    return "—" if x is None else f"{x:,.{d}f}"


def tabla_md(R):
    """Resumen en Markdown (zonas, días y semana)."""
    sem = R['semillas']
    L = [f"# Resumen de la semana (semilla {sem[0]})" if len(sem) == 1 else
         f"# Resumen de la semana (mejor de las semillas {', '.join(map(str, sem))})", ""]
    if R['faltan']:
        L += [f"**Incompleto:** faltan {len(R['faltan'])} corridas.", ""]
    L += ["## Por zona y tipo de día", "",
          "| Zona | Días | Horario | Día | Rutas | Mín. por capacidad | km | t | Costo (USD) | Semilla |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for f in R['filas']:
        L.append(f"| {f['zona']} | {f['dias']} | {f['hora_inicio']:02d}–{f['hora_fin']:02d} | {f['dia']} | "
                 f"{f['rutas']} | {_n(f['rutas_min'])} | {_n(f['km'], 1)} | {_n(f['toneladas'], 1)} | "
                 f"{_n(f['costo_usd'], 2)} | {f['semilla']} |")
    L += ["", "## Por día", "",
          "| Día | Grupo | Rutas | Camiones | ≤ flota | km | t | Costo (USD) |",
          "|---|---|---|---|---|---|---|---|"]
    for d in R['por_dia']:
        ok = ("—" if d['camiones'] is None else "incompleto" if not d['completo']
              else "sí" if d['dentro_de_flota'] else "no")
        L.append(f"| {d['dia']} | {d['grupo']} | {d['rutas']} | {_n(d['camiones'])} | {ok} | "
                 f"{_n(d['km'], 1)} | {_n(d['toneladas'], 1)} | {_n(d['costo_usd'], 2)} |")
    s = R['semana']
    L += ["", "## Semana", "",
          f"- Rutas: {s['rutas']:,}",
          f"- km: {s['km']:,.1f}",
          f"- Toneladas: {s['toneladas']:,.1f}",
          f"- Costo: {s['costo_usd']:,.2f} USD",
          f"- Camiones por día: máx(rutas de la mañana, rutas de tarde y noche); flota de {R['max_trucks']}.",
          ""]
    return "\n".join(L)


def guardar(R, carpeta="resultados"):
    sem = R['semillas']
    base = os.path.join(carpeta, f"semana_seed{sem[0]}" if len(sem) == 1
                        else "semana_seeds" + "-".join(map(str, sem)))
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
    with open(base + ".md", "w", encoding="utf-8") as f:
        f.write(tabla_md(R))
    return base + ".md"
