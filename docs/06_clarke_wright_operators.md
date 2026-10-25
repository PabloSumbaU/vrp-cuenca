# Paso 6 — `clarke_wright.py` + `operators_genetic.py`

> **Vigencia (26 oct).** Documento de la migración, en la que la lógica no cambió.
> Después se corrigieron la reparación (por camión, corrección 4) y la evaluación
> (regreso al garaje y flota de 28, corrección 5), y Clarke & Wright pasó a numba
> (`010_numba_clarke_wright.md`). Ver `15_correcciones_ga_fase1.md` y
> `GUIA_DEL_CODIGO.md`.

## Qué hace
La heurística de construcción Clarke & Wright (población inicial de élite) y todos
los operadores evolutivos: reparación de cromosomas, fitness, cruce y las dos
mutaciones.

## Diferencias respecto al original
**Ninguna en la lógica.** Ambos archivos ya usaban exactamente la interfaz que
`VRPSystem` sigue exponiendo (`get_dist_km`, `get_path`, `.garage`, `.landfill`,
`.customers`, `.city_graph.nodes`), que mantuvimos idéntica a propósito en el paso 5
precisamente para que esto fuera posible. El único cambio real es el import de
`config` (`from src.config import CONFIG`, para encajar en la estructura de
paquete).

## Verificación de fidelidad
Se releyó `operators_genetic.py` y `clarke_wright.py` completos desde el archivo
original antes de migrar (incluyendo la sección de `evaluate_chromosome` que se
había truncado en una vista anterior), para no repetir el error cometido con
`compactacion.py` v1 (reconstruir a ciegas en vez de revisar el original).

## Pendiente / notas de rendimiento (no bloqueante)
- **H9 del informe, ahora con datos reales**: `calculate_savings` en
  `clarke_wright.py` es O(n²) en pares de clientes. Con los ~4,799 clientes
  compactados de la zona urbana completa, son ~11.5 millones de pares por cada
  individuo Clarke & Wright generado (5 veces en la población inicial del
  original). No se optimizó en esta migración -- si el arranque del GA resulta
  lento en la práctica, este es el primer lugar a revisar.
- `mutate` y `greedy_subtour_crossover` ordenan listas de distancias de tamaño
  proporcional al número de clientes en cada llamada -- mismo hallazgo M1 del
  informe, aún sin resolver, pendiente para cuando se mida el tiempo real del
  bucle evolutivo completo.

## Checkpoint sugerido
Antes de armar `main.py` (paso 8), probar manualmente con los datos ya compactados
del paso 5/6: generar un individuo Clarke & Wright, uno Nearest Neighbor, correr
`evaluate_chromosome` sobre cada uno y confirmar que el fitness es un número finito
razonable (no `inf`, no una penalización gigante por defecto). Eso valida que la
migración funciona de punta a punta antes de construir el bucle completo.
