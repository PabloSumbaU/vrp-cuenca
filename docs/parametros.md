# Parámetros del modelo y sus fuentes

Cada parámetro del modelo con su valor, unidad, fuente y confianza. Lo que se cambie
en `src/config.py` tiene que coincidir con esta tabla y llevar la fuente en un
comentario.

Estos son los valores por defecto. Para medir el efecto de otro valor (por ejemplo,
el mantenimiento de la propuesta para los grupos) no hace falta editar
`config.py`: se corre un escenario ([09_escenarios.md](09_escenarios.md)).

**Confianza:**
- **A**: dato oficial o medido en Cuenca;
- **B**: dato de Cuenca indirecto (especificación, estudio con datos de la EMAC) o
  valor de manual técnico;
- **C**: referencia de otro lugar o heredado sin fuente.

La columna **Propuesto** tiene los valores decididos (sección 4); ya están en
`src/config.py`. La columna **Hoy** es el valor anterior. La versión para
compartir con los demás grupos es [propuesta_parametros_comunes.md](propuesta_parametros_comunes.md).

## 1. Operación de la EMAC (datos de contexto)

No son parámetros del modelo, pero lo acotan y sirven para contrastar resultados.

| Dato | Valor | Fuente | Conf. |
|---|---|---|---|
| Frecuencias del área consolidada | LMV o MJS; Centro Histórico LMV de 20:00 a 24:00 | [1] | A |
| Ventanas de recolección | 08–12, 13–17, 15–19 o 20–24 (4 h) | [1] | A |
| Flota de carga posterior | 28 recolectores (de 43 unidades) | [1] | A |
| Garaje | Planta de Operaciones, Parque Industrial, Av. del Toril | [1], [2] (IAO 14.7) | A |
| Disposición final | Relleno Sanitario de Pichacay | [1] | A |
| Jornada del vehículo | Hasta 12 h/día: 8 h de recolección "continuas o discontinuas" + 4 h de traslado al relleno | [2], sección VII, 3.1.1 | B |
| Días de operación del vehículo | 26 días/mes | [2], 3.1.1 | B |
| Recorrido por vehículo | ~120 km/día | [2], 3.1.1 | B |
| Recorrido de la flota urbana | 2,946 km/día de recolección en 2024 (rural: 1,431); 2,670 en 2019 (rural: 1,456) | [15], [3] | A |
| Personal de recolección | 190 trabajadores | [4] | B |
| Jornada del trabajador | 8 h/día | [5] | B |
| Turnos de personal | 06:00–14:30, 13:00–21:30 y 15:00–24:00; un viaje al relleno por turno | [14] | B |
| Zona rural | La atiende un consorcio privado | [14] | B |
| Pendientes de las vías | 2 % a 30 %; 97.5 % asfaltadas | [2], 3.1.1 | B |

## 2. Parámetros del modelo

### 2.1 Demanda (decididos en el Hito 1)

| Parámetro | Valor | Fuente | Conf. |
|---|---|---|---|
| GPC urbana | 0.566 kg/hab/día | [1] (base 2023) | A |
| Población urbana | 361,476 hab (596,101 × 0.6064) | INEC, Censo 2022 ([02_demanda.md](02_demanda.md)) | A |
| *B* (basura generada por día) | 204.6 t/día | Población × GPC | A |
| Días acumulados | 3 el primer día de la semana (L o M), 2 los demás | Frecuencias de [1] | A |
| Reparto entre esquinas | Por zona (D11): habitantes de la zona por área de las parroquias, partes iguales entre las esquinas de la zona. Antes: por parroquia | Pedido del ingeniero; coincide con la tabla común de [propuesta_zonas.md](propuesta_zonas.md). Contraste con WorldPop en [02_demanda.md](02_demanda.md) | B |

### 2.2 Vehículo

