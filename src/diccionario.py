"""
src/diccionario.py
===================
Diccionarios del programa (Hito 15). Es la única fuente de estos textos: de aquí salen
la ayuda de la pestaña Escenario, la pestaña Ayuda de la portada y los documentos

    docs/11_diccionario_usuario.md    para el personal de la EMAC
    docs/12_diccionario_experto.md    para quien mantiene o estudia el modelo

Los nombres, unidades y límites vienen de src/escenario.py, y los valores, de
src/config.py. Después de cambiar algo, regenerar los documentos:

    python -X utf8 -m src.diccionario

tests/test_diccionario.py comprueba que cada parámetro tenga su entrada y que los
documentos estén al día.
"""
import html
import os

from src.escenario import BASICOS, EDITABLES, GRUPOS, OCULTOS, por_defecto

# ---------------------------------------------------------------------------
# Usuario final: {clave: (qué es, qué pasa si cambia)}
# ---------------------------------------------------------------------------
USUARIO = {
    'MAX_CAPACITY': (
        "Toneladas de basura que lleva un camión, como máximo, antes de ir al relleno.",
        "Con más capacidad pueden bastar menos rutas. Con menos, hacen falta más."),
    'MAX_TRUCKS': (
        "Camiones recolectores que se pueden usar a la vez en un mismo horario.",
        "Si es menor que las rutas que necesita una zona, la flota no alcanza para ese plan."),
    'MAX_SHIFT_TIME': (
        "Horas de trabajo de una tripulación en un turno, incluidos los traslados y las pausas.",
        "Un turno más corto deja menos tiempo para recoger y puede exigir más rutas."),
    'SPEED_COLLECTING': (
        "Velocidad promedio del camión mientras recoge la basura. Ya incluye las paradas para cargar.",
        "Si el camión recoge más despacio, cada ruta cubre menos calles y pueden hacer falta más rutas."),
    'LANDFILL_TIME_H': (
        "Minutos que pasa el camión dentro del relleno de Pichacay en cada viaje: pesaje al entrar y "
        "al salir, espera y descarga. No incluye el viaje de ida ni el de regreso.",
        "Si sube, cada turno dura más. Si el turno ya está lleno, pueden hacer falta más rutas."),
    'NUM_DRIVERS_PER_TRUCK': (
        "Choferes que van en cada camión en un turno.",
        "Cambia el costo del personal de cada ruta."),
    'NUM_COLLECTORS_PER_TRUCK': (
        "Trabajadores que cargan la basura en cada camión, sin contar al chofer.",
        "Cambia el costo del personal. El programa no cambia la velocidad de recolección por su cuenta."),
    'SALARY_DRIVER': (
        "Sueldo mensual de un chofer, sin los beneficios de ley. El programa los suma aparte.",
        "Si sube, sube el costo de cada ruta."),
    'SALARY_COLLECTOR': (
        "Sueldo mensual de un recolector, sin los beneficios de ley. El programa los suma aparte.",
        "Si sube, sube el costo de cada ruta."),
    'FUEL_PRICE_PER_GALLON': (
        "Lo que cuesta un galón de diésel. Cambia cada mes: revíselo antes de hacer un plan.",
        "Si sube, sube el costo de cada kilómetro."),
    'KM_PER_GALLON': (
        "Kilómetros que recorre un camión con un galón de diésel.",
        "Si el camión rinde más, gasta menos diésel y baja el costo."),
    'MAINTENANCE_USD_PER_KM': (
        "Costo promedio de mantener y reparar los camiones, repartido por cada kilómetro recorrido.",
        "Si sube, sube el costo de cada kilómetro."),
}

