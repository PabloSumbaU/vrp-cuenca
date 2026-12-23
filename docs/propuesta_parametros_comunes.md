# Propuesta de parámetros comunes: recolección urbana de Cuenca

Propuesta para que todos los grupos usen los mismos datos y los resultados se puedan
comparar. Cada valor tiene su fuente o su cálculo; los números entre corchetes
remiten a la lista de fuentes del final.

**Confianza:** A = dato oficial o medido en Cuenca · B = dato indirecto de Cuenca o
de manual técnico · C = referencia de otro lugar.

## 1. Zona, red y puntos fijos

| # | Parámetro | Valor | Unidad | Cómo se obtuvo | Conf. |
|---|---|---|---|---|---|
| 1.1 | Zona de estudio | Límite urbano oficial (15 parroquias urbanas) | — | Capa del Municipio. La zona rural la atiende un consorcio privado [22] | A |
| 1.2 | Red vial | OpenStreetMap, red para vehículos (`network_type="drive"`) | — | osmnx, recortada al límite urbano | A |
| 1.3 | Garaje | −2.87585, −78.98143 | lat, lon | Planta de Operaciones de la EMAC, Av. del Toril [1][2] | A |
| 1.4 | Relleno | −2.96548, −78.93021 | lat, lon | Relleno Sanitario de Pichacay [1] | A |
| 1.5 | Distancia garaje–relleno | 11.4 (en línea recta) | km | Calculada con las coordenadas | A |
| 1.6 | Vías | 97.5 % asfaltadas; pendientes de 2 % a 30 % | — | Condiciones de uso del pliego de la EMAC [2] | B |

## 2. Demanda

| # | Parámetro | Valor | Unidad | Cómo se obtuvo | Conf. |
|---|---|---|---|---|---|
| 2.1 | Población del cantón | 596,101 | hab | Censo 2022 [3] | A |
| 2.2 | Proporción urbana | 60.64 | % | *Cuenca Cómo Vamos 2025* [4] | A |
| 2.3 | Población urbana | 361,476 | hab | 596,101 × 0.6064 | A |
| 2.4 | GPC urbana | 0.566 | kg/hab/día | EMAC, base 2023 [1] | A |
| 2.5 | **Basura generada *B*** | **204.6** | t/día | 361,476 × 0.566. Con 200 t la diferencia es de 2.3 % | A |
| 2.6 | Reparto entre parroquias | Población × GPC | t/día | Población de cada parroquia = población urbana × (densidad × área) / Σ (densidad × área); densidades del Municipio, 2024 [4] | A |
| 2.7 | Reparto dentro de la parroquia | Partes iguales entre las esquinas | — | No hay dato público por calle | B |
| 2.8 | Días acumulados | 3 el primer día de la semana (L o M); 2 los demás | días | Frecuencias LMV y MJS [1]. El chofer reporta 12–12.5 t los lunes y martes y 6–8 t de miércoles a sábado: razón de 1.5–2, coherente con 3 / 2 = 1.5 [22] | A |
| 2.9 | Basura por día de recolección, por grupo de frecuencia | 306.9 el primer día; 204.6 los otros dos | t | (204.6 / 2) × días acumulados, con las zonas partidas en mitades de basura | A |

Basura por parroquia (2.6), en t/día: Yanuncay 38.44 · San Sebastián 28.08 · Bellavista
19.11 · Machángara 19.07 · Totoracocha 15.96 · El Vecino 15.79 · Monay 12.17 ·
Hermano Miguel 11.71 · El Batán 10.46 · Sucre 8.62 · Huayna Cápac 8.45 ·
Cañaribamba 6.45 · San Blas 4.78 · Gil Ramírez Dávalos 2.96 · El Sagrario 2.55.

## 3. Calendario

| # | Parámetro | Valor | Unidad | Cómo se obtuvo | Conf. |
|---|---|---|---|---|---|
| 3.1 | Frecuencias | LMV o MJS (3 veces por semana) | — | [1] | A |
| 3.2 | Centro Histórico | LMV, de 20:00 a 24:00 | — | [1] | A |
| 3.3 | Ventanas de recolección | 08–12, 13–17, 15–19 o 20–24 | h | [1] | A |
| 3.4 | Ventanas por camión y día | 2, cada una con su tripulación | — | El camión pasa de un turno de personal al siguiente [22]; recolecta 8 h "continuas o discontinuas" [2] | B |
| 3.5 | Turnos de personal | 06:00–14:30 · 13:00–21:30 · 15:00–24:00 | h | [22] | B |
| 3.6 | Viajes al relleno por turno | 1 | viajes | Cada chofer va al relleno una vez por turno [22] | B |
| 3.7 | Días de operación del vehículo | 26 | días/mes | [2] (6 días por semana, como las frecuencias) | B |

