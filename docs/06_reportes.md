# Reportes y herramientas de salida

## 1. Consola de `main.py`

1. **Preparación.** Por cada etapa (demanda, compactación, `VRPSystem`, población
   inicial) imprime su tiempo y sus cifras: población, toneladas por componente,
   esquinas, clientes y entrega dividida.
2. **Parámetros efectivos.** Élite, padres, probabilidad de mutación, composición
   de la población inicial, flota y capacidad. Con la aptitud en costo, también el
   costo por km, el costo por camión y las emisiones por km.
3. **Progreso.** Cada 10 generaciones: aptitud, camiones, km, eventos de
   deadheading y tiempo transcurrido.
4. **Resultados finales:**
   - la cobertura (`COMPLETA` o cuántos puntos faltan) y si la solución excede la
     flota;
   - el **costo de la operación** (`costos.imprimir_desglose`), en ambos modos de
     aptitud;
   - `metrics.print_detailed_solution_analysis`: km de recolección frente a
     traslado, viajes al relleno, combustible, costos y jornada de cada camión;
   - `metrics.print_detailed_trips_table`: un cuadro con cada viaje de cada camión,
     titulado con la basura que la solución recolecta de verdad.

En PowerShell 5, para que un archivo redirigido con `>` conserve los acentos, hay
que ejecutar antes `[Console]::OutputEncoding = [Text.Encoding]::UTF8`. `main.py`
ya reconfigura su salida a UTF-8.

## 2. JSON de la solución

`resultados/mejor_solucion[_equitativo]_seed<N>.json` se escribe cada 50
generaciones y al final. Contiene:

| Campo | Contenido |
|---|---|
| `generacion`, `fitness`, `camiones`, `rutas` | La mejor solución: cada ruta es una lista de IDs de nodo, en texto, con el relleno intercalado en las descargas |
| `aptitud`, `desglose` | Modo de aptitud y `costos.desglose()` de la mejor solución |
| `semilla`, `poblacion`, `generaciones`, `decodificacion`, `reparar`, `demanda`, `ubicacion`, `reparto`, `fusion_m`, `dias_acumulados`, `no_domiciliaria` | Los argumentos de la corrida, para poder reconstruir la instancia |
| `historial` | `[generación, mejor aptitud, camiones, km]` por generación |
| `minutos` | Tiempo transcurrido |

## 3. Reporte HTML de rutas (`src/reporte_rutas.py`)

`main.py` lo escribe al terminar, junto al JSON:
`resultados/reporte_rutas[_equitativo]_seed<N>.html`. `--sin-reporte` lo omite.

Para una corrida guardada:

```bash
python -X utf8 src/reporte_rutas.py --plan resultados/mejor_solucion_seed42.json
python -X utf8 src/reporte_rutas.py --plan resultados/mejor_solucion_seed42.json --servir
python -X utf8 src/reporte_rutas.py --plan resultados/mejor_solucion_seed42.json --solo-servir
python -X utf8 src/reporte_rutas.py --plan resultados/mejor_solucion_equitativo_seed42.json --solo-servir --puerto 8001
```

**Opciones:**
- **`--plan`:** reconstruye la instancia con los argumentos guardados en el JSON
  (`reconstruir`, que usa `main.preparar_instancia`) y dibuja ese plan, sin volver a
  optimizar.
  - Tarda un par de minutos con el grafo común.
  - Verifica que el plan tenga exactamente las mismas paradas. Si no coinciden,
    avisa: hacen falta el mismo `data/pois_osm.geojson` y la misma `--fusion-m`.
- **`--servir`:** abre la página desde un servidor local en `127.0.0.1`. El fondo de
  OpenStreetMap no carga desde un archivo suelto. Si el puerto está ocupado, prueba
  los siguientes.
- **`--solo-servir`:** abre un reporte ya generado sin volver a calcularlo.
- **`--puerto`:** permite abrir dos reportes a la vez, cada uno en su puerto.
- **`--salida`:** cambia el nombre del archivo HTML.

| Pestaña | Contenido |
|---|---|
| **Mapa de rutas** | Un color por camión, que cambia de trazo cada 8 camiones (continuo, guiones, puntos). Traslados al relleno, paradas, garaje y relleno. Al elegir un camión: sus cifras, su jornada frente a las 8 h, la carga de cada viaje frente a las 12 t y un recorrido animado. Al hacer clic en una parada: su orden, viaje, basura y hora de llegada |
| **Resumen** | Costo, camiones, km, toneladas, viajes, jornada, diésel, CO2, km improductivos y cobertura. Desglose del costo, km por sección, jornada y carga por camión, convergencia del algoritmo y parámetros de la corrida |
| **Viajes** | El cuadro de viajes de la consola |
| **Modelo y algoritmo** | El problema, los datos de la instancia, la función de aptitud con sus variables y fuentes, los tiempos, las restricciones, la demanda, la representación, los operadores, los parámetros y los supuestos por confirmar |
| **Fuentes** | Lista numerada, con enlaces |

**Cómo se calcula:**
- **Simulación de cada camión** (`simular_camion`): las mismas reglas que
  `metrics.calculate_detailed_route_metrics`. `tests/test_reporte_rutas.py`
  comprueba que km, horas y carga coinciden.
- **Costo:** `costos.desglose()`.
- **Parámetros:** la pestaña Modelo lee `config.py` y `costos.py` al generar la
  página.
- **Geometría:** el camino más corto de cada tramo, con la forma de cada arista de
  OSM, simplificada a ~1 m y codificada en enteros con diferencias para que la
  página pese poco.