# Palabras que aparecen en las pantallas: (término, explicación)
TERMINOS_USUARIO = [
    ("Garaje", "La Planta de Operaciones de la EMAC, en el Parque Industrial. De allí salen y allí regresan los camiones."),
    ("Relleno", "El relleno sanitario de Pichacay, donde los camiones descargan la basura."),
    ("Tripulación y turno", "La tripulación es el equipo de un camión: un chofer y cuatro recolectores. El turno es su "
                            "jornada de trabajo, de 8 horas."),
    ("Zona", "Una de las 8 zonas de recolección de la EMAC. Cada una tiene sus días y su horario."),
    ("LMV y MJS", "Los días de recolección: lunes, miércoles y viernes (zonas 1 a 4), o martes, jueves y sábado (zonas 5 a 8)."),
    ("Horario de la zona", "Las 4 horas en que se recoge la basura. El camión sale antes del garaje para llegar a tiempo, y "
                           "después va al relleno y regresa."),
    ("Ruta", "El trabajo de un camión con su tripulación en un turno: sale del garaje, recoge la basura, "
             "descarga en Pichacay y vuelve al garaje. Un camión puede hacer hasta dos rutas en un día."),
    ("Parada", "Una esquina, o varias esquinas cercanas de la misma calle, donde el camión recoge la basura."),
    ("Primer día", "El lunes o el martes. Se recoge la basura de 3 días, porque el domingo no hay recolección."),
    ("Otro día", "Cualquier otro día de recolección. Se recoge la basura de 2 días."),
    ("Viaje al relleno", "Cada vez que el camión va a descargar en Pichacay. En el plan, cada ruta hace uno."),
    ("Traslado", "Kilómetros que el camión recorre sin recoger: del garaje a la zona, al relleno y de regreso."),
    ("Costo de la semana", "Personal, diésel y mantenimiento de todas las rutas, de lunes a sábado. No incluye la "
                           "compra de camiones, los seguros ni los gastos administrativos."),
    ("Costo por tonelada", "El costo de la semana dividido para las toneladas recogidas. Permite comparar zonas de distinto tamaño."),
    ("Kilómetros por tonelada", "Cuánto recorren los camiones por cada tonelada. Un valor alto indica que la zona está lejos o "
                                "que tiene poca basura en cada calle."),
    ("Porcentaje recolectando", "De todos los kilómetros recorridos, la parte que se hizo recogiendo basura."),
    ("Horas en ruta", "El tiempo desde que los camiones salen del garaje hasta que regresan, sumado para todas las rutas."),
    ("Camiones del día", "Los camiones distintos que hacen falta ese día. No cuenta camiones de reserva."),
    ("Flota", "Los 28 camiones recolectores de la EMAC. En los gráficos es la línea punteada."),
    ("Cobertura", "Indica si todos los puntos de la zona quedaron atendidos. Debe decir «Completa»."),
    ("Ruta más larga", "La que más tiempo toma. Se compara con las 6.8 horas que quedan del turno después de revisar el "
                       "camión, hacer pausas y lavarlo."),
    ("Escenario", "Un plan de prueba: usted cambia uno o más datos y el programa calcula las rutas de nuevo. "
                  "El plan actual no se modifica."),
    ("CO2 y CO", "Gases que salen del escape de los camiones: dióxido y monóxido de carbono. Se calculan con el diésel gastado."),
    ("Unidades", "t: toneladas (1,000 kg). gal: galones. h: horas. USD: dólares."),
]

# ---------------------------------------------------------------------------
# Mantenimiento: qué incluye (docs/propuesta_mantenimiento.md)
# ---------------------------------------------------------------------------
MANT_INCLUYE = [
    ("Mantenimiento y reparación de vehículos", "802,554.54 USD al año", "partida 53/63/73.04.05"),
    ("Repuestos y accesorios", "517,859.65 USD al año", "partida 53/63/73.08.13"),
]
MANT_NO_INCLUYE = [
    ("Diésel", "se calcula aparte, con el precio del galón y el rendimiento"),
    ("Aceites y lubricantes", "están en la partida de combustibles (73.08.03), que no los separa"),
    ("Sueldos del taller de la EMAC", "no están en estas partidas"),
    ("Compra o desgaste (depreciación) del camión", "no es mantenimiento"),
]
MANT_NO_SE_SABE = [
    ("Llantas", "no tienen partida propia; si se compran como repuestos, ya están incluidas"),
    ("Lavado de los camiones", "no tiene partida propia"),
]
MANT_CALCULO = "1,320,414.19 USD al año ÷ (4,377 km al día × 312 días) = 0.967 USD por km"
MANT_AVISO = ("Es el presupuesto de 2024 para todos los vehículos de la EMAC, no el gasto real de los "
              "camiones recolectores. Para afinarlo haría falta el gasto ejecutado por tipo de vehículo.")

