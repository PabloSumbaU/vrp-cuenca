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
  - Camiones por día (Hito 10), con las horas de salida y de regreso al garaje de
    cada ruta: el mínimo con hasta dos rutas por camión y HOLGURA_CAMION_H entre
    una y otra (src/camiones.py). Las horas salen del JSON de cada corrida
    (horas.horario, desde el Hito 10) o, en las corridas anteriores, del .rutas.json
    de su página. Si a alguna zona del día le faltan, se usa la fórmula por turnos
    y se avisa. Fórmula por turnos (respaldo y cota superior): un camión hace un
    turno de mañana (08-12) y uno de tarde o de noche; los turnos de tarde
    (13:00-21:30) y de noche (15:00-24:00) se cruzan, así que
        camiones = máx(rutas de la mañana, rutas de 13-17 + 15-19 + 20-24)
    Debe ser <= MAX_TRUCKS.
  - Costo de la semana: por zona, día 'primero' + 2 x día 'otro'.
  - Con varias semillas, para cada zona y día se toma la corrida de menor costo.
  - Rutas de un viaje: techo(toneladas / MAX_CAPACITY). Con MAX_VIAJES_POR_RUTA = 1
    (decisión D12) es el mínimo de rutas; con más viajes, solo una referencia.
  - Habitantes de la zona: toneladas / (GPC x días acumulados). Con los dos
    repartos (src/demanda.py) cada esquina recoge habitantes x GPC x días.
  - Diésel, CO2 y CO salen del desglose de cada corrida (src/costos.py); las horas,
    de src/simulacion.resumen_horas. Las corridas anteriores a esta versión no
    guardaban las horas ni el CO: quedan en blanco.
