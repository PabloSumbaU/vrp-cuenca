# Guía del código — cómo funciona el proyecto por dentro

> **Versión descrita: el código corregido entregado el 26 de octubre** (las siete
> correcciones del informe integrado, `informes/informe_19oct.tex`) **más la fase 2
> en curso**: aptitud en costo (D.3, `docs/16_aptitud_costo.md`) y partición óptima
> del cromosoma (D.5, `docs/17_split.md`). La versión
> anterior a las correcciones es el commit `0da275f`; donde algo cambió, se indica
> cómo era antes. El pseudocódigo formal está en la sección 5 del informe.

Esta guía explica qué hace cada pieza del código y cómo se conectan, con
referencias a las líneas reales (`archivo.py:línea`). Está pensada para leerse con
el código abierto al lado. Si el código cambia, los números de línea pueden moverse.

---

## 1. El problema en una frase

Tenemos miles de puntos donde hay basura (los **clientes**), un **garaje** de donde
salen los camiones y un **relleno** (Pichacay) donde se descarga. Queremos decidir
**qué camión visita qué clientes y en qué orden**, respetando:

- **Capacidad**: un camión carga como máximo `MAX_CAPACITY` toneladas
  (`src/config.py:16`). Si se llena, va al relleno a descargar y puede volver.
- **Jornada**: un camión trabaja como máximo `MAX_SHIFT_TIME` horas
  (`src/config.py:17`), incluido el viaje al relleno y el regreso al garaje.
- **Flota**: como máximo `MAX_TRUCKS = 28` camiones (`src/config.py:18`).
- **Sentido de las calles**: el grafo es dirigido; no se puede ir contra una vía.

Es una variante del **problema de ruteo de vehículos con capacidad** (VRP),
demasiado grande para resolverla de forma exacta, así que se usa un **algoritmo
genético** (GA): una búsqueda que imita la evolución para encontrar soluciones
buenas, aunque no necesariamente la óptima.

---

## 2. El flujo completo

```
recorte.py          grafo de toda la ciudad  ->  grafo común de la zona urbana
                    (se corre una vez; etiqueta cliente / transito / estacion / relleno
                     y la parroquia de cada cliente)
      |
demanda.py          kg/día de cada cliente: población + establecimientos
      |
compactacion.py     agrupa clientes que se atienden en la misma parada;
                    divide los que superan la capacidad del camión
      |
vrp_problem.py      distancias y caminos entre todos los puntos de interés
      |
main.py             población inicial  ->  bucle evolutivo  ->  mejor solución
      |             (reparar, cortar en camiones con split.py, costo con costos.py;
      |              la mejor se guarda cada 50 generaciones)
compactacion.py     verifica que la mejor solución cubra todos los puntos
      |
metrics.py / exporters.py   reportes en consola, mapas, capas GIS
```

`main.py` empieza en la demanda: el grafo común ya viene recortado. La
verificación de accesibilidad (`accesibilidad.py`) es opcional
(`--check-accesibilidad`), porque el recorte la garantiza.

Con `main.py --demanda heredada` se usan el reparto de demanda y la compactación del
programa anterior (`pipeline_demanda.py` y `compactar(..., exigir_destino_cliente=False)`,
sin entrega dividida), para comparar con los mismos datos (`main.py:137-161`). Con
`--aptitud heredada` se usa la aptitud anterior (km + penalizaciones) en vez del
costo, y con `--decodificacion heredada` el corte anterior en camiones (ver 4.5).

---

## 3. Preparación de datos

### 3.1 `recorte.py` — de la ciudad a la zona urbana

Toma el grafo vial completo y se queda con los nodos dentro del límite urbano
oficial (capa `ide:limites_parroquias_urbanas` del GAD), más el camino
garaje↔relleno, que sale de la zona.

- `_cargar_poligono` (`:36`) une las 15 parroquias en un polígono y le añade un
  margen de 10 m para no perder calles que corren justo sobre el límite.
- Tras recortar, se queda con la **componente fuertemente conexa** que contiene al
  garaje (`:141-142`): desde cualquier nodo se puede ir a cualquier otro y volver.
  Así no quedan islas de calles inalcanzables (se descartaron 58 nodos).
- `_asignar_parroquia` (`:72`) guarda la parroquia de cada cliente; la usa la
  demanda y servirá para sectorizar.

Resultado: el grafo común, 10,652 nodos y 10,586 clientes
(`docs/GRAFO_URBANO_CUENCA.md`).

