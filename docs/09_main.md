# Paso 8 — `main.py` (orquestador final)

## Qué hace
Ensambla todos los pasos ya migrados y probados por separado en `tests/`:
accesibilidad → demanda → compactación → `VRPSystem` → bucle genético → reportes →
(opcional) exportación de mapas y capas GIS.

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
python main.py --population 20 --generations 30

# Corrida real completa, con exportación de mapas al final
python main.py --population 60 --generations 2500 --export

# Verificar además la accesibilidad de cada cliente (opcional, redundante con recorte.py)
python main.py --population 20 --generations 30 --check-accesibilidad
```

## Advertencia de tiempo (importante, con datos reales ya medidos)
Con la zona urbana completa (4,799 clientes tras compactar), el mini-GA de prueba
(`tests/test_mini_ga.py`) midió **~10.4 segundos por generación** con población 40.
Una corrida completa con los parámetros de producción (población 60, 2,500
generaciones) se proyecta en **~14 horas**. Antes de lanzar una corrida de
producción completa, revisar las mejoras de rendimiento identificadas (uso de
`numba` en las funciones calientes, y la mejora pendiente al operador de mutación
para que ataque directamente la penalización de deadheading -- ver conversación y
sección de mejoras del informe). Para pruebas de desarrollo, usar
`--generations` chico (30-100) y `--population` chico (20-40).

## Checkpoint sugerido
Correr `python main.py --population 20 --generations 30` (sin `--export`) de punta a
punta y confirmar que termina sin errores, imprime el reporte final de
`print_detailed_solution_analysis` y `print_detailed_trips_table`, y que el
`PROCESO FINALIZADO` se imprime al final. Ese es el primer run end-to-end completo
del proyecto migrado.
