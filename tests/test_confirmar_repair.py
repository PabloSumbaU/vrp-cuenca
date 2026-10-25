r"""
tests/test_confirmar_repair.py
================================
Confirma (o descarta) una hipótesis sobre repair_chromosome, SIN tocar producción.

HIPÓTESIS (H17 candidata)
  repair_chromosome nunca reinicia `current_time` por camión: el reloj acumula a lo largo
  de TODO el cromosoma (~17 turnos de 8 h = ~130 h simuladas). Como solo inserta un
  cliente intermedio si  current_time + ... <= MAX_SHIFT_TIME (8 h), una vez que el reloj
  acumulado pasa de 8 h ya no inserta nada. Resultado: solo se repara el primer camión;
  el resto del cromosoma queda con deadheading. evaluate_chromosome, en cambio, sí
  reinicia el reloj en cada camión nuevo.

  Pista numérica previa: repair hizo 4,420 llamadas a get_path y evaluate 4,799 (una por
  cliente); la diferencia (379) son los clientes que repair adelantó = 379 inserciones.

QUÉ HACE (3 partes)
  A) Réplica instrumentada de repair_chromosome (verifica primero que da EXACTAMENTE el
     mismo resultado que la real) que registra cada inserción / rechazo con el reloj.
  B) Contrafactual con funciones de producción SIN MODIFICAR: aplicar repair_chromosome
     a cada camión por separado (reloj en 0, como en evaluate) y medir cuánto baja el
     deadheading y el fitness. Se clasifican los eventos residuales: dentro del mismo
     camión / entre camiones distintos / en fronteras de camión o descarga.
  C) Veredicto automático con criterios declarados de antemano.

Uso:   python tests\test_confirmar_repair.py
"""

import sys
import random

sys.path.append(".")

from src.config import CONFIG
# Descompone fitness = km + 5000*eventos + 2000*(camiones-1): aptitud heredada.
CONFIG['APTITUD'] = 'heredada'
CONFIG['DECODIFICACION'] = 'heredada'
from src.operators_genetic import (
    repair_chromosome, evaluate_chromosome, create_individual,
)

# Valor medido antes (tests/test_diagnostico_fitness.py): eventos de deadheading del
# cromosoma Clarke & Wright (randomness=0) ya reparado, sobre el grafo y datos actuales.
EVENTOS_REFERENCIA_CW0 = 5160


# ---------------------------------------------------------------------------
# A) Réplica instrumentada de repair_chromosome (misma lógica, con registro)
# ---------------------------------------------------------------------------
def repair_instrumentado(chromosome, system, reg):
    pending = list(chromosome)
    repaired = []
    unvisited_set = set(pending)

    garage = system.garage
    landfill = system.landfill
    get_dist_km = system.get_dist_km
    get_path = system.get_path
    nodes_data = system.city_graph.nodes

    current_node = garage
    current_load = 0.0
    current_time = 0.0

    dist_dump_to_garage = get_dist_km(landfill, garage)
    time_dump_to_garage = dist_dump_to_garage / CONFIG['SPEED_RETURN_EMPTY']

    max_capacity = CONFIG['MAX_CAPACITY']
    max_shift_time = CONFIG['MAX_SHIFT_TIME']
    speed_empty_to_zone = CONFIG['SPEED_EMPTY_TO_ZONE']
    speed_collecting = CONFIG['SPEED_COLLECTING']
    speed_full_to_landfill = CONFIG['SPEED_FULL_TO_LANDFILL']
    stop_time_sec = CONFIG['STOP_TIME_SEC']

    reg['ev'] = []               # (posición_en_salida, reloj_h, resultado)
    reg['reloj'] = []            # (posición_en_salida, reloj_h) antes de cada cliente
    reg['reinicios_carga'] = 0

    i = 0
    while i < len(pending):
        customer = pending[i]
        if customer not in unvisited_set:
            i += 1
            continue

        path = get_path(current_node, customer)
        reg['reloj'].append((len(repaired), current_time))

        if path:
            for intermediate_node in path[1:-1]:
                if intermediate_node not in unvisited_set:
                    continue

                demand_b = nodes_data[intermediate_node].get('demand', 1.0)
                if current_load + demand_b > max_capacity:
                    reg['ev'].append((len(repaired), current_time, 'rechazo_capacidad'))
                    continue

                dist_to_b = get_dist_km(current_node, intermediate_node)
                if current_node == garage or current_node == landfill:
                    speed = speed_empty_to_zone
                else:
                    speed = speed_collecting if dist_to_b <= 0.25 else speed_full_to_landfill
                time_to_b = dist_to_b / speed
                dist_b_dump = get_dist_km(intermediate_node, landfill)
                time_b_dump = dist_b_dump / speed_full_to_landfill

                demand_b_kg = demand_b * 1000.0
                service_time_b = (stop_time_sec + 0.122 * demand_b_kg) / 3600.0

                time_if_insert = (current_time + time_to_b + service_time_b +
                                   time_b_dump + time_dump_to_garage)
                if time_if_insert > max_shift_time:
                    reg['ev'].append((len(repaired), current_time, 'rechazo_tiempo'))
                    continue

                reg['ev'].append((len(repaired), current_time, 'insertado'))
                repaired.append(intermediate_node)
                unvisited_set.discard(intermediate_node)
                current_load += demand_b
                current_time += time_to_b + service_time_b
                current_node = intermediate_node

        repaired.append(customer)
        unvisited_set.discard(customer)

        dist_to_c = get_dist_km(current_node, customer)
        if current_node == garage or current_node == landfill:
            speed = speed_empty_to_zone
        else:
            speed = speed_collecting if dist_to_c <= 0.25 else speed_full_to_landfill
        demand_c = nodes_data[customer].get('demand', 1.0)
        current_load += demand_c

        demand_c_kg = demand_c * 1000.0
        service_time_c = (stop_time_sec + 0.122 * demand_c_kg) / 3600.0
        current_time += dist_to_c / speed + service_time_c

        if current_load >= max_capacity:
            current_load = 0.0
            current_time += (get_dist_km(customer, landfill) / speed_full_to_landfill)
            reg['reinicios_carga'] += 1
        current_node = customer
        i += 1

    reg['reloj_final'] = current_time
    return repaired


