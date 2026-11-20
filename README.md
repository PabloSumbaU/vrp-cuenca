# VRP Cuenca — rutas de recolección de basura en la zona urbana de Cuenca

Optimiza las rutas de los camiones recolectores en las 15 parroquias urbanas de
Cuenca con un **algoritmo genético** sobre la red vial real (OpenStreetMap).

Es un problema de ruteo de vehículos con capacidad (VRP), con estas condiciones:

- **Capacidad:** cada camión carga hasta 12 t. Cuando se llena, va al relleno de
  Pichacay a descargar y puede volver a la zona.
- **Jornada:** cada camión trabaja como máximo 8 h. Eso incluye el viaje final al
  relleno y el regreso al garaje.
- **Flota:** hay como máximo 28 camiones.
- **Sentido de las calles:** el grafo es dirigido, así que ningún camión va contra
  el sentido de una vía.

El objetivo es el **costo de la operación en USD**: diésel y mantenimiento por km,
más la tripulación de cada camión usado. La solución debe atender todos los puntos
de la zona urbana.

## Flujo

```
src/recorte.py        red vial de OSM  ->  grafo de la zona urbana (se corre una vez)
       |
src/demanda.py        kg/día de basura: población + establecimientos, ubicada en las esquinas
       |
src/compactacion.py   esquinas cercanas de la misma calle -> una parada; entrega dividida
       |
src/vrp_problem.py    distancias y caminos más cortos entre todos los puntos de interés
       |
main.py               población inicial -> bucle genético (reparar, split, costo, élite,
       |              cruce, mutación) -> mejor solución
       |
reportes              consola, JSON de la solución, reporte HTML con el mapa de rutas
```

## Instalación

Hace falta Python 3; está probado con 3.13.

```bash
pip install -r requirements.txt
```

Todos los comandos se corren desde la raíz del repositorio. En Windows conviene
agregar `-X utf8` para que la consola no falle con los acentos.

## Datos

| Archivo | Versionado | Qué es |
|---|---|---|
| `data/limite_urbano_oficial.json` | Sí | Límite de las 15 parroquias urbanas (GeoJSON, capa oficial del GAD Municipal) |
| `data/grafo_urbano_cuenca.graphml` | No (pesado) | Red vial de la zona urbana, con cada nodo etiquetado. Se genera con `src/recorte.py` ([docs/01_grafo.md](docs/01_grafo.md)) |
| `data/pois_osm.geojson` | No, todavía | Establecimientos de OSM. La primera corrida los descarga de Overpass y los guarda aquí, y las siguientes los leen de este archivo |
| `data/_prueba_piloto.geojson`, `data/_prueba_zona_chica.geojson` | Sí | Polígonos que usan dos scripts de prueba antiguos ([docs/07_pruebas.md](docs/07_pruebas.md)) |

Sin `data/grafo_urbano_cuenca.graphml`, `main.py` no corre. Para probar el
programa sin ese grafo y sin conexión a internet, usa
`python tests/humo_main_sintetico.py`.

## Uso

```bash
python -X utf8 main.py                                   # corrida por defecto (población 20, 50 generaciones)
python -X utf8 main.py --population 60 --generations 2500 --export
python -X utf8 main.py --reparto equitativo              # misma basura total, en partes iguales por esquina
python -X utf8 main.py --ubicacion puntos --no-domiciliaria heredada   # demanda en los nodos de OSM, tasas heredadas
python -X utf8 main.py --demanda heredada --aptitud heredada --decodificacion heredada  # programa heredado

python -X utf8 src/reporte_rutas.py --plan resultados/mejor_solucion_seed42.json --servir
python -X utf8 src/presentacion.py --servir              # página HTML del modelo de demanda
python -X utf8 src/evaluar_plan.py --plan resultados/mejor_solucion_seed42.json --real equitativo
```

### Argumentos de `main.py`

| Argumento | Por defecto | Qué hace |
|---|---|---|
| `--population`, `--generations` | 20, 50 | Tamaño de la población y número de generaciones (`CONFIG['POPULATION_SIZE']`, `CONFIG['GENERATIONS']`) |
| `--seed` | 42 | Semilla de `random` y `numpy`. Con los mismos datos de entrada, la misma semilla da el mismo resultado |
| `--demanda` | `poblacion` | `poblacion`: modelo de [docs/02_demanda.md](docs/02_demanda.md). `heredada`: reparto de 60 t del programa heredado, con su compactación y sin entrega dividida |
| `--ubicacion` | `esquinas` | `esquinas`: la basura de cada calle va a sus dos esquinas. `puntos`: a los nodos de OSM, con la compactación por puntos |
| `--no-domiciliaria` | `fuentes` | `fuentes`: tasas de Puno (2013), sin grandes generadores. `heredada`: tasas heredadas, con mercados y centros educativos |
| `--reparto` | `modelo` | `modelo`: cada esquina recibe la basura de sus calles y locales. `equitativo`: la basura de cada parroquia, en partes iguales entre sus esquinas. Requiere `--ubicacion esquinas` |
| `--fusion-m` | 80 | Distancia máxima (m) para unir dos esquinas de la misma calle en una parada. Con 0, cada esquina es un cliente |
| `--actualizar-pois` | no | Vuelve a descargar los establecimientos de OSM y reescribe `data/pois_osm.geojson` |
| `--dias-acumulados` | 1 | Días de basura que recoge cada visita (solo con `--demanda poblacion`) |
| `--aptitud` | `costo` | `costo`: USD ([docs/05_costos.md](docs/05_costos.md)). `heredada`: km + penalizaciones |
| `--decodificacion` | `split` | `split`: corte óptimo del cromosoma en camiones. `heredada`: llenar el camión mientras quepa |
| `--reparar` | `si` | `no` apaga la reparación ("recoger al pasar"). Úsalo solo para experimentos |
| `--check-accesibilidad` | no | Verifica que cada cliente tenga ida y vuelta, y excluye los que no ([docs/01_grafo.md](docs/01_grafo.md)) |
| `--export` | no | Al final, exporta mapas Folium, un GeoPackage y un JSON de las rutas |
| `--sin-reporte` | no | No genera el reporte HTML de resultados |