# ---------------------------------------------------------------------------
# Experto: {clave: (definición y uso en el modelo, fuente)}. La confianza de cada dato
# está en docs/parametros.md.
# ---------------------------------------------------------------------------
EXPERTO = {
    'MAX_CAPACITY': ("Carga máxima por viaje (Q). El split cierra el viaje cuando la siguiente parada no cabe.",
                     "Entrevista a un chofer: 12–12.5 t reales, 14 t nominales. El pliego de 2026 pide 10 t como mínimo."),
    'MAX_SHIFT_TIME': ("Turno de una ruta. Jornada efectiva H = MAX_SHIFT_TIME × (1 − OFF_ROUTE_FRACTION) = 6.8 h; "
                       "incluye el viaje final al relleno y el regreso.",
                       "Gerencia de la EMAC (prensa, 2025) y entrevista."),
    'OFF_ROUTE_FRACTION': ("Parte del turno que no se dedica a la ruta: inspección, salida, pausas y lavado.",
                           "Factor fuera de ruta típico, Tchobanoglous et al. (1993)."),
    'MAX_COLLECTION_TIME': ("Máximo entre la llegada a la primera parada y el fin de la última. Es una restricción "
                            "aparte de la jornada efectiva.", "Ventanas de recolección de 4 h de la EMAC."),
    'MAX_VIAJES_POR_RUTA': ("Viajes al relleno permitidos por ruta (D12). Limita el split, la reparación y "
                            "simulacion.factible. Con más de 1, el camión descarga y sigue recogiendo.",
                            "Regla común de los grupos (3.6) y entrevista."),
    'LANDFILL_TIME_H': ("Tiempo en el relleno por viaje, en horas: pesaje, espera y descarga. Se suma a la jornada en "
                        "cada llegada. Es fijo: no se simulan colas.",
                        "Rellenos de EE. UU., 14–22 min (Jaunich et al., 2016). No hay medición en Pichacay."),
    'STOP_TIME_SEC': ("Tiempo fijo por parada (t0). Vale 0 porque la velocidad de recolección ya incluye las paradas "
                      "(D6). No se muestra en pantalla; se conserva para la sensibilidad.",
                      "Decisión D6. Valor anterior: 10 s."),
    'SERVICE_SEC_PER_KG': ("Tiempo de servicio por kg (σ): servicio = t0 + σ × kg. Vale 0 por la misma razón que "
                           "STOP_TIME_SEC. No se muestra en pantalla.",
                           "Decisión D6. Valor anterior: 0.122 s/kg."),
    'MAX_TRUCKS': ("Rutas permitidas por corrida (una zona en un horario). Cada ruta de más suma PENALTY_FLEET_EXCESS "
                   "= 10⁷ a la aptitud.", "Recolectores de carga posterior de la EMAC."),
    'MAX_RUTAS_POR_CAMION': ("Rutas que un camión puede hacer en un día (D5). Solo cambia el conteo de camiones "
                             "(src/camiones.py), no las rutas.", "Entrevista: el camión pasa de un turno al siguiente."),
    'HOLGURA_CAMION_H': ("Tiempo mínimo entre el regreso de una ruta y la salida de la siguiente con el mismo camión. "
                         "Solo cambia el conteo de camiones.", "Supuesto propio."),
    'SPEED_COLLECTING': ("Velocidad entre paradas a distancia ≤ COLLECTING_THRESHOLD_KM. Incluye las paradas (D6).",
                         "Requisito del curso. Estudio de 2016 en Cuenca: 2.93–5.13 km/h, promedio 3.88."),
    'SPEED_DEADHEAD': ("Velocidad entre paradas a distancia > COLLECTING_THRESHOLD_KM.",
                       "Tráfico urbano: se toma la de planta → sector."),
    'COLLECTING_THRESHOLD_KM': ("Distancia que separa recolección de traslado entre dos paradas.",
                                "Supuesto propio."),
    'SPEED_EMPTY_TO_ZONE': ("Velocidad del garaje, o del relleno, a la primera parada del viaje.",
                            "GPS de la EMAC, fase planta → sector (Orellana, 2022)."),
    'SPEED_FULL_TO_LANDFILL': ("Velocidad de la última parada al relleno.",
                               "GPS de la EMAC, fase sector → planta (Orellana, 2022)."),
    'SPEED_RETURN_EMPTY': ("Velocidad del relleno al garaje.", "Sin dato propio: mismo corredor que la ida."),
    'FUEL_PRICE_PER_GALLON': ("Precio p del diésel. Combustible por km = p ÷ KM_PER_GALLON.",
                              "ARCH, del 12 de diciembre de 2026 al 11 de enero de 2027."),
    'KM_PER_GALLON': ("Rendimiento r. Galones = km ÷ r. Define también las emisiones.",
                      "Entrevista: 35–60 gal al día para 95–120 km al día."),
    'MAINTENANCE_USD_PER_KM': ("Mantenimiento m, lineal con los km. Costo por km = p ÷ r + m. "
                               "Qué incluye: sección de mantenimiento.",
                               "Presupuesto 2024 de la EMAC ÷ km de recolección (docs/propuesta_mantenimiento.md)."),
    'CO2_KG_PER_GALLON': ("Factor de emisión de CO2. Solo se reporta, salvo que CO2_PRICE_USD_PER_KG > 0.",
                          "EPA (2022), diésel."),
    'CO_KG_PER_GALLON': ("Factor de emisión de CO. Solo se reporta.",
                         "EMEP/EEA 2023: 6.10 g/kg de diésel (rango 2.79–13.80)."),
    'CO2_PRICE_USD_PER_KG': ("Precio del carbono que se suma al costo por km. Con 0, las emisiones no pesan en la aptitud.",
                             "Opción del modelo; no se usa en los resultados."),
    'NUM_DRIVERS_PER_TRUCK': ("Choferes por ruta. Entra en el costo de tripulación.", "Entrevista."),
    'NUM_COLLECTORS_PER_TRUCK': ("Recolectores por ruta. Entra en el costo de tripulación; no afecta la velocidad.",
                                 "Entrevista. La cabina del pliego admite 5."),
    'SALARY_DRIVER': ("Salario mensual del chofer. Costo mensual = salario × (1 + cargas) + SBU ÷ 12.",
                      "Mínimo sectorial de chofer de camión pesado. Es un piso legal."),
    'SALARY_COLLECTOR': ("Salario mensual del recolector. Misma fórmula que el del chofer.",
                         "Salario básico unificado 2026. Es un piso legal."),
    'EMPLOYER_CHARGES_FRACTION': ("Cargas sobre el salario: aporte patronal 12.15 %, fondos de reserva 1/12, décimo "
                                  "tercero 1/12 y vacaciones 1/24.", "Código del Trabajo e IESS."),
    'SBU_USD': ("Salario básico unificado, para el décimo cuarto (uno al año por trabajador).",
                "Ministerio del Trabajo, 2026."),
    'WORKDAYS_PER_MONTH': ("Turnos que trabaja una persona al mes. Tripulación por ruta = costo mensual ÷ este valor.",
                           "5 × 52 ÷ 12."),
    'MUTATION_PROBABILITY': ("Probabilidad de mutar a cada hijo. Se aplica una de dos mutaciones, al 50 %.",
                             "Heredado; falta calibrarlo."),
    'ELITE_FRACTION': ("Parte de la población que pasa sin cambios a la siguiente generación.", "Heredado (10 de 60)."),
    'PARENT_POOL_FRACTION': ("Parte mejor de la población de la que salen los padres.", "Heredado (30 de 60)."),
    'CW_INDIVIDUALS': ("Individuos iniciales generados con Clarke & Wright; el primero es determinista.", "Decisión propia."),
    'CW_RANDOMNESS': ("Parte de los ahorros que se ignora al azar en los demás individuos de Clarke & Wright.",
                      "Decisión propia."),
    'NN_FRACTION': ("Parte de la población inicial generada con el vecino más cercano.", "Decisión propia."),
    'NN_RANDOMNESS': ("El siguiente cliente se elige al azar entre esta parte de los no visitados más cercanos.",
                      "Decisión propia."),
    'CROSSOVER_K_NEIGHBORS': ("Paradas más cercanas a un centro al azar que el cruce copia del primer padre.",
                              "Heredado."),
}