### 3.2 `demanda.py` — cuánta basura genera cada punto

> **Desde noviembre de 2026** (`docs/18_demanda_esquinas.md`): por defecto
> `ubicacion='esquinas'` y `no_domiciliaria='fuentes'`.
> - `src/esquinas.py` arma las calles (cadenas de tramos entre esquinas) y reparte
>   la basura de cada una 50 % y 50 % entre sus dos esquinas; los establecimientos,
>   según su posición en la calle.
> - Los grandes generadores se excluyen y las tasas salen de Puno 2013.
> - La compactación es solo la fusión de esquinas cercanas (`compactar_esquinas`).
> - Lo de abajo describe el modelo por puntos, que sigue disponible con
>   `--ubicacion puntos --no-domiciliaria heredada`.

`calcular_demanda_poblacion` (`:149`) separa la basura domiciliaria de la no
domiciliaria. Todos los datos de entrada están, con su fuente, en
`src/parametros_demanda.py`. Metodología completa: `docs/13_demanda_poblacion.md`.

1. **Domiciliaria** (`:166-179`).
   - Población urbana: 596,101 hab del cantón (censo 2022,
     `parametros_demanda.py:15`) × 60.64 % urbano = 361,476 hab.
   - Se reparte entre las 15 parroquias en proporción a *densidad × área*
     (`poblacion_por_parroquia`, `:58`). La densidad (`parametros_demanda.py:27`)
     solo da la proporción, no la población absoluta.
   - Dentro de cada parroquia, en proporción a la **longitud de calle que cubre cada
     nodo**: la mitad de cada tramo que llega a él, contando una sola vez la ida y la
     vuelta (`longitud_cubierta`, `:74`).
   - Por la generación per cápita: 0.576 kg/hab/día (EMAC). Total: 208.2 t/día.
2. **No domiciliaria** (`:190-225`). Se descargan de OpenStreetMap los
   establecimientos dentro del límite (`descargar_pois`, `:121`), se clasifican
   (`clasificar_poi`, `:97`) y cada uno suma su tasa en kg/día
   (`PESOS_NO_DOMICILIARIOS`) al **cliente** más cercano, nunca a un nodo de tránsito,
   al garaje ni al relleno. Un mercado es grande si su polígono mide al menos
   2,000 m² (`parametros_demanda.py:89`).
3. **Días acumulados** (`:232-234`). Con `--dias-acumulados 2` o `3` (una visita
   recoge 2 o 3 días de basura) se multiplica la demanda, excepto la de los grandes
   generadores (mercados, centros educativos), que tienen servicio diario aparte.
4. **Validaciones** (`:237-243`): el programa se detiene si alguna demanda es ≤ 0 o si
   los totales no cuadran; antes (`:159-171`) exige que todo cliente tenga parroquia y
   longitud de calle.

Resultado con un día de generación: **318.4 t/día**, 65 % domiciliaria, 25 % en los
22 mercados, mínimo 0.14 kg por punto.

**Antes** (`pipeline_demanda.py`, solo modo heredado): se repartía una meta fija de
60 t en proporción a pesos (1 por nodo + peso por establecimiento), con ±5 % de ruido
y un mínimo de 1 kg cuyo exceso se restaba al nodo de mayor demanda. Resultado: 81 %
de la basura en 22 mercados y un nodo con −1,711.79 kg (H2 del informe).

### 3.3 `compactacion.py` — menos clientes, mismo problema

`compactar` (`:147`) junta los clientes que el camión atiende en la misma parada; la
demanda del grupo se suma en un nodo representante (`:182`). Reglas:

- **Callejones sin salida** (`identificar_callejones`, `:40`): si a un nodo solo se
  entra y se sale por el mismo vecino (o es fuente o sumidero), se atiende desde la
  primera intersección real de la cadena. Si esa intersección no es un cliente
  (tránsito, garaje o relleno), el callejón queda como su propio punto (`:72-74`).
- **Misma calle, muy cerca** (`identificar_lados_calle`, `:102`): dos clientes con el
  mismo nombre de calle y a ≤ 80 m por la red **en ambos sentidos** se fusionan. Se
  hace **una búsqueda acotada a 80 m por punto** (`:115-117`) y se fusionan los pares
  que se alcanzan mutuamente (`:138-139`). **Antes** eran dos Dijkstra completos por
  par: mismo resultado, 22.8 min frente a 0.7 s.