| Parámetro | Hoy | Propuesto | Fuente | Conf. |
|---|---|---|---|---|
| `MAX_CAPACITY` | 12 t | **12 t** (sin cambio) | Entrevista [14]: nominal 14 t y cargas reales de hasta 12–12.5 t. Pliego [2], 3.3.2, para camiones nuevos: caja de 15.29 m³ (20 yd³) como mínimo, densidad compactada de 0.595 t/m³ como mínimo (= 9.1 t) y carga útil del chasis de 10 t como mínimo. Con 19.11 m³ (25 yd³) y la misma densidad serían 11.4 t | B |
| `MAX_VIAJES_POR_RUTA` (nuevo, D12) | sin límite | **1** | Regla común 3.6; entrevista [14]: un viaje al relleno por turno | B |
| `MAX_TRUCKS` | 28 | 28 por ventana | [1]. Un camión cubre hasta dos ventanas al día, cada una con su tripulación (sección 3) | A |
| Tripulación | 1 chofer + 3 | **1 chofer + 4** | Entrevista [14]. La cabina del pliego [2] admite 1 + 5 | B |

### 2.3 Velocidades

| Parámetro | Hoy | Propuesto | Fuente | Conf. |
|---|---|---|---|---|
| `SPEED_COLLECTING` | 10 km/h | **3.8 km/h** | Requisito del curso. Estudio de 2016 con la EMAC: 2.93–5.13 km/h en cuatro sectores, promedio 3.88 [6] | A |
| `SPEED_EMPTY_TO_ZONE` (garaje o relleno → zona) | 50 km/h | **13.9 km/h** | GPS de la EMAC, fase f1 (planta → sector) [7] | B |
| `SPEED_FULL_TO_LANDFILL` (zona → relleno) | 40 km/h | **20.4 km/h** | GPS de la EMAC, fase f3 (sector → planta) [7] | B |
| `SPEED_RETURN_EMPTY` (relleno → garaje) | 50 km/h | **20.4 km/h** | Sin dato. Mismo corredor que f3 | C |
| Traslado dentro de la zona (> 250 m entre clientes) | usa `SPEED_FULL_TO_LANDFILL` | **13.9 km/h**, parámetro nuevo `SPEED_DEADHEAD` | Tráfico urbano como f1 [7] | C |
| `COLLECTING_THRESHOLD_KM` | 0.25 km | 0.25 km | Sin cambio. Revisar en el Hito 6 qué parte de los km cae de cada lado del umbral | C |

### 2.4 Tiempos

| Parámetro | Hoy | Propuesto | Fuente | Conf. |
|---|---|---|---|---|
| `STOP_TIME_SEC` + `SERVICE_SEC_PER_KG` | 10 s + 0.122 s/kg | **0 + 0** (decisión D6) | Si la velocidad de 3.8 km/h es la de recolección medida con las paradas incluidas, sumar tiempo de servicio las cuenta dos veces | C |
| `MAX_SHIFT_TIME` | 8 h (una jornada) | **8 h por ruta** (un turno de personal), con **4 h de recolección** como máximo | Jornada del trabajador [5], [14]; ventanas de 4 h [1] | B |
| Tiempo en el relleno (pesaje, espera y descarga) | No existe | **20 min por viaje**, parámetro nuevo `LANDFILL_TIME_H` | Medido en rellenos de EE. UU.: 14–22 min [13]. Tchobanoglous da 6 min solo para descargar [8]. En Pichacay se pesa al entrar y al salir y se sube a la celda; con 28 camiones puede haber cola | C |
| Tiempo improductivo (inspección, salida, lavado diario, pausas) | No existe | **15 % de la jornada**, parámetro nuevo `OFF_ROUTE_FRACTION` | Factor fuera de ruta típico de 15 % [8]; la EMAC lava la flota a diario en la planta [1] | B |

### 2.5 Costos