# Enlaces a las fuentes: {clave: [(texto, dirección)]}. Solo direcciones comprobadas; las
# entrevistas, los supuestos propios y los libros no tienen.
_L = {
    'emac': ("EMAC: servicio de recolección", "https://emac.gob.ec/servicio-de-recoleccion-de-desechos-y-residuos-solidos/"),
    'pliego': ("EMAC: pliego de flota 2026", "https://emac.gob.ec/wp-content/uploads/2026/01/Documento-de-Licitacion-Pliego-enero-28-2026-signed.pdf"),
    'proforma': ("EMAC: proforma 2024", "https://emac.gob.ec/wp-content/uploads/2025/02/1.-INFORME-EJECUTIVO-PROFORMA-PRESUPUESTARIA-2024.pdf"),
    'rdc': ("EMAC: rendición de cuentas 2024", "https://emac.gob.ec/wp-content/uploads/2025/06/RDC_2024_edicion_1_BCalidad.pdf"),
    'relleno': ("Jaunich et al. (2016)", "https://econpapers.repec.org/RePEc:eee:recore:v:114:y:2016:i:c:p:92-102"),
    'diesel': ("Primicias: precios de diciembre", "https://www.primicias.ec/economia/precio-gasolina-extra-ecopais-diesel-diciembre2026-enero2027-ecuador-139276/"),
    'epa': ("EPA: factores de emisión", "https://www.epa.gov/system/files/documents/2022-04/ghg_emission_factors_hub.pdf"),
    'emep': ("Guía EMEP/EEA 2023", "https://www.eea.europa.eu/publications/emep-eea-guidebook-2023/part-b-sectoral-guidance-chapters/1-energy/1-a-combustion/1-a-3-b-i"),
    'chofer': ("WageIndicator: salario de choferes", "https://wageindicator.org/es-ec/trabajo-en-ecuador/salario-minimo/5184-transporte-almacenamiento-y-logistica/5185-choferes-conductores"),
    'sbu': ("Ministerio del Trabajo: SBU 2026", "https://www.trabajo.gob.ec/wp-content/uploads/2026/03/Anexo-Fijacion-Salario-Basico-Planta-Central-2025.pdf"),
    'iess': ("IESS: tasas de aportación", "https://www.iess.gob.ec/documents/13718/54965/Tasasdeaportacion.pdf"),
    'cw': ("Clarke y Wright (1964)", "https://doi.org/10.1287/opre.12.4.568"),
}
ENLACES = {k: [_L[x] for x in v.split()] for k, v in {
    'MAX_CAPACITY': "pliego", 'MAX_COLLECTION_TIME': "emac", 'MAX_TRUCKS': "emac", 'LANDFILL_TIME_H': "relleno",
    'FUEL_PRICE_PER_GALLON': "diesel", 'KM_PER_GALLON': "pliego", 'MAINTENANCE_USD_PER_KM': "proforma rdc",
    'CO2_KG_PER_GALLON': "epa", 'CO_KG_PER_GALLON': "emep", 'NUM_COLLECTORS_PER_TRUCK': "pliego",
    'SALARY_DRIVER': "chofer", 'SALARY_COLLECTOR': "sbu", 'SBU_USD': "sbu", 'EMPLOYER_CHARGES_FRACTION': "iess",
    'CW_INDIVIDUALS': "cw"}.items()}

