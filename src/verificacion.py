"""
src/verificacion.py
====================
Revisa los resultados de la semana contra las reglas del modelo, sin repetir corridas
(Hito 10; docs/PLAN.md). Lee el resumen de src/semana.py y los .rutas.json que
escribe src/reporte_rutas.py junto a cada página de rutas (semana.py --reportes).

  viajes_por_ruta(R, rutas)    rutas con más de un viaje al relleno. La propuesta
                               común (3.6) dice un viaje por turno; el split permite
                               varios si caben en la ventana de 4 h.
  camiones_por_horas(...)      camiones necesarios con las horas de salida y de
                               regreso al garaje de cada ruta, frente a la fórmula de
                               src/semana.camiones_del_dia.
  fuera_de_horario(R, rutas)   rutas que regresan al garaje después de medianoche.
  mantenimiento(R, valores)    costo de la semana con otro costo de mantenimiento por
                               km (mismas rutas y km).

Horas del día: las de la página de rutas. Supuesto de presentación: cada ruta llega
a su primera parada al inicio del horario de la zona (reporte_rutas.desfase_h).
"""

from src.config import CONFIG
from src.semana import DIAS_SEMANA, camiones_del_dia
from src.zonas import CALENDARIO

MAX_RUTAS_POR_CAMION = 2     # decisión D5: un camión hace hasta 2 rutas al día


def _clave(f):
    return f"{f['zona']}_{f['dia']}"


def viajes_por_ruta(R, rutas):
    """Por zona y tipo de día: rutas, rutas con más de un viaje y su carga (t).
    Solo las zonas con .rutas.json."""
    out = []
    for f in R['filas']:
        rj = rutas.get(_clave(f))
        if not rj:
            continue
        rs = rj['rutas']
        varias = [r for r in rs if r.get('v', 1) > 1]
        out.append({'zona': f['zona'], 'dia': f['dia'], 'rutas': len(rs),
                    'varios_viajes': len(varias),
                    'viajes': sum(r.get('v', 1) for r in rs),
                    'carga_t_varios': [round(r.get('kg', 0) / 1000, 2) for r in varias],
                    'toneladas': f.get('toneladas')})
    return out


def asignar_camiones(intervalos, holgura_h=0.0, max_rutas=MAX_RUTAS_POR_CAMION):
    """Asigna rutas [(salida, regreso)] a camiones: un camión toma una ruta si regresó
    al garaje holgura_h antes de su salida y tiene menos de max_rutas.

    Recorre las rutas por hora de salida y usa el camión libre que regresó más tarde
    (el que menos margen desperdicia). Sin el límite de rutas por camión, esto da el
    mínimo exacto (máximo de rutas fuera del garaje a la vez); con el límite es una
    cota superior. Devuelve (camiones, máximo de rutas a la vez).
    """
    camiones = []                         # [libre_desde, rutas]
    for s, e in sorted(intervalos):
        libres = [c for c in camiones if c[0] + holgura_h <= s + 1e-9 and c[1] < max_rutas]
        if libres:
            c = max(libres, key=lambda c: c[0])
            c[0], c[1] = e, c[1] + 1
        else:
            camiones.append([e, 1])
    eventos = sorted([(s, 1) for s, _ in intervalos] + [(e + holgura_h, -1) for _, e in intervalos],
                     key=lambda x: (x[0], x[1]))
    a_la_vez = maxv = 0
    for _, d in eventos:
        a_la_vez += d
        maxv = max(maxv, a_la_vez)
    return len(camiones), maxv


def camiones_por_horas(R, rutas, holguras=(0.0,)):
    """Por día de la semana: camiones con la fórmula actual y con las horas.
    Si falta el .rutas.json de alguna zona del día, las cifras por horas van en None."""
    out = []
    for dia in DIAS_SEMANA:
        grupo = next(g for g, cal in CALENDARIO.items() if any(dia in v for v in cal.values()))
        tipo = next(t for t, v in CALENDARIO[grupo].items() if dia in v)
        fs = [f for f in R['filas'] if f['dias'] == grupo and f['dia'] == tipo]
        rutas_h = {}
        for f in fs:
            rutas_h[f['hora_inicio']] = rutas_h.get(f['hora_inicio'], 0) + f['rutas']
        fila = {'dia': dia, 'grupo': grupo, 'tipo': tipo, 'rutas': sum(f['rutas'] for f in fs),
                'formula': camiones_del_dia(rutas_h) if fs else None, 'por_horas': {}}
        rjs = [rutas.get(_clave(f)) for f in fs]
        completo = bool(fs) and all(rj and rj.get('con_hora') for rj in rjs)
        intervalos = [tuple(r['h']) for rj in rjs if rj for r in rj['rutas'] if r.get('h')] if completo else []
        for h in holguras:
            fila['por_horas'][h] = asignar_camiones(intervalos, h) if completo else (None, None)
        out.append(fila)
    return out


def fuera_de_horario(R, rutas, limite_h=24.0):
    """Por zona y tipo de día: primera salida, último regreso y rutas que regresan al
    garaje después de limite_h (medianoche)."""
    out = []
    for f in R['filas']:
        rj = rutas.get(_clave(f))
        if not rj or not rj.get('con_hora'):
            continue
        hs = [r['h'] for r in rj['rutas'] if r.get('h')]
        if not hs:
            continue
        out.append({'zona': f['zona'], 'dia': f['dia'], 'horario': (f['hora_inicio'], f['hora_fin']),
                    'primera_salida': min(h[0] for h in hs), 'ultimo_regreso': max(h[1] for h in hs),
                    'despues_de_limite': sum(1 for h in hs if h[1] > limite_h + 1e-9)})
    return out


