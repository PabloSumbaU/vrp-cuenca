# Correcciones del algoritmo genético — fase 1

**Entregado** como correcciones 4 a 7 del informe integrado (26 oct): H1 →
corrección 4, H3 → 5, H6 → 6, H13 → 7. El pseudocódigo está en la sección 5 del
informe.

Atiende los hallazgos H1, H3, H6 y H13 del informe de observaciones. Pruebas sin
conexión: `python tests\test_correcciones_ga.py` (10 pruebas). Comparación con el
grafo común: `python -X utf8 tests\test_reparacion_grafo_real.py`.

La versión anterior a estas correcciones es el commit `0da275f` (la usada en la
corrida base del 15 de octubre). La reparación heredada se conserva sin cambios
como `repair_chromosome_heredado`, solo para comparar.

## H1 — Reparación con reloj y carga por camión

**Defecto.** `repair_chromosome` simulaba todo el cromosoma con un único reloj que
nunca se reiniciaba al empezar un camión nuevo. Pasadas las primeras 8 horas
acumuladas, rechazaba todas las inserciones.

**Corrección.** Para cada cliente del cromosoma, la reparación decide primero, con
las mismas reglas que la evaluación, de dónde sale el camión:
1. si el cliente cabe en el camión actual (capacidad y jornada), desde el último
   cliente;
2. si no cabe por capacidad pero hay tiempo para descargar y volver, desde el
   relleno;
3. si no, desde el garaje, con un camión nuevo: reloj y carga en 0.

Después recorre el camino desde ese punto y recoge los clientes pendientes que
caben en la carga y la jornada **de ese camión**. Así la reparación y la evaluación
parten el cromosoma en camiones de la misma forma.

**Resultado en el grafo sintético** (Clarke & Wright): eventos de deadheading
4,766 con la reparación heredada frente a **163 con la corregida (−97 %)**. Con
una solución aleatoria: 41,188 frente a 469 (−99 %).

**Resultado en el grafo común** (`tests/test_reparacion_grafo_real.py`, 16 oct):

| Solución | Reparación | Eventos | km | Camiones | Tiempo (s) |
|---|---|---|---|---|---|
| Clarke & Wright | ninguna | 5,946 | 4,163.3 | 19 | — |
| Clarke & Wright | heredada | 4,932 | 4,227.6 | 19 | 0.17 |
| Clarke & Wright | **corregida** | **341** | **3,586.9** | **17** | 0.12 |
| Aleatoria | ninguna | 87,525 | 32,079.4 | 104 | — |
| Aleatoria | heredada | 64,153 | 30,382.2 | 99 | 1.13 |
| Aleatoria | **corregida** | **345** | **10,810.2** | **39** | 0.19 |

Con Clarke & Wright, la reparación corregida reduce los eventos un 93 % frente a
la heredada, y además baja los km un 15 % y usa 2 camiones menos. Es también más
rápida. Que con la reparación heredada los km *suban* respecto a no reparar
(4,163 → 4,228) es coherente con H1: reordena solo el principio del cromosoma.

## H3 — Regreso al garaje y límite de flota

**Regreso.** Al cerrar un camión, la evaluación sumaba el viaje al relleno pero no
el regreso al garaje; solo el último camión lo sumaba. Ahora cada camión suma su
regreso. **Validación**: el kilometraje de la aptitud coincide exactamente con el
recorrido completo calculado ruta por ruta (garaje → clientes → relleno → garaje).
En el grafo sintético faltaban 130 km (5.2 % del total).

**Flota.** La evaluación abría camiones sin límite. Ahora cada camión por encima de
`MAX_TRUCKS = 28` suma `PENALTY_FLEET_EXCESS = 1e7`, un valor que domina cualquier
otro término de la aptitud. Así, el algoritmo prefiere cualquier solución dentro de
la flota frente a una que la exceda, y entre dos que la exceden, la que lo hace por
menos. Al final, `main.py` informa si la mejor solución excede la flota.

Pendiente de definir: si las 28 unidades se aplican por día o por turno. Hoy cada
"camión" de la evaluación es una jornada de 8 h.

## H6 — Parámetros en `config.py` y selección proporcional

- Pasan a `config.py`: el umbral de 0.25 km de velocidad de recolección
  (`COLLECTING_THRESHOLD_KM`), el coeficiente de 0.122 s/kg del tiempo de servicio
  (`SERVICE_SEC_PER_KG`), las penalizaciones de 5,000 y 2,000, la proporción de la
  población inicial (5 Clarke & Wright, 40 % vecino más cercano), sus factores de
  aleatoriedad y el tamaño del vecindario del cruce.
- **Élite y grupo de padres proporcionales a la población**: `ELITE_FRACTION = 10/60`
  y `PARENT_POOL_FRACTION = 30/60`. Con población 60 se reproducen exactamente los
  valores fijos heredados (10 y 30). Con población 20 pasan a 3 y 10: la élite ya no
  es la mitad de la población y la selección de padres vuelve a ejercer presión.
- **`MUTATION_PROBABILITY` se usa**. El código heredado declaraba 0.25 pero mutaba
  siempre. Se fija en 1.0 para conservar ese comportamiento y que la comparación
  con el programa anterior refleje solo las correcciones; ajustarla es parte de la
  calibración (fase 2).
- Al iniciar, el programa imprime los parámetros efectivos.

## H13 — Robustez

- **Salida en UTF-8** al inicio de `main.py`: el reporte final ya no falla al
  redirigir la salida a un archivo en Windows.
- **Puntos de control**: cada `CHECKPOINT_EVERY = 50` generaciones y al final se
  guarda la mejor solución en `resultados/mejor_solucion_seed<semilla>.json`
  (fitness, generación, camiones, rutas). Se escribe en un archivo temporal y se
  renombra, para que una interrupción no deje el archivo a medias.
- **Una sola semilla**: `--seed` fija `random` y `numpy`. El modelo de demanda nuevo
  es determinista; la demanda heredada conserva su semilla 40 para reproducirse.
- **Cobertura**: al final se verifica que todos los puntos originales queden
  cubiertos por la mejor solución.

## Lo que no cambia en esta fase

La función de aptitud sigue siendo km + penalizaciones (H4); el rediseño en
unidades de costo y la representación con partición óptima (*split*) son la fase 2.