TERMINOS_EXPERTO = [
    ("Instancia", "Un problema de rutas: una zona y un tipo de día. La semana tiene 16 (8 × 2); semana = primero + 2 × otro."),
    ("Grafo común", "Red vial dirigida de OpenStreetMap recortada al límite urbano: 10,652 nodos y 23,048 aristas (docs/01_grafo.md)."),
    ("Esquina y parada", "Esquina: nodo con 3 o más vecinos. Parada: esquinas de la misma calle a ≤ 80 m, fusionadas (docs/03_compactacion.md)."),
    ("GPC", "Generación per cápita: 0.566 kg por habitante al día (EMAC, 2023)."),
    ("Reparto por zona (D11)", "Los habitantes de cada parroquia se reparten entre las zonas por área y, dentro de la zona, en partes iguales por esquina (docs/02_demanda.md)."),
    ("Aptitud", "Lo que se minimiza: costo por km × km + tripulación × rutas + 10⁷ × rutas sobre la flota (docs/05_costos.md)."),
    ("Cromosoma", "Permutación de todas las paradas, sin decir qué camión atiende a cada una."),
    ("Split", "Programación dinámica que corta el cromosoma en rutas factibles al menor costo (Prins, 2004). Es óptima para ese orden."),
    ("Reparación", "Reordena el cromosoma para que el camión recoja las paradas por las que pasa. No es idempotente."),
    ("Clarke & Wright", "Heurística de ahorros. Aquí solo aporta individuos iniciales; el split decide los cortes."),
    ("Generación, población y semilla", "Vueltas del algoritmo, soluciones que mantiene a la vez y número que fija el azar. La misma semilla, con los mismos datos, repite el resultado."),
    ("Parar sin mejora", "Generaciones seguidas sin bajar el costo tras las que se detiene una corrida (--sin-mejora)."),
    ("Arranque en caliente", "Solución previa que entra en la población inicial (--inicial): la del primer día para el otro, o un plan de otro algoritmo (docs/10_interfaz_resultados.md)."),
    ("Deadheading", "Pasar por una parada pendiente sin recogerla. Se cuenta, pero no tiene costo propio."),
    ("Cobertura", "Comprobación final de que cada nodo cliente original queda atendido por una parada visitada."),
    ("Rutas de un viaje", "Techo(toneladas ÷ capacidad). Con un viaje por ruta es el mínimo por capacidad; las 4 h pueden exigir más."),
    ("Escenario", "Archivo JSON con los parámetros que difieren de src/config.py (docs/09_escenarios.md)."),
]

