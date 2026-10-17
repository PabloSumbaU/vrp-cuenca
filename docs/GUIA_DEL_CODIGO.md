# Guía del código — cómo funciona el proyecto por dentro

> **Versión descrita: commit `0da275f` (programa heredado migrado, antes de las
> correcciones del punto 3).** Las secciones 3.3 (demanda), 3.4 (compactación),
> 4.4 (reparación) y 4.5 (evaluación) cambiaron; ver `docs/13`, `docs/14`,
> `docs/15` y `docs/CORRECCIONES_PUNTO3.md`. Actualización completa pendiente.

Esta guía explica qué hace cada pieza del código y cómo se conectan, con
referencias a las líneas reales (`archivo.py:línea`). Está pensada para leerse
con el código abierto al lado.

Los números de línea corresponden al commit en el que se escribió esta guía;
si el código cambia, pueden moverse un poco.

---

## 1. El problema en una frase

Tenemos miles de puntos donde hay basura (los **clientes**), un **garaje** de
donde salen los camiones y un **relleno** (Pichacay) donde se descarga. Queremos
decidir **qué camión visita qué clientes y en qué orden** para recorrer la menor
distancia posible, respetando:

- **Capacidad**: un camión carga como máximo `MAX_CAPACITY` toneladas
  (`src/config.py:16`). Si se llena, va al relleno a descargar y puede volver.
- **Jornada**: un camión trabaja como máximo `MAX_SHIFT_TIME` horas
  (`src/config.py:17`), incluyendo el regreso al garaje.
- **Sentido de las calles**: el grafo es dirigido; no se puede ir contra una vía.

Esto es una variante del **problema de ruteo de vehículos** (VRP). Es demasiado
grande para resolverlo de forma exacta, así que se usa un **algoritmo genético**
(GA): una búsqueda que imita la evolución para encontrar soluciones buenas,
aunque no necesariamente la óptima.

---

## 2. El flujo completo

```
recorte.py          grafo de toda la ciudad  ->  grafo de la zona urbana
                    (etiqueta nodos: cliente / transito / estacion / relleno)
      |
accesibilidad.py    marca 'no_accesible' a clientes sin ruta ida y vuelta
      |
pipeline_demanda.py asigna kg/día a cada cliente (según POIs de OSM)
      |
compactacion.py     fusiona clientes muy cercanos  ->  menos clientes
      |
vrp_problem.py      calcula distancias y caminos entre todos los puntos
      |
main.py             población inicial  ->  bucle evolutivo  ->  mejor solución
      |
metrics.py / exporters.py   reportes en consola, mapas, capas GIS
```

Los pasos 1 a 5 son **preparación de datos** (se hacen una vez). El paso de
`main.py` es la **optimización** (donde se va casi todo el tiempo de cómputo).

---

## 3. Preparación de datos

### 3.1 `recorte.py` — de la ciudad a la zona urbana

Toma el grafo vial completo y se queda con los nodos dentro del límite urbano
oficial, más el camino Garaje↔Relleno (que sale de la zona). Detalles:

- `_cargar_poligono` une todas las parroquias en un solo polígono y le añade un
  margen de 10 m para no perder calles que corren justo sobre el límite.
- Tras recortar, se queda solo con la **componente fuertemente conexa** que
  contiene al garaje: el conjunto de nodos desde los que se puede ir a cualquier
  otro y volver. Así no quedan "islas" de calles inalcanzables.
- Cada nodo queda con `tipo_nodo` y, si se activa `campo_parroquia`, con su
  parroquia (útil para sectorizar después).

### 3.2 `accesibilidad.py` — ¿se puede llegar y salir?

Para cada cliente comprueba que exista ruta Garaje→Cliente y Cliente→Relleno
(`src/accesibilidad.py:28`). Los que fallan pasan a `tipo_nodo='no_accesible'`.

Con el recorte nuevo este paso debería excluir **0** clientes, porque la
componente fuertemente conexa ya lo garantiza. Si excluye alguno, hay que
investigar.

### 3.3 `pipeline_demanda.py` — cuánta basura genera cada punto

La idea es repartir una meta total de basura (`MAX_BASURA_SUBGRAFO`, hoy 60 t)
entre todos los clientes según qué hay cerca de cada uno:

1. Cada cliente empieza con **peso 1.0** (`:116`).
2. Se descargan de OpenStreetMap los establecimientos (POIs) de la zona:
   restaurantes, bares, mercados, escuelas, hoteles, tiendas (`TAGS_POI`, `:29`).
3. Cada POI se asigna al cliente más cercano y le **suma** un peso según su tipo
   (`PESOS_RESIDUO`, `:23`): un mercado grande suma 7,208.96; un restaurante, 8.5.
4. Al final, la meta total se reparte en proporción a esos pesos, con un ±5% de
   ruido aleatorio (`:155-158`). Ningún cliente queda con menos de 1 kg.

### 3.4 `compactacion.py` — menos clientes, mismo problema

Miles de clientes hacen el problema muy lento. La compactación junta clientes que
en la práctica se atienden en la misma parada:

- **Callejones sin salida** (`identificar_callejones`, `:29`): si a un nodo solo se
  entra y sale por el mismo vecino, se fusiona con ese vecino, siguiendo la cadena
  hasta la primera intersección real.
- **Misma calle, muy cerca** (`identificar_lados_calle`, `:114`): dos clientes con
  el mismo nombre de calle y a ≤80 m en **ambos sentidos** se fusionan.

La demanda de los clientes fusionados se suma en un nodo representante
(`:202-205`). La basura total no cambia; solo cambia en cuántos puntos se reparte.

### 3.5 `vrp_problem.py` — la tabla de distancias

`VRPSystem` precalcula, con el algoritmo de Dijkstra, la distancia más corta desde
cada punto de interés (clientes, garaje, relleno) hacia todos los nodos del grafo
(`:60-62`). Después ofrece dos consultas rápidas que usa todo el resto:

- `get_dist_km(u, v)` (`:68`): distancia en km de `u` a `v` por la red.
- `get_path(u, v)` (`:76`): la lista de nodos por los que pasa ese camino. La
  reconstruye hacia atrás con la matriz de **predecesores** (para cada nodo, de
  qué nodo se llegó a él en el camino más corto).

---

## 4. El algoritmo genético

### 4.1 Vocabulario

| Término | Qué es en este código |
|---|---|
| **Cromosoma / individuo** | Una lista con **todos los clientes en un orden**. Ejemplo: `[A, C, B, D, ...]`. No dice explícitamente qué camión hace qué. |
| **Decodificar** | Convertir esa lista en rutas de camiones. Lo hace `evaluate_chromosome`. |
| **Fitness (aptitud)** | Puntaje de un cromosoma. Aquí, **menor es mejor**: km recorridos + penalizaciones. |
| **Población** | El conjunto de cromosomas en cada generación (`--population`, por defecto 20). |
| **Generación** | Una vuelta del bucle: evaluar, seleccionar, cruzar, mutar. |
| **Élite** | Los mejores de una generación, que pasan intactos a la siguiente. |
| **Cruce** | Combinar dos padres en un hijo. |
| **Mutación** | Un cambio pequeño al azar en un individuo. |
| **Reparación** | Corregir un cromosoma antes de evaluarlo (ver 4.4). |
| **Deadheading** | Pasar por un cliente sin recogerlo (ver 4.5). |

### 4.2 El bucle principal (`main.py:131-151`)

En cada generación:

1. **Reparar y evaluar** cada individuo de la población (`:134-135`).
2. **Ordenar** por fitness (`:141`).
3. **Élite**: los 10 mejores pasan tal cual (`:142-143`).
4. **Rellenar** el resto de la población con hijos: se eligen dos padres al azar
   entre los 30 mejores (`:146-147`), se cruzan (`:148`) y el hijo recibe **una**
   de las dos mutaciones, 50% cada una (`:149`).
5. Se guarda la mejor solución vista hasta el momento (`:137-139`).

### 4.3 La población inicial (`main.py:111-123`)

Un GA mejora soluciones existentes, así que conviene empezar con algunas buenas:

- **5 de Clarke & Wright** (`clarke_wright.py` / `clarke_wright_numba.py`). Una
  heurística clásica: empieza con un camión por cliente y va uniendo rutas en el
  orden en que más distancia se ahorra. El ahorro de unir `i` con `j` es
  `d(garaje,i) + d(j,garaje) − d(i,j)` (`clarke_wright.py:31-34`): lo que te ahorras
  al no volver al garaje entre ambos. Una es determinista y 4 tienen un 15% de
  azar (ignoran ahorros al azar) para dar variedad.