## 4. Flota y vehículo

| # | Parámetro | Valor | Unidad | Cómo se obtuvo | Conf. |
|---|---|---|---|---|---|
| 4.1 | **Camiones disponibles** | **28 por ventana** (hasta 56 rutas al día) | camiones | Recolectores de carga posterior de la EMAC [1]. Un camión no puede estar en dos ventanas a la vez; cubre hasta 2 al día (3.4) | A |
| 4.2 | Volumen de la caja | 15.29 (20 yd³) como mínimo | m³ | Pliego de la EMAC, 2026 [2] | B |
| 4.3 | Densidad compactada | 0.595 como mínimo | t/m³ | [2] | B |
| 4.4 | **Capacidad** | **12** | t | Carga máxima reportada: 12–12.5 t; capacidad nominal 14 t [22]. Para camiones nuevos, el pliego pide 10 t como mínimo [2] | B |
| 4.5 | Tripulación | 1 chofer + 4 recolectores | personas | [22]. La cabina del pliego admite 1 + 5 [2]; 190 trabajadores [5] / 5 = 38 tripulaciones por día | B |

**Definición de "ruta":** una tripulación en un turno. Cubre una ventana de
recolección y hace un viaje al relleno. La tripulación se paga por ruta, y un camión
hace hasta 2 rutas al día.

**Orden de un turno** [22]: el chofer recibe el camión lleno del turno anterior, lo
descarga en el relleno, recolecta en su sector y deja el camión lleno. Recorre los
mismos tramos que garaje → zona → relleno → garaje.

## 5. Jornada y tiempos

| # | Parámetro | Valor | Unidad | Cómo se obtuvo | Conf. |
|---|---|---|---|---|---|
| 5.1 | **Jornada por ruta** | **8** | h | Jornada del trabajador: gerencia de la EMAC [21] y el chofer [22]. Los turnos de 8.5–9 h incluyen la pausa | B |
| 5.2 | Tiempo de recolección por ruta | 4 como máximo | h | Una ventana [1] | A |
| 5.3 | Uso del vehículo | 2 turnos (06:00–24:00) | — | [22]. El pliego dice hasta 12 h al día [2] | B |
| 5.4 | Tiempo improductivo | 15 % de la jornada | — | Factor fuera de ruta típico [7]. Cubre la inspección, la salida, las pausas y el lavado diario en la planta [1] | B |
| 5.5 | Jornada efectiva por ruta | 6.8 | h | 8 × (1 − 0.15) | B |
| 5.6 | **Tiempo en el relleno** | **20** por viaje | min | Medido en rellenos de EE. UU.: 14–22 min [8]. En Pichacay se pesa al entrar y al salir y se sube a la celda; puede haber cola en las horas de descarga | C |
| 5.7 | Tiempo de servicio por parada | 0 | s | Ya está incluido en la velocidad de recolección (6.1): el chofer da 3–4 km/h "durante la labor activa" [22] | B |

## 6. Velocidades

| # | Tramo | Valor | Unidad | Cómo se obtuvo | Conf. |
|---|---|---|---|---|---|
| 6.0 | Umbral recolección / traslado | 250 | m | Entre paradas a ≤ 250 m se usa 6.1; a más distancia, 6.5 | C |
| 6.1 | **Recolección** (entre paradas a ≤ 250 m) | **3.8** | km/h | Requisito del curso. Estudio de 2016 con la EMAC: 2.93–5.13 km/h en cuatro sectores, promedio 3.88 [6]. El chofer: 3–4 km/h [22] | A |
| 6.2 | Garaje o relleno → zona (vacío) | 13.9 | km/h | GPS de la EMAC, fase planta → sector [9] | B |
| 6.3 | Zona → relleno (lleno) | 20.4 | km/h | GPS de la EMAC, fase sector → planta [9]. El chofer va a 50–60 km/h en carretera, con máximo de 70 [22]: es velocidad de crucero, no promedio con tráfico | B |
| 6.4 | Relleno → garaje (vacío) | 20.4 | km/h | Mismo corredor que 6.3 | C |
| 6.5 | Traslado dentro de la zona (paradas a > 250 m) | 13.9 | km/h | Tráfico urbano, como 6.2 | C |