"""

import json
import math
import os

from src.camiones import camiones_minimos, max_a_la_vez
from src.config import CONFIG
from src.escenario import cambios
from src.parametros_demanda import GPC_URBANA_KG
from src.reporte_rutas import nombre_rutas_json
from src.zonas import cargar_zonas, CALENDARIO

DIAS_SEMANA = ['L', 'M', 'X', 'J', 'V', 'S']


def ruta_resultado(carpeta, zona, dia, seed):
    return os.path.join(carpeta, f"zona{zona}_{dia}_seed{seed}.json")


def camiones_del_dia(rutas_por_horario):
    """rutas_por_horario: {hora_inicio: rutas}. Mañana = horario que empieza a las 8."""
    manana = sum(r for h, r in rutas_por_horario.items() if h < 12)
    resto = sum(r for h, r in rutas_por_horario.items() if h >= 12)
    return max(manana, resto)


def horario_corrida(c, carpeta, zona, dia, seed):
    """[(salida, regreso)] de cada ruta de una corrida, en horas del día, y de dónde
    salió: 'corrida' (JSON de main.py) o 'pagina' (.rutas.json). (None, None) si no hay."""
    h = (c.get('horas') or {}).get('horario')
    if h:
        return [tuple(x) for x in h], 'corrida'
    p = os.path.join(carpeta, nombre_rutas_json(f"reporte_rutas_zona{zona}_{dia}_seed{seed}.html"))
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            rj = json.load(f)
        if rj.get('con_hora'):
            hs = [tuple(r['h']) for r in rj.get('rutas', []) if r.get('h')]
            if hs:
                return hs, 'pagina'
    return None, None


def resumir(carpeta="resultados", semillas=(42,), zonas=None):
    """Lee las corridas y arma el resumen. Con varias semillas, se queda con la de menor
    costo de cada zona y día. Devuelve un dict; 'faltan' lista las zonas y días sin
    ninguna corrida."""
    if isinstance(semillas, int):
        semillas = (semillas,)
    Z = zonas if zonas is not None else cargar_zonas()
    filas, faltan = [], []
    # Escenario (Hito 11): parámetros de este resumen frente a los de cada corrida. Las
    # corridas anteriores al Hito 11 no guardan 'parametros': se toman por defecto.
    actuales = cambios(CONFIG)
    distintas = []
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
            distintas += [f"zona {int(z['zona'])}, día {dia}, semilla {s}" for c, s in corridas
                          if not _mismos(c.get('parametros') or {}, actuales)]
            c, sem = min(corridas, key=lambda x: x[0]['fitness'])
            d = c.get('desglose') or {}
            t = c.get('toneladas')
            h = c.get('horas') or {}
            dias_ac = c.get('dias_acumulados')
            horario, fuente_h = horario_corrida(c, carpeta, int(z['zona']), dia, sem)
            filas.append({'horario': horario, 'fuente_horario': fuente_h,'reparto': c.get('reparto', 'parroquia'),
                          'habitantes': t * 1000 / (GPC_URBANA_KG * dias_ac) if t and dias_ac else None,
                          'galones': d.get('galones'), 'co2_kg': d.get('co2_kg'), 'co_kg': d.get('co_kg'),
                          'horas': h.get('total'), 'horas_recoleccion': h.get('recoleccion'),
                          'horas_max_ruta': h.get('max_ruta'),'zona': int(z['zona']), 'dias': z['dias'], 'dia': dia,
                          'hora_inicio': int(z['hora_inicio']), 'hora_fin': int(z['hora_fin']),
                          'rutas': c['camiones'], 'km': d.get('km'), 'toneladas': t,
                          'rutas_min': math.ceil(t / CONFIG['MAX_CAPACITY'] - 1e-9) if t else None,
                          'semilla': sem, 'n_semillas': len(corridas),
                          'costo_usd': d.get('costo_usd'), 'aptitud': c['fitness'],
                          'generaciones': c.get('generaciones'), 'poblacion': c.get('poblacion'),
                          'generaciones_corridas': (c['generacion'] + 1) if c.get('generacion') is not None else None,
                          'inicial': c.get('inicial')})
    por_dia = []
    for dia_sem in DIAS_SEMANA:
        grupo = next(g for g, cal in CALENDARIO.items() if any(dia_sem in v for v in cal.values()))
        tipo = next(t for t, v in CALENDARIO[grupo].items() if dia_sem in v)
        fs = [f for f in filas if f['dias'] == grupo and f['dia'] == tipo]
        completo = len(fs) == int((Z['dias'] == grupo).sum())
        rutas_h = {}
        for f in fs:
            rutas_h[f['hora_inicio']] = rutas_h.get(f['hora_inicio'], 0) + f['rutas']
        turnos = camiones_del_dia(rutas_h) if fs else None
        con_horas = bool(fs) and all(f['horario'] and len(f['horario']) == f['rutas'] for f in fs)
        if con_horas:
            iv = [x for f in fs for x in f['horario']]
            cam, _ = camiones_minimos(iv)
            a_la_vez = max_a_la_vez(iv, CONFIG['HOLGURA_CAMION_H'])
        else:
            cam, a_la_vez = turnos, None
        por_dia.append({'dia': dia_sem, 'grupo': grupo, 'tipo': tipo, 'completo': completo,
                        'rutas': sum(f['rutas'] for f in fs),
                        'camiones': cam, 'camiones_turnos': turnos, 'a_la_vez': a_la_vez,
                        'camiones_fuente': 'horas' if con_horas else 'turnos',
                        'dentro_de_flota': cam is not None and cam <= CONFIG['MAX_TRUCKS'],
                        'km': sum(f['km'] or 0 for f in fs),
                        'toneladas': sum(f['toneladas'] or 0 for f in fs),
                        'costo_usd': sum(f['costo_usd'] or 0 for f in fs),
                        **{k: _suma(fs, k) for k in SUMABLES}})
    semana = {k: sum(d[k] for d in por_dia) for k in ('rutas', 'km', 'toneladas', 'costo_usd')}
    semana.update({k: (None if any(d[k] is None for d in por_dia) else sum(d[k] for d in por_dia))
                   for k in SUMABLES})
    # Habitantes por zona (una vez por zona: la del día 'primero', o la que haya).
    hab = {}
    for f in filas:
        if f['habitantes'] is not None and (f['zona'] not in hab or f['dia'] == 'primero'):
            hab[f['zona']] = f['habitantes']
    return {'semillas': list(semillas), 'filas': filas, 'por_dia': por_dia, 'semana': semana,
            'habitantes_zona': hab, 'repartos': sorted({f['reparto'] for f in filas}),
            'completo': not faltan, 'faltan': faltan, 'max_trucks': CONFIG['MAX_TRUCKS'],
            'holgura_camion_h': CONFIG['HOLGURA_CAMION_H'],
            'parametros': actuales, 'parametros_distintos': distintas,
            'camiones_con_horas': all(d['camiones_fuente'] == 'horas' for d in por_dia if d['camiones'] is not None)}


def _mismos(a, b):
    """True si dos conjuntos de cambios de parámetros son iguales (con tolerancia)."""
    return a.keys() == b.keys() and all(math.isclose(a[k], b[k], rel_tol=1e-12, abs_tol=0) for k in a)


# Cifras que se suman por día y por semana; None si falta en alguna corrida.
SUMABLES = ('galones', 'co2_kg', 'co_kg', 'horas', 'horas_recoleccion')


def _suma(fs, k):
    if any(f[k] is None for f in fs):
        return None
    return sum(f[k] for f in fs)


def _n(x, d=0):
    return "—" if x is None else f"{x:,.{d}f}"


def tabla_md(R):
    """Resumen en Markdown (zonas, días y semana)."""
    sem = R['semillas']
    L = [f"# Resumen de la semana (semilla {sem[0]})" if len(sem) == 1 else
         f"# Resumen de la semana (mejor de las semillas {', '.join(map(str, sem))})", ""]
    if R['faltan']:
        L += [f"**Incompleto:** faltan {len(R['faltan'])} corridas.", ""]
    from src.escenario import texto_cambios
    par = R.get('parametros') or {}
    L += [f"Parámetros: {('escenario; ' + texto_cambios(par)) if par else 'los de src/config.py'}", ""]
    if R.get('parametros_distintos'):
        L += [f"**Aviso:** {len(R['parametros_distintos'])} corridas se hicieron con otros parámetros "
              "(las cifras no son comparables).", ""]
    rep = R.get('repartos') or []
    L += [f"Reparto de la basura: {', '.join(rep) or '—'}"
          + (" (**mezclado**: las corridas no son comparables)" if len(rep) > 1 else ""), ""]
    L += ["## Por zona y tipo de día", "",
          "| Zona | Días | Horario | Día | Habitantes | Rutas | Rutas de un viaje | km | t | Horas | "
          "Horas de recolección | Diésel (gal) | CO2 (kg) | CO (kg) | Costo (USD) | Semilla |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for f in R['filas']:
        L.append(f"| {f['zona']} | {f['dias']} | {f['hora_inicio']:02d}–{f['hora_fin']:02d} | {f['dia']} | "
                 f"{_n(f['habitantes'])} | {f['rutas']} | {_n(f['rutas_min'])} | {_n(f['km'], 1)} | "
                 f"{_n(f['toneladas'], 1)} | {_n(f['horas'], 1)} | {_n(f['horas_recoleccion'], 1)} | "
                 f"{_n(f['galones'], 1)} | {_n(f['co2_kg'], 0)} | {_n(f['co_kg'], 2)} | "
                 f"{_n(f['costo_usd'], 2)} | {f['semilla']} |")
    L += ["", "## Por día", "",
          "| Día | Grupo | Rutas | Camiones | Camiones (turnos) | ≤ flota | km | t | Horas | Diésel (gal) | "
          "CO2 (kg) | CO (kg) | Costo (USD) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for d in R['por_dia']:
        ok = ("—" if d['camiones'] is None else "incompleto" if not d['completo']
              else "sí" if d['dentro_de_flota'] else "no")
        marca = "" if d['camiones_fuente'] == 'horas' or d['camiones'] is None else " (turnos)"
        L.append(f"| {d['dia']} | {d['grupo']} | {d['rutas']} | {_n(d['camiones'])}{marca} | "
                 f"{_n(d['camiones_turnos'])} | {ok} | "
                 f"{_n(d['km'], 1)} | {_n(d['toneladas'], 1)} | {_n(d['horas'], 1)} | "
                 f"{_n(d['galones'], 1)} | {_n(d['co2_kg'], 0)} | {_n(d['co_kg'], 2)} | "
                 f"{_n(d['costo_usd'], 2)} |")
    s = R['semana']
    hab = R.get('habitantes_zona') or {}
    L += ["", "## Semana", "",
          f"- Rutas: {s['rutas']:,}",
          f"- km: {s['km']:,.1f}",
          f"- Toneladas: {s['toneladas']:,.1f}",
          f"- Horas en ruta: {_n(s['horas'], 1)} (de recolección: {_n(s['horas_recoleccion'], 1)})",
          f"- Diésel: {_n(s['galones'], 1)} gal",
          f"- Emisiones: {_n(s['co2_kg'] / 1000 if s['co2_kg'] is not None else None, 2)} t CO2; "
          f"{_n(s['co_kg'], 1)} kg CO",
          f"- Costo: {s['costo_usd']:,.2f} USD",
          f"- Habitantes atendidos: {_n(sum(hab.values()) if hab else None)}",
          f"- Camiones por día: {texto_camiones(R)}",
          ""]
    return "\n".join(L)


def texto_camiones(R):
    """Cómo se contaron los camiones, para el resumen."""
    h = R.get('holgura_camion_h', CONFIG['HOLGURA_CAMION_H'])
    base = (f"mínimo con las horas de la simulación (cada ruta llega a su primera parada al inicio "
            f"del horario; hasta {CONFIG['MAX_RUTAS_POR_CAMION']} rutas por camión; {h * 60:g} min entre "
            f"regresar y volver a salir). «Turnos»: máx(rutas de la mañana, rutas de tarde y noche), "
            f"cota superior. Flota de {R['max_trucks']}.")
    if R.get('camiones_con_horas', False):
        return base
    sin = [d['dia'] for d in R['por_dia'] if d['camiones'] is not None and d['camiones_fuente'] != 'horas']
    return (base + f" **Aviso:** sin horas de salida y regreso para {', '.join(sin)}; ahí se usa la "
            "fórmula por turnos (generar las páginas con --reportes o repetir las corridas).")


def guardar(R, carpeta="resultados"):
    sem = R['semillas']
    base = os.path.join(carpeta, f"semana_seed{sem[0]}" if len(sem) == 1
                        else "semana_seeds" + "-".join(map(str, sem)))
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
    with open(base + ".md", "w", encoding="utf-8") as f:
        f.write(tabla_md(R))
    return base + ".md"
