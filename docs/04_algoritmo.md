# Algoritmo genético

Este documento explica cómo `main.py` busca las rutas: la matriz de distancias,
qué es un cromosoma, cómo se arma la población inicial, la reparación, el corte en
camiones (*split*), los operadores y el bucle evolutivo. La función de aptitud y
sus parámetros de costo están en [05_costos.md](05_costos.md).

## 1. El problema

Hay miles de clientes (paradas con basura), un **garaje** del que salen los
camiones y un **relleno** donde descargan. Hay que decidir **qué camión visita qué
clientes y en qué orden**. Es demasiado grande para resolverlo de forma exacta, así
que se usa un algoritmo genético: encuentra soluciones buenas, aunque no
necesariamente la óptima.

Parámetros operativos (`src/config.py`):

| Parámetro | Valor | Qué es |
|---|---|---|
| `MAX_CAPACITY` | 12 t | Carga máxima de un camión por viaje |
| `MAX_SHIFT_TIME` × (1 − `OFF_ROUTE_FRACTION`) | 8 h × 0.85 = 6.8 h | Jornada efectiva de una ruta (un turno), incluidos el viaje final al relleno y el regreso al garaje |
| `MAX_COLLECTION_TIME` | 4 h | De la llegada al primer cliente al fin del último (una ventana de la EMAC) |
| `MAX_TRUCKS` | 28 | Rutas por horario. Cada "camión" de la evaluación es una ruta |
| `SPEED_EMPTY_TO_ZONE` | 13.9 km/h | Desde el garaje o el relleno hasta el primer cliente del viaje |
| `SPEED_COLLECTING` | 3.8 km/h | Entre clientes a ≤ `COLLECTING_THRESHOLD_KM` (0.25 km); incluye las paradas |
| `SPEED_DEADHEAD` | 13.9 km/h | Entre clientes más alejados |
| `SPEED_FULL_TO_LANDFILL` | 20.4 km/h | Del último cliente del viaje al relleno |
| `SPEED_RETURN_EMPTY` | 20.4 km/h | Del relleno al garaje |
| `STOP_TIME_SEC` + `SERVICE_SEC_PER_KG` | 0 | Tiempo de servicio de cada parada (incluido en la velocidad de recolección) |
| `LANDFILL_TIME_H` | 20 min | Tiempo en el relleno en cada viaje |

Fuentes y alternativas de cada valor: [parametros.md](parametros.md).

### Simulación de un camión (`src/simulacion.py`)

Las reglas de tiempo y distancia están en un solo módulo:

| Función | Qué hace |
|---|---|
| `velocidad(origen, destino, km, garaje, relleno)` | Velocidad del tramo: al garaje, de regreso; desde el garaje o el relleno, vacío; al relleno, lleno; entre clientes, de recolección si están a ≤ 0.25 km y de traslado si no |
| `servicio_h(q)` | Tiempo de servicio de una parada con *q* toneladas |
| `jornada_efectiva_h()` | Horas disponibles por ruta: `MAX_SHIFT_TIME` × (1 − `OFF_ROUTE_FRACTION`) |
| `factible(sim)` | La ruta cabe en la jornada efectiva, su recolección en `MAX_COLLECTION_TIME` y cada viaje en la capacidad |
| `simular_camion(vrp, ruta)` | Recorre la jornada completa: garaje → clientes → (relleno → clientes)* → relleno → garaje. Devuelve cada tramo, cada parada con su hora de llegada, cada viaje (clientes, carga, km, duración) y los totales (km por sección, horas, carga) |

**Quién usa cada parte:**
- `simular_camion` es la referencia de todos los reportes: la consola
  (`metrics.py`), el reporte HTML y el JSON de `--export`.
- La reparación usa `velocidad` y `servicio_h`.
- El split está compilado con numba y no puede llamar a estas funciones. Aplica las
  mismas reglas, y `tests/test_split.py` comprueba que sus km y horas coinciden con
  `simular_camion`.
- `tests/test_simulacion.py` compara `simular_camion` con un simulador escrito a mano
  en la prueba, también con otros valores de los parámetros.

