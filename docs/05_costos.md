# Función de aptitud en costo (`src/costos.py`)

La aptitud por defecto (`CONFIG['APTITUD'] = 'costo'`) es el costo de la operación
en dólares. Las fórmulas están solo en `src/costos.py`, y las usan la evaluación,
el split, los reportes y las pruebas. Los parámetros están en `src/config.py`.

## 1. Fórmula

```
costo (USD) = (combustible + mantenimiento + carbono) por km × km
            + tripulación por jornada × camiones
            + penalización por deadheading × eventos                (0 por defecto)
            + 10⁷ × máx(0, camiones − MAX_TRUCKS)
```

- **km:** el recorrido completo de cada camión: garaje, clientes, descargas, viaje
  final al relleno y regreso al garaje.
- **camiones:** cada camión es una jornada de 8 h con su tripulación.
- **Exceso de flota:** cada camión por encima de 28 suma 10⁷
  (`PENALTY_FLEET_EXCESS`). Como una solución cuesta del orden de 10⁴ USD, el
  algoritmo siempre prefiere una solución dentro de la flota.
- **Emisiones:** son proporcionales al diésel, así que minimizar el combustible ya
  las minimiza. Se reportan siempre, y se pueden ponderar con
  `CO2_PRICE_USD_PER_KG`, que vale 0 por defecto.

## 2. Parámetros y fuentes

| Parámetro (`config.py`) | Valor | Fuente | Confianza |
|---|---|---|---|
| `FUEL_PRICE_PER_GALLON` | 3.113 USD/gal | Diésel Premium automotor, precio de la ARCH vigente del 12 de octubre al 11 de noviembre de 2026 [1] | Alta, pero cambia cada mes (sección 5) |
| `KM_PER_GALLON` | 4.5 km/gal (2.8 mi/gal) | Heredado | Media: recolectores medidos en EE. UU. rinden 3.1–3.9 km/gal [2] |
| `MAINTENANCE_USD_PER_KM` | 0.282 USD/km | ATRI: 0.404 USD/mi de reparación y mantenimiento + 0.050 USD/mi de llantas [3] | Baja: son camiones pesados de larga distancia en EE. UU. |
| `CO2_KG_PER_GALLON` | 10.21 kg CO2/gal | EPA, *Emission Factors for Greenhouse Gas Inventories*, diésel [4] | Alta |
| `SALARY_COLLECTOR`, `SALARY_DRIVER` | 665 y 801 USD/mes | Heredados, sin fuente | Media |
| `NUM_COLLECTORS_PER_TRUCK`, `NUM_DRIVERS_PER_TRUCK` | 3 + 1 | Heredado | Media |
| `EMPLOYER_CHARGES_FRACTION` | 32.98 % | Aporte patronal 12.15 % (IESS 11.15 + IECE 0.5 + SECAP 0.5) + fondos de reserva 1/12 + décimo tercero 1/12 + vacaciones 1/24 [5] | Alta para el esquema |
| `SBU_USD` | 482 USD | Décimo cuarto: un SBU al año por trabajador (SBU 2026) [6] | Alta |
| `WORKDAYS_PER_MONTH` | 21.67 | 5 jornadas por semana × 52 ÷ 12 | Alta |

Valores derivados (los comprueba `tests/test_aptitud_costo.py`):

| Fórmula (`costos.py`) | Valor |
|---|---|
| Combustible: `costo_combustible_km()` = precio ÷ rendimiento | 0.692 USD/km |
| Combustible + mantenimiento: `costo_variable_km()` | **0.974 USD/km** |
| Costo mensual de un trabajador = salario × (1 + cargas) + SBU/12: recolector / conductor | 924.50 / 1,105.37 USD |
| Tripulación: `costo_tripulacion_jornada()` = (3 × recolector + conductor) ÷ jornadas por mes | **179.03 USD** |
| Emisiones: `emisiones_kg_km()` | 2.269 kg CO2/km |