def km_semana(R):
    """km de la semana: por zona, primer día + 2 x otro día (como el costo)."""
    return sum((f['km'] or 0) * (1 if f['dia'] == 'primero' else 2) for f in R['filas'])


def mantenimiento(R, valores):
    """Costo de la semana con otros costos de mantenimiento (USD/km), con las mismas
    rutas y km: costo + (m - m_base) x km. [(m, costo, diferencia)]."""
    base = CONFIG['MAINTENANCE_USD_PER_KM']
    km = km_semana(R)
    costo = R['semana']['costo_usd']
    return [(m, costo + (m - base) * km, (m - base) * km) for m in valores]


def _hora(h):
    if h is None:
        return "—"
    m = round(h * 60)
    d, m = divmod(m, 24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}" + (" (+1)" if d else "")


def informe_md(R, rutas, holguras=(0.0, 0.5), valores_mant=()):
    """Informe en Markdown con las cuatro revisiones."""
    L = ["# Verificación de la operación (Hito 10)", ""]
    faltan = [_clave(f) for f in R['filas'] if _clave(f) not in rutas]
    if faltan:
        L += [f"**Faltan {len(faltan)} archivos .rutas.json** ({', '.join(faltan)}): se generan con "
              "`semana.py --solo-resumen --reportes`. Las revisiones 1 a 3 quedan incompletas.", ""]

    V = viajes_por_ruta(R, rutas)
    n_r = sum(v['rutas'] for v in V)
    n_v = sum(v['varios_viajes'] for v in V)
    L += ["## 1. Viajes al relleno por ruta", "",
          "Propuesta común 3.6: un viaje por turno. El split permite más si caben en la ventana de 4 h.", "",
          "| Zona | Día | t | Rutas | Viajes | Rutas con más de un viaje | Carga de esas rutas (t) |",
          "|---|---|---|---|---|---|---|"]
    for v in V:
        L.append(f"| {v['zona']} | {v['dia']} | {v['toneladas'] or 0:,.1f} | {v['rutas']} | {v['viajes']} | "
                 f"{v['varios_viajes']} | {', '.join(f'{c:.2f}' for c in v['carga_t_varios']) or '—'} |")
    L += ["", f"Rutas con más de un viaje (por tipo de día): {n_v} de {n_r}.", ""]

    C = camiones_por_horas(R, rutas, holguras)
    cab = " | ".join(f"Por horas, holgura {h * 60:.0f} min" for h in holguras)
    L += ["## 2. Camiones por día", "",
          "Fórmula actual: máx(rutas de la mañana, rutas de 13–17 + 15–19 + 20–24). Por horas: cada "
          f"ruta ocupa un camión de la salida al regreso al garaje; hasta {MAX_RUTAS_POR_CAMION} rutas por "
          "camión; la holgura es el tiempo entre regresar y volver a salir. Entre paréntesis, el máximo de "
          "rutas fuera del garaje a la vez.", "",
          f"| Día | Grupo | Rutas | Fórmula | {cab} |",
          "|---|---|---|---|" + "---|" * len(holguras)]
    for c in C:
        cel = " | ".join("—" if c['por_horas'][h][0] is None else f"{c['por_horas'][h][0]} ({c['por_horas'][h][1]})"
                         for h in holguras)
        L.append(f"| {c['dia']} | {c['grupo']} | {c['rutas']} | {c['formula'] if c['formula'] is not None else '—'} | {cel} |")
    L.append("")

    F = fuera_de_horario(R, rutas)
    L += ["## 3. Horario de las rutas", "",
          "Salida y regreso al garaje con el supuesto de la página de rutas (llegada a la primera parada al "
          "inicio del horario).", "",
          "| Zona | Día | Horario | Primera salida | Último regreso | Rutas que regresan después de medianoche |",
          "|---|---|---|---|---|---|"]
    for x in F:
        L.append(f"| {x['zona']} | {x['dia']} | {x['horario'][0]:02d}–{x['horario'][1]:02d} | "
                 f"{_hora(x['primera_salida'])} | {_hora(x['ultimo_regreso'])} | {x['despues_de_limite']} |")
    L.append("")

    if valores_mant:
        km = km_semana(R)
        L += ["## 4. Costo de mantenimiento (sensibilidad)", "",
              f"Mismas rutas: {km:,.1f} km en la semana. Base: {CONFIG['MAINTENANCE_USD_PER_KM']:.3f} USD/km "
              "(docs/propuesta_mantenimiento.md).", "",
              "| Mantenimiento (USD/km) | Costo de la semana (USD) | Diferencia (USD) | Diferencia (%) |",
              "|---|---|---|---|"]
        c0 = R['semana']['costo_usd']
        for m, c, d in mantenimiento(R, valores_mant):
            L.append(f"| {m:.3f} | {c:,.2f} | {d:+,.2f} | {100 * d / c0:+.1f} % |")
        L.append("")
    return "\n".join(L)
