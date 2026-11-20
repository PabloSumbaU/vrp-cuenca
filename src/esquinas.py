"""
src/esquinas.py
================
Ubicación de la basura en las esquinas.

Supuesto del modelo: los vecinos sacan la basura a la esquina más cercana de su
calle, y el camión la recoge ahí. No es como funciona hoy la recolección en Cuenca
(el camión recoge a lo largo de la calle), pero deja una parada por esquina en
lugar de una por nodo de OSM.

Definiciones, sobre la red no dirigida (una calle de doble sentido cuenta una vez):

  esquina       nodo cliente con 3 o más vecinos distintos (cruce de calles).
  nodo de paso  nodo cliente con exactamente 2 vecinos: OSM lo usa para dibujar una
                curva o para marcar dónde cambia un atributo de la vía. No es una
                esquina y no recibe basura.
  fin de calle  nodo cliente con 1 vecino: el fondo de una calle sin salida.
  calle         la cadena de tramos entre dos nodos que no son de paso (esquinas,
                fines de calle o nodos que no son clientes: tránsito, garaje,
                relleno). Cada tramo de OSM pertenece a exactamente una calle.

Cada calle entrega su basura a sus "receptores":

  1. Calle entre dos esquinas: sus dos esquinas.
  2. Calle con una sola esquina (callejón, o calle que termina en un nodo que no es
     cliente): esa esquina. Los recolectores caminan el tramo.
  3. Calle sin ninguna esquina (p. ej. un callejón que cuelga de un nodo de
     tránsito): la calle queda como su propio punto, en el fin de calle o, si no
     hay, en el nodo más cercano a su mitad. La basura nunca va a un nodo de
     tránsito, al garaje ni al relleno.
  4. Un ciclo formado solo por nodos de paso (una rotonda aislada, por ejemplo)
     no tiene esquinas: se toma uno de sus nodos como esquina.

Los receptores son las esquinas que reciben basura en el reparto equitativo
(src/demanda.py), y mapa_punto dice qué receptor atiende a cada nodo cliente.
Detalle: docs/02_demanda.md.
"""

import math
from collections import defaultdict


def _clave(a, b):
    return (a, b) if str(a) < str(b) else (b, a)


def tramos_no_dirigidos(G):
    """{(u, v): metros}, una entrada por par de nodos vecinos.

    La ida y la vuelta de una calle de doble sentido se cuentan una vez, y entre
    aristas paralelas se usa la más corta (igual que demanda.longitud_cubierta).
    """
    tramos = {}
    for u, v, d in G.edges(data=True):
        if u == v:
            continue
        k = _clave(u, v)
        L = float(d.get('length', 0.0))
        tramos[k] = min(L, tramos.get(k, math.inf))
    return tramos


def _coords_tramo(G, u, v):
    """Coordenadas (lon, lat) del tramo de u a v, con la geometría de OSM si existe."""
    for a, b, invertir in ((u, v, False), (v, u, True)):
        datos = G.get_edge_data(a, b)
        if not datos:
            continue
        d = min(datos.values(), key=lambda x: float(x.get('length', math.inf)))
        geom = d.get('geometry')
        if geom is not None and hasattr(geom, 'coords'):
            c = list(geom.coords)
        else:
            c = [(G.nodes[a]['x'], G.nodes[a]['y']), (G.nodes[b]['x'], G.nodes[b]['y'])]
        return c[::-1] if invertir else c
    return [(G.nodes[u]['x'], G.nodes[u]['y']), (G.nodes[v]['x'], G.nodes[v]['y'])]