def analizar_reloj(nombre, x, vrp, detalle):
    """Parte A para un cromosoma. Devuelve un dict con las métricas del veredicto."""
    n = len(x)
    max_shift = CONFIG['MAX_SHIFT_TIME']

    reg = {}
    rep_inst = repair_instrumentado(x, vrp, reg)
    rep_prod = repair_chromosome(x, vrp)
    if rep_inst != rep_prod:
        print(f"\n  [ERROR] La réplica instrumentada NO coincide con repair_chromosome real "
              f"para '{nombre}'. Las mediciones no serían confiables: se detiene.")
        raise SystemExit(1)

    ev = reg['ev']
    ins = [e for e in ev if e[2] == 'insertado']
    rej_t = [e for e in ev if e[2] == 'rechazo_tiempo']
    rej_c = [e for e in ev if e[2] == 'rechazo_capacidad']
    candidatos = len(ev)
    cand_tras_8h = sum(1 for e in ev if e[1] > max_shift)
    rej_tras_8h = sum(1 for e in (rej_t + rej_c) if e[1] > max_shift)
    pos_cruce = next((p for p, t in reg['reloj'] if t > max_shift), None)

    print(f"\n  --- {nombre} (n={n}) ---   réplica == repair real: SI")
    print(f"  Candidatos (clientes pendientes hallados en un camino): {candidatos:,}")
    print(f"     insertados          : {len(ins):,}")
    print(f"     rechazo por TIEMPO  : {len(rej_t):,}")
    print(f"     rechazo por CAPAC.  : {len(rej_c):,}")
    print(f"  Reloj acumulado FINAL: {reg['reloj_final']:.1f} h "
          f"(= {reg['reloj_final'] / max_shift:.1f} turnos de {max_shift:.0f} h)")
    if pos_cruce is None:
        print(f"  El reloj nunca superó las {max_shift:.0f} h.")
    else:
        print(f"  El reloj supera las {max_shift:.0f} h en la posición {pos_cruce:,} del cromosoma "
              f"({pos_cruce / n * 100:.1f}%); el {100 - pos_cruce / n * 100:.1f}% restante "
              f"se procesa con el reloj ya agotado.")
    if ins:
        ult = ins[-1]
        print(f"  Última inserción: posición {ult[0]:,}, reloj {ult[1]:.2f} h")
    print(f"  Candidatos con el reloj > {max_shift:.0f} h: {cand_tras_8h:,} de {candidatos:,} "
          f"({cand_tras_8h / max(candidatos, 1) * 100:.1f}%)")
    print(f"  Reinicios de carga (descarga simulada): {reg['reinicios_carga']}")

    if detalle:
        print(f"\n  Por decil de posición en el cromosoma:")
        print(f"  {'decil':<6} | {'reloj al inicio (h)':>19} | {'insertados':>10} | "
              f"{'rech. tiempo':>12} | {'rech. capac.':>12}")
        print("  " + "-" * 70)
        for d in range(10):
            lo, hi = d * n / 10, (d + 1) * n / 10
            en = [e for e in ev if lo <= e[0] < hi]
            reloj_ini = next((t for p, t in reg['reloj'] if p >= lo), reg['reloj_final'])
            print(f"  {d + 1:<6} | {reloj_ini:>19.1f} | "
                  f"{sum(1 for e in en if e[2] == 'insertado'):>10} | "
                  f"{sum(1 for e in en if e[2] == 'rechazo_tiempo'):>12} | "
                  f"{sum(1 for e in en if e[2] == 'rechazo_capacidad'):>12}")

    n_rej = len(rej_t) + len(rej_c)
    return {
        'frac_cand_tras_8h': cand_tras_8h / max(candidatos, 1),
        'frac_rech_tiempo': len(rej_t) / max(n_rej, 1),
        'reloj_final_turnos': reg['reloj_final'] / max_shift,
        'n_ins': len(ins),
        'rep_prod': rep_prod,
    }


