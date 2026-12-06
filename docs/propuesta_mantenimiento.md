# Propuesta: costo de mantenimiento por km

El profesor pidió estimar mejor el costo de mantenimiento. Es un parámetro común
(7.4 de [propuesta_parametros_comunes.md](propuesta_parametros_comunes.md)), así que
este documento reúne la información para que **todos los grupos** decidan el mismo
valor. Mientras no se decida, el modelo sigue con 0.282 USD/km (`src/config.py` no
cambia).

## 1. Qué se usa hoy

`MAINTENANCE_USD_PER_KM` = 0.282 USD/km. Viene de ATRI 2026 [1]: reparación y
mantenimiento 0.404 USD/mi (0.251 USD/km) + llantas 0.050 USD/mi (0.031 USD/km).

- Son camiones de carga de larga distancia en EE. UU.: muchos km a velocidad
  constante, pocos arranques y frenadas, y sin compactador.
- Confianza C. Ya estaba señalado en [05_costos.md](05_costos.md), sección 5, como el
  parámetro menos confiable.

## 2. Fuentes encontradas

| # | Fuente | Qué da | USD/km | Confianza |
|---|---|---|---|---|
| 1 | ATRI 2026 [1] (lo que se usa) | Camiones de carretera, EE. UU. | 0.282 | C |
| 2 | NREL 2022 [2], costo total de propiedad | Recolector diésel clase 8: 0.45 USD/mi de operación y mantenimiento, 25,000 mi al año | 0.280 | C |
| 3 | EMAC, presupuesto 2021 [3] | Mantenimiento de vehículos y repuestos de toda la empresa | 0.888 | B |
| 4 | EMAC, proforma 2024 [4] | Igual, año 2024 | **0.967** | B |

**Cálculo con la EMAC** (presupuesto ÷ km de recolección al año):

| | 2021 [3] | 2024 [4] |
|---|---|---|
| Mantenimiento y reparación de vehículos (53/63/73.04.05) | 1,069,208.16 | 802,554.54 |
| Repuestos y accesorios (53/63/73.08.13) | 74,222.52 | 517,859.65 |
| **Total (USD/año)** | **1,143,430.68** | **1,320,414.19** |
| km de recolección por día (urbano + rural) | 2,670 + 1,456 (2019) [5] | 2,946 + 1,431 (2024) [6] |
| km al año (× 312 días: 6 por semana) | 1,287,312 | 1,365,624 |
| **USD/km** | **0.888** | **0.967** |

Las dos fuentes de EE. UU. coinciden en ~0.28 USD/km. El dato de Cuenca da entre 3 y
3.5 veces más.

## 3. Límites del dato de la EMAC

Hacen que el valor sea más alto que el real:
- es **toda la flota** de la empresa, no solo los 28 recolectores de carga posterior:
  carga frontal, volquetas, vehículos de áreas verdes y de barrido mecanizado;
- la flota es vieja (la EMAC está renovándola [6], [7]): los camiones viejos gastan
  más en mantenimiento correctivo.

Hacen que sea más bajo:
- los lubricantes están en la partida de combustibles (73.08.03), no aquí;
- las llantas no tienen partida propia: no se sabe si están incluidas;
- el mantenimiento que la EMAC hace con su propio personal (sueldos del taller) no
  está en estas partidas.

Y además:
- es **presupuesto**, no gasto ejecutado;
- si los km rurales no son de la flota de la EMAC (la entrevista dice que la zona
  rural la atiende un consorcio), el valor sube a 1,320,414 ÷ (2,946 × 312) = 1.44
  USD/km.

Por qué tiene sentido que un recolector cueste más por km que un camión de
carretera: recorre pocos km al año, se detiene en cada esquina (frenos, embrague,
motor en ralentí) y tiene un compactador hidráulico que trabaja todo el turno. Parte
de su mantenimiento depende de las horas, no de los km, así que repartido por km
sale más caro.

## 4. Efecto en nuestros resultados

Con las mismas rutas (`resultados/zona_cw`, 8,759.3 km por semana), el costo cambia
en (m − 0.282) × km. Lo calcula `verificar_operacion.py`, sección 4:

| Mantenimiento | Costo variable | Costo de la semana | Diferencia |
|---|---|---|---|
| 0.282 (hoy) | 1.507 USD/km | 36,931 USD | — |
| 0.888 (EMAC 2021) | 2.113 USD/km | ≈ 42,240 USD | +5,308 (+14 %) |
| 0.967 (EMAC 2024) | 2.192 USD/km | ≈ 42,931 USD | +6,000 (+16 %) |

- Con las mismas rutas solo sube el costo. Si se corriera de nuevo, el algoritmo
  pesaría más los km frente a las rutas (una ruta pasaría de "valer" 114 km a 78 km),
  pero el número de rutas lo fijan sobre todo la capacidad y las 4 h, así que el
  cambio en las rutas sería pequeño.
- Afecta igual a todos los grupos: no cambia la comparación entre algoritmos, sí el
  costo total que se presenta.

## 5. Propuesta para los grupos

1. **Valor base:** 0.967 USD/km (EMAC 2024, confianza B). Es el único dato de
   Cuenca, y es del mismo año que los demás parámetros.
2. **Sensibilidad:** de 0.28 (EE. UU., recolectores y carretera) a 1.44 USD/km (solo
   km urbanos).
3. **Alternativa:** mantener 0.282 y presentar el dato de la EMAC solo como
   sensibilidad, si los grupos prefieren no mezclar un presupuesto de toda la flota
   con el costo por camión.
4. **Para mejorar el dato:** pedir a la EMAC, por la LOTAIP, la cédula presupuestaria
   de gastos **ejecutada** por partida (73.04.05, 73.08.13, 73.08.03) y los km y el
   número de vehículos por tipo. Con eso se separan los recolectores del resto.

Hasta que los grupos decidan, nuestro modelo sigue con 0.282 USD/km.

## Fuentes

1. ATRI, *An Analysis of the Operational Costs of Trucking: 2026 Update* (datos de
   2025).
2. S. Gilleon, M. Penev y C. Hunter, *Powertrain Performance and Total Cost of
   Ownership Analysis for Class 8 Yard Tractors and Refuse Trucks*, NREL/TP-5400-83968,
   noviembre de 2022, tabla 16. <https://www.nrel.gov/docs/fy23osti/83968.pdf>
3. EMAC EP, *Presupuesto 2021* (presupuesto codificado por partida).
   <https://emac.gob.ec/wp-content/uploads/2022/04/PRESUPUESTO-2021.pdf>
4. EMAC EP, *Informe ejecutivo, proforma presupuestaria 2024*.
   <https://emac.gob.ec/wp-content/uploads/2025/02/1.-INFORME-EJECUTIVO-PROFORMA-PRESUPUESTARIA-2024.pdf>
5. EMAC EP, *Informe de rendición de cuentas 2019* ([parametros.md](parametros.md),
   fuente 3).
6. EMAC EP, *Rendición de cuentas 2024*: 2,946 km diarios de recolección en el área
   urbana y 1,431 en la rural; renovación de la flota.
   <https://emac.gob.ec/wp-content/uploads/2025/06/RDC_2024_edicion_1_BCalidad.pdf>
7. EMAC EP, *Documento de licitación LPB-EMAC-AFD-001-2026* (renovación de parte de
   la flota), enero de 2026.