Resultado: 10,586 → **4,511** clientes.

Después se aplican:

- **Entrega dividida** (`dividir_demandas_grandes`, `:198`): un punto con demanda
  d mayor que la capacidad Q se reemplaza por k = ⌈d/Q⌉ clientes de d/k en el mismo
  lugar. Cada cliente extra es un nodo virtual unido al real por dos aristas de
  longitud 0, así que el resto del programa no cambia. **Antes**, la evaluación
  cargaba ese punto en un camión nuevo aunque superara la capacidad, sin aviso.
- **Cobertura** (`validar_cobertura`, `:240`): al final de `main.py` (`:264`) se
  comprueba que cada uno de los 10,586 puntos originales quede cubierto; un cliente
  virtual cuenta como visita a su nodo real.

### 3.4 `vrp_problem.py` — la tabla de distancias

`VRPSystem` convierte la demanda a toneladas (`:29-32`) y precalcula, con Dijkstra
(scipy), la distancia más corta desde cada punto de interés (clientes, garaje,
relleno) hacia todos los nodos del grafo, junto con la matriz de **predecesores**
(`:67-70`). Ofrece dos consultas que usa todo el resto:

- `get_dist_km(u, v)` (`:78`): distancia en km de `u` a `v` por la red.
- `get_path(u, v)` (`:86`): la lista de nodos del camino, reconstruida hacia atrás
  con los predecesores (para cada nodo, desde qué nodo se llegó a él).

Si dos aristas unen los mismos nodos en el mismo sentido, se usa la más corta
(`:52-63`); la estructura dispersa de scipy sumaba sus longitudes (66 casos en el
grafo). Si el garaje y el relleno no están conectados, el programa se detiene.

---

## 4. El algoritmo genético

### 4.1 Vocabulario

| Término | Qué es en este código |
|---|---|
| **Cromosoma / individuo** | Una lista con **todos los clientes en un orden**. No dice explícitamente qué camión hace qué. |
| **Decodificar** | Convertir esa lista en rutas de camiones. Lo hace el *split* (`src/split.py`, ver 4.5), o la decodificación heredada de `evaluate_chromosome`. |
| **Aptitud (fitness)** | Puntaje de un cromosoma. **Menor es mejor**: el costo de la operación en USD (antes, km + penalizaciones). |
| **Población** | El conjunto de cromosomas en cada generación (`--population`). |
| **Generación** | Una vuelta del bucle: reparar, evaluar, seleccionar, cruzar, mutar. |
| **Élite** | Los mejores de una generación, que pasan intactos a la siguiente. |
| **Cruce** | Combinar dos padres en un hijo. |
| **Mutación** | Un cambio pequeño al azar en un individuo. |
| **Reparación** | Reordenar un cromosoma antes de evaluarlo (ver 4.4). |
| **Deadheading** | Pasar por delante de un cliente aún no visitado sin recogerlo (ver 4.5). |

Todos los parámetros están en `src/config.py`; al iniciar, `main.py` imprime los
efectivos, incluidos el costo por km y por camión, la decodificación y la reparación (`:180-193`).

### 4.2 El bucle principal (`main.py:224-258`)

En cada generación:

1. **Reparar** cada individuo, si `REPARAR` está activo (`:227`), **cortarlo en
   camiones y evaluarlo** (`:228`), y guardar la mejor solución vista con su
   desglose de km, eventos y camiones (`:229-233`).
2. **Ordenar** por aptitud (`:235`).
3. **Élite**: los `n_elite` mejores pasan tal cual (`:236-237`).
4. **Rellenar** el resto con hijos: dos padres al azar entre los `n_padres` mejores
   (`:240-241`), cruce (`:242-243`) y, con probabilidad `MUTATION_PROBABILITY`, una
   de las dos mutaciones, 50 % cada una (`:244-246`).
5. Cada `CHECKPOINT_EVERY = 50` generaciones y al final, guardar la mejor solución
   en `resultados/mejor_solucion_seed<semilla>.json`, con el modo de aptitud y el
   desglose de costos (`:250-252`); se escribe en un archivo temporal y se renombra,
   para que una interrupción no lo deje a medias.