## 7. Costos

| # | Parámetro | Valor | Unidad | Cómo se obtuvo | Conf. |
|---|---|---|---|---|---|
| 7.1 | Precio del diésel | 3.019 | USD/gal | ARCH, vigente del 12 de diciembre de 2026 al 11 de enero de 2027 [10]. Cambia cada mes | A |
| 7.2 | Rendimiento | 2.5 | km/gal | Consumo diario de ½ a ¾ de un tanque de 70–80 gal = 35–60 gal [22], para 95–120 km al día [2][18]: 1.6–3.4 km/gal. En EE. UU. se midieron 3.1–3.9 [11], pero Cuenca está a 2,500 m, con pendientes de hasta 30 % [2] | B |
| 7.3 | Combustible por km | 1.208 | USD/km | 3.019 / 2.5 | — |
| 7.4 | Mantenimiento y reparación | 0.967 | USD/km | Presupuesto 2024 de la EMAC: 1,320,414.19 USD/año ÷ (4,377 km/día × 312 días) [12] | B |
| 7.5 | **Costo variable** | **2.175** | USD/km | 7.3 + 7.4 | — |
| 7.6 | Emisiones | 10.21 kg/gal = 4.084 kg/km | kg CO2 | [13] | A |
| 7.7 | Salario del chofer | 722.44 | USD/mes | Mínimo sectorial, chofer de camión pesado C1 [14], vigente en 2026 [15] | B |
| 7.8 | Salario del recolector | 482 | USD/mes | Salario básico unificado 2026 [16] | B |
| 7.9 | Cargas del empleador | 32.98 % | del salario | IESS 12.15 % + fondos de reserva 1/12 + décimo tercero 1/12 + vacaciones 1/24 [17] | A |
| 7.10 | Décimo cuarto | 482 / 12 = 40.17 | USD/mes | Un SBU al año [17] | A |
| 7.11 | Días laborables por persona | 21.67 | días/mes | 5 × 52 / 12 | A |
| 7.12 | Costo mensual por persona | 1,000.89 (chofer) · 681.15 (recolector) | USD/mes | Salario × 1.3298 + 40.17 | — |
| 7.13 | **Costo de tripulación** | **171.95** | USD/ruta | (1,000.89 + 4 × 681.15) / 21.67 | — |
| 7.14 | Función de costo | 2.175 × km + 171.95 × rutas | USD/día | 7.5 y 7.13 | — |

## 8. Cifras para contrastar resultados

| Indicador | Referencia | Fuente |
|---|---|---|
| km por camión y día | ~120 (de diseño) | [2] |
| km de recolección por ruta (sin los viajes) | 4–10 | [22] |
| Carga por ruta | 12–12.5 t lunes y martes; 6–8 t de miércoles a sábado (incluye basura no domiciliaria) | [22] |
| Productividad en un sector denso | 6–8 t en 2 h (3–4 t/h); hasta 8 t en El Vecino | [22] |
| km de la flota urbana por día | 2,670 (2019); 95 por camión | [18] |
| Toneladas por turno de 8 h, carga posterior | 14–20 (Quito) | [19] |
| Productividad puerta a puerta | 2.3–2.6 t/h de recolección | [20] |
| Recolección total de la EMAC | 475 t/día (cantón, con rural, grandes generadores y barrido) | [1] |

## 9. Rangos para el análisis de sensibilidad

| Parámetro | Base | Rango |
|---|---|---|
| Velocidad de recolección | 3.8 km/h | 2.93–5.13 km/h [6] |
| Tiempo de servicio por parada | 0 | 10 s + 0.122 s/kg (si los 3.8 km/h no incluyen las paradas) |
| Capacidad | 12 t | 10–14 t (mínimo del pliego y nominal) |
| Ventanas por camión y día | 2 | 1 |
| Tiempo en el relleno | 20 min | 15–30 min |
| Tiempo improductivo | 15 % | 0–25 % |
| Tripulación y salarios | 1 + 4; 722.44 / 482 USD | 1 + 5 (cabina del pliego); 801 / 665 USD (valores heredados, sin fuente) |
| Velocidad zona → relleno y relleno → garaje | 20.4 km/h | 20.4–30 km/h |
| Rendimiento | 2.5 km/gal | 2.0–3.5 km/gal |

