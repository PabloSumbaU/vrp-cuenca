# Diccionario del experto

Para quien mantiene, revisa o continúa el modelo: todos los parámetros editables con su clave, límites, uso y fuente, y los términos del algoritmo. El detalle y la confianza de cada fuente están en [parametros.md](parametros.md) y el del algoritmo, en [04_algoritmo.md](04_algoritmo.md).

<!-- Generado por src/diccionario.py: python -X utf8 -m src.diccionario. No editar a mano. -->

## Parámetros

Los enlaces abren la fuente original. Las entrevistas, los supuestos propios y los documentos que no están en internet no tienen enlace.

### Vehículo y jornada

| Nombre en pantalla | Clave en config.py | Por defecto | Límites | Definición y uso | Fuente |
|---|---|---|---|---|---|
| Capacidad del camión | `MAX_CAPACITY` | 12 t | 1–40 | Carga máxima por viaje (Q). El split cierra el viaje cuando la siguiente parada no cabe. | Entrevista a un chofer: 12–12.5 t reales, 14 t nominales. El pliego de 2026 pide 10 t como mínimo. [EMAC: pliego de flota 2026](https://emac.gob.ec/wp-content/uploads/2026/01/Documento-de-Licitacion-Pliego-enero-28-2026-signed.pdf) |
| Duración del turno | `MAX_SHIFT_TIME` | 8 h | 1–24 | Turno de una ruta. Jornada efectiva H = MAX_SHIFT_TIME × (1 − OFF_ROUTE_FRACTION) = 6.8 h; incluye el viaje final al relleno y el regreso. | Gerencia de la EMAC (prensa, 2025) y entrevista. |
| Tiempo del turno fuera de ruta | `OFF_ROUTE_FRACTION` | 15 % | 0–90 | Parte del turno que no se dedica a la ruta: inspección, salida, pausas y lavado. | Factor fuera de ruta típico, Tchobanoglous et al. (1993). |
| Tiempo máximo de recolección por ruta | `MAX_COLLECTION_TIME` | 4 h | 0.5–24 | Máximo entre la llegada a la primera parada y el fin de la última. Es una restricción aparte de la jornada efectiva. | Ventanas de recolección de 4 h de la EMAC. [EMAC: servicio de recolección](https://emac.gob.ec/servicio-de-recoleccion-de-desechos-y-residuos-solidos/) |
| Viajes al relleno por ruta | `MAX_VIAJES_POR_RUTA` | 1 viajes | 1–10 | Viajes al relleno permitidos por ruta (D12). Limita el split, la reparación y simulacion.factible. Con más de 1, el camión descarga y sigue recogiendo. | Regla común de los grupos (3.6) y entrevista. |
| Permanencia en el relleno (pesaje, espera y descarga) | `LANDFILL_TIME_H` | 20 min por viaje | 0–240 | Tiempo en el relleno por viaje, en horas: pesaje, espera y descarga. Se suma a la jornada en cada llegada. Es fijo: no se simulan colas. | Rellenos de EE. UU., 14–22 min (Jaunich et al., 2016). No hay medición en Pichacay. [Jaunich et al. (2016)](https://econpapers.repec.org/RePEc:eee:recore:v:114:y:2016:i:c:p:92-102) |
| Tiempo fijo por parada (oculto) | `STOP_TIME_SEC` | 0 s | 0–600 | Tiempo fijo por parada (t0). Vale 0 porque la velocidad de recolección ya incluye las paradas (D6). No se muestra en pantalla; se conserva para la sensibilidad. | Decisión D6. Valor anterior: 10 s. |
| Tiempo de servicio por kg (oculto) | `SERVICE_SEC_PER_KG` | 0 s/kg | 0–10 | Tiempo de servicio por kg (σ): servicio = t0 + σ × kg. Vale 0 por la misma razón que STOP_TIME_SEC. No se muestra en pantalla. | Decisión D6. Valor anterior: 0.122 s/kg. |

### Flota y camiones por día

| Nombre en pantalla | Clave en config.py | Por defecto | Límites | Definición y uso | Fuente |
|---|---|---|---|---|---|
| Camiones disponibles en cada horario | `MAX_TRUCKS` | 28 camiones | 1–200 | Rutas permitidas por corrida (una zona en un horario). Cada ruta de más suma PENALTY_FLEET_EXCESS = 10⁷ a la aptitud. | Recolectores de carga posterior de la EMAC. [EMAC: servicio de recolección](https://emac.gob.ec/servicio-de-recoleccion-de-desechos-y-residuos-solidos/) |
| Rutas que puede hacer un camión al día | `MAX_RUTAS_POR_CAMION` | 2 rutas | 1–2 | Rutas que un camión puede hacer en un día (D5). Solo cambia el conteo de camiones (src/camiones.py), no las rutas. | Entrevista: el camión pasa de un turno al siguiente. |
| Tiempo entre dos rutas del mismo camión | `HOLGURA_CAMION_H` | 30 min | 0–300 | Tiempo mínimo entre el regreso de una ruta y la salida de la siguiente con el mismo camión. Solo cambia el conteo de camiones. | Supuesto propio. |

### Velocidades

| Nombre en pantalla | Clave en config.py | Por defecto | Límites | Definición y uso | Fuente |
|---|---|---|---|---|---|
| Velocidad mientras recoge | `SPEED_COLLECTING` | 3.8 km/h | 0.5–60 | Velocidad entre paradas a distancia ≤ COLLECTING_THRESHOLD_KM. Incluye las paradas (D6). | Requisito del curso. Estudio de 2016 en Cuenca: 2.93–5.13 km/h, promedio 3.88. |
| Velocidad entre paradas lejanas | `SPEED_DEADHEAD` | 13.9 km/h | 1–120 | Velocidad entre paradas a distancia > COLLECTING_THRESHOLD_KM. | Tráfico urbano: se toma la de planta → sector. |
| Distancia entre paradas cercanas | `COLLECTING_THRESHOLD_KM` | 250 m | 0–5000 | Distancia que separa recolección de traslado entre dos paradas. | Supuesto propio. |
| Velocidad del garaje (o relleno) a la zona | `SPEED_EMPTY_TO_ZONE` | 13.9 km/h | 1–120 | Velocidad del garaje, o del relleno, a la primera parada del viaje. | GPS de la EMAC, fase planta → sector (Orellana, 2022). |
| Velocidad de la zona al relleno | `SPEED_FULL_TO_LANDFILL` | 20.4 km/h | 1–120 | Velocidad de la última parada al relleno. | GPS de la EMAC, fase sector → planta (Orellana, 2022). |
| Velocidad del relleno al garaje | `SPEED_RETURN_EMPTY` | 20.4 km/h | 1–120 | Velocidad del relleno al garaje. | Sin dato propio: mismo corredor que la ida. |

### Combustible, mantenimiento y emisiones

| Nombre en pantalla | Clave en config.py | Por defecto | Límites | Definición y uso | Fuente |
|---|---|---|---|---|---|
| Precio del diésel | `FUEL_PRICE_PER_GALLON` | 3.019 USD/gal | 0–20 | Precio p del diésel. Combustible por km = p ÷ KM_PER_GALLON. | ARCH, del 12 de diciembre de 2026 al 11 de enero de 2027. [Primicias: precios de diciembre](https://www.primicias.ec/economia/precio-gasolina-extra-ecopais-diesel-diciembre2026-enero2027-ecuador-139276/) |
| Rendimiento del camión | `KM_PER_GALLON` | 2.5 km/gal | 0.5–20 | Rendimiento r. Galones = km ÷ r. Define también las emisiones. | Entrevista: 35–60 gal al día para 95–120 km al día. [EMAC: pliego de flota 2026](https://emac.gob.ec/wp-content/uploads/2026/01/Documento-de-Licitacion-Pliego-enero-28-2026-signed.pdf) |
| Mantenimiento y reparación de los camiones | `MAINTENANCE_USD_PER_KM` | 0.967 USD/km | 0–10 | Mantenimiento m, lineal con los km. Costo por km = p ÷ r + m. Qué incluye: sección de mantenimiento. | Presupuesto 2024 de la EMAC ÷ km de recolección (docs/propuesta_mantenimiento.md). [EMAC: proforma 2024](https://emac.gob.ec/wp-content/uploads/2025/02/1.-INFORME-EJECUTIVO-PROFORMA-PRESUPUESTARIA-2024.pdf) [EMAC: rendición de cuentas 2024](https://emac.gob.ec/wp-content/uploads/2025/06/RDC_2024_edicion_1_BCalidad.pdf) |
| CO2 por galón | `CO2_KG_PER_GALLON` | 10.21 kg/gal | 0–50 | Factor de emisión de CO2. Solo se reporta, salvo que CO2_PRICE_USD_PER_KG > 0. | EPA (2022), diésel. [EPA: factores de emisión](https://www.epa.gov/system/files/documents/2022-04/ghg_emission_factors_hub.pdf) |
| CO por galón | `CO_KG_PER_GALLON` | 19.6 g/gal | 0–1000 | Factor de emisión de CO. Solo se reporta. | EMEP/EEA 2023: 6.10 g/kg de diésel (rango 2.79–13.80). [Guía EMEP/EEA 2023](https://www.eea.europa.eu/publications/emep-eea-guidebook-2023/part-b-sectoral-guidance-chapters/1-energy/1-a-combustion/1-a-3-b-i) |
| Precio del carbono | `CO2_PRICE_USD_PER_KG` | 0 USD/kg CO2 | 0–10 | Precio del carbono que se suma al costo por km. Con 0, las emisiones no pesan en la aptitud. | Opción del modelo; no se usa en los resultados. |

### Personal

| Nombre en pantalla | Clave en config.py | Por defecto | Límites | Definición y uso | Fuente |
|---|---|---|---|---|---|
| Choferes por ruta | `NUM_DRIVERS_PER_TRUCK` | 1 persona | 0–3 | Choferes por ruta. Entra en el costo de tripulación. | Entrevista. |
| Recolectores por ruta | `NUM_COLLECTORS_PER_TRUCK` | 4 personas | 0–10 | Recolectores por ruta. Entra en el costo de tripulación; no afecta la velocidad. | Entrevista. La cabina del pliego admite 5. [EMAC: pliego de flota 2026](https://emac.gob.ec/wp-content/uploads/2026/01/Documento-de-Licitacion-Pliego-enero-28-2026-signed.pdf) |
| Salario del chofer | `SALARY_DRIVER` | 722.44 USD/mes | 0–10000 | Salario mensual del chofer. Costo mensual = salario × (1 + cargas) + SBU ÷ 12. | Mínimo sectorial de chofer de camión pesado. Es un piso legal. [WageIndicator: salario de choferes](https://wageindicator.org/es-ec/trabajo-en-ecuador/salario-minimo/5184-transporte-almacenamiento-y-logistica/5185-choferes-conductores) |
| Salario del recolector | `SALARY_COLLECTOR` | 482 USD/mes | 0–10000 | Salario mensual del recolector. Misma fórmula que el del chofer. | Salario básico unificado 2026. Es un piso legal. [Ministerio del Trabajo: SBU 2026](https://www.trabajo.gob.ec/wp-content/uploads/2026/03/Anexo-Fijacion-Salario-Basico-Planta-Central-2025.pdf) |
| Beneficios de ley que paga el empleador | `EMPLOYER_CHARGES_FRACTION` | 32.983 % | 0–200 | Cargas sobre el salario: aporte patronal 12.15 %, fondos de reserva 1/12, décimo tercero 1/12 y vacaciones 1/24. | Código del Trabajo e IESS. [IESS: tasas de aportación](https://www.iess.gob.ec/documents/13718/54965/Tasasdeaportacion.pdf) |
| Salario básico unificado (décimo cuarto) | `SBU_USD` | 482 USD | 0–10000 | Salario básico unificado, para el décimo cuarto (uno al año por trabajador). | Ministerio del Trabajo, 2026. [Ministerio del Trabajo: SBU 2026](https://www.trabajo.gob.ec/wp-content/uploads/2026/03/Anexo-Fijacion-Salario-Basico-Planta-Central-2025.pdf) |
| Turnos al mes por persona | `WORKDAYS_PER_MONTH` | 21.667 turnos | 1–31 | Turnos que trabaja una persona al mes. Tripulación por ruta = costo mensual ÷ este valor. | 5 × 52 ÷ 12. |

### Algoritmo genético

| Nombre en pantalla | Clave en config.py | Por defecto | Límites | Definición y uso | Fuente |
|---|---|---|---|---|---|
| Probabilidad de mutación | `MUTATION_PROBABILITY` | 100 % | 0–100 | Probabilidad de mutar a cada hijo. Se aplica una de dos mutaciones, al 50 %. | Heredado; falta calibrarlo. |
| Élite | `ELITE_FRACTION` | 16.667 % de la población | 1–90 | Parte de la población que pasa sin cambios a la siguiente generación. | Heredado (10 de 60). |
| Grupo de padres | `PARENT_POOL_FRACTION` | 50 % de la población | 5–100 | Parte mejor de la población de la que salen los padres. | Heredado (30 de 60). |
| Individuos de Clarke & Wright | `CW_INDIVIDUALS` | 5 individuos | 0–50 | Individuos iniciales generados con Clarke & Wright; el primero es determinista. | Decisión propia. [Clarke y Wright (1964)](https://doi.org/10.1287/opre.12.4.568) |
| Aleatoriedad de Clarke & Wright | `CW_RANDOMNESS` | 15 % | 0–100 | Parte de los ahorros que se ignora al azar en los demás individuos de Clarke & Wright. | Decisión propia. |
| Vecino más cercano | `NN_FRACTION` | 40 % de la población | 0–100 | Parte de la población inicial generada con el vecino más cercano. | Decisión propia. |
| Aleatoriedad del vecino más cercano | `NN_RANDOMNESS` | 20 % | 0–100 | El siguiente cliente se elige al azar entre esta parte de los no visitados más cercanos. | Decisión propia. |
| Paradas del barrio en el cruce | `CROSSOVER_K_NEIGHBORS` | 30 paradas | 1–500 | Paradas más cercanas a un centro al azar que el cruce copia del primer padre. | Heredado. |

## Fórmulas principales

| Qué calcula | Fórmula | Detalle |
|---|---|---|
| Habitantes de una zona | P_z = Σ_p P_p × A(p ∩ z) ÷ A(p ∩ zonas) | P_p: habitantes de la parroquia; A: superficie |
| Basura de una esquina | b = P_z × GPC ÷ Q_z × días | Q_z: esquinas de la zona; días acumulados: 3 o 2 |
| Tiempo de un tramo | t(u, v) = d(u, v) ÷ velocidad | d: camino más corto por la red; la velocidad depende del tipo de tramo |
| Duración de una ruta | T = Σ t(u, v) + permanencia en el relleno ≤ turno × (1 − fuera de ruta) | 8 × 0.85 = 6.8 h; incluye el regreso al garaje |
| Tiempo de recolección | fin de la última parada − llegada a la primera ≤ 4 h | es una condición aparte de la anterior |
| Costo por km | c_km = p ÷ r + m | precio del galón ÷ rendimiento + mantenimiento |
| Costo mensual de una persona | W(S) = S × (1 + φ) + SBU ÷ 12 | φ: beneficios de ley |
| Costo por ruta | c_ruta = (choferes × W(S_chofer) + recolectores × W(S_recolector)) ÷ turnos al mes | una tripulación en un turno |
| Aptitud | F = c_km × D + c_ruta × R + 10⁷ × máx(0, R − flota) | D: km de todas las rutas; R: rutas |
| Semana | X = Σ_z (X_primero + 2 × X_otro) | toneladas, rutas, km, horas o costo |
| Camiones del día | K = rutas − parejas de rutas que comparten camión | comparten si regreso + 30 min ≤ salida de la otra; máximo de parejas |
| División en rutas (split) | V_j = mín_i { V_i + c_km × D(i+1…j) + c_ruta } | solo con las rutas i+1…j factibles; V_0 = 0 |
| Ahorro de Clarke & Wright | a_ij = d(g, i) + d(j, g) − d(i, j) | g: garaje |

## Qué incluye el costo de mantenimiento

| Incluye | Presupuesto 2024 de la EMAC | Partida |
|---|---|---|
| Mantenimiento y reparación de vehículos | 802,554.54 USD al año | partida 53/63/73.04.05 |
| Repuestos y accesorios | 517,859.65 USD al año | partida 53/63/73.08.13 |

| No incluye | Por qué |
|---|---|
| Diésel | se calcula aparte, con el precio del galón y el rendimiento |
| Aceites y lubricantes | están en la partida de combustibles (73.08.03), que no los separa |
| Sueldos del taller de la EMAC | no están en estas partidas |
| Compra o desgaste (depreciación) del camión | no es mantenimiento |

| No se sabe con certeza | Por qué |
|---|---|
| Llantas | no tienen partida propia; si se compran como repuestos, ya están incluidas |
| Lavado de los camiones | no tiene partida propia |

Cálculo: 1,320,414.19 USD al año ÷ (4,377 km al día × 312 días) = 0.967 USD por km.

Es el presupuesto de 2024 para todos los vehículos de la EMAC, no el gasto real de los camiones recolectores. Para afinarlo haría falta el gasto ejecutado por tipo de vehículo.

## Términos del modelo y del algoritmo

| Término | Definición |
|---|---|
| Instancia | Un problema de rutas: una zona y un tipo de día. La semana tiene 16 (8 × 2); semana = primero + 2 × otro. |
| Grafo común | Red vial dirigida de OpenStreetMap recortada al límite urbano: 10,652 nodos y 23,048 aristas (docs/01_grafo.md). |
| Esquina y parada | Esquina: nodo con 3 o más vecinos. Parada: esquinas de la misma calle a ≤ 80 m, fusionadas (docs/03_compactacion.md). |
| GPC | Generación per cápita: 0.566 kg por habitante al día (EMAC, 2023). |
| Reparto por zona (D11) | Los habitantes de cada parroquia se reparten entre las zonas por área y, dentro de la zona, en partes iguales por esquina (docs/02_demanda.md). |
| Aptitud | Lo que se minimiza: costo por km × km + tripulación × rutas + 10⁷ × rutas sobre la flota (docs/05_costos.md). |
| Cromosoma | Permutación de todas las paradas, sin decir qué camión atiende a cada una. |
| Split | Programación dinámica que corta el cromosoma en rutas factibles al menor costo (Prins, 2004). Es óptima para ese orden. |
| Reparación | Reordena el cromosoma para que el camión recoja las paradas por las que pasa. No es idempotente. |
| Clarke & Wright | Heurística de ahorros. Aquí solo aporta individuos iniciales; el split decide los cortes. |
| Generación, población y semilla | Vueltas del algoritmo, soluciones que mantiene a la vez y número que fija el azar. La misma semilla, con los mismos datos, repite el resultado. |
| Parar sin mejora | Generaciones seguidas sin bajar el costo tras las que se detiene una corrida (--sin-mejora). |
| Arranque en caliente | Solución previa que entra en la población inicial (--inicial): la del primer día para el otro, o un plan de otro algoritmo (docs/10_interfaz_resultados.md). |
| Deadheading | Pasar por una parada pendiente sin recogerla. Se cuenta, pero no tiene costo propio. |
| Cobertura | Comprobación final de que cada nodo cliente original queda atendido por una parada visitada. |
| Rutas de un viaje | Techo(toneladas ÷ capacidad). Con un viaje por ruta es el mínimo por capacidad; las 4 h pueden exigir más. |
| Escenario | Archivo JSON con los parámetros que difieren de src/config.py (docs/09_escenarios.md). |
