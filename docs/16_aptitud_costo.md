# Fase 2 — D.3: aptitud en costo (`src/costos.py`)

Atiende el hallazgo **H4** del informe integrado ("la aptitud no mide el objetivo")
y la decisión de la reunión del 12 de octubre: priorizar el **costo** con cobertura
de toda la zona urbana y, en consecuencia, las **emisiones**.

Pruebas sin conexión: `python -X utf8 tests\test_aptitud_costo.py` (21 pruebas).
Experimento comparativo: `python -X utf8 tests\comparar_aptitud_sintetico.py`.
La versión anterior a este cambio es el commit `5423f8a`.

## 1. Qué estaba mal

La aptitud heredada era

```
F = km + 5,000 × eventos de deadheading + 2,000 × (camiones − 1)
```

Las penalizaciones no derivan de ningún costo real y dominan la aptitud. En la
corrida del programa corregido (16 oct) aún pesaban ~84 %: para quitar ~160
eventos, el algoritmo agregó 8 camiones y ~2,660 km, y varios camiones salieron
casi vacíos. Con la aptitud heredada eso es una mejora (8 camiones "cuestan"
16,000 puntos y 160 eventos, 800,000); en la operación real son 8 tripulaciones y
2,660 km de diésel más para nada.

## 2. Aptitud nueva

```
costo (USD) = (combustible + mantenimiento) × km  +  tripulación × camiones
            + 10⁷ × máx(0, camiones − 28)
```

- **km**: la misma simulación de siempre (incluye viajes al relleno y el regreso
  de cada camión al garaje, corrección 5).
- **camiones**: cada "camión" de la evaluación es una jornada de 8 h con su
  tripulación.
- La penalización por exceso de flota se conserva: domina cualquier costo real
  (una solución cuesta del orden de 10⁴ USD), así que el algoritmo prefiere
  siempre una solución dentro de las 28 unidades.
- **Emisiones**: `kg CO2 = km × 10.21 / 4.5`. Son proporcionales al diésel, así
  que minimizar el costo de combustible ya las minimiza. Se reportan siempre y se
  pueden ponderar aparte con `CO2_PRICE_USD_PER_KG` (0 por defecto).

### 2.1 Parámetros y fuentes (`src/config.py`)

| Parámetro | Valor | Fuente | Confianza |
|---|---|---|---|
| Precio del diésel | 3.113 USD/gal | Diésel Premium automotor, precio de la ARCH del 12 oct al 11 nov de 2026 [1]. Antes: 2.99 (heredado) | Alta; cambia cada mes |
| Rendimiento | 4.5 km/gal (2.8 mi/gal) | Heredado | **Media**: recolectores medidos en EE. UU. rinden 1.9–2.4 mi/gal (3.1–3.9 km/gal) [2]; por confirmar con la EMAC |
| Mantenimiento + llantas | 0.282 USD/km | ATRI 2025: 0.404 USD/mi reparación y mantenimiento + 0.050 USD/mi llantas [3] | **Baja**: camiones pesados de larga distancia en EE. UU.; un recolector frena y arranca más, y la mano de obra en Ecuador es más barata |
| Emisiones | 10.21 kg CO2/gal | EPA, *Emission Factors for Greenhouse Gas Inventories* (2022), tabla 2, diésel [4] | Alta |
| Salarios | 665 (recolector), 801 (conductor) USD/mes | Heredados, sin fuente | **Media**: por confirmar con la EMAC |
| Tripulación | 3 recolectores + 1 conductor | Heredado | Media |
| Cargas de ley | 12.15 % aporte patronal + 1/12 fondos de reserva + 1/12 décimo tercero + 1/24 vacaciones = 32.98 % | Código del Trabajo e IESS [5] | Alta para el esquema; el aporte puede variar por régimen |
| Décimo cuarto | 1 SBU al año = 482/12 USD/mes por trabajador | SBU 2026: 482 USD [6] | Alta |
| Jornadas por mes | 5 × 52 / 12 = 21.67 | Semana de 40 h | Alta |

Valores resultantes (calculados por `src/costos.py` y verificados a mano en la
prueba):