Cualquier regla nueva (tiempo de descarga en el relleno, tiempos fijos, ventanas
horarias) se agrega aquí y en el kernel del split.

## 2. Distancias y caminos (`src/vrp_problem.py`)

`VRPSystem(G, clientes, demandas_kg, garaje, relleno)` hace lo siguiente:

1. Guarda la demanda de cada cliente en toneladas, en los atributos `demanda` y
   `demand` del nodo.
2. Verifica que haya camino entre el garaje y el relleno. Si no lo hay, se detiene.
3. Arma la matriz de adyacencia dispersa de scipy. Si dos aristas unen los mismos
   nodos en el mismo sentido, se queda con **la más corta**: `csr_matrix` sumaría
   sus longitudes. En el grafo común hay 66 casos.
4. Ejecuta **Dijkstra (scipy) desde cada punto de interés** (clientes, garaje y
   relleno) hacia todos los nodos del grafo. Guarda las distancias y la matriz de
   predecesores.

Todo el resto del programa usa dos consultas:

- `get_dist_km(u, v)`: distancia en km por la red. `u` debe ser un punto de
  interés; si no lo es, o si no hay camino, devuelve `inf`.
- `get_path(u, v)`: la lista de nodos del camino, reconstruida hacia atrás con los
  predecesores en Python.

Con 4,255 clientes, las distancias ocupan unos 4,257 × 10,652 valores de 8 bytes
(~360 MB), y los predecesores, la mitad.

## 3. Representación

| Término | En este código |
|---|---|
| **Cromosoma / individuo** | Una lista con **todos los clientes en un orden**. No dice qué camión atiende a cada uno |
| **Decodificar** | Cortar esa lista en jornadas de camión, con sus descargas en el relleno (sección 6) |
| **Ruta** | Lista de clientes de un camión. Con más de un viaje permitido (`MAX_VIAJES_POR_RUTA` > 1), lleva el nodo del relleno intercalado en cada descarga intermedia. El viaje final al relleno y el regreso al garaje no se escriben |
| **Aptitud** | Costo de la solución, a minimizar (USD por defecto) |
| **Deadheading** | Pasar por delante de un cliente todavía no visitado sin recogerlo |

## 4. Población inicial (`main.py`)

| Individuos | Cómo se generan | Parámetros |
|---|---|---|
| 5 | **Clarke & Wright** (`clarke_wright_numba.generate_cw_chromosome_numba`). Uno es determinista y 4 ignoran al azar el 15 % de los ahorros | `CW_INDIVIDUALS`, `CW_RANDOMNESS` |
| 40 % de la población | **Vecino más cercano** (`create_nearest_neighbor_individual`): desde el garaje, ir a un cliente elegido al azar entre el 20 % más cercano de los no visitados | `NN_FRACTION`, `NN_RANDOMNESS` |
| El resto | **Aleatorios** (`create_individual`) | — |
| 1 o más (opcional) | **Planes iniciales** (`main.individuo_inicial`, `--inicial`): las paradas de una solución guardada o de otro algoritmo, en su orden, con sus nodos traducidos a nuestras paradas; cada uno reemplaza a un individuo del final | `semana.py` lo usa en el día `otro` (abajo) y con `--inicial-de` ([10_interfaz_resultados.md](10_interfaz_resultados.md)) |

### Clarke & Wright

**Algoritmo:**
- Empieza con una ruta por cliente y une rutas en el orden en que más distancia se
  ahorra, sin superar la capacidad.
- El ahorro de unir *i* con *j* es
  *d*(garaje, *i*) + *d*(*j*, garaje) − *d*(*i*, *j*).
- Como el grafo es dirigido, se calculan los dos órdenes de cada par y se conserva
  el de mayor ahorro.

**Versión compilada** (`clarke_wright_numba.py`), la que usa `main.py`:
- Calcula los ahorros con un kernel numba paralelo y une rutas con listas enlazadas.
- Con `randomness=0`, da el **mismo cromosoma** que la versión en Python
  (`clarke_wright.py`); lo comprueba `tests/test_cw_numba.py`.
- Con `randomness > 0`, la secuencia aleatoria es otra, aunque igual de
  reproducible con `--seed`.