### Salidas

| Archivo | Cuándo se genera |
|---|---|
| `resultados/mejor_solucion[_equitativo]_seed<N>.json` | Cada 50 generaciones y al final. Guarda la mejor solución, el desglose de costos, los argumentos y el historial por generación |
| `resultados/reporte_rutas[_equitativo]_seed<N>.html` | Al final, salvo que se use `--sin-reporte` |
| `rutas_optimizadas.html`, `rutas_optimizadas.json`, `solucion_gis.gpkg` | Con `--export`, en el directorio de trabajo |
| `resultados/presentacion/` | `src/presentacion.py` |
| `resultados/evaluacion_<plan>_con_<real>.json` | `src/evaluar_plan.py` |

La carpeta `resultados/` no se versiona. Detalle en
[docs/06_reportes.md](docs/06_reportes.md).

## Pruebas

```bash
python -X utf8 tests/test_esquinas.py          # y el resto de la tabla de docs/07_pruebas.md
python -X utf8 tests/humo_main_sintetico.py    # main.py completo sobre un grafo sintético
```

Hay siete scripts de prueba que corren sin conexión y sin el grafo común, con
139 verificaciones en total. Cada script se ejecuta por separado y termina con
`TODO OK: n/n pruebas`. El detalle está en [docs/07_pruebas.md](docs/07_pruebas.md).

## Documentación

| Documento | Contenido |
|---|---|
| [docs/PLAN.md](docs/PLAN.md) | Plan de trabajo de la etapa actual, por hitos, con las decisiones tomadas |
| [docs/01_grafo.md](docs/01_grafo.md) | Grafo de la zona urbana: cómo se genera, atributos, cifras, accesibilidad |
| [docs/02_demanda.md](docs/02_demanda.md) | Modelo de demanda: población, esquinas, establecimientos, modos y fuentes |
| [docs/03_compactacion.md](docs/03_compactacion.md) | De puntos con basura a paradas del camión; entrega dividida; cobertura |
| [docs/04_algoritmo.md](docs/04_algoritmo.md) | Distancias, cromosoma, población inicial, reparación, split, operadores y bucle |
| [docs/05_costos.md](docs/05_costos.md) | Función de aptitud en USD: parámetros, fuentes y modo heredado |
| [docs/06_reportes.md](docs/06_reportes.md) | Consola, JSON, reporte HTML, presentación de la demanda, evaluación de planes |
| [docs/07_pruebas.md](docs/07_pruebas.md) | Scripts de prueba, experimentos y perfilados |
| [docs/08_pendientes.md](docs/08_pendientes.md) | Pendientes verificados en el código, datos por confirmar y deuda técnica |

## Estructura

```
vrp-cuenca/
├── main.py                    programa principal
├── requirements.txt
├── data/                      límite urbano; grafo y establecimientos (locales)
├── src/
│   ├── config.py              todos los parámetros (CONFIG)
│   ├── recorte.py             genera el grafo de la zona urbana
│   ├── accesibilidad.py       verificación opcional de ida y vuelta
│   ├── parametros_demanda.py  datos del modelo de demanda, con su fuente
│   ├── demanda.py             modelo de demanda
│   ├── esquinas.py            calles, esquinas y reparto de la basura a las esquinas
│   ├── pipeline_demanda.py    reparto heredado (solo --demanda heredada)
│   ├── compactacion.py        paradas, entrega dividida y cobertura
│   ├── vrp_problem.py         VRPSystem: matriz de distancias y caminos
│   ├── clarke_wright.py       Clarke & Wright en Python (referencia de validación)
│   ├── clarke_wright_numba.py Clarke & Wright compilado (el que usa main.py)
│   ├── operators_genetic.py   reparación, evaluación heredada, población inicial, cruce, mutaciones
│   ├── split.py               partición óptima del cromosoma en camiones
│   ├── costos.py              aptitud en USD y emisiones
│   ├── metrics.py             reportes en consola
│   ├── exporters.py           mapas Folium, GeoPackage y JSON (--export)
│   ├── reporte_rutas.py       reporte HTML de una corrida
│   ├── presentacion.py        página HTML del modelo de demanda
│   └── evaluar_plan.py        un plan de rutas evaluado con otra demanda
├── tests/                     pruebas, experimentos y perfilados (scripts independientes)
├── docs/                      documentación técnica
└── informes/                  fuentes LaTeX
```