# ---------------------------------------------------------------------------
# B) Contrafactual con funciones de producción sin modificar
# ---------------------------------------------------------------------------
def contar_deadheading(vrp, cromosoma, seg_de=None, pares_frontera=None):
    """
    Réplica del conteo de evaluate_chromosome: para cada par consecutivo (garaje, c0, c1, ...)
    cuenta los clientes AÚN NO VISITADOS que el camino atraviesa. (En evaluate el "nodo actual"
    siempre es el cliente anterior, incluso al abrir un camión nuevo o tras una descarga.)
    Devuelve (total, dentro_mismo_camión, entre_camiones, en_fronteras).
    """
    unvisited = set(cromosoma)
    actual = vrp.garage
    total = intra = inter = frontera = 0
    for c in cromosoma:
        unvisited.discard(c)
        path = vrp.get_path(actual, c)
        if path:
            for nodo in path[1:-1]:
                if nodo in unvisited:
                    total += 1
                    if seg_de is not None:
                        if seg_de[nodo] == seg_de[c]:
                            intra += 1
                        else:
                            inter += 1
                    if pares_frontera is not None and (actual, c) in pares_frontera:
                        frontera += 1
        actual = c
    return total, intra, inter, frontera


def segmentos_y_fronteras(routes, landfill):
    segs = [[c for c in r if c != landfill] for r in routes]
    fronteras = set()
    for k, r in enumerate(routes):
        for idx, c in enumerate(r):          # descarga intermedia: (cliente previo, cliente siguiente)
            if c == landfill and 0 < idx < len(r) - 1:
                fronteras.add((r[idx - 1], r[idx + 1]))
        if k + 1 < len(routes) and r and routes[k + 1]:   # cambio de camión
            fronteras.add((r[-1], routes[k + 1][0]))
    return segs, fronteras


def contrafactual_por_camion(vrp, r1, max_iter=5):
    print("\n  Contrafactual: aplicar repair_chromosome (producción, sin cambios) a CADA camión")
    print("  por separado -> el reloj arranca en 0 en cada uno, como en evaluate_chromosome.")
    print("  Los clientes de OTROS camiones no se pueden mover (eso sería reasignación).\n")
    print(f"  {'iter':<5} | {'fitness':>16} | {'camiones':>8} | {'eventos':>8} | "
          f"{'mismo camión':>12} | {'entre camiones':>14} | {'en fronteras':>12}")
    print("  " + "-" * 92)

    r = list(r1)
    filas = []
    for it in range(max_iter + 1):
        f, routes = evaluate_chromosome(r, vrp)
        segs, fronteras = segmentos_y_fronteras(routes, vrp.landfill)
        if it == 0 and [c for s in segs for c in s] != r:
            print("  [AVISO] las rutas de evaluate no reproducen el orden del cromosoma; "
                  "el contrafactual no es confiable.")
        seg_de = {c: k for k, s in enumerate(segs) for c in s}
        E, intra, inter, fr = contar_deadheading(vrp, r, seg_de, fronteras)
        filas.append((f, len(routes), E, intra, inter, fr))
        etiqueta = "base" if it == 0 else str(it)
        print(f"  {etiqueta:<5} | {f:>16,.0f} | {len(routes):>8} | {E:>8,} | "
              f"{intra:>12,} | {inter:>14,} | {fr:>12,}")
        if it == max_iter:
            break
        nuevo = [c for s in segs for c in repair_chromosome(s, vrp)]
        if nuevo == r:
            print("  (sin cambios en esta iteración: converge)")
            break
        r = nuevo
    return filas