# Fórmulas principales. El desarrollo completo está en informes/diccionario_experto.tex.
FORMULAS = [
    ("Habitantes de una zona", "P_z = Σ_p P_p × A(p ∩ z) ÷ A(p ∩ zonas)", "P_p: habitantes de la parroquia; A: superficie"),
    ("Basura de una esquina", "b = P_z × GPC ÷ Q_z × días", "Q_z: esquinas de la zona; días acumulados: 3 o 2"),
    ("Tiempo de un tramo", "t(u, v) = d(u, v) ÷ velocidad", "d: camino más corto por la red; la velocidad depende del tipo de tramo"),
    ("Duración de una ruta", "T = Σ t(u, v) + permanencia en el relleno ≤ turno × (1 − fuera de ruta)", "8 × 0.85 = 6.8 h; incluye el regreso al garaje"),
    ("Tiempo de recolección", "fin de la última parada − llegada a la primera ≤ 4 h", "es una condición aparte de la anterior"),
    ("Costo por km", "c_km = p ÷ r + m", "precio del galón ÷ rendimiento + mantenimiento"),
    ("Costo mensual de una persona", "W(S) = S × (1 + φ) + SBU ÷ 12", "φ: beneficios de ley"),
    ("Costo por ruta", "c_ruta = (choferes × W(S_chofer) + recolectores × W(S_recolector)) ÷ turnos al mes", "una tripulación en un turno"),
    ("Aptitud", "F = c_km × D + c_ruta × R + 10⁷ × máx(0, R − flota)", "D: km de todas las rutas; R: rutas"),
    ("Semana", "X = Σ_z (X_primero + 2 × X_otro)", "toneladas, rutas, km, horas o costo"),
    ("Camiones del día", "K = rutas − parejas de rutas que comparten camión", "comparten si regreso + 30 min ≤ salida de la otra; máximo de parejas"),
    ("División en rutas (split)", "V_j = mín_i { V_i + c_km × D(i+1…j) + c_ruta }", "solo con las rutas i+1…j factibles; V_0 = 0"),
    ("Ahorro de Clarke & Wright", "a_ij = d(g, i) + d(j, g) − d(i, j)", "g: garaje"),
]


