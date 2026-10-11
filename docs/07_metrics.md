# Paso 7a — `metrics.py`

## Qué hace
Funciones de auditoría y reporte en consola: desglose de kilometraje
(recolección vs. traslado), viajes al relleno por camión, consumo de combustible,
costos, cobertura de clientes.

## Diferencias respecto al original
**Ninguna en lógica.** Se migró el archivo completo tal cual, solo se corrigió el
import (`from src.config import CONFIG, safe_hours_mins`). Se revisó línea por línea
desde el archivo original antes de copiar (incluida la sección que se había
truncado en una vista anterior), para evitar repetir el error de `compactacion.py` v1.

## Confirmación útil para el informe
Ninguna función de este archivo lee `speed_kph`/`travel_time` de las aristas --
todas recalculan su propia velocidad por umbral de distancia (`<=0.25 km` =
velocidad de recolección, igual que `operators_genetic.py`). Esto confirma que la
decisión de no migrar el recálculo de atributos de arista de la Celda 1 (ver
docs/05_vrp_problem.md, sección "Pendiente") fue correcta -- no quedó ningún cabo
suelto.

## Confirma el hallazgo H12 del informe (no se corrige aquí)
`calculate_detailed_route_metrics`, `detailed_audit`, `detailed_trip_audit` y
`print_detailed_trips_table` reimplementan, cada una por separado, casi la misma
simulación física (velocidades, tiempos de parada, viajes al relleno). Es deuda
técnica real -- queda documentada como mejora pendiente, no se toca en esta
migración (acordado con el equipo: primero migrar todo, mejorar después).

## Entradas / Salidas
Todas las funciones reciben `(vrp, routes)` -- misma interfaz de `VRPSystem` que el
resto del proyecto ya migrado. `calculate_detailed_route_metrics` es la única que
retorna datos estructurados (un diccionario); el resto solo imprime en consola.

## Checkpoint sugerido
Con las rutas obtenidas del mini-GA (`tests/test_mini_ga.py`), correr
`print_detailed_solution_analysis(vrp, best_routes)` y confirmar que el reporte se
imprime sin errores y los números (km, combustible, costos) tienen sentido de orden
de magnitud frente a los ~3,302 km de distancia real que ya vimos en el diagnóstico
de fitness.