- **Tiempo:** 4.7 s con 4,799 clientes, frente a unos 5 min estimados para la
  versión en Python.
- **Memoria:** el pico es de ~0.7–1 GB (estimado).
- **Acoplamiento:** `_distance_arrays()` lee atributos internos de `VRPSystem`
  (`_dist_matrix`, `_interest_pos`, `_node_to_idx`).

**Por qué solo en la población inicial (Hito 7).** El profesor pidió mejorar el
algoritmo con Clarke & Wright. Se revisó dónde más podría ayudar:
- En un genético con split, C&W solo aporta el **orden** de las paradas: el split
  vuelve a cortar el recorrido en rutas respetando la capacidad y las 4 h. Por eso
  un C&W que controle el tiempo, o que calcule los ahorros contra el relleno,
  cambiaría poco: ese control ya lo hace el split.
- **Unir rutas al estilo C&W** como búsqueda local tampoco sirve donde quedan rutas
  de más: son zonas que limitan por tiempo, y dos rutas de ~3.5 h de recolección no
  caben en una ventana de 4 h.
- **Cuánto margen hay.** Con las corridas por zona (D11), 13 de 16 instancias usan
  las rutas de un viaje (techo de t ÷ 12). Las otras 3 son días `otro` que limitan
  por tiempo, con un piso aproximado de techo(horas de recolección ÷ 4): zona 5,
  6 rutas (20.6 h → 6); zona 8, 5 (16.5 h → 5); zona 3, 7 (23.4 h → 6). Como mucho
  sobra una ruta en la zona 3, unos 350 USD por semana (< 1 %).
- Conclusión: C&W se queda como semilla de la población inicial, que es el uso
  habitual en este esquema (Prins, 2004). No se reporta "C&W solo" frente al
  genético: otro grupo trabaja con C&W puro, y esa comparación le corresponde.

### Arranque en caliente del día `otro`

Las paradas de una zona son las mismas todos los días; el día `otro` solo tiene
menos basura (2 días acumulados en vez de 3). La mejor solución del primer día
(`semana.mejor_primero`, la semilla de menor costo) entra como un individuo de la
población inicial del día `otro` (`main.py --inicial`):
- El split la vuelve a cortar con la basura del día `otro`. Los cortes del primer
  día siguen siendo factibles (menos carga, mismas calles), así que el día `otro`
  no puede costar más que el primero (`tests/test_zonas.py`, sección 7).
- Resultado (Hito 7, 3 semillas): la semana baja 0.3 % (36,931 frente a 37,047
  USD); mejoran 5 zonas y empeoran 3 por menos de 6 USD, que es la variación entre
  corridas. La zona 8 ya no sale más cara el día `otro` (1,318.68 frente a 1,320.90
  USD del primer día). La zona 3 sigue con 7 rutas.
- `semana.py --sin-arranque` lo apaga. El JSON de la corrida guarda el archivo de
  partida en `inicial`.

## 5. Reparación (`repair_chromosome`)

**Idea:** si el camino hacia el siguiente cliente pasa por la puerta de clientes que
todavía no se visitaron, el camión los recoge al pasar.

**Ejemplo:** en el cromosoma `[A, D, B, C]`, si el camino de A a D pasa por B, la
reparación lo convierte en `[A, B, D, C]`.

La reparación simula los camiones, **cada uno con su propio reloj y su propia
carga**. Para cada cliente pendiente:

1. **Decide de dónde sale el camión**, llenándolo mientras quepa:
   - desde el último cliente, si el nuevo cabe en carga y jornada;
   - desde el relleno, si falta capacidad pero hay tiempo para descargar y volver;
   - si no, desde el garaje, con un camión nuevo (reloj y carga en 0).
2. **Recorre el camino** desde ese punto y agrega los clientes pendientes que caben
   en la carga y en la jornada **de ese camión**.
3. **Atiende al cliente.**

Sobre el modelo:
- La reparación es lo que modela que el camión **recoge al pasar**. Por eso el
  deadheading no se penaliza en la aptitud en costo.
- Sus cortes internos no son los definitivos, porque los decide el split después.
  Funciona como una heurística de mejora.
