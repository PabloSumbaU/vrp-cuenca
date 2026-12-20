# Propuesta: costo de mantenimiento por km

El profesor pidió estimar mejor el costo de mantenimiento. Es un parámetro común
(7.4 de [propuesta_parametros_comunes.md](propuesta_parametros_comunes.md)), así que
este documento reúne la información para que **todos los grupos** usen el mismo
valor.

**Decisión (Hito 11):** 0.967 USD/km (EMAC 2024), en `src/config.py` desde el 18 de
diciembre de 2026. Se propuso a los grupos como valor común único, para que los
resultados sean comparables, y quedó aceptado sin objeciones. Las secciones 1 a 5 son el análisis que lo respalda;
la sección 6, lo que se consideró y no se incluyó.

## 1. Qué se usaba antes y una corrección

`MAINTENANCE_USD_PER_KM` = 0.282 USD/km, atribuido a ATRI 2026 [1] como reparación y
mantenimiento 0.404 USD/mi + llantas 0.050 USD/mi. **La atribución era errónea:** en
el informe de ATRI, 0.404 USD/mi es la compra o arrendamiento de camión (0.283) y
remolque (0.121); la reparación y el mantenimiento son 0.215 USD/mi. El error venía
de una nota de prensa. Con el dato correcto, ATRI da (0.215 + 0.050) ÷ 1.609 =
0.165 USD/km. El valor de 0.282 coincidía, por casualidad, con el de NREL para
recolectores (0.280 USD/km [2]).

- Son camiones de carga de larga distancia en EE. UU.: muchos km a velocidad
  constante, pocos arranques y frenadas, y sin compactador.
- Confianza C. Ya estaba señalado en [05_costos.md](05_costos.md), sección 5, como el
  parámetro menos confiable.

## 2. Fuentes encontradas

| # | Fuente | Qué da | USD/km | Confianza |
|---|---|---|---|---|
| 1 | ATRI 2026 [1] (corregido) | Camiones de carretera, EE. UU. | 0.165 | C |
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

Las fuentes de EE. UU. dan de 0.165 (camiones de carretera) a 0.280 USD/km (recolectores). El dato de Cuenca da entre 3 y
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

Semana completa corrida de nuevo con 0.967 USD/km (escenario de la pestaña
Escenario, con 0.97; mismas opciones que las corridas finales):

| | 0.282 USD/km | 0.97 USD/km |
|---|---|---|
| Rutas por semana | 139 | 139 |
| km por semana | 8,768.5 | 8,768.4 |
| Camiones por día (L a S) | 16, 16, 12, 15, 12, 15 | 16, 16, 12, 15, 12, 15 |
| Costo de la semana | 37,117 USD | 43,149 USD (+16.3 %) |
| Costo por tonelada | 25.92 USD/t | 30.13 USD/t |

- **Las rutas no cambian.** El número de rutas ya es el mínimo que permiten la
  capacidad y la ventana de 4 h, así que un km más caro no tiene contra qué
  compensarse. El aumento coincide con km × (0.97 − 0.282).
- Afecta igual a todos los grupos: no cambia la comparación entre algoritmos, sí el
  costo total que se presenta.

**Resultados finales con los valores adoptados** (0.967 USD/km de mantenimiento y
3.019 USD/gal de diésel; `resultados/final_2175`, mismas opciones): 139 rutas,
8,773.8 km, **42,979 USD** por semana (30.01 USD/t). Camiones por día: 16, 16, 12,
16, 12, 16 (el jueves y el sábado, uno más que antes; dentro de la flota de 28).

## 5. Propuesta para los grupos

1. **Valor común: 0.967 USD/km** (EMAC 2024, confianza B), el mismo para todos los
   grupos. Es el único dato de Cuenca y es del mismo año que los demás parámetros.
2. **Para mejorar el dato:** pedir a la EMAC, por la LOTAIP, la cédula presupuestaria
   de gastos **ejecutada** por partida (73.04.05, 73.08.13, 73.08.03) y los km y el
   número de vehículos por tipo. Con eso se separan los recolectores del resto.

## 6. Considerado y no incluido

| Factor | Por qué no se incluye | Fuente |
|---|---|---|
| Lavado del camión | Sin partida propia en el presupuesto de la EMAC. El único dato encontrado es de unos 120 L de agua por camión al día: centavos por ruta. Sería un costo por día, no por km: no cambiaría las rutas | [4], [9] |
| Llantas aparte | Sin partida propia: si se compran como repuestos, ya están en 73.08.13. Sumarlas aparte las contaría dos veces | [4] |
| Lubricantes | La partida 73.08.03 (76,070.10 USD en 2024) junta combustibles y lubricantes, y el diésel ya está en el modelo por galón | [4] |
| Mantenimiento por hora (ralentí, compactador) | En recolectores medidos un año, el mantenimiento fue de 0.519 USD/mi o 5.95 USD por hora de motor (dólares de 1999); a la velocidad media de nuestras rutas (11.8 km/h) parte del costo depende de las horas. Exige cambiar la función de costo de todos los grupos: queda para otra iteración | [8] |
| Depreciación o compra del camión | No es mantenimiento | — |

## Fuentes

1. ATRI, *An Analysis of the Operational Costs of Trucking: 2026 Update*, julio de
   2026 (datos de 2025): reparación y mantenimiento 0.215 USD/mi, llantas 0.050 USD/mi,
   compra o arrendamiento de camión y remolque 0.404 USD/mi.
   <https://truckingresearch.org/wp-content/uploads/2026/07/ATRI-Operational-Costs-of-Trucking-07-2026.pdf>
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
8. K. Chandler, P. Norton y N. Clark, *Waste Management's LNG Truck Fleet: Final
   Results*, NREL, 2001, tabla A-1 (recolectores diésel de control).
   <https://www.nrel.gov/docs/fy01osti/29073.pdf>
9. F. Ruiz Fallas, "Diseño de una planta de lavado de vehículos recolectores",
   *Ingeniería*, Universidad de Costa Rica, 17(1), 2007, 17–26.
   <https://www.redalyc.org/pdf/441/44170519001.pdf>