`n_elite` y `n_padres` son fracciones de la población, 1/6 y 1/2 (`:180-181`): con
población 60 dan los valores heredados (10 y 30); con 20 dan 3 y 10. **Antes** eran
10 y 30 fijos, y con población 20 los padres eran toda la población. La probabilidad
de mutación vale 1.0 para conservar el comportamiento heredado (antes estaba
declarada en 0.25 pero no se usaba: se mutaba siempre).

`--seed` fija `random` y `numpy` para todo el programa (`:107-109`).

### 4.3 La población inicial (`main.py:175-205`)

- **5 de Clarke & Wright** (`clarke_wright_numba.py:161`). Empieza con una ruta por
  cliente y une rutas en el orden en que más distancia se ahorra. El ahorro de unir
  `i` con `j` es `d(garaje,i) + d(j,garaje) − d(i,j)` (`clarke_wright.py:31-34`).
  Como el grafo es dirigido, se calculan los dos órdenes de cada par y se conserva el
  de mayor ahorro. Una solución es determinista y 4 ignoran al azar el 15 % de los
  ahorros. La versión numba da el mismo cromosoma que la original
  (`tests/test_cw_numba.py`) en 4.7 s frente a ~5 min.
- **40 % de vecino más cercano** (`operators_genetic.py:395`): desde el garaje, ir a
  uno de los clientes más cercanos aún no visitados, elegido al azar entre el 20 %
  más cercano.
- **El resto, aleatorios** (`create_individual`, `:388`).

### 4.4 `repair_chromosome` — la reparación (`operators_genetic.py:122`)

**Idea.** Si el camino hacia el siguiente cliente pasa por la puerta de clientes que
todavía no se visitaron, se los **adelanta**: el camión los recoge al pasar.

**Ejemplo.** Cromosoma `[A, D, B, C]`. Si el camino de A a D pasa por B, la
reparación produce `[A, B, D, C]`.

**Cómo lo hace.** Simula los camiones con su propio reloj y su propia carga. Para
cada cliente pendiente del cromosoma:

1. **Decide de dónde sale el camión** con las mismas reglas que la evaluación
   (`:153-168`): desde el último cliente si el nuevo cabe en carga y jornada; desde
   el relleno si falta capacidad pero hay tiempo para descargar y volver; si no,
   desde el garaje con un camión nuevo (reloj y carga en 0).
2. **Recorre el camino** desde ese punto y agrega los clientes pendientes que caben
   en la carga y la jornada **de ese camión** (`:170-187`).
3. **Atiende al cliente** (`:189-195`).

Con la aptitud en costo, la reparación es lo que modela que **el camión recoge al
pasar**: por eso el deadheading ya no se penaliza (ver 4.5). Con el *split*, los
cortes que la reparación usa internamente no son los definitivos (los decide el
*split* después); la reparación funciona como heurística que adelanta clientes que
están en el camino. Sigue siendo necesaria: sin ella, el costo final es 50–60 %
mayor en el grafo sintético (`docs/17_split.md`, sección 5).

Las funciones auxiliares `_velocidad` (`:110`) y `_servicio_h` (`:118`) aplican las
mismas reglas de tiempo que la evaluación. Así, reparación y evaluación dividen el
cromosoma en camiones de la misma forma.

**Antes** (`repair_chromosome_heredado`, `:14`, conservada solo para comparar): un
único reloj para todo el cromosoma que nunca se reiniciaba al cambiar de camión.
Pasadas 8 h acumuladas, rechazaba toda inserción, así que solo reparaba el primer
~11 % del cromosoma (H1 del informe). Con la corrección, sobre Clarke & Wright, los
eventos bajan de 4,932 a 341 y la distancia un 15 %.

### 4.5 `evaluate_chromosome` — cortar en camiones y calcular la aptitud (`operators_genetic.py:200`)

La evaluación tiene dos partes: **cortar** la permutación en camiones (jornadas) y
**calcular la aptitud** de esas rutas. El corte se elige con
`CONFIG['DECODIFICACION']`.

**Split (por defecto, `src/split.py`, `docs/17_split.md`).** `evaluate_chromosome`
delega en `_evaluar_split` (`:217`, `:368`). Una jornada es un tramo consecutivo
de la permutación; la programación dinámica de `_split_kernel` (`split.py:47`)
elige los cortes que minimizan la aptitud:

- `V[0] = 0` (`split.py:74`). Para cada inicio `i`, la jornada sale del garaje y
  se extiende cliente por cliente (`:98`), descargando en el relleno cuando el
  siguiente cliente no cabe en la carga. En cada cliente se prueba cerrar la
  jornada (ir al relleno y volver al garaje, `:88`); si cabe en las 8 h, se
  actualiza `V[j+1] = mín(V[j+1], V[i] + costo de la jornada)`.
