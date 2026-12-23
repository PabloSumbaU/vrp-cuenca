# Función de aptitud en costo (`src/costos.py`)

La aptitud por defecto (`CONFIG['APTITUD'] = 'costo'`) es el costo de la operación
en dólares. Las fórmulas están solo en `src/costos.py`, y las usan la evaluación,
el split, los reportes y las pruebas. Los parámetros están en `src/config.py`.

## 1. Fórmula

```
costo (USD) = (combustible + mantenimiento + carbono) por km × km
            + tripulación por jornada × camiones
            + 10⁷ × máx(0, camiones − MAX_TRUCKS)
```

- **km:** el recorrido completo de cada camión: garaje, clientes, descargas, viaje
  final al relleno y regreso al garaje.
- **camiones:** cada camión es una ruta: una tripulación en un turno de 8 h.
- **Exceso de flota:** cada camión por encima de 28 suma 10⁷
  (`PENALTY_FLEET_EXCESS`). Como una solución cuesta del orden de 10⁴ USD, el
  algoritmo siempre prefiere una solución dentro de la flota.
- **Emisiones:** son proporcionales al diésel, así que minimizar el combustible ya
  las minimiza. Se reportan siempre, y se pueden ponderar con
  `CO2_PRICE_USD_PER_KG`, que vale 0 por defecto.

## 2. Parámetros y fuentes

| Parámetro (`config.py`) | Valor | Fuente | Confianza |
|---|---|---|---|
| `FUEL_PRICE_PER_GALLON` | 3.019 USD/gal | Precio de la ARCH vigente del 12 de diciembre de 2026 al 11 de enero de 2027 [1] | Alta, pero cambia cada mes (sección 5) |
| `KM_PER_GALLON` | 2.5 km/gal | Chofer de la EMAC: 35–60 gal/día para 95–120 km/día ([parametros.md](parametros.md)) | Media: recolectores medidos en EE. UU. rinden 3.1–3.9 km/gal [2] |
| `MAINTENANCE_USD_PER_KM` | 0.967 USD/km | EMAC 2024: mantenimiento y reparación de vehículos + repuestos (1,320,414.19 USD/año) ÷ km de recolección (4,377 km/día × 312 días) [3] ([propuesta_mantenimiento.md](propuesta_mantenimiento.md)) | Media: presupuesto de toda la flota, no solo de los recolectores |
| `CO2_KG_PER_GALLON` | 10.21 kg CO2/gal | EPA, *Emission Factors for Greenhouse Gas Inventories*, diésel [4] | Alta |
| `CO_KG_PER_GALLON` | 0.0196 kg CO/gal | EMEP/EEA 2023, 1.A.3.b, Tier 1, tabla 3-5: camiones pesados diésel, 6.10 g/kg de diésel (rango 2.79–13.80) [8]. kg de diésel por galón = 10.21 ÷ 3.180 kg CO2/kg (tabla 3-12) = 3.21. Solo se reporta | Baja: depende del motor y de su mantenimiento |
| `SALARY_COLLECTOR`, `SALARY_DRIVER` | 482 y 722.44 USD/mes | Salario básico unificado 2026; mínimo sectorial de chofer de camión pesado C1 ([parametros.md](parametros.md)) | Media: son pisos legales |
| `NUM_COLLECTORS_PER_TRUCK`, `NUM_DRIVERS_PER_TRUCK` | 4 + 1 | Chofer de la EMAC ([parametros.md](parametros.md)) | Media |
| `EMPLOYER_CHARGES_FRACTION` | 32.98 % | Aporte patronal 12.15 % (IESS 11.15 + IECE 0.5 + SECAP 0.5) + fondos de reserva 1/12 + décimo tercero 1/12 + vacaciones 1/24 [5] | Alta para el esquema |
| `SBU_USD` | 482 USD | Décimo cuarto: un SBU al año por trabajador (SBU 2026) [6] | Alta |
| `WORKDAYS_PER_MONTH` | 21.67 | 5 jornadas por semana × 52 ÷ 12 | Alta |

Valores derivados (los comprueba `tests/test_costos.py`):

| Fórmula (`costos.py`) | Valor |
|---|---|
| Combustible: `costo_combustible_km()` = precio ÷ rendimiento | 1.208 USD/km |
| Combustible + mantenimiento: `costo_variable_km()` | **2.175 USD/km** |
| Costo mensual de un trabajador = salario × (1 + cargas) + SBU/12: recolector / conductor | 681.15 / 1,000.89 USD |
| Tripulación: `costo_tripulacion_jornada()` = (4 × recolector + conductor) ÷ jornadas por mes | **171.95 USD** |
| Emisiones: `emisiones_kg_km()` | 4.084 kg CO2/km |