**Qué significa:**
- Un camión adicional cuesta lo mismo que ~184 km.
- Con la aptitud heredada, un camión "costaba" 2,000 km y un evento de deadheading
  5,000 km. El algoritmo cambiaba un camión por menos de un evento evitado, y
  agregaba camiones casi vacíos ([04_algoritmo.md](04_algoritmo.md), sección 9).

## 3. Deadheading: no se penaliza

`PENALTY_DEADHEADING_USD` vale 0 por defecto:
- En la operación real, el camión recoge al pasar, y eso lo modela la reparación.
- Pasar por una calle sin recoger no cuesta nada por sí mismo. Si obliga a volver
  después, el recorrido extra ya se paga en km.
- Los eventos se siguen contando para la mejor solución y se reportan.
- Si se quiere una presión contra el deadheading, se le asigna un valor en USD.
  Atención: el split no lo tiene en cuenta al elegir los cortes
  ([08_pendientes.md](08_pendientes.md)).

## 4. Modo heredado (`--aptitud heredada`)

```
aptitud = km + 5,000 × eventos + 2,000 × (camiones − 1) + 10⁷ × máx(0, camiones − 28)
```

- Las penalizaciones están en `PENALTY_DEADHEADING` y `PENALTY_TRUCK`.
- Reproduce **exactamente** la aptitud del código heredado: lo comprueba
  `tests/test_aptitud_costo.py` con 6 cromosomas de referencia guardados en
  `tests/datos/aptitud_heredada_referencia.json`.
- Sirve para comparar con el programa anterior. El costo en USD se imprime en
  ambos modos, así que dos corridas siempre se pueden comparar con el mismo
  criterio.

## 5. Uso en el resto del programa

- **`desglose(km, camiones, eventos)`:** devuelve km, camiones, eventos, galones,
  kg de CO2 y el costo de cada componente en USD. `main.py` lo guarda en el JSON
  de la solución y lo imprime con `imprimir_desglose`.
- **`split.pesos_aptitud()`:** toma de aquí el costo por km y por camión, para que
  el split minimice lo mismo que se evalúa.
- **Reportes:**
  - `metrics.py` y `exporters.py` leen `FUEL_PRICE_PER_GALLON` directamente para
    sus columnas de combustible.
  - `reporte_rutas.py` usa `desglose()`. Si los parámetros cambiaron después de la
    corrida, avisa que el costo guardado no coincide.

**Precio del diésel por actualizar:**
- Desde el 12 de noviembre de 2026, el diésel cuesta **3.063 USD/gal** [7]. Con ese
  precio, el costo por km baja a 0.963 USD/km.
- `config.py` todavía tiene 3.113. El reporte HTML ya muestra un aviso.
- El precio cambia cada mes: hay que revisarlo antes de cada corrida que se vaya a
  presentar.

## 6. Limitaciones

- El mantenimiento y el rendimiento son los parámetros menos confiables (sección
  2). Conviene un análisis de sensibilidad o el dato de la EMAC.
- **No incluye el costo fijo del vehículo** (depreciación, seguro). Si se agrega,
  va como costo por camión usado, junto a la tripulación.
- **No hay horas extra:** la jornada es un límite duro de 8 h. No se modela pagar
  horas extra a cambio de usar menos camiones.

## Fuentes

1. El Comercio, "Precio de los combustibles baja en Ecuador desde el 12 de octubre
   de 2026" (precios de la ARCH).
2. K. Simpson, "Ideal Idle Idea", *Waste360*, 2006 (recolectores de Abilene, Texas:
   1.9 mi/gal sin y 2.4 mi/gal con sistema de ralentí).
3. ATRI, *An Analysis of the Operational Costs of Trucking: 2026 Update* (datos de
   2025), reportado por Transport Topics.
4. U.S. EPA, *Emission Factors for Greenhouse Gas Inventories*, 1 de abril de 2022,
   tabla 2.
5. Código del Trabajo del Ecuador e IESS: aporte patronal, fondos de reserva,
   décimo tercero, décimo cuarto y vacaciones.
6. El Universo, "Salario básico unificado 2026": 482 USD.
7. El Universo (2026). Decreto 531: precio del diésel del 12 de noviembre al 11 de
   diciembre de 2026.