- Al final se reconstruyen las jornadas y sus descargas (`:129`).
- Usa una matriz de distancias entre puntos de interés que `preparar` (`:144`)
  calcula una vez; no recorre caminos, así que tarda ~4 ms por cromosoma.
- Nunca es peor que el corte heredado (lo considera entre sus opciones) y es el
  óptimo exacto de su modelo. No optimiza el lugar de las descargas dentro de la
  jornada (se descarga al llenarse).
- Los eventos de deadheading solo se cuentan si la aptitud los usa
  (`contar_eventos`, `split.py:212`).

**Decodificación heredada (`--decodificacion heredada`).** Recorre la permutación
llenando el camión mientras quepa. Para cada cliente:

1. **Deadheading** (`:255-259`): cuenta cada cliente no visitado que está en el
   camino hacia el siguiente.
2. **Velocidad del tramo** (`:263-266`): 50 km/h desde el garaje o el relleno;
   10 km/h si el siguiente cliente está a ≤ 250 m (recolección); 40 km/h si no. Cada
   parada dura 10 s + 0.122 s/kg (`:270-271`).
3. **¿Cabe en el camión?** (`:279-287`): si la carga lo permite y alcanza la jornada
   para atenderlo, ir al relleno y volver al garaje, se agrega.
4. **Descarga intermedia** (`:289-317`): si solo falta capacidad, el cliente no
   supera por sí solo la capacidad y hay tiempo, el camión va al relleno, descarga y
   vuelve por este cliente.
5. **Camión nuevo** (`:319-338`): si no, el camión va al relleno, **vuelve al garaje**
   (`:322-324`) y sale uno nuevo.

Al final, el último camión va al relleno y vuelve al garaje (`:340-345`).

**La aptitud** se calcula igual con ambas decodificaciones, con `src/costos.py`
(`:349` y `:382`) según `CONFIG['APTITUD']`:

```
costo (por defecto) = 0.974 USD/km × km  +  179.03 USD × camiones  +  10⁷ × máx(0, camiones − 28)
heredada            = km  +  5,000 × eventos  +  2,000 × (camiones − 1)  +  10⁷ × máx(0, camiones − 28)
```

- **0.974 USD/km** = diésel (3.113 USD/gal ÷ 4.5 km/gal) + mantenimiento
  (0.282 USD/km). **179.03 USD** = tripulación de una jornada (3 recolectores y
  1 conductor con cargas de ley). Fórmulas y fuentes: `docs/16_aptitud_costo.md`.
- El deadheading **no se penaliza** en el modo costo (`PENALTY_DEADHEADING_USD = 0`):
  el camión recoge al pasar (lo hace la reparación) y el recorrido extra ya está en
  los km. Los eventos se reportan para la mejor solución.
- Las emisiones (2.269 kg CO2/km) son proporcionales al diésel; se reportan y se
  pueden ponderar con `CO2_PRICE_USD_PER_KG`.
- La penalización por exceso de flota domina cualquier costo real (una solución
  cuesta del orden de 10⁴ USD).
- `evaluate_chromosome(..., con_desglose=True)` devuelve además
  `{'km', 'eventos', 'camiones'}`; `costos.desglose()` lo convierte en USD, galones
  y kg de CO2, y `main.py` lo imprime al final (`:271`).

**Antes** (H3): solo el último camión sumaba el regreso al garaje (~18 km de menos
por camión) y la flota no tenía límite. Ahora los km coinciden exactamente con el
recorrido calculado ruta por ruta.

**Antes** (H1, H5): el corte en camiones era siempre "llenar mientras quepa", y
las rutas de Clarke & Wright se volvían a cortar con ese criterio. Con el *split*,
dentro del algoritmo genético y en el grafo sintético, el costo final baja 4–8 % y
cada generación tarda un tercio menos (`docs/17_split.md`, sección 5).

**Antes** (H4): la aptitud era la fórmula heredada en todos los casos. Las
penalizaciones no derivaban de costos reales y decidían por sí solas: en la corrida
del 16 de octubre, para quitar ~160 eventos el algoritmo agregó 8 camiones y
~2,660 km. En el grafo sintético, con la misma población inicial, la aptitud en
costo llega a soluciones 32–38 % más baratas, con 39–46 % menos km y 4–5 camiones
menos (`docs/16_aptitud_costo.md`, sección 5).