**Qué significa:**
- Un camión adicional cuesta lo mismo que ~79 km (antes, con 1.507 USD/km, ~114 km).
- La aptitud del código heredado medía km más penalizaciones: un camión "costaba"
  2,000 km y un evento de deadheading 5,000 km. El algoritmo cambiaba un camión por
  menos de un evento evitado, y agregaba camiones casi vacíos
  ([04_algoritmo.md](04_algoritmo.md), sección 9).

## 3. Deadheading: no tiene costo propio

- En la operación real, el camión recoge al pasar, y eso lo modela la reparación.
- Pasar por una calle sin recoger no cuesta nada por sí mismo. Si obliga a volver
  después, el recorrido extra ya se paga en km.
- Los eventos se cuentan para la mejor solución y se reportan, pero no entran en la
  aptitud.

## 4. Uso en el resto del programa

- **`aptitud(km, camiones)`:** el costo más la penalización por exceso de flota. La
  usa `evaluate_chromosome`.
- **`desglose(km, camiones, eventos)`:** devuelve km, camiones, eventos (solo
  informativos), galones, kg de CO2 y el costo de cada componente en USD. `main.py` lo guarda en el JSON
  de la solución y lo imprime con `imprimir_desglose`.
- **`split.pesos_aptitud()`:** toma de aquí el costo por km y por camión, para que
  el split minimice lo mismo que se evalúa.
- **Reportes:**
  - `metrics.py` y `exporters.py` leen `FUEL_PRICE_PER_GALLON` directamente para
    sus columnas de combustible.
  - `reporte_rutas.py` usa `desglose()`. Si los parámetros cambiaron después de la
    corrida, avisa que el costo guardado no coincide.

**Precio del diésel:** cambia cada mes. Hay que revisar `FUEL_PRICE_PER_GALLON`
antes de cada corrida que se vaya a presentar. El precio anterior (3.113 USD/gal,
del 12 de octubre al 11 de noviembre de 2026 [7]) daba 0.974 USD/km; las cifras de
[04_algoritmo.md](04_algoritmo.md), sección 9, se calcularon con él.

## 5. Limitaciones

- El mantenimiento y el rendimiento son los parámetros menos confiables (sección
  2). El mantenimiento sale del presupuesto de toda la flota de la EMAC, no solo de
  los recolectores ([propuesta_mantenimiento.md](propuesta_mantenimiento.md));
  `verificar_operacion.py` recalcula el costo de la semana con otros valores.
- **No incluye el costo fijo del vehículo** (depreciación, seguro). Si se agrega,
  va como costo por camión usado, junto a la tripulación.
- **No hay horas extra:** la jornada efectiva (6.8 h de un turno de 8 h) es un límite duro. No se modela pagar
  horas extra a cambio de usar menos camiones.

## Fuentes

1. Primicias, *Precios de las gasolinas extra, ecopaís y diésel premium desde el 12 de
   diciembre de 2026* (comunicado de la ARCH): diésel premium a 3.019 USD/gal hasta el
   11 de enero de 2027.
   <https://www.primicias.ec/economia/precio-gasolina-extra-ecopais-diesel-diciembre2026-enero2027-ecuador-139276/>
2. K. Simpson, "Ideal Idle Idea", *Waste360*, 2006 (recolectores de Abilene, Texas:
   1.9 mi/gal sin y 2.4 mi/gal con sistema de ralentí).
3. EMAC EP, *Informe ejecutivo, proforma presupuestaria 2024* y *Rendición de cuentas
   2024* ([propuesta_mantenimiento.md](propuesta_mantenimiento.md), fuentes 4 y 6).
4. U.S. EPA, *Emission Factors for Greenhouse Gas Inventories*, 1 de abril de 2022,
   tabla 2.
5. Código del Trabajo del Ecuador e IESS: aporte patronal, fondos de reserva,
   décimo tercero, décimo cuarto y vacaciones.
6. El Universo, "Salario básico unificado 2026": 482 USD.
7. El Comercio, "Precio de los combustibles baja en Ecuador desde el 12 de octubre
   de 2026" (precios de la ARCH).
8. EEA (2024). *EMEP/EEA air pollutant emission inventory guidebook 2023*, cap.
   1.A.3.b.i–iv (transporte por carretera), tablas 3-5 y 3-12.
   <https://www.eea.europa.eu/publications/emep-eea-guidebook-2023/part-b-sectoral-guidance-chapters/1-energy/1-a-combustion/1-a-3-b-i>