- Se puede apagar con `--reparar no`, pero el costo final sube 50–60 % (sección 9).
- **No es idempotente.** Reparar de nuevo un cromosoma ya reparado lo vuelve a
  cambiar. En el grafo sintético, una segunda pasada bajó el costo entre 1.7 % y
  4.6 % en 5 cromosomas, y una tercera ya no mejoró de forma consistente. Como
  `main.py` repara de nuevo a la élite en cada generación, parte de la mejora
  durante la corrida puede venir de ahí.

La reparación del código heredado usaba un único reloj para todo el cromosoma, que
nunca se reiniciaba al cambiar de camión, así que solo reparaba el primer ~11 % del
cromosoma (H1).

**Versión compilada.** `repair_chromosome` llama a `src/reparacion_numba.py`, que
hace lo mismo sobre arreglos (matriz de distancias del split y predecesores de
Dijkstra para los caminos). `repair_chromosome_python` queda como referencia, y
`tests/test_reparacion.py` comprueba que dan el mismo cromosoma, también con otros
parámetros.

**Operadores con numpy.** El vecino más cercano, el cruce y las dos mutaciones usan
la matriz de distancias del split en lugar de `get_dist_km`. Dan el mismo resultado
que sus versiones `*_python`, porque usan el mismo desempate, las mismas sumas de
izquierda a derecha y el mismo consumo del generador aleatorio. Con la misma
semilla, una corrida da lo mismo que antes, pero unas 10 veces más rápido.
Perfil con cProfile sobre el grafo sintético, en una zona de unas 1,000 paradas
con población 60 y 30 generaciones: de 87 s a 8 s, incluida la preparación.

## 6. Decodificación: cortar el cromosoma en camiones (`src/split.py`)

Es la representación "tour gigante + *split*" de Prins (2004), adaptada a camiones
que pueden hacer varios viajes al relleno en una jornada. Desde la decisión D12
(Hito 10) se permite **un solo viaje** por ruta (`MAX_VIAJES_POR_RUTA` = 1): es la
regla común de los grupos (3.6) y lo que dijo el chofer de la EMAC. Antes el split
dejaba descargar y seguir si cabía en la ventana; en las corridas de
`resultados/zona_cw` solo una ruta de 96 lo hacía (zona 2, primer día). Con un valor
mayor se recupera ese modelo, para la sensibilidad. El límite está en los tres
lugares que deciden o validan rutas: el split, la reparación y
`simulacion.factible`.

**Modelo.** Una jornada es un tramo consecutivo de la permutación, π[i..j−1]:

```
garaje → π[i] → … → (relleno → …)* → π[j−1] → relleno → garaje
```

- **Descargas:** dentro de la jornada, el camión va al relleno cuando el siguiente
  cliente no cabe en la carga, si le quedan viajes; si no, la jornada no puede
  seguir creciendo. Con un viaje por ruta, la jornada termina al llenarse.
- **Costo:** `w_km × km + w_camión`: 2.175 USD/km y 171.95 USD por camión, los
  mismos de la aptitud (`pesos_aptitud`).
- **Factibilidad:** la jornada es factible si
  - el tiempo total (traslados con las velocidades por umbral, servicio, 20 min en
    el relleno por viaje, viaje final al relleno y regreso al garaje) no supera la
    jornada efectiva, y
  - la recolección (de la llegada al primer cliente al fin del último, con las
    descargas intermedias) no supera `MAX_COLLECTION_TIME`.
  Los dos tiempos solo crecen al alargar la jornada, así que el kernel deja de
  extenderla en cuanto uno se pasa.

**Programación dinámica** (`_split_kernel`, compilada con numba):

