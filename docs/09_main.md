# Paso 8 — `main.py` (orquestador final)

> **Vigencia (26 oct).** Las secciones "Cómo usarlo" y "Tiempo" están al día con el
> programa corregido. El resto describe la migración: después, la élite y los padres
> pasaron a ser fracciones de la población (corrección 6), y se agregaron la
> demanda por población, la entrega dividida, los puntos de control, la semilla
> única, la salida UTF-8 y la verificación de cobertura (correcciones 2, 3 y 7).

## Qué hace
Ensambla todos los pasos ya migrados y probados por separado en `tests/`:
demanda → compactación → `VRPSystem` → bucle genético → cobertura → reportes →
(opcional) exportación de mapas y capas GIS. La accesibilidad es opcional.

## Diferencias respecto al original
- **Sin consola interactiva** (hallazgo H14): se reemplazó
  `request_config_from_console()` por argumentos de línea de comandos
  (`--population`, `--generations`, `--seed`, `--check-accesibilidad`, `--export`).
  *Actualización:* la accesibilidad ya no se verifica por defecto (antes había que
  saltarla con `--skip-accesibilidad`). `recorte.py` conserva solo la componente
  fuertemente conexa, así que todo cliente tiene ida y vuelta por construcción
  (0 excluidos de 10,586 con el límite oficial). Se puede pedir con `--check-accesibilidad`.
  Esto permite correr pruebas repetidas sin teclear valores cada vez, y es lo que
  usamos durante todo el desarrollo con `tests/test_mini_ga.py`.
- **`--export` es opcional y desactivado por defecto**: generar mapas HTML y capas
  GIS (`exporters.py`) reproyecta el grafo completo y puede tardar bastante en la
  zona urbana completa. Se separó del bucle principal para poder iterar rápido en
  el ajuste de población/generaciones sin pagar ese costo cada vez.
- **No se migró la "solución inicial zonal"** del original (la comparación con 5
  camiones aleatorios por franjas verticales) -- es solo una referencia cosmética
  para el reporte, no afecta el resultado optimizado. Se puede agregar después si
  hace falta para la presentación final.
- **Mismos parámetros estructurales del bucle evolutivo** que el original: elitismo
  top 10, torneo entre los 30 mejores, cruce + mutación 50/50, proporción de
  población inicial (5 CW, 40% NN, resto aleatorio).

## Cómo usarlo

```powershell
# Prueba rápida (población/generaciones chicas, sin exportar mapas)
python -X utf8 main.py --population 20 --generations 30

# Corrida real completa, con exportación de mapas al final
python -X utf8 main.py --population 60 --generations 2500 --export

# Programa del 26 de octubre (puntos de OSM, tasas heredadas, compactación v3)
python -X utf8 main.py --ubicacion puntos --no-domiciliaria heredada

# Programa anterior (demanda de 60 t, compactación v2 y aptitud km + penalizaciones), para comparar
python -X utf8 main.py --demanda heredada --aptitud heredada --decodificacion heredada

# Escenario de un día real de recolección: cada visita recoge 2 días de basura
python -X utf8 main.py --dias-acumulados 2

# Verificar además la accesibilidad de cada cliente (opcional, redundante con recorte.py)
python -X utf8 main.py --population 20 --generations 30 --check-accesibilidad
```

| Argumento | Por defecto | Qué hace |
|---|---|---|
| `--population`, `--generations` | 20, 50 (`config.py`) | Tamaño del GA |
| `--seed` | 42 | Fija `random` y `numpy` |
| `--demanda` | `poblacion` | `poblacion` (modelo nuevo) o `heredada` |
| `--ubicacion` | `esquinas` | `esquinas` (la basura de cada calle a sus dos esquinas, `docs/18_demanda_esquinas.md`) o `puntos` (nodos de OSM y compactación v3) |
| `--no-domiciliaria` | `fuentes` | `fuentes` (sin grandes generadores, tasas de Puno 2013) o `heredada` (tasas del programa anterior) |
| `--reparto` | `modelo` | `modelo` (calles y locales de cada esquina) o `equitativo` (basura de la parroquia en partes iguales entre sus esquinas; `docs/18`, sección 5) |
| `--fusion-m` | 80 | Distancia máxima para unir dos esquinas de la misma calle en una parada; 0 = cada esquina es un cliente |
| `--actualizar-pois` | no | Volver a descargar los establecimientos (si no, se leen de `data/pois_osm.geojson`) |
| `--dias-acumulados` | 1 | Días de basura por visita (solo modelo por población) |
| `--aptitud` | `costo` | `costo` (USD, `docs/16_aptitud_costo.md`) o `heredada` (km + penalizaciones) |
| `--decodificacion` | `split` | `split` (corte óptimo en camiones, `docs/17_split.md`) o `heredada` (llenar mientras quepa) |
| `--reparar` | `si` | `no` apaga la reparación ("recoger al pasar"); solo para experimentos: sin ella el costo es 50–60 % mayor |
| `--check-accesibilidad` | no | Chequeo opcional |
| `--export` | no | Mapas HTML, GeoPackage y JSON al final |
| `--sin-reporte` | no | No generar el reporte HTML de resultados (`docs/19_reporte_rutas.md`) |

La mejor solución se guarda cada 50 generaciones y al final en
`resultados/mejor_solucion_seed<semilla>.json`, con el modo de aptitud, el desglose
de costos, los argumentos de la corrida y la mejor aptitud de cada generación. Al
terminar se escribe `resultados/reporte_rutas_seed<semilla>.html`: mapa con el
recorrido de cada camión, resumen, viajes y el modelo con sus fuentes
(`docs/19_reporte_rutas.md`). El reporte final empieza con el costo de la operación (camiones, km,
diésel, CO2 y USD por componente), en ambos modos de aptitud. En PowerShell 5, para que un
archivo redirigido con `>` conserve los acentos, ejecutar antes
`[Console]::OutputEncoding = [Text.Encoding]::UTF8`.

## Probar sin el grafo común ni conexión

`python -X utf8 tests\humo_main_sintetico.py [argumentos de main.py]` corre el
programa completo sobre el grafo sintético de las pruebas, con establecimientos
inventados en lugar de la descarga de Overpass (que puede fallar con 502 cuando el
servidor público está saturado). Tarda menos de un minuto.

## Tiempo (programa corregido, 16 oct)
Con el grafo común (4,511 clientes) y población 20, 30 generaciones: **13.7 min** en
total. La preparación de datos toma 0.3 min (antes 23.1); la población inicial,
8.5 min (casi todo vecino más cercano en Python); cada generación, ~9.7 s. Una
corrida con población 60 y 2,500 generaciones sigue llevando muchas horas: las
mejoras de rendimiento son parte de la fase 2 (`TODO_MEJORAS.md`, Bloque B). Para
pruebas, usar `--generations` 30–100 y `--population` 20–40.

## Checkpoint sugerido
Correr `python main.py --population 20 --generations 30` (sin `--export`) de punta a
punta y confirmar que termina sin errores, imprime el reporte final de
`print_detailed_solution_analysis` y `print_detailed_trips_table`, y que el
`PROCESO FINALIZADO` se imprime al final. Ese es el primer run end-to-end completo
del proyecto migrado.