- **40% de Vecino Más Cercano** (`operators_genetic.py:255`): desde el garaje, ir
  siempre a uno de los clientes más cercanos aún no visitados (con `randomness=0.2`
  elige al azar entre el 20% más cercano).
- **El resto, aleatorios** (`create_individual`, `:248`): el orden barajado.

La versión numba de Clarke & Wright da exactamente el mismo resultado que la
original (validado en `tests/test_cw_numba.py`), pero ~80 veces más rápido.

### 4.4 `repair_chromosome` — la reparación (`operators_genetic.py:13`)

**Qué intenta hacer.** Recorre el cromosoma simulando al camión. Para ir del
punto actual al siguiente cliente, mira el camino real por las calles
(`get_path`, `:50`). Si en ese camino hay clientes que todavía no se visitaron
(`:53-55`), los **adelanta**: los inserta ahí, porque el camión de todos modos
pasa por ahí (`:78-82`). Solo inserta si caben en el camión (`:58`) y si no se
pasa de la jornada (`:73-76`).

**Ejemplo.** Cromosoma `[A, D, B, C]`. Si el camino de A a D pasa por la puerta
de B, la reparación produce `[A, B, D, C]`: recoge B al pasar.

**El defecto conocido (H17).** El reloj `current_time` empieza en 0 (`:30`) y
nunca se reinicia al empezar un camión nuevo; solo se reinicia la carga
(`:99-101`). Como el cromosoma completo equivale a ~14 jornadas, después del
primer ~11% el reloj ya superó las 8 h y la condición de `:75` rechaza todas las
inserciones. En la práctica, la reparación solo funciona al inicio del cromosoma.

### 4.5 `evaluate_chromosome` — el fitness (`operators_genetic.py:108`)

Recorre el cromosoma **decodificándolo** en camiones. Para cada cliente
(`:138`):

1. **Penalización por deadheading** (`:142-147`): por cada cliente no visitado
   que esté en el camino hacia el siguiente cliente, suma **5,000** al fitness.
2. **¿Cabe en el camión actual?** (`:171`) Si hay capacidad y tiempo, lo agrega
   a la ruta y suma la distancia.
3. **Si no cabe por capacidad pero sí hay tiempo** (`:190-206`): el camión va al
   relleno, descarga y vuelve a este cliente (viaje intermedio al relleno).
4. **Si no hay tiempo**: cierra el camión (va al relleno) y **empieza un camión
   nuevo** desde el garaje (`:208-225`), sumando una penalización de **2,000** por
   camión extra (`:213`).

Al final, el último camión va al relleno y vuelve al garaje (`:227-232`).

Así, el fitness es:

```
fitness = km recorridos  +  5,000 × (eventos de deadheading)  +  2,000 × (camiones − 1)
```

Las velocidades usadas para el tiempo son simplificaciones (`:152-155`): si el
siguiente cliente está a ≤250 m se usa la velocidad de recolección (10 km/h); si
está más lejos, 40 km/h; desde el garaje o el relleno, 50 km/h.

**Por qué el fitness es casi todo penalización.** Con ~3,300 km de distancia real
y ~5,000 eventos de deadheading, las penalizaciones suman ~25 millones contra
~3,300 de kilómetros. El GA, en la práctica, minimiza eventos, no kilómetros.

### 4.6 Cruce: `greedy_subtour_crossover` (`operators_genetic.py:280`)

1. Elige un cliente al azar del padre 1 como **centro** (`:286`).
2. Toma los `k` clientes más cercanos a ese centro (`k=30` en `main.py`)
   (`:289-297`).
3. El hijo **copia del padre 1 las posiciones de esos clientes** (`:299-302`).
4. **Rellena los huecos con el resto de clientes en el orden del padre 2**
   (`:304-310`).

Idea: conservar un "barrio" bien ordenado de un padre y heredar el resto del otro.

### 4.7 Mutaciones

- **`mutate`** (`:315`): elige un cliente al azar y lo **intercambia** de posición
  con uno de sus 15 vecinos más cercanos.
- **`smart_inversion_mutation`** (`:339`): elige un tramo del cromosoma y lo
  **invierte** solo si eso acorta la distancia de ese tramo (`:361`). Es un paso
  del método conocido como 2-opt. Respeta el sentido de las calles, porque recalcula
  las distancias en el orden inverso (`:358-359`).

