"""
src/intercambio.py
===================
Formato común para pasar las rutas de un algoritmo a otro (Hito 12; punto 3 de la
revisión del 21 de diciembre de 2026: "interfaz para transferir los resultados de
Clarke & Wright hacia los otros algoritmos"). Detalle en docs/10_interfaz_resultados.md.

Un archivo por zona y tipo de día, `zona<Z>_<dia>.json`:

    {
      "formato": "vrp-cuenca/rutas-v1",
      "grupo": "Grupo C&W",
      "algoritmo": "Clarke & Wright + mejora entre rutas",
      "zona": 1,
      "dia": "primero",
      "grafo": {"nodos": 10652, "aristas": 23048},
      "parametros": {"precio_diesel_usd_galon": 3.019, ...},
      "resumen": {"rutas": 7, "km": 345.8, "costo_usd": 1955.53, "toneladas": 78.56},
      "rutas": [["10975893486", "1566365638", ...], ...]
    }

- `rutas`: una lista por ruta, con las paradas en el orden de visita, como ids de
  nodo de OpenStreetMap en texto. Sin garaje ni relleno: cada ruta sale del garaje,
  recoge, va al relleno y vuelve. Es lo único obligatorio.
- Lo demás es informativo: quién lo hizo, con qué parámetros y su resultado, para
  comparar.

Al leer un plan (`leer`) se aceptan también el JSON de una corrida de main.py (que
tiene `rutas` en el mismo formato) y el `Z<Z>_<tipo>_secuencias.json` del script de
Clarke & Wright del otro grupo ({"1": [nodos], "2": [...]}).

`traducir` convierte las rutas en el recorrido gigante de esta instancia: cada nodo se
lleva a su parada con el mapa de compactación (cada grupo agrupa las esquinas a su
manera), se quitan los repetidos y los clientes que faltan van al final. El split
vuelve a cortar el recorrido en rutas con la basura y las restricciones de este modelo.
"""

import json
import os
import re

FORMATO = "vrp-cuenca/rutas-v1"
ARCHIVO_CW = re.compile(r"^Z(\d+)_(primero|otro)_secuencias\.json$")


def nombre_archivo(zona, dia):
    """Nombre del archivo de una zona y tipo de día en el formato común."""
    return f"zona{int(zona)}_{dia}.json"


def _rutas_validas(rutas, origen):
    if not isinstance(rutas, list) or not all(isinstance(r, list) for r in rutas):
        raise ValueError(f"{origen}: 'rutas' debe ser una lista de listas de nodos.")
    return [[str(x) for x in r] for r in rutas]


def leer(ruta):
    """Plan de rutas de un archivo: formato común, corrida de main.py o secuencias del
    script de C&W. Devuelve el dict del formato común (al menos 'rutas')."""
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)
    nombre = os.path.basename(ruta)
    if isinstance(datos, dict) and 'rutas' in datos:
        plan = dict(datos)
        plan['rutas'] = _rutas_validas(datos['rutas'], nombre)
        return plan
    if isinstance(datos, dict) and datos and all(isinstance(v, list) for v in datos.values()):
        # Z<Z>_<tipo>_secuencias.json: {"1": [nodos], "2": [...]}, ordenado por id de ruta.
        claves = sorted(datos, key=lambda k: (0, int(k)) if str(k).lstrip('-').isdigit() else (1, str(k)))
        plan = {'formato': FORMATO, 'rutas': _rutas_validas([datos[k] for k in claves], nombre)}
        m = ARCHIVO_CW.match(nombre)
        if m:
            plan.update(zona=int(m.group(1)), dia=m.group(2))
        return plan
    raise ValueError(f"{nombre}: no es un plan de rutas (falta 'rutas').")


def escribir(ruta, rutas, zona=None, dia=None, grupo=None, algoritmo=None, grafo=None,
             parametros=None, resumen=None):
    """Escribe un plan en el formato común. Devuelve la ruta del archivo."""
    plan = {'formato': FORMATO}
    for k, v in (('grupo', grupo), ('algoritmo', algoritmo), ('zona', zona), ('dia', dia),
                 ('grafo', grafo), ('parametros', parametros), ('resumen', resumen)):
        if v is not None:
            plan[k] = v
    plan['rutas'] = _rutas_validas(rutas, os.path.basename(ruta))
    os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    return ruta


def traducir(rutas, clientes, mapa=None):
    """Recorrido gigante de esta instancia a partir de las rutas de un plan.

    rutas: listas de ids (texto). clientes: los clientes de esta instancia.
    mapa: {nodo original: cliente} (mapa de compactación de main.preparar_instancia),
    para los nodos que en este modelo no son clientes, sino parte de una parada.

    Devuelve (recorrido, info) con info = {'nodos', 'directos', 'traducidos',
    'repetidos', 'sin_parada', 'faltan'}: nodos del plan; los que ya eran clientes;
    los llevados a su parada; los que caen en una parada ya vista (su orden se pierde);
    los que no son de esta instancia (otra zona, o un nodo virtual); y los clientes que
    el plan no visita, que van al final.
    """
    por_str = {str(n): n for n in clientes}
    mapa_str = {str(k): v for k, v in (mapa or {}).items()}
    tour, vistos = [], set()
    info = {'nodos': 0, 'directos': 0, 'traducidos': 0, 'repetidos': 0, 'sin_parada': 0, 'faltan': 0}
    for r in rutas:
        for x in r:
            info['nodos'] += 1
            n = por_str.get(str(x))
            if n is not None:
                tipo = 'directos'
            else:
                p = mapa_str.get(str(x))
                n = por_str.get(str(p)) if p is not None else None
                if n is None:
                    info['sin_parada'] += 1
                    continue
                tipo = 'traducidos'
            if n in vistos:
                info['repetidos'] += 1
                continue
            info[tipo] += 1
            tour.append(n)
            vistos.add(n)
    faltan = [n for n in clientes if n not in vistos]
    info['faltan'] = len(faltan)
    return tour + faltan, info


def texto_info(info, clientes):
    """'412 de 425 paradas en su orden (380 directas, 32 traducidas); 13 al final; ...'."""
    en_orden = len(clientes) - info['faltan']
    partes = [f"{en_orden:,} de {len(clientes):,} paradas en el orden del plan "
              f"({info['directos']:,} directas, {info['traducidos']:,} traducidas)"]
    if info['faltan']:
        partes.append(f"{info['faltan']:,} al final (el plan no las visita)")
    if info['repetidos']:
        partes.append(f"{info['repetidos']:,} nodos del plan en una parada ya vista")
    if info['sin_parada']:
        partes.append(f"{info['sin_parada']:,} nodos del plan sin parada en esta instancia")
    return "; ".join(partes)