```
función Split(π):                         ▷ π: permutación de los n clientes
    V[0] ← 0;  V[1..n] ← ∞
    para i ← 0 hasta n−1, si V[i] < ∞:
        km ← d(g, π[i]);  T ← d(g, π[i]) / v_vacío + s(π[i]);  L ← q(π[i]);  viajes ← 1;  j ← i
        repetir:
            si T + d(r, g)/v_regreso > H: salir                ▷ ninguna jornada más larga cabe
            si T + d(π[j], r)/v_lleno + d(r, g)/v_regreso ≤ H:  ▷ cerrar tras π[j]
                c ← V[i] + w_km · (km + d(π[j], r) + d(r, g)) + w_camión
                si c < V[j+1]: V[j+1] ← c;  P[j+1] ← i
            si j = n−1: salir
            k ← π[j+1]
            si L + q(k) ≤ Q:                                 ▷ sigue en el mismo viaje
                km ← km + d(π[j], k);  T ← T + t(π[j], k) + s(k);  L ← L + q(k)
            si no si viajes = V: salir                        ▷ sin viajes (D12): no cabe
            si no:                                           ▷ descarga y vuelve
                viajes ← viajes + 1
                km ← km + d(π[j], r) + d(r, k)
                T ← T + d(π[j], r)/v_lleno + d(r, k)/v_vacío + s(k);  L ← q(k)
            j ← j + 1
    reconstruir las jornadas desde n siguiendo P; dentro de cada una, descargar
    antes de cada cliente que no cabe en la carga
```

`t(u, v)` usa la velocidad de recolección si *d*(*u*, *v*) ≤ 0.25 km, y la de
traslado si no.

**Propiedades:**
- **Complejidad:** O(n × L), con L el número de clientes que caben en una jornada.
  Tarda ~4 ms por cromosoma con 3,822 clientes.
- **Nunca es peor que llenar el camión mientras quepa:** ese corte es una de las
  particiones que considera (comprobado en `tests/test_split.py`).
- **Es el óptimo exacto de su modelo:** coincide con la fuerza bruta en instancias
  pequeñas.
- **No optimiza el lugar de las descargas** dentro de la jornada; descarga al
  llenarse. Optimizarlo exige una programación dinámica anidada de unos 2 × 10⁸
  operaciones por evaluación a escala real.
  - Con fuerza bruta en instancias pequeñas, la pérdida es de 0.01 % en promedio
    (0.20 % como máximo), pero esas instancias tienen pocas descargas.
  - Una alternativa en dos niveles (primero los viajes, después las jornadas) dio
    más camiones y mayor costo, y se descartó.
- **No limita la flota:** el límite de 28 camiones se aplica como penalización en la
  aptitud.
- **Memoria:** `preparar(vrp)` calcula una vez la matriz (n + 2)² de distancias entre
  puntos de interés y la guarda en `vrp._split_datos` (~145 MB con 4,255
  clientes).

**Eventos de deadheading.** El split no recorre caminos: contarlos exige `get_path`,
que es lo más caro. La aptitud no los usa, así que la evaluación no los cuenta.
`main.py` los cuenta solo para la mejor solución, al reportarla
(`split.contar_eventos`), sobre el camino realmente recorrido.

## 7. Aptitud

`evaluate_chromosome` corta el cromosoma con el split y calcula
`costos.aptitud(km, camiones)`:

```
aptitud = 2.175 USD/km × km + 171.95 USD × camiones + 10⁷ × máx(0, camiones − 28)
```

Con `con_desglose=True` devuelve además `{'km', 'eventos', 'camiones'}`, con
`eventos = None`. El detalle de los parámetros y sus fuentes está en
[05_costos.md](05_costos.md).

## 8. Bucle evolutivo (`main.py`)

En cada generación:

1. **Reparar** cada individuo (si `REPARAR`), **decodificarlo y evaluarlo**. Se
   guarda la mejor solución vista, con sus km, eventos y camiones.
2. **Ordenar** la población por aptitud.
3. **Élite:** los `n_elite` mejores pasan sin cambios.
4. **Rellenar** con hijos:
   - se eligen dos padres al azar entre los `n_padres` mejores;
   - se cruzan (`greedy_subtour_crossover`);
   - con probabilidad `MUTATION_PROBABILITY`, se aplica una de las dos mutaciones
     (50 % cada una).
5. Guardar en `historial` la mejor aptitud, los camiones y los km de la generación.
6. Cada `CHECKPOINT_EVERY = 50` generaciones y al final, escribir la mejor solución
   en `resultados/`. Se escribe en un archivo temporal y después se renombra, para
   que una interrupción no lo deje a medias.