def _num(x):
    return f"{x:,.6g}" if abs(x) < 1e6 else f"{x:,.0f}"


def valor(clave, d=None):
    """Valor por defecto en la unidad mostrada, con su unidad: '20 min por viaje'."""
    p = EDITABLES[clave]
    v = (d or por_defecto())[clave] * p['escala']
    return f"{_num(round(v, 3))} {'persona' if v == 1 and p['unidad'] == 'personas' else p['unidad']}"


# ---------------------------------------------------------------------------
# Páginas (pestaña Ayuda) y documentos: las mismas tablas en HTML y en Markdown
# ---------------------------------------------------------------------------
def _bloques_mantenimiento(experto):
    b = [('h', "Qué incluye el costo de mantenimiento"),
         ('t', ["Incluye", "Presupuesto 2024 de la EMAC"] + (["Partida"] if experto else []),
          [[a, m] + ([p] if experto else []) for a, m, p in MANT_INCLUYE]),
         ('t', ["No incluye", "Por qué"], [list(x) for x in MANT_NO_INCLUYE]),
         ('t', ["No se sabe con certeza", "Por qué"], [list(x) for x in MANT_NO_SE_SABE])]
    if experto:
        b.append(('p', f"Cálculo: {MANT_CALCULO}."))
    b.append(('p', MANT_AVISO))
    return b


def bloques_usuario():
    d = por_defecto()
    b = [('h', "Palabras que usa el programa"), ('t', ["Palabra", "Qué significa"], [list(x) for x in TERMINOS_USUARIO]),
         ('h', "Datos que puede cambiar")]
    for titulo, claves in BASICOS:
        b += [('h3', titulo),
              ('t', ["Dato", "Qué es", "Valor normal", "Qué pasa si cambia"],
               [[EDITABLES[k]['nombre'], USUARIO[k][0], valor(k, d), USUARIO[k][1]] for k in claves])]
    return b + _bloques_mantenimiento(False)


def bloques_experto():
    d = por_defecto()
    b = [('h', "Parámetros"), ('p', "Los enlaces abren la fuente original. Las entrevistas, los supuestos propios y los "
                                    "documentos que no están en internet no tienen enlace.")]
    for titulo, ps in GRUPOS:
        filas = []
        for p in ps:
            k = p['clave']
            uso, fuente = EXPERTO[k]
            filas.append([p['nombre'] + (" (oculto)" if k in OCULTOS else ""), ('c', k), valor(k, d),
                          f"{p['min']:g}–{p['max']:g}", uso, ('f', fuente, ENLACES.get(k, []))])
        b += [('h3', titulo),
              ('t', ["Nombre en pantalla", "Clave en config.py", "Por defecto", "Límites", "Definición y uso", "Fuente"], filas)]
    b += [('h', "Fórmulas principales"), ('t', ["Qué calcula", "Fórmula", "Detalle"], [list(x) for x in FORMULAS])]
    b += _bloques_mantenimiento(True)
    b += [('h', "Términos del modelo y del algoritmo"), ('t', ["Término", "Definición"], [list(x) for x in TERMINOS_EXPERTO])]
    return b


