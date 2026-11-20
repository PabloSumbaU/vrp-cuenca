# Pruebas, experimentos y perfilados

Todo lo que está en `tests/` son scripts independientes, que se ejecutan uno por
uno desde la raíz del repositorio:

```bash
python -X utf8 tests/<script>.py
```

No hay un ejecutor común como pytest. Las pruebas con aserciones terminan con
`TODO OK: n/n pruebas` y devuelven un código distinto de 0 si algo falla.

## 1. Grafo sintético (`tests/grafo_sintetico.py`)

Es una cuadrícula construida dentro del límite urbano real, con los mismos
atributos que da OSMnx (`x`, `y`, `length`, `name`, `oneway`, `tipo_nodo`,
`parroquia`). Incluye:
- calles de un sentido;
- nodos de paso;
- una arista paralela;
- garaje y relleno;
- un nodo de tránsito con un callejón;
- establecimientos inventados.

Lo usan todas las pruebas que corren sin conexión. Tiene 4,851 nodos.

## 2. Pruebas sin conexión ni grafo común

| Script | Verificaciones | Qué cubre |
|---|---|---|
| `test_demanda_compactacion_v3.py` | 24 | Demanda por puntos (población × GPC por parroquia, tasas, mercados, días acumulados, modo residual); compactación por puntos (búsqueda acotada igual a Dijkstra por par, destino de callejones, variante de un sentido); entrega dividida; cobertura; aristas paralelas |
| `test_esquinas.py` | 41 | Clasificación de nodos y calles; reglas de reparto; conservación de la masa; tasas de Puno; grandes generadores excluidos; compactación sobre esquinas; reparto equitativo; caché de establecimientos. La prueba 6 compara, nodo por nodo, `ubicacion='puntos', no_domiciliaria='heredada'` con `src/demanda.py` del commit `c8e3af4`. Lee ese commit con `git show`, así que en un clon superficial se omite y quedan 40 |
| `test_correcciones_ga.py` | 10 | Reparación por camión; regreso al garaje y límite de flota; élite y padres proporcionales; ninguna constante de negocio escrita en las funciones corregidas |
| `test_aptitud_costo.py` | 21 | Parámetros de costo calculados a mano; modo heredado idéntico al código anterior (`tests/datos/aptitud_heredada_referencia.json`); modo costo igual a la fórmula exacta; penalizaciones |
| `test_split.py` | 17 | Factibilidad según un simulador independiente; km y costo exactos; nunca peor que la decodificación heredada; óptimo frente a la fuerza bruta; velocidad; eventos en el modo heredado |
| `test_reporte_rutas.py` | 19 | `simular_camion` igual a `metrics.py` (km por sección, horas, carga), también con otros valores de umbral y tiempo por kg; codificación de la geometría; pestañas de la página; reconstrucción desde el JSON |
| `test_evaluar_plan.py` | 7 | Plan evaluado con otra demanda; aviso si las paradas no coinciden |

En total son 139 verificaciones (138 en un clon superficial). Cada script tarda segundos o pocos minutos.

## 3. Prueba de punta a punta

```bash
python -X utf8 tests/humo_main_sintetico.py
python -X utf8 tests/humo_main_sintetico.py --aptitud heredada --decodificacion heredada
```

Corre `main.py` completo sobre el grafo sintético: demanda, compactación,
`VRPSystem`, población inicial, bucle, reportes, punto de control y reporte HTML.
- Usa establecimientos inventados en lugar de Overpass.
- Acepta los mismos argumentos que `main.py`.
- Tarda menos de un minuto.
- La solución queda en `resultados/mejor_solucion_seed3.json`.

Conviene correrla después de cada cambio.

## 4. Experimentos (sin aserciones)

| Script | Qué compara |
|---|---|
| `comparar_aptitud_sintetico.py` | Aptitud heredada frente a la aptitud en costo, con la misma población inicial |
| `comparar_split_sintetico.py` | Decodificación heredada + reparación, split + reparación y split sin reparación |

Los resultados están resumidos en [04_algoritmo.md](04_algoritmo.md), sección 9.

## 5. Scripts que necesitan el grafo común

| Script | Qué hace |
|---|---|
| `test_reparacion_grafo_real.py` | Compara la reparación heredada y la corregida sobre Clarke & Wright y sobre una solución aleatoria (demanda por puntos, tasas heredadas) |
| `test_cw_numba.py` | Comprueba que Clarke & Wright compilado da el mismo cromosoma que el original. Con `--full-original` usa todos los clientes (~5 min) |
| `test_confirmar_repair.py` | Réplica instrumentada de la reparación heredada que mide el defecto del reloj único |
| `test_profile_inicializacion.py` | Tiempo de cada pieza de la población inicial, con un subconjunto (`--n`) |
| `test_profile_generacion.py` | Tiempo de cada operador del bucle, a escala completa |
| `test_profile_detalle.py` | Llamadas a `get_dist_km` y `get_path` dentro de la reparación y la evaluación |
| `test_diagnostico_fitness.py` | Descompone la aptitud heredada en km y penalizaciones |
| `test_mini_ga.py` | Un algoritmo genético mínimo, para ver que la aptitud baja |
| `test_operators.py` | Prueba manual de Clarke & Wright y los operadores |

Todos, salvo `test_reparacion_grafo_real.py`, arman la instancia con el reparto
heredado (`pipeline_demanda.calcular_demanda`). Sus cifras no corresponden a la
demanda por defecto.

## 6. Scripts que necesitan datos que no están en el repositorio

| Script | Archivo que falta |
|---|---|
| `test_compactacion_piloto.py` | `data/grafo_limpio.graphml`: el grafo de la zona piloto del código heredado |
| `test_demanda.py` | `data/_prueba_zona_chica.graphml`: un grafo chico de pruebas |

Los polígonos que usan (`data/_prueba_piloto.geojson` y
`data/_prueba_zona_chica.geojson`) sí están versionados. Sin esos grafos, los dos
scripts no corren ([08_pendientes.md](08_pendientes.md)).