### 4.6 Cruce: `greedy_subtour_crossover` (`operators_genetic.py:420`)

1. Elige un cliente al azar del padre 1 como **centro**.
2. Toma los `k` clientes más cercanos a ese centro (`CROSSOVER_K_NEIGHBORS = 30`),
   midiendo ida + vuelta.
3. El hijo **copia del padre 1 las posiciones de esos clientes**.
4. **Rellena los huecos con el resto de clientes en el orden del padre 2**.

Idea: heredar un barrio bien ordenado de un padre y el orden general del otro.

### 4.7 Mutaciones

- **`mutate`** (`:455`): elige un cliente al azar y lo **intercambia** con uno de sus
  15 vecinos más cercanos.
- **`smart_inversion_mutation`** (`:479`): elige un tramo del cromosoma y lo
  **invierte** solo si eso acorta la distancia del tramo (`:501`), recalculando las
  distancias en el sentido inverso porque las calles tienen sentido. Es un paso del
  método 2-opt.

Ambas, y el cruce, siguen ordenando las distancias a todos los clientes en cada
llamada para usar solo 15 o 30 (ineficiencia H8, fase 2).

---

## 5. Reportes y exportación

- **Costo de la operación** (`src/costos.py`, `imprimir_desglose`): camiones, km,
  diésel, toneladas de CO2, eventos y costo en USD por componente. Se imprime en
  ambos modos de aptitud, para comparar con el mismo criterio.
- **`metrics.py`**: para la mejor solución, km de recolección frente a traslado,
  viajes al relleno, combustible, costos y cobertura
  (`print_detailed_solution_analysis`, `:524`; `print_detailed_trips_table`, `:723`).
  Simula el recorrido de nuevo por su cuenta: la misma lógica está repetida en
  `detailed_audit` (`:48`), `detailed_trip_audit` (`:194`) y
  `calculate_detailed_route_metrics` (`:405`) (H12; en la fase 2 se unifica en una sola
  simulación).
- La tabla de viajes (`print_detailed_trips_table`) titula el escenario con la
  basura que la solución realmente recolecta. Antes mostraba la meta heredada de
  60 t ("Escenario 60000 kg") aunque la demanda fuera de 318 t.
- **`exporters.py`**: mapas HTML interactivos (Folium), capas GeoPackage para QGIS y
  un JSON con las rutas. Solo con `python main.py --export`.
- **`reporte_rutas.py`** (`docs/19_reporte_rutas.md`): reporte HTML que `main.py`
  escribe al terminar (`resultados/reporte_rutas_seed<N>.html`). Mapa con el
  recorrido de cada camión, resumen, cuadro de viajes y una pestaña con el modelo y
  el algoritmo genético con sus fuentes. Su simulación (`simular_camion`) da los
  mismos km, horas y carga que `calculate_detailed_route_metrics` (lo prueba
  `tests/test_reporte_rutas.py`). También dibuja una corrida guardada:
  `python -X utf8 src\reporte_rutas.py --plan resultados\mejor_solucion_seed42.json`.
- La salida se reconfigura a UTF-8 al iniciar (`main.py:97-101`); antes el reporte
  fallaba al redirigirlo a un archivo en Windows.

---

## 6. Pendiente (fase 2)

Lo que sigue, en el orden de la sección 6 del informe. Detalle en `TODO_MEJORAS.md`.

1. ~~**Aptitud en costo** (H4)~~: hecho (4.5, `docs/16_aptitud_costo.md`). Falta
   correrla sobre el grafo común y confirmar mantenimiento y rendimiento.
2. ~~**Partición óptima (*split*)** (H1, H5)~~: hecho (4.5, `docs/17_split.md`).
   Falta correrla en el grafo común y medir si conviene optimizar también el lugar
   de las descargas.
3. **Simulación única** del camión para evaluación y reportes (H12): hoy las
   reglas están en la decodificación heredada, la reparación, `split.py` y
   `metrics.py`.
4. **Rendimiento** (H7–H9): `get_path` reconstruye cada camino en Python; la élite
   se repara y evalúa de nuevo cada generación; el vecino más cercano ocupa casi
   toda la población inicial.
5. **Datos por confirmar**: tasa de los mercados, capacidad real del camión, turnos
   y escenario de operación.