7. Cada 10 generaciones, imprimir el progreso.

Parámetros:
- `n_elite = round(ELITE_FRACTION × población)`, con `ELITE_FRACTION` = 1/6.
- `n_padres = round(PARENT_POOL_FRACTION × población)`, con `PARENT_POOL_FRACTION`
  = 1/2.
- Con población 60 dan 10 y 30, los valores fijos del código heredado. Con
  población 20 dan 3 y 10.
- `MUTATION_PROBABILITY` = 1.0: se muta a todos los hijos, como en el código
  heredado. Ajustarla es parte de la calibración pendiente.
- `--seed` fija `random` y `numpy` para todo el programa.

### Operadores

- **Cruce** (`greedy_subtour_crossover`):
  - elige un cliente al azar del padre 1 como centro;
  - toma sus `CROSSOVER_K_NEIGHBORS = 30` clientes más cercanos, midiendo ida más
    vuelta;
  - copia esos clientes del padre 1, en sus mismas posiciones;
  - rellena los huecos con el resto de los clientes, en el orden del padre 2.

  La idea es heredar un barrio bien ordenado de un padre y el orden general del
  otro.
- **`mutate`:** intercambia un cliente al azar con otro, elegido al azar entre los
  15 clientes más cercanos a él por la red.
- **`smart_inversion_mutation`:**
  - elige un tramo del cromosoma y lo invierte solo si eso acorta la distancia del
    tramo (un paso de 2-opt);
  - recalcula las distancias en sentido inverso, porque las calles tienen sentido;
  - mide en km, no en la aptitud;
  - usa el garaje como vecino del inicio del cromosoma y el relleno como vecino del
    final.

El cruce y `mutate` ordenan, en cada llamada, las distancias a todos los clientes
para usar solo 30 o 15.

### Rendimiento (Hito 9)

El bucle de `main.py` da las mismas soluciones que antes (misma semilla, mismas
rutas y mismo historial; `tests/test_rendimiento.py`), en menos tiempo:

- **Cromosomas como posiciones.** La población son arreglos de posiciones en la
  matriz de distancias (`split.preparar`). La reparación (`repair_posiciones`) y el
  split (`decodificar_pos`) los reciben sin convertir nodo por nodo, y los
  operadores trabajan sobre ellos (`cruce_pos`, `mutar_pos`, `inversion_pos`), con
  el mismo consumo del generador aleatorio que los anteriores.
- **Caché de evaluaciones** (`src/evaluador.py`): un cromosoma que ya se evaluó en
  la generación actual o en la anterior no se vuelve a reparar ni a evaluar. La
  clave es el cromosoma que entra, así que el resultado es el mismo aunque la
  reparación no sea idempotente.
- **Rutas solo para la mejor solución.** El split devuelve los cortes; las listas de
  nodos se arman solo cuando hay una mejor solución.
- **Los k más cercanos sin ordenar todo** (`_k_menores`).

Medido en el grafo sintético (zona 3 primer día, población 20, 500 generaciones):
el bucle pasa de ~11 s a ~3.4 s (unas 3 veces más rápido); la zona 7, de ~5 s a
~1.4 s. Lo que queda es casi todo el split compilado, que ya es O(n·L). Con el grafo real (zona 3, primer día, 619 clientes, 300 generaciones): de ~22 s a
9.8 s, con las mismas rutas; el 43 % de las evaluaciones sale de la caché.

`semana.py --paralelo N` corre N corridas a la vez, cada una en su proceso
(primero los días `primero` y después los `otro`, por el arranque en caliente). Los
resultados no cambian: cada corrida tiene su semilla. Cada proceso carga el grafo,
así que N depende de los núcleos y de la memoria del computador.

## 9. Evidencia de las decisiones de diseño

Corridas cortas (población 12–20, 30–50 generaciones), hechas antes de pasar al
reparto equitativo: demanda por puntos de 318 t, 4,511 clientes y diésel a
0.974 USD/km. El código con el que se compararon ya no está en el repositorio.
Indican tendencias, no magnitudes.