def a_html(bloques):
    def celda(c):
        if not isinstance(c, tuple):
            return html.escape(c)
        if c[0] == 'c':
            return f"<code>{html.escape(c[1])}</code>"
        return html.escape(c[1]) + "".join(f'<a class="fuente" href="{html.escape(u)}" target="_blank" rel="noopener">'
                                           f'{html.escape(t)} ↗</a>' for t, u in c[2])
    # Índice: solo las secciones grandes
    out = ['<p class="indice-ayuda">' + "".join(f'<a href="#ayuda" data-ir-a="{k}">{html.escape(b[1])}</a>'
                                                for k, b in enumerate(bloques) if b[0] == 'h') + '</p>']
    for k, b in enumerate(bloques):
        if b[0] == 'h':
            out.append(f'<h2 data-seccion="{k}">{html.escape(b[1])}</h2>')
        elif b[0] == 'h3':
            out.append(f"<h3>{html.escape(b[1])}</h3>")
        elif b[0] == 'p':
            out.append(f'<p class="nota">{html.escape(b[1])}</p>')
        else:
            cab = "".join(f"<th>{html.escape(x)}</th>" for x in b[1])
            filas = "".join("<tr>" + "".join(f"<td>{celda(c)}</td>" for c in f) + "</tr>" for f in b[2])
            out.append(f'<div class="tabla-ancha"><table class="izq dicc c{len(b[1])}"><tr>{cab}</tr>{filas}</table></div>')
    return "\n".join(out)


def a_md(titulo, intro, bloques):
    def celda(c):
        if isinstance(c, tuple):
            c = f"`{c[1]}`" if c[0] == 'c' else " ".join([c[1], *(f"[{t}]({u})" for t, u in c[2])])
        return c.replace("|", "\\|")
    out = [f"# {titulo}", "", intro, "",
           "<!-- Generado por src/diccionario.py: python -X utf8 -m src.diccionario. No editar a mano. -->"]
    for b in bloques:
        out.append("")
        if b[0] == 'h':
            out.append(f"## {b[1]}")
        elif b[0] == 'h3':
            out.append(f"### {b[1]}")
        elif b[0] == 'p':
            out.append(b[1])
        else:
            out.append("| " + " | ".join(b[1]) + " |")
            out.append("|" + "---|" * len(b[1]))
            out += ["| " + " | ".join(celda(c) for c in f) + " |" for f in b[2]]
    return "\n".join(out) + "\n"


def documentos():
    """{ruta: contenido} de los dos documentos."""
    return {
        "docs/11_diccionario_usuario.md": a_md(
            "Diccionario del usuario",
            "Para el personal de la EMAC que usa el programa: qué significa cada dato que puede cambiar y cada "
            "palabra que ve en pantalla. Los mismos textos están en la pestaña **Ayuda**.", bloques_usuario()),
        "docs/12_diccionario_experto.md": a_md(
            "Diccionario del experto",
            "Para quien mantiene, revisa o continúa el modelo: todos los parámetros editables con su clave, "
            "límites, uso y fuente, y los términos del algoritmo. El detalle y la confianza de cada fuente están en "
            "[parametros.md](parametros.md) y el del algoritmo, en [04_algoritmo.md](04_algoritmo.md).", bloques_experto()),
    }


if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for ruta, texto in documentos().items():
        with open(os.path.join(raiz, ruta), "w", encoding="utf-8", newline="\n") as f:
            f.write(texto)
        print(f"Escrito {ruta}")