## 10. Lo que cada grupo decide

- El algoritmo y sus parámetros.
- Cómo se agrupan las paradas (por ejemplo, fundir esquinas cercanas de la misma
  calle).
- Cómo se dividen las parroquias entre LMV y MJS. Se recomienda que cada grupo
  reporte la basura y los camiones por día.

## Fuentes

1. EMAC EP, *Recolección de desechos y residuos sólidos*, <https://emac.gob.ec/servicio-de-recoleccion-de-desechos-y-residuos-solidos/>.
2. EMAC EP, *Documento de licitación LPB-EMAC-AFD-001-2026* (renovación de flota), enero de 2026, sección VII (3.1.1 y 3.3.2), <https://emac.gob.ec/wp-content/uploads/2026/01/Documento-de-Licitacion-Pliego-enero-28-2026-signed.pdf>.
3. INEC, Censo de Población y Vivienda 2022.
4. *Cuenca Cómo Vamos 2025*, y densidades poblacionales del Municipio de Cuenca, 2024.
5. El Mercurio (Cuenca), agosto de 2025: la EMAC tiene 190 trabajadores en recolección.
6. *Análisis de rutas de recolección de residuos sólidos domiciliarios en el cantón Cuenca*, 2016, con datos de la EMAC.
7. G. Tchobanoglous, H. Theisen y S. Vigil, *Integrated Solid Waste Management*, McGraw-Hill, 1993, cap. 8.
8. M. K. Jaunich et al., "Characterization of municipal solid waste collection operations", *Resources, Conservation and Recycling* 114 (2016) 92–102, <https://econpapers.repec.org/RePEc:eee:recore:v:114:y:2016:i:c:p:92-102>.
9. P. I. Orellana Capelo, *Localización de una estación de transferencia de residuos sólidos para el cantón Cuenca*, Universidad de Cuenca, 2022 (GPS de la EMAC, julio de 2020 a junio de 2021).
10. ARCH, precios de combustibles del 12 de diciembre de 2026 al 11 de enero de 2027 (Primicias, 12 de diciembre de 2026), <https://www.primicias.ec/economia/precio-gasolina-extra-ecopais-diesel-diciembre2026-enero2027-ecuador-139276/>.
11. K. Simpson, "Ideal Idle Idea", *Waste360*, 2006 (1.9–2.4 mi/gal).
12. EMAC EP, *Informe ejecutivo, proforma presupuestaria 2024*, <https://emac.gob.ec/wp-content/uploads/2025/02/1.-INFORME-EJECUTIVO-PROFORMA-PRESUPUESTARIA-2024.pdf>, y *Rendición de cuentas 2024*, <https://emac.gob.ec/wp-content/uploads/2025/06/RDC_2024_edicion_1_BCalidad.pdf>. Detalle en [propuesta_mantenimiento.md](propuesta_mantenimiento.md).
13. U.S. EPA, *Emission Factors for Greenhouse Gas Inventories*, 2022, tabla 2.
14. WageIndicator, salarios mínimos sectoriales, choferes y conductores (tabla del Ministerio del Trabajo, 2025), <https://wageindicator.org/es-ec/trabajo-en-ecuador/salario-minimo/5184-transporte-almacenamiento-y-logistica/5185-choferes-conductores>.
15. El Diario, "Salarios mínimos sectoriales en Ecuador 2026", 7 de febrero de 2026.
16. Salario básico unificado 2026: 482 USD (Ministerio del Trabajo).
17. Código del Trabajo del Ecuador e IESS.
18. EMAC EP, *Informe de rendición de cuentas 2019*.
19. EMASEO EP, términos de referencia de flota, 2018, <https://planv.com.ec/wp-content/uploads/2018/11/terminosdereferenciaemaseo.pdf>.
20. JICA, *Manual para el mejoramiento del servicio de recolección*, <https://openjicareport.jica.go.jp/pdf/171025_03.pdf>.
21. El Mercurio (Cuenca), octubre de 2025: la gerencia de la EMAC indica jornadas de 8 h.
22. Entrevista a un chofer de la EMAC (cuestionario de un grupo anterior del curso, sin fecha, un solo informante). Se usa cuando coincide con otra fuente o cuando no hay otro dato.