| Parámetro | Hoy | Propuesto | Fuente | Conf. |
|---|---|---|---|---|
| `FUEL_PRICE_PER_GALLON` | 3.063 USD | 3.063 USD | Decreto 531 ([05_costos.md](05_costos.md)). Revisar cada mes | A |
| `KM_PER_GALLON` | 4.5 km/gal | **2.5 km/gal** | Entrevista [14]: 35–60 gal/día para 95–120 km/día [2][3] = 1.6–3.4 km/gal. En EE. UU. se midieron 3.1–3.9 km/gal [05_costos.md, fuente 2] | B |
| `MAINTENANCE_USD_PER_KM` | 0.282 | 0.282 | ATRI 2026 ([05_costos.md](05_costos.md)). El presupuesto de la EMAC da 0.89–0.97 USD/km: propuesta a los grupos en [propuesta_mantenimiento.md](propuesta_mantenimiento.md) | C |
| `CO_KG_PER_GALLON` (nuevo, solo se reporta) | No existía | **0.0196 kg CO/gal** | EMEP/EEA 2023, camiones pesados diésel: 6.10 g/kg de diésel (rango 2.79–13.80) × 3.21 kg/gal ([05_costos.md](05_costos.md)) | C |
| `SALARY_DRIVER` | 801 USD/mes | **722.44 USD/mes** | Salario mínimo sectorial de chofer de camiones pesados, C1 [9], que sigue vigente en 2026 [10] | B |
| `SALARY_COLLECTOR` | 665 USD/mes | **482 USD/mes** | Salario básico unificado 2026 (piso legal) ([05_costos.md](05_costos.md)) | B |
| Cargas del empleador, décimo cuarto, días laborables | sin cambio | sin cambio | Código del Trabajo e IESS ([05_costos.md](05_costos.md)) | A |

Los salarios propuestos son pisos legales: la EMAC, como empresa pública, puede pagar
más. Sus remuneraciones (LOTAIP) no se pudieron consultar.

## 3. Turnos (decisión D5)

- **Entrevista [14]:**
  - hay tres turnos de personal de 8 h;
  - el camión pasa de un turno al siguiente;
  - cada chofer descarga en el relleno el camión que dejó lleno el turno anterior,
    recolecta en su sector y lo deja lleno.
- **Modelo:**
  - una **ruta** es una tripulación en un turno: una ventana de 4 h y un viaje al
    relleno;
  - un camión hace hasta 2 rutas al día (`MAX_RUTAS_POR_CAMION` = 2);
  - hay como máximo 28 rutas por ventana;
  - la tripulación se paga por ruta.
- **Orden de los tramos:** la ruta del modelo (garaje → zona → relleno → garaje)
  recorre los mismos tramos que la real.
- **Personal:** 190 trabajadores [4] / 5 = 38 tripulaciones por día.
- **Camiones por día (Hito 10, `src/camiones.py`):** el mínimo con las horas de
  salida y regreso de cada ruta: dos rutas comparten camión si una regresa al
  garaje, más `HOLGURA_CAMION_H` = **30 min** (supuesto propio: entregar el camión,
  revisarlo y cargar combustible), antes de que salga la otra. Supuesto de las
  horas: cada ruta llega a su primera parada al inicio del horario de su zona. No
  es un parámetro de la optimización ni compartido: solo cambia el conteo del
  resumen. La cuenta por turnos, máx(rutas de la mañana, rutas de tarde y noche),
  queda como respaldo y cota superior. Tampoco cuenta camiones de reserva (en
  taller): no hay dato de disponibilidad de la flota.
- **Alternativa para la sensibilidad (Hito 6):** una sola ventana por camión.

## 4. Decisiones (todas aceptadas)

La alternativa queda para el análisis de sensibilidad (Hito 6).

| # | Decisión | Decidido | Alternativa |
|---|---|---|---|
| D6 | ¿Los 3.8 km/h incluyen las paradas? | Sí: tiempo de servicio 0. La tesis de 2016 no se pudo leer completa | Mantener 10 s + 0.122 s/kg además de los 3.8 km/h (más conservador) |
| D7 | Capacidad | 12 t (cambió con D10) | 10 t (pliego) o 14 t (nominal) |
| D8 | Tripulación y salarios | 1 + 4 (cambió con D10), con pisos legales | 1 + 5; salarios heredados |
| D9 | Tiempos nuevos | Agregarlos: relleno 20 min por viaje y 15 % improductivo | Relleno 15 o 30 min; sin tiempo improductivo |
| D10 | Entrevista al chofer [14] | Por confirmar: capacidad 12 t, tripulación 1 + 4, ruta = un turno de 8 h con una ventana, 2.5 km/gal | Los valores anteriores (10 t, 1 + 5, 12 h por camión, 3.5 km/gal) |
| D11 | Reparto de la basura | Por zona: habitantes de la zona por área (polígonos oficiales), partes iguales entre sus esquinas. Lo pidió el ingeniero | Por parroquia (`--reparto parroquia`); WorldPop como contraste |
| D12 | Viajes al relleno por ruta | **Uno** (`MAX_VIAJES_POR_RUTA` = 1): la regla común (3.6), D5 y la entrevista [14]. El código permitía varios si cabían en la ventana de 4 h; solo una ruta de 96 lo hacía (zona 2, primer día) | Varios viajes por ruta (`MAX_VIAJES_POR_RUTA` > 1), para la sensibilidad |