# ---------------------------------------------------------------------------
def construir_vrp():
    from src.pipeline_demanda import calcular_demanda
    from src.compactacion import compactar
    from src.vrp_problem import VRPSystem

    G, dict_demandas, _ = calcular_demanda(
        grafo_zona_path=CONFIG['GRAFO_ZONA_PATH'],
        polygon_path=CONFIG['POLIGONO_ZONA_PATH'],
        total_basura_ton=CONFIG['MAX_BASURA_SUBGRAFO'],
    )
    clientes_finales, dict_demandas = compactar(G, dict_demandas)
    garage = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'estacion')
    relleno = next(n for n, d in G.nodes(data=True) if d.get('tipo_nodo') == 'relleno')
    return VRPSystem(G, clientes_finales, dict_demandas, garage, relleno)


def analizar(vrp, cromosoma_cw, evento_ref=EVENTOS_REFERENCIA_CW0):
    random.seed(42)
    print("\n" + "=" * 80)
    print("A) ¿EL RELOJ ACUMULADO AGOTA LA REPARACIÓN?")
    print("=" * 80)
    resumen = analizar_reloj("Clarke & Wright (randomness=0)", cromosoma_cw, vrp, detalle=True)
    analizar_reloj("Individuo aleatorio", create_individual(list(vrp.customers)), vrp, detalle=False)
    r1 = resumen['rep_prod']

    print("\n" + "=" * 80)
    print("B) CONTRAFACTUAL: ¿CUÁNTO BAJA EL DEADHEADING CON EL RELOJ EN 0 POR CAMIÓN?")
    print("=" * 80)
    E_ref, _, _, _ = contar_deadheading(vrp, r1)
    estado = "COINCIDE" if E_ref == evento_ref else f"NO coincide (esperado {evento_ref:,})"
    print(f"\n  Chequeo del contador: eventos del C&W reparado = {E_ref:,} -> {estado} "
          f"con el diagnóstico previo.")
    filas = contrafactual_por_camion(vrp, r1)

    print("\n" + "=" * 80)
    print("C) VEREDICTO (criterios fijados de antemano)")
    print("=" * 80)
    c1 = resumen['frac_cand_tras_8h'] >= 0.80
    c2 = resumen['frac_rech_tiempo'] >= 0.90
    print(f"  Criterio 1: >=80% de los candidatos ocurren con el reloj > "
          f"{CONFIG['MAX_SHIFT_TIME']:.0f} h -> {resumen['frac_cand_tras_8h'] * 100:.1f}%  "
          f"{'CUMPLE' if c1 else 'NO CUMPLE'}")
    print(f"  Criterio 2: >=90% de los rechazos son por TIEMPO            -> "
          f"{resumen['frac_rech_tiempo'] * 100:.1f}%  {'CUMPLE' if c2 else 'NO CUMPLE'}")
    f0, f_fin = filas[0], filas[-1]
    mejora_ev = (1 - f_fin[2] / max(f0[2], 1)) * 100
    print(f"  Efecto del contrafactual: eventos {f0[2]:,} -> {f_fin[2]:,} ({mejora_ev:.1f}% de reducción), "
          f"fitness {f0[0]:,.0f} -> {f_fin[0]:,.0f}")
    if mejora_ev >= 50:
        impacto = "explica la MAYOR PARTE del deadheading"
    elif mejora_ev >= 20:
        impacto = "explica una parte IMPORTANTE, pero no todo"
    else:
        impacto = "existe pero NO explica el grueso de la penalización"
    print(f"  Impacto (criterio informativo: >=50% mayor parte, 20-50% importante, <20% menor): "
          f"el reloj acumulado {impacto}.")
    if c1 and c2:
        print("\n  HIPÓTESIS CONFIRMADA: repair solo opera mientras el reloj acumulado <= 8 h.")
        print("  El resto del cromosoma queda sin reparar. Es comportamiento heredado del original,")
        print("  no un error de la migración. NO portar repair a C++ tal cual antes de decidir su")
        print("  semántica: se congelaría el defecto.")
    else:
        print("\n  HIPÓTESIS NO CONFIRMADA (o solo parcialmente): revisar las tablas de arriba antes de")
        print("  concluir. El plan de acelerar repair/evaluate sin cambiar semántica sigue en pie.")
    print(f"\n  Residuo tras el contrafactual: {f_fin[3]:,} eventos dentro del mismo camión, "
          f"{f_fin[4]:,} entre camiones, {f_fin[5]:,} en fronteras (camión/descarga).")
    print("  - 'entre camiones' solo se arregla reasignando clientes (asignación / sectorización).")
    print("  - 'en fronteras' son pares que el camión no recorre de verdad (cambio de camión o ida")
    print("    al relleno) pero que evaluate penaliza igual: posible defecto menor de evaluate.")


if __name__ == "__main__":
    from src.clarke_wright_numba import generate_cw_chromosome_numba
    vrp = construir_vrp()
    cw0 = generate_cw_chromosome_numba(vrp, CONFIG['MAX_CAPACITY'], randomness=0.0)
    analizar(vrp, cw0)