**Aptitud en costo frente a la del código heredado** (km + 5,000 por evento de
deadheading + 2,000 por camión):
- *Grafo sintético* (3 semillas, misma población inicial): la solución final es
  **32–38 % más barata**, con 39–46 % menos km y 4–5 camiones menos.
- *Grafo común:* 17 camiones y 6,278 USD, frente a 26 camiones y 10,898 USD.
- Con la aptitud heredada, 17 de 26 camiones hacían un solo viaje con 5.9 t en
  promedio: agregaba camiones casi vacíos para evitar eventos de deadheading.

**Split frente a llenar el camión mientras quepa:**
- *Grafo sintético:* costo final **4–8 % menor**, 9–12 % menos km y un tercio menos
  de tiempo por generación.
- *Grafo común:* −0.24 % de costo a igual número de generaciones; el efecto es
  pequeño. Una explicación plausible, no medida: casi todos los viajes salen llenos
  y la jornada se agota, así que cortar en otro lugar ahorra poco.

**La reparación sigue haciendo falta.** Sin ella (split sin reparación), el costo
casi no baja durante la corrida (−0.2 % a −0.6 % en 40 generaciones) y termina
**50–60 % más caro**. El split decide los cortes pero no reordena, y el cruce y las
mutaciones no logran ordenar a los clientes por sí solos.

**El algoritmo genético mejora poco la solución inicial.**
- En el grafo común, la mejor solución bajó solo 0.9 % en 50 generaciones; en la
  práctica es la población inicial, reparada y cortada.
- Persiste un problema de orden: los camiones de un solo viaje recorren ~175 km en
  ese viaje, frente a ~80 km por viaje de los demás. Son los clientes dispersos del
  final del cromosoma.
- Es la principal línea de mejora ([08_pendientes.md](08_pendientes.md)).

**Rendimiento** (grafo común, 4,511 clientes, población 20):
- ~7.2 s por generación.
- La población inicial tarda ~12.5 min, casi todo en vecino más cercano.
- Una corrida de población 60 y 2,500 generaciones llevaría muchas horas.

## 10. Identificadores en los comentarios del código

Los comentarios del código citan los defectos del código heredado con estos
identificadores:

| Id | Qué designa | Dónde se resolvió |
|---|---|---|
| H1 | La reparación usaba un único reloj para todo el cromosoma | `repair_chromosome` (sección 5) |
| H2 | Reparto de demanda con meta arbitraria, concentración en mercados y demanda negativa | `demanda.py`: reparto equitativo ([02_demanda.md](02_demanda.md)) |
| H3 | Solo el último camión sumaba el regreso al garaje; la flota no tenía límite | `split.py`, `costos.aptitud` |
| H4 | La aptitud no medía el costo real | `costos.py` ([05_costos.md](05_costos.md)) |
| H5 | Las rutas de Clarke & Wright se volvían a cortar con otro criterio | `split.py` |
| H6 | Parámetros escritos en el código; élite y padres fijos; probabilidad de mutación sin efecto | `config.py`, `main.py` |
| H7 | Distancias en diccionarios de Python (decenas de GB) | `vrp_problem.py` (scipy) |
| H8 | Fallos silenciosos (p. ej., garaje y relleno sin conexión) | `vrp_problem.py` |
| H10 | Compactación con dos Dijkstra completos por par | `compactacion.py` (búsqueda acotada) |
| H12 | Simulación del camión repetida en varias funciones | `simulacion.py` (sección 1) |
| H13 | Salida no UTF-8, sin puntos de control, varias semillas | `main.py` |
| H14 | Configuración interactiva por consola | Argumentos de línea de comandos |
| D.5 | La partición óptima del cromosoma (no es un defecto, sino una mejora) | `split.py` |

## Fuentes

- C. Prins, "A simple and effective evolutionary algorithm for the vehicle routing
  problem", *Computers & Operations Research*, 31(12), 1985–2002, 2004.
- B. Golden y R. Wong, "Capacitated arc routing problems", *Networks*, 11(3),
  305–315, 1981. La recolección por calles completas es formalmente un problema de
  ruteo por arcos (CARP). El modelo por nodos con recolección al pasar es una
  aproximación.