## 5. Cifras para contrastar los resultados

| Indicador | Referencia | Fuente |
|---|---|---|
| km por camión y día | ~120 km (de diseño); 2,670 / 28 = 95 km en 2019; 2,946 / 28 = 105 km en 2024 | [2], [3], [15] |
| Toneladas por turno de 8 h, carga posterior | 14–20 t (Quito) | [11] |
| Productividad puerta a puerta con 3 recolectores | 2.3–2.6 t/h de recolección | [12] |
| Carga por ruta | 12–12.5 t lunes y martes; 6–8 t de miércoles a sábado | [14] |
| km de recolección por ruta | 4–10 km | [14] |

## Fuentes

1. EMAC EP, *Recolección de desechos y residuos sólidos*,
   <https://emac.gob.ec/servicio-de-recoleccion-de-desechos-y-residuos-solidos/>.
2. EMAC EP, *Documento de licitación LPB-EMAC-AFD-001-2026, Renovación de parte de la
   flota vehicular*, 28 de enero de 2026, sección VII (especificaciones técnicas),
   <https://emac.gob.ec/wp-content/uploads/2026/01/Documento-de-Licitacion-Pliego-enero-28-2026-signed.pdf>.
3. EMAC EP, *Informe de rendición de cuentas 2019*.
4. El Mercurio (Cuenca), agosto de 2025: la EMAC tiene 190 trabajadores en
   recolección.
5. El Mercurio (Cuenca), octubre de 2025: declaraciones de la gerencia (jornada de
   8 h).
6. *Análisis de rutas de recolección de residuos sólidos domiciliarios en el cantón
   Cuenca* (2016, con datos de la EMAC). Solo se pudo consultar el resumen.
7. P. I. Orellana Capelo, *Localización de una estación de transferencia de residuos
   sólidos para el cantón Cuenca*, Universidad de Cuenca, 2022 (GPS de la EMAC de
   julio de 2020 a junio de 2021).
8. G. Tchobanoglous, H. Theisen y S. Vigil, *Integrated Solid Waste Management*,
   McGraw-Hill, 1993, cap. 8 (sistemas de contenedor fijo: tiempo en el sitio y
   factor fuera de ruta).
9. WageIndicator, *Salario mínimo: choferes y conductores* (tabla del Ministerio del
   Trabajo, vigente desde el 1 de enero de 2025),
   <https://wageindicator.org/es-ec/trabajo-en-ecuador/salario-minimo/5184-transporte-almacenamiento-y-logistica/5185-choferes-conductores>.
10. El Diario, *Salarios mínimos sectoriales en Ecuador 2026*, 7 de febrero de 2026:
    se mantienen los de 2025 salvo los inferiores al SBU.
11. EMASEO EP, términos de referencia de flota (2018): rutas de 14–20 t por turno de
    8 h en carga posterior,
    <https://planv.com.ec/wp-content/uploads/2018/11/terminosdereferenciaemaseo.pdf>.
12. JICA, *Manual para el mejoramiento del servicio de recolección*,
    <https://openjicareport.jica.go.jp/pdf/171025_03.pdf>.
13. M. K. Jaunich et al., "Characterization of municipal solid waste collection
    operations", *Resources, Conservation and Recycling* 114 (2016) 92–102.
14. Entrevista a un chofer de la EMAC (cuestionario de un grupo anterior del curso,
    sin fecha, un solo informante).
15. EMAC EP, *Rendición de cuentas 2024*: 2,946 km diarios de recolección en el área
    urbana y 1,431 en la rural,
    <https://emac.gob.ec/wp-content/uploads/2025/06/RDC_2024_edicion_1_BCalidad.pdf>.