## 4. Exportación (`--export`, `src/exporters.py`)

Escribe en el directorio de trabajo:

| Archivo | Función | Contenido |
|---|---|---|
| `rutas_optimizadas.html` | `export_routes_to_html` | Mapa Folium con animación temporal de los camiones |
| `rutas_optimizadas.json` | `export_routes_to_json` | Rutas y métricas por camión |
| `solucion_gis.gpkg` | `save_solution_to_gpkg`, `export_area_recoleccion`, `export_full_network` | Capas para QGIS: rutas (también una por camión), trayectoria en puntos, área de recolección (envolvente convexa con 50 m de margen) y red vial completa |

Es lenta con el grafo común, porque reproyecta el grafo completo. Si falla, el
error se imprime y la corrida termina igual.

## 5. Página del modelo de demanda (`src/presentacion.py`)

Explica con mapas y gráficos cómo se identifican las esquinas, cuánta basura se
modela, cómo se reparte y cómo queda la compactación.

```bash
python -X utf8 src/presentacion.py --servir              # genera la página y la abre
python -X utf8 src/presentacion.py --solo-servir         # abre la página ya generada
python -X utf8 src/presentacion.py --solo-servir --carto-key TU_CLAVE
```

Opciones: `--salida` (por defecto `resultados/presentacion`), `--actualizar-pois`,
`--fusion-m`, `--puerto` y `--carto-key`.

**Salidas:**
- `resultados/presentacion/presentacion_demanda.html`.
- `resultados/presentacion/capas/*.geojson`: puntos de OSM, calles, esquinas,
  establecimientos, clientes finales, parroquias…, para CARTO o QGIS. La capa
  `esquinas` trae los campos `calles` y `establecimientos`; la capa
  `establecimientos` trae `etiqueta_osm`, `que_es` y `esquinas_id`.

**Pestañas:**
- **Mapa:** la zona urbana con un panel de capas y un selector entre el reparto del
  modelo y el equitativo.
  - Al hacer clic en una esquina, se ven las calles que se cruzan ahí, cada
    establecimiento que le aporta basura (nombre, tipo, fracción y kg) y los
    grandes generadores cercanos, que no suman.
- **Explicación**, una pestaña por paso: nodos de OSM, basura total, reparto por
  población, establecimientos, esquinas, compactación, reparto equitativo,
  comparación y fuentes. Cada una tiene un botón "Ver en el mapa" que activa sus
  capas.

**Fondos del mapa:**
- **Esri gris claro:** es el fondo por defecto y carga sin clave.
- **CARTO (Voyager y claro):**
  - Exige una clave gratuita para uso no comercial, que se obtiene en
    <https://carto.com/basemaps/apikey>.
  - La clave se puede pegar en el panel del mapa, donde queda guardada en ese
    navegador, o pasar con `--carto-key` o con la variable `CARTO_API_KEY`.
  - Con `--carto-key` se escribe `clave_carto.js` junto a la página. Está en
    `.gitignore`, pero quien reciba la carpeta podrá ver la clave.
- **OpenStreetMap:** no pide clave, pero solo carga desde el servidor local
  (`--servir`).

El reporte de rutas usa los mismos fondos y el mismo panel de clave.

## 6. Evaluar un plan con otra demanda (`src/evaluar_plan.py`)

Las rutas se planifican con una demanda supuesta y se ejecutan con la basura que
de verdad hay. Este script toma un plan ya optimizado (el JSON de `main.py`) y lo
evalúa con otra demanda, sin volver a optimizar. Usa
`metrics.calculate_detailed_route_metrics`: evaluado con su propia demanda, da el
mismo costo que `main.py`.

```bash
python -X utf8 src/evaluar_plan.py      # plan equitativo (seed 42) con la basura del modelo
python -X utf8 src/evaluar_plan.py --plan resultados/mejor_solucion_seed42.json --real equitativo
```

Hace dos evaluaciones:

1. **El plan tal cual:** mismas paradas, mismo orden y mismas descargas. Cuenta los
   viajes que pasan de 12 t y los camiones que pasan de 8 h.
2. **La operación ajustada:** el camión descarga cuando la siguiente parada no cabe.
   Cuenta los viajes al relleno de más o de menos, los km y el costo extra, y las
   horas fuera de la jornada.

El resultado se imprime y se guarda en
`resultados/evaluacion_<plan>_con_<real>.json`.

**Resultado en el grafo común** (planes de `--seed 42 --population 20
--generations 30`, 15 camiones y 22 viajes cada uno):

| | Plan equitativo con la basura del modelo | Plan del modelo con la basura equitativa |
|---|---|---|
| Viajes que pasan de 12 t (tal cual) | 6 de 22 | 7 de 22 |
| Exceso total / mayor exceso en un viaje | 4,126 kg / 1,587 kg | 3,512 kg / 1,437 kg |
| Camiones fuera de jornada (tal cual) | 0 | 2 |
| Viajes al relleno (ajustado) | 25 (+3) | 24 (+2) |
| Distancia y costo extra (ajustado) | +135.3 km, +131.74 USD (+2.4 %) | +128.3 km, +124.91 USD (+2.2 %) |
| Camiones fuera de jornada (ajustado) | 5 (1 h 13 min en total) | 7 (1 h 03 min en total) |

Las dos demandas tienen el mismo total, pero esquina por esquina son lo bastante
distintas como para que un plan hecho con una no se pueda cumplir con la otra.

El efecto es simétrico: no demuestra cuál demanda es la correcta. Lo que muestra es
que la elección de la demanda importa para que el plan sea ejecutable.