def construir_red(G, verbose=False):
    """Clasifica los nodos y arma las calles con sus receptores.

    Devuelve un dict con:
      clase       {nodo: 'esquina' | 'paso' | 'fin_calle' | 'punto_propio' |
                   tipo_nodo de los que no son clientes}
      calles      lista de dicts: nodos (en orden), pos (metros acumulados desde el
                  primer nodo), largo, tramos [(u, v, L)], coords (lon, lat),
                  receptores [nodos que reciben su basura], extremos_receptores
                  (True/False para el primer y el último nodo).
      mapa_punto  {nodo cliente original: receptor que lo atiende}
      receptores  conjunto de nodos que reciben basura (las esquinas y los
                  puntos propios de la regla 3).
      stats       conteos para los reportes.
    """
    tramos = tramos_no_dirigidos(G)
    vecinos = defaultdict(set)
    for u, v in tramos:
        vecinos[u].add(v)
        vecinos[v].add(u)

    clase = {}
    for n, d in G.nodes(data=True):
        t = d.get('tipo_nodo')
        if t != 'cliente':
            clase[n] = t or 'otro'
            continue
        g = len(vecinos[n])
        clase[n] = 'esquina' if g >= 3 else ('paso' if g == 2 else 'fin_calle')

    def es_ancla(n):
        return clase[n] != 'paso'

    vistos = set()
    cadenas = []

    def recorrer(a, b):
        cadena, prev, cur = [a], a, b
        vistos.add(_clave(a, b))
        while not es_ancla(cur) and cur != a:
            sig = next(x for x in vecinos[cur] if x != prev)
            cadena.append(cur)
            vistos.add(_clave(cur, sig))
            prev, cur = cur, sig
        cadena.append(cur)
        return cadena

    for a in G.nodes:
        if not es_ancla(a):
            continue
        for b in vecinos[a]:
            if _clave(a, b) not in vistos:
                cadenas.append(recorrer(a, b))

    # Regla 4: ciclos formados solo por nodos de paso.
    n_ciclos = 0
    for n in list(G.nodes):
        if clase[n] == 'paso' and any(_clave(n, x) not in vistos for x in vecinos[n]):
            clase[n] = 'esquina'
            n_ciclos += 1
            for b in vecinos[n]:
                if _clave(n, b) not in vistos:
                    cadenas.append(recorrer(n, b))

    calles = []
    mapa_punto = {}
    receptores = set()
    n_regla = defaultdict(int)
    for cad in cadenas:
        pos = [0.0]
        lista_tramos = []
        coords = []
        for u, v in zip(cad[:-1], cad[1:]):
            L = tramos[_clave(u, v)]
            lista_tramos.append((u, v, L))
            pos.append(pos[-1] + L)
            c = _coords_tramo(G, u, v)
            coords.extend(c if not coords else c[1:])
        largo = pos[-1]
        a, b = cad[0], cad[-1]
        ext = [clase[a] == 'esquina', clase[b] == 'esquina']
        if ext[0] and ext[1] and a != b:
            rec = [a, b]
            n_regla['dos_esquinas'] += 1
        elif ext[0] or ext[1]:
            rec = [a if ext[0] else b]
            n_regla['una_esquina'] += 1
        else:
            clientes_cad = [n for n in cad if G.nodes[n].get('tipo_nodo') == 'cliente']
            if not clientes_cad:
                rec = []          # corredor fuera de la zona urbana: no lleva basura
                n_regla['sin_clientes'] += 1
            else:
                fines = [n for n in (a, b) if clase[n] == 'fin_calle']
                if fines:
                    p = fines[0]
                else:
                    medio = largo / 2
                    p = min((n for n in clientes_cad),
                            key=lambda n: abs(pos[cad.index(n)] - medio))
                clase[p] = 'punto_propio'
                rec = [p]
                n_regla['punto_propio'] += 1
        receptores.update(rec)
        calles.append(dict(nodos=cad, pos=pos, largo=largo, tramos=lista_tramos,
                           coords=coords, receptores=rec,
                           extremos_receptores=(a in rec, b in rec)))

        # Cada punto original de la calle queda atendido por el receptor más
        # cercano a lo largo de la calle.
        for i, n in enumerate(cad):
            if G.nodes[n].get('tipo_nodo') != 'cliente' or not rec:
                continue
            if n in rec:
                mapa_punto[n] = n
                continue
            if clase[n] == 'esquina':
                continue          # una esquina sin basura propia se resuelve abajo
            if len(rec) == 2:
                mapa_punto[n] = rec[0] if pos[i] <= largo - pos[i] else rec[1]
            else:
                mapa_punto[n] = rec[0]

    # Las esquinas se atienden a sí mismas aunque ninguna calle les asigne basura.
    for n, c in clase.items():
        if c in ('esquina', 'punto_propio'):
            mapa_punto[n] = n

    conteo = defaultdict(int)
    for n, c in clase.items():
        conteo[c] += 1
    stats = {'clases': dict(conteo), 'calles': len(calles), 'reglas': dict(n_regla),
             'ciclos_sin_esquina': n_ciclos,
             'largo_total_km': sum(c['largo'] for c in calles if c['receptores']) / 1000}
    if verbose:
        print(f"  Esquinas: {conteo['esquina']:,} | nodos de paso: {conteo['paso']:,} | "
              f"fines de calle: {conteo['fin_calle']:,} | puntos propios: "
              f"{conteo['punto_propio']:,} | calles: {len(calles):,}")
    return dict(clase=clase, calles=calles, mapa_punto=mapa_punto,
                receptores=receptores, stats=stats)