| | Valor |
|---|---|
| Combustible | 0.692 USD/km |
| Combustible + mantenimiento | **0.974 USD/km** |
| Costo mensual de un recolector / conductor | 924.50 / 1,105.37 USD |
| Tripulación por jornada | **179.03 USD** |
| Emisiones | 2.269 kg CO2/km |

**Qué significa la relación.** Un camión adicional cuesta lo mismo que ~184 km.
Con la aptitud heredada, un camión "costaba" 2,000 km y un evento 5,000 km: el
algoritmo cambiaba un camión por menos de un evento evitado.

### 2.2 Deadheading: deja de penalizarse

Un evento de deadheading es pasar por delante de un cliente aún no visitado. En
la operación real el camión recoge al pasar (lo hace la reparación, que se
mantiene), y pasar por una calle sin recoger no cuesta nada por sí mismo: si eso
obliga a volver después, el recorrido extra ya se paga en km. Por eso la
penalización por evento vale 0 en el modo costo (`PENALTY_DEADHEADING_USD`). Los
eventos se siguen contando y reportando.

Es una decisión de modelo, coherente con el informe (sección 3.3, H4: "el
deadheading se castiga como error cuando en la operación real el camión recoge
los puntos por los que pasa"). Si el equipo quiere conservar una presión contra
el deadheading, se asigna un valor en USD a `PENALTY_DEADHEADING_USD`.

### 2.3 Modo heredado

`CONFIG['APTITUD'] = 'heredada'` (o `main.py --aptitud heredada`) reproduce la
aptitud anterior, para la comparación del punto 4. Se verificó que da
**exactamente** el mismo valor que el código anterior en 6 cromosomas de
referencia (Clarke & Wright, vecino más cercano y aleatorio, con y sin reparar),
guardados en `tests/datos/aptitud_heredada_referencia.json`.

## 3. Cambios en el código

| Archivo | Cambio |
|---|---|
| `src/costos.py` (nuevo) | Fórmulas de costo por km, tripulación por jornada, emisiones, `desglose()`, `aptitud()` e `imprimir_desglose()`. Un solo lugar para las fórmulas que usan la evaluación, el reporte y las pruebas. |
| `src/config.py` | `APTITUD`, `PENALTY_DEADHEADING_USD`, `FUEL_PRICE_PER_GALLON` actualizado, `CO2_KG_PER_GALLON`, `CO2_PRICE_USD_PER_KG`, `MAINTENANCE_USD_PER_KM`, cargas de ley, `SBU_USD`, `WORKDAYS_PER_MONTH`. Se retiró `COST_PER_KM`, que no se usaba. |
| `src/operators_genetic.py` | `evaluate_chromosome` mide por separado km, eventos y camiones, y calcula la aptitud con `costos.aptitud()`. La decodificación no cambia. Con `con_desglose=True` devuelve también `{'km', 'eventos', 'camiones'}`. |
| `main.py` | `--aptitud {costo,heredada}`; el registro por generación muestra aptitud, camiones, km y eventos; al final se imprime el desglose de costos (en ambos modos); el punto de control guarda el modo y el desglose. |
| `tests/test_correcciones_ga.py`, `test_reparacion_grafo_real.py`, `test_confirmar_repair.py` | Fijan `APTITUD = 'heredada'`: validan la fase 1 o descomponen la fórmula heredada. |
| `tests/test_aptitud_costo.py` (nuevo) | 21 pruebas (sección 4). |
| `tests/comparar_aptitud_sintetico.py` (nuevo) | Experimento de la sección 5. |

`metrics.py` y `exporters.py` usan `FUEL_PRICE_PER_GALLON`, así que sus reportes de
combustible pasan a usar el precio actualizado. Su simulación sigue duplicada
(H12, Bloque I).

### Pseudocódigo (actualiza el algoritmo 1 del informe)

La decodificación (líneas 2–14) no cambia; cambia solo la línea 15:

```
15:  si APTITUD = costo:
         F ← (c_comb + c_mant) · D + c_trip · C
     si no:
         F ← D + α · E + β · (C − 1)
     F ← F + γ · máx(0, C − C_máx)
     devolver F
```

con `c_comb = precio_diésel / rendimiento`, `c_mant` el mantenimiento por km y
`c_trip = (3 · costo_recolector + costo_conductor) / jornadas_por_mes`, donde
`costo_trabajador = salario · (1 + cargas) + SBU / 12`.

## 4. Validación (`tests/test_aptitud_costo.py`, 21/21)

1. **Parámetros**: combustible, combustible + mantenimiento, tripulación por
   jornada y emisiones por km coinciden con el cálculo a mano.
2. **Modo heredado idéntico** al código anterior en los 6 cromosomas de referencia
   (misma aptitud y mismos camiones).
3. **Modo costo = fórmula exacta** en 3 soluciones (Clarke & Wright, vecino más
   cercano y aleatoria, reparadas), y no cambia si se modifican las penalizaciones
   heredadas.
4. Los km del desglose son el recorrido completo de cada camión; cada camión sobre
   la flota suma 10⁷; la penalización opcional por deadheading suma lo que debe; un
   modo desconocido se rechaza.

Las pruebas de la fase 1 (`test_correcciones_ga.py`) siguen en 10/10.

## 5. Resultados en el grafo sintético

`tests/comparar_aptitud_sintetico.py`: 3,219 clientes, 217 t, población 12, 40
generaciones. Las dos corridas parten de la **misma población inicial** y la misma
semilla; solo cambia la aptitud con la que se seleccionan los individuos. Al final
las dos mejores soluciones se miden con el mismo criterio (costo en USD).

| Semilla | Aptitud | Costo final (USD) | Km | Camiones | Eventos | Cambio del costo en la corrida |
|---|---|---|---|---|---|---|
| 42 | heredada | 6,857.8 | 3,916.7 | 17 | 12 | +4.9 % |
| 42 | **costo** | **4,217.7** | **2,124.9** | **12** | 224 | −14.8 % |
| 1 | heredada | 6,637.7 | 3,690.7 | 17 | 13 | +34.0 % |
| 1 | **costo** | **4,523.8** | **2,255.4** | **13** | 121 | −5.2 % |
| 7 | heredada | 6,857.4 | 3,916.3 | 17 | 10 | −0.4 % |
| 7 | **costo** | **4,532.9** | **2,264.7** | **13** | 211 | −8.5 % |

Observaciones:

- **La solución final es 32–38 % más barata** con la aptitud en costo, con 39–46 %
  menos km y 4–5 camiones menos, en las tres semillas.
- **Con la aptitud heredada el costo real sube o se estanca** mientras la aptitud
  "mejora": en la semilla 1, el costo sube 34 % durante la corrida. Es el mismo
  comportamiento que el informe documentó sobre el grafo real (la distancia subió
  8.5 % mientras la aptitud bajaba 9 %).
- **El caso de la generación 0 (semilla 42) lo muestra directamente.** En la misma
  población inicial, la aptitud heredada elige como mejor una solución de 3,773 km
  y 16 camiones (138 eventos), y descarta la de Clarke & Wright reparada, de
  2,512 km y 14 camiones (163 eventos), que cuesta 24 % menos: 25 eventos pesan
  125,000 puntos, más que 1,261 km y 2 camiones.
- **Los eventos de deadheading suben** con la aptitud en costo (de ~140 a 120–220),
  porque ya no se penalizan. Es lo esperado (sección 2.2): no tienen costo propio,
  la cobertura sigue siendo completa y el recorrido extra que provoquen ya está en
  los km.

Es un grafo sintético en cuadrícula y una corrida corta; la magnitud en el grafo
común puede ser distinta. Falta repetirlo con `main.py --aptitud costo` y
`--aptitud heredada` sobre la instancia real.

## 5b. Resultados en el grafo común (25 oct)

Corridas del equipo: `main.py --population 20 --generations 30` (semilla 42),
demanda por población (318.38 t), 4,511 clientes, capacidad 12 t. El costo y el CO2
se calcularon con los km y camiones de la tabla de viajes del reporte. La corrida
del 16 de octubre usa los mismos parámetros y datos, con el programa anterior a la
fase 2 (`CORRECCIONES_PUNTO3.md`).
Las dos corridas del 25 de octubre se hicieron con la versión de D.3 (commit
`7566e58`), **anterior al split**: ambas usan la decodificación heredada. Por eso
aíslan exactamente el efecto de la aptitud.

| Corrida | Aptitud | Decodificación | Camiones | Viajes | Km | CO2 (t) | Costo (USD) |
|---|---|---|---|---|---|---|---|
| 16 oct (programa corregido, antes de la fase 2) | heredada | heredada | 26 | — | 6,452.7 | 14.6 | 10,939 |
| 25 oct, `--aptitud heredada` | heredada | heredada | 26 | 38 | 6,411.1 | 14.5 | 10,898 |
| **25 oct, aptitud en costo** | **costo** | **heredada** | **17** | **30** | **3,320.8** | **7.5** | **6,278** |

**Efecto de la aptitud en costo** (las dos corridas del 25 de octubre; solo
cambia la aptitud, ambas con la decodificación heredada):

- **Costo −42 %** (10,898 → 6,278 USD), **km −48 %** (6,411 → 3,321), **9 camiones
  menos** (26 → 17, dentro de la flota de 28), emisiones −48 % (14.5 → 7.5 t CO2).
- **Lo que hacía mal la aptitud heredada se ve en los camiones.** Con ella, 17 de
  26 camiones hacen un solo viaje con 5.9 t en promedio (la mitad de la capacidad)
  y recorren 254 km en ese viaje. Con la aptitud en costo, 7 de 17 camiones hacen
  un solo viaje y llevan 10.5 t en promedio. La aptitud heredada agregaba camiones
  casi vacíos para evitar eventos de deadheading.
- Los km por tonelada recolectada bajan de 20.1 a 10.4.

Se confirma en la instancia real lo observado en el grafo sintético, con un efecto
mayor (−42 % frente a −32 a −38 %).

**Lo que queda por mejorar**, visible en la misma tabla: los 10 camiones con dos o
tres viajes recorren 75 km por viaje, pero los 7 de un solo viaje recorren 183 km
para recoger una carga parecida. Son los camiones del final del cromosoma, donde los
clientes quedan dispersos por la ciudad. Es un problema de orden, no de corte:
corresponde a D.4 (operadores más efectivos y orden inicial espacialmente
coherente) y a corridas más largas (30 generaciones es una corrida de prueba).

## 6. Limitaciones y pendientes

- **Mantenimiento y rendimiento** son los parámetros menos confiables (sección
  2.1). Conviene un análisis de sensibilidad o el dato de la EMAC.
- **Costo fijo del vehículo** (depreciación, seguro) no se incluye: el profesor
  pidió combustible, tripulación y mantenimiento. Si se agrega, va como costo por
  camión usado, junto a la tripulación.
- **Horas extra**: la jornada sigue siendo un límite duro de 8 h; no se modela
  pagar horas extra a cambio de usar menos camiones.
- **La decodificación no cambia**: el cromosoma se sigue cortando en camiones con
  la regla heredada (llenar mientras quepa). Con la aptitud en costo, el siguiente
  paso natural es la partición óptima (*split*, D.5), que corta el cromosoma
  minimizando justamente este costo.
- ~~Falta correrlo sobre el grafo común~~: hecho el 25 de octubre (sección 5b).

## Fuentes

1. El Comercio, "Precio de los combustibles baja en Ecuador desde el 12 de octubre
   de 2026" (precios de la ARCH).
2. K. Simpson, "Ideal Idle Idea", *Waste360*, 2006 (recolectores de Abilene, Texas:
   1.9 mi/gal sin y 2.4 mi/gal con sistema de ralentí en marcha).
3. ATRI, *An Analysis of the Operational Costs of Trucking: 2026 Update* (datos de
   2025), reportado por Transport Topics.
4. U.S. EPA, *Emission Factors for Greenhouse Gas Inventories*, 1 de abril de 2022.
5. Código del Trabajo del Ecuador e IESS: aporte patronal (11.15 % IESS + 0.5 % IECE
   + 0.5 % SECAP), fondos de reserva, décimo tercero, décimo cuarto y vacaciones.
6. El Universo, "Salario básico unificado 2026": 482 USD.