---

## 5. Reportes y exportación

- **`metrics.py`**: recalcula para la mejor solución los km de recolección frente
  a los de traslado, viajes al relleno, combustible, costos y cobertura. Simula
  el recorrido de nuevo por su cuenta (deuda técnica H12: la misma lógica está
  repetida en varias funciones).
- **`exporters.py`**: mapas HTML interactivos (Folium), capas GeoPackage para QGIS
  y un JSON con las rutas. Solo se ejecuta con `python main.py --export`.

---

## 6. Observaciones nuevas al leer el código

Estas no estaban en `TODO_MEJORAS.md`. Todas son **de lectura del código**; ninguna
se ha medido todavía.

1. **Los camiones intermedios no cuentan el regreso al garaje.** Al cerrar un
   camión (`operators_genetic.py:209-213`) se suma el viaje al relleno, pero no
   el regreso relleno→garaje; solo el último camión lo suma (`:230-231`). Cada
   camión extra subestima ~17.8 km. Sí se respeta en el chequeo de tiempo, así que
   no genera rutas imposibles, solo un kilometraje reportado menor.
2. **Clarke & Wright pierde su estructura de rutas.** Construye rutas
   respetando solo capacidad (`clarke_wright.py:77`), las concatena en una sola
   lista (`:84-87`) y luego `evaluate` vuelve a partirlas en camiones a su manera.
   Las rutas que Clarke & Wright armó no tienen por qué ser las que salen
   evaluadas.
3. **Dos categorías de demanda casi nunca se usan.** `_clasificar_poi` asigna
   `universidad` y `hogar_urbano` (`pipeline_demanda.py:64-65`, `:75-76`), pero
   `TAGS_POI` (`:29-34`) no descarga ni `amenity=university` ni
   `building=house/residential`. Solo se activan de rebote, si un POI descargado
   por otra etiqueta trae también esa (en la corrida con el límite oficial:
   `hogar_urbano` = 4 de 5,939 POIs). (Igual que `mercado_pequeno`, ya documentado.)
4. **La paralelización de `accesibilidad.py` no acelera.** Usa hilos
   (`ThreadPoolExecutor`), pero el cálculo es Python puro, y por el GIL de Python
   los hilos no corren cálculo en paralelo. Con el recorte nuevo el paso además
   debería ser redundante.
5. **`compactacion.py` puede ser lento sin necesidad.** Para cada par de clientes
   en la misma calle calcula un Dijkstra completo (`:106`) para luego solo
   preguntar si la distancia es ≤80 m. Un Dijkstra con límite de 80 m daría el
   mismo resultado mucho más rápido.
6. **El destino de una fusión podría no ser un cliente.** En
   `identificar_callejones` (`:46-51`) el "padre" de un callejón es su vecino, sea
   del tipo que sea. Si ese vecino es un nodo de tránsito o el garaje, la demanda
   se trasladaría a un nodo que no es cliente. Probablemente es raro, pero conviene
   comprobarlo con los datos reales.
7. **La demanda está dominada por 22 mercados.** Calculado con los conteos de la
   corrida del límite oficial (10,586 clientes, 60 t): la suma de pesos es
   ~195,600, de la cual 22 × 7,208.96 = ~158,600 (**81%**) son mercados. Es decir,
   ~48.6 t de 60 t van a 22 nodos (~2.2 t cada uno) y todo lo residencial recibe
   ~5%. La causa: el peso base de 1.0 es **por nodo**, no por hogar, mientras que
   el peso de un mercado es por establecimiento. Todo `amenity=marketplace` cuenta
   como "mercado grande".
8. **El piso de 1 kg descuadra el total y lo corrige un solo nodo.** Con ese
   reparto, un nodo de peso 1 recibiría ~0.31 kg, pero el piso lo sube a 1 kg
   (`pipeline_demanda.py:158`). La suma excede la meta en varias toneladas, y la
   diferencia se resta entera al nodo de mayor demanda (`:160-161`). Por eso el
   total impreso cuadra exacto, pero ese nodo podría quedar con demanda muy baja o
   incluso **negativa**. **Confirmado** con el límite oficial: demanda mínima
   −1,711.79 kg, y 9,293 de 10,586 clientes (88%) en el piso de 1 kg. Registrado
   como H18 en `TODO_MEJORAS.md`.
