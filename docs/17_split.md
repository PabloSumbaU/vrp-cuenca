# Fase 2 — D.5: partición óptima del cromosoma (`src/split.py`)

Atiende los hallazgos **H1** (la reparación y la evaluación cortaban el cromosoma
con reglas propias) y **H5** (las rutas de Clarke & Wright no se evaluaban tal como
se construyeron) del informe integrado. Es la representación "tour gigante +
*split*" de Prins (2004), adaptada a camiones con varios viajes al relleno por
jornada.

Pruebas sin conexión: `python -X utf8 tests\test_split.py` (17 pruebas).
Experimento: `python -X utf8 tests\comparar_split_sintetico.py`.
La versión anterior a este cambio es el commit `7566e58` (aptitud en costo).

## 1. Qué estaba mal

El cromosoma es una permutación de todos los clientes; no dice qué camión atiende
a cada uno. La evaluación heredada lo corta **mientras quepa**: agrega clientes al
camión hasta que ya no alcanza la jornada y entonces abre un camión nuevo. El
lugar del corte lo decide solo el momento en que se acaba el tiempo:

- Un camión puede cerrar con un cliente lejos del relleno cuando, unos clientes
  antes o después, habría un corte mucho más barato.
- Clarke & Wright construye rutas y las concatena; la evaluación las vuelve a
  cortar con su propio criterio, así que las rutas que diseñó se pierden (H5).

## 2. Qué hace el split

### 2.1 Modelo

Una **jornada** es un tramo consecutivo de la permutación, π[i..j−1], atendido por
un camión:

```
garaje → π[i] → … → (relleno → …)* → π[j−1] → relleno → garaje
```

Dentro de la jornada, el camión va al relleno cuando el siguiente cliente no cabe
en la carga (la misma regla de la decodificación heredada). Su costo es el de la
aptitud activa (`docs/16_aptitud_costo.md`):

```
costo(i, j) = c_km × km(i, j) + c_camión
```

y es factible si el tiempo total (traslados con las velocidades por umbral,
servicio, descargas, viaje final al relleno y regreso al garaje) no supera
`MAX_SHIFT_TIME`. Son exactamente las reglas de tiempo y distancia de
`evaluate_chromosome`.

### 2.2 Programación dinámica

```
V[0] = 0
V[j] = mín sobre i < j de  V[i] + costo(i, j)     si la jornada i..j-1 es factible
```

`V[n]` es el costo mínimo de cortar esa permutación en jornadas, y los
predecesores dan los cortes. Para cada inicio `i`, la jornada se extiende cliente
por cliente actualizando km, tiempo y carga en O(1); se detiene cuando el tiempo
acumulado ya no permite volver al garaje (el tiempo solo crece). El costo total es
O(n × L), con L el número de clientes que caben en una jornada.

Con `c_km` y `c_camión` de la aptitud en costo (0.974 USD/km y 179.03 USD), el
split elige dónde cortar comparando el costo de un camión más con los km que se
ahorran. Con la aptitud heredada usa 1 por km y 2,000 por camión.

**Por qué nunca es peor que la decodificación heredada.** El corte heredado es una
de las particiones factibles que la programación dinámica considera (mismas reglas
de tiempo, carga y descarga), así que el mínimo no puede costar más.

### 2.3 Lo que no optimiza: el lugar de las descargas

Dentro de una jornada, el camión descarga al llenarse. Elegir también el mejor
lugar para cada descarga exige una programación dinámica anidada (por cada
jornada candidata, otra sobre sus viajes). Su costo es del orden de
n × L_jornada × L_viaje ≈ 4,511 × 265 × 167 ≈ 2 × 10⁸ operaciones por evaluación
en el grafo común: decenas o cientos de milisegundos incluso compilado, para cada
individuo de cada generación.

Se probó primero una alternativa más barata, en dos niveles: cortar primero los
viajes por capacidad minimizando km y después agrupar los viajes en jornadas. Dio
**más camiones y mayor costo** que la decodificación heredada en los 6 cromosomas
de referencia (+1.4 % a +6 %). La razón es que los viajes se decidían sin conocer
las jornadas, y después no se podían agrupar sin dejar tiempo ocioso. Se
descartó.

La prueba de fuerza bruta mide cuánto se pierde por descargar al llenarse (sección
4).

### 2.4 Formato de salida

Las rutas tienen el mismo formato que las de la decodificación heredada: una lista
por camión, con el nodo del relleno intercalado en cada descarga intermedia. Por
eso `metrics.py`, `exporters.py`, `validar_cobertura` y el desglose de costos
funcionan sin cambios.

### 2.5 Eventos de deadheading

El split no recorre caminos: solo usa la matriz de distancias. Contar los eventos
de deadheading sí exige recorrerlos con `get_path`, que era la mayor parte del
costo de la evaluación heredada. Como la aptitud en costo no los usa
(`PENALTY_DEADHEADING_USD = 0`), la evaluación con split solo los cuenta cuando la
aptitud los necesita (modo heredado o penalización en USD mayor que 0).
`main.py` los cuenta para la mejor solución al reportarla.

`contar_eventos` cuenta los clientes pendientes en el camino **realmente
recorrido** (garaje o relleno → primer cliente de cada viaje, y entre clientes).
La evaluación heredada contaba el camino desde el cliente anterior aun cuando
después abría un camión nuevo (el defecto menor de "fronteras" de
`012_confirmacion_repair.md`). Por eso los conteos de ambas decodificaciones no
son idénticos.

### 2.6 La reparación

La reparación ("recoger al pasar") sigue disponible. Reordena el cromosoma
simulando camiones con la regla heredada, así que sus cortes internos no son los
del split. Funciona como una heurística de mejora: adelanta clientes que están en
el camino. `CONFIG['REPARAR']` (o `main.py --reparar no`) permite apagarla para
medir si sigue aportando (sección 5).

## 3. Cambios en el código

| Archivo | Cambio |
|---|---|
| `src/split.py` (nuevo) | `_split_kernel` (numba): programación dinámica y reconstrucción de jornadas y descargas. `preparar(vrp)`: matriz de distancias entre puntos de interés (se calcula una vez y se guarda en `vrp`). `decodificar(cromosoma, vrp)`: km y rutas. `pesos_aptitud()`: pesos de la aptitud activa. `contar_eventos(rutas, vrp)`. |
| `src/operators_genetic.py` | `evaluate_chromosome` usa el split cuando `CONFIG['DECODIFICACION'] = 'split'` (por defecto); el código heredado queda intacto para `'heredada'`. |
| `src/config.py` | `DECODIFICACION` (`'split'`), `REPARAR`. |
| `main.py` | `--decodificacion {split,heredada}`, `--reparar {si,no}`; los eventos de la mejor solución se cuentan al reportarla. |
| `tests/test_split.py` (nuevo) | 17 pruebas (sección 4). |
| `tests/comparar_split_sintetico.py` (nuevo) | Experimento de la sección 5. |
| `tests/humo_main_sintetico.py` (nuevo) | Corre `main.py` completo sobre el grafo sintético, sin el grafo común ni Overpass; acepta los argumentos de `main.py`. |
| `tests/test_aptitud_costo.py`, `test_correcciones_ga.py`, `test_reparacion_grafo_real.py`, `test_confirmar_repair.py` | Fijan `DECODIFICACION = 'heredada'`: validan la decodificación heredada o la reproducen. |

Memoria: `preparar` guarda una matriz de (n + 2)² distancias, unos 163 MB con
4,511 clientes, además de la matriz de `VRPSystem`.

### Pseudocódigo (reemplaza la decodificación del algoritmo 1 del informe)

```
función Split(π):                         ▷ π: permutación de los n clientes
    V[0] ← 0;  V[1..n] ← ∞
    para i ← 0 hasta n−1, si V[i] < ∞:
        km ← d(g, π[i]);  T ← d(g, π[i]) / v_vacío + s(π[i]);  L ← q(π[i]);  j ← i
        repetir:
            si T + d(r, g)/v_regreso > H: salir                ▷ ninguna jornada más larga cabe
            si T + d(π[j], r)/v_lleno + d(r, g)/v_regreso ≤ H:  ▷ cerrar tras π[j]
                c ← V[i] + c_km · (km + d(π[j], r) + d(r, g)) + c_camión
                si c < V[j+1]: V[j+1] ← c;  P[j+1] ← i
            si j = n−1: salir
            k ← π[j+1]
            si L + q(k) ≤ Q:                                 ▷ sigue en el mismo viaje
                km ← km + d(π[j], k);  T ← T + t(π[j], k) + s(k);  L ← L + q(k)
            si no:                                           ▷ descarga y vuelve
                km ← km + d(π[j], r) + d(r, k)
                T ← T + d(π[j], r)/v_lleno + d(r, k)/v_vacío + s(k);  L ← q(k)
            j ← j + 1
    reconstruir las jornadas desde n siguiendo P; dentro de cada una, descargar
    antes de cada cliente que no cabe en la carga
    devolver V[n] (+ γ · máx(0, camiones − C_máx))
```

`t(u, v)` usa la velocidad de recolección si d(u, v) ≤ δ y la de traslado si no,
como en el informe (tabla 9).

## 4. Validación (`tests/test_split.py`, 17/17)

1. **Factibilidad** (12 cromosomas: los 6 de referencia y 6 aleatorios reparados).
   Un simulador independiente, escrito en la prueba con las reglas de la
   evaluación, comprueba que cada viaje respeta la capacidad, cada jornada
   respeta las 8 h y los clientes aparecen en el orden del cromosoma.
2. **Km y costo exactos.** Los km del split coinciden con el recorrido completo de
   cada camión, y el costo minimizado coincide con la aptitud reportada.
3. **Nunca peor que la decodificación heredada.** En los 12 cromosomas, el costo
   bajó entre 0.6 % y 4.3 % (promedio 2.1 %).
4. **Óptimo exacto de su modelo.** En 15 instancias de 9 clientes, con capacidad y
   jornada reducidas para forzar cortes (3.6 jornadas por instancia en promedio),
   el split coincide con la fuerza bruta sobre las 256 particiones posibles.
5. **Informativo, descargas libres.** Contra la fuerza bruta sobre jornadas y
   descargas (3⁸ = 6,561 combinaciones), el split pierde en promedio 0.01 % y
   como máximo 0.20 % (igual en 14 de 15). Estas instancias tienen pocas descargas
   intermedias (0.4 en promedio), así que es una medición débil; en el grafo
   común, con ~1.5 viajes por jornada, la diferencia puede ser mayor.
6. **Velocidad.** 4.2 ms por cromosoma frente a 25.9 ms de la decodificación
   heredada (3,219 clientes).
7. Con la aptitud heredada, los eventos se cuentan y se suman a la aptitud.

**`main.py` de punta a punta** (`tests/humo_main_sintetico.py`, grafo sintético,
sin Overpass): termina con cobertura completa en ambos modos (`split` y
`--decodificacion heredada --aptitud heredada`); los km del reporte de
`metrics.py` coinciden con los del split (2,152.26 km), y el punto de control
guarda el modo de aptitud y el desglose de costos.

## 5. Resultados en el grafo sintético

`tests/comparar_split_sintetico.py`: 3,219 clientes, 217 t, población 12, 40
generaciones, aptitud en costo. Las tres variantes parten de la **misma población
inicial** y la misma semilla.

| Semilla | Variante | Costo inicial (USD) | Costo final (USD) | Km | Camiones | Eventos | s/generación |
|---|---|---|---|---|---|---|---|
| 42 | A. heredada + reparación | 4,953.1 | 4,217.7 | 2,124.9 | 12 | 91 | 1.07 |
| 42 | **B. split + reparación** | 4,740.5 | **4,039.5** | **1,942.0** | 12 | 6 | **0.71** |
| 42 | C. split sin reparación | 6,473.8 | 6,458.2 | 3,506.3 | 17 | 7,056 | 0.25 |
| 1 | A. heredada + reparación | 4,774.0 | 4,523.8 | 2,255.4 | 13 | 71 | 1.12 |
| 1 | **B. split + reparación** | 4,740.1 | **4,255.5** | **1,979.9** | 13 | 23 | **0.72** |
| 1 | C. split sin reparación | 6,437.9 | 6,399.3 | 3,445.9 | 17 | 6,820 | 0.23 |
| 7 | A. heredada + reparación | 4,953.1 | 4,532.9 | 2,264.7 | 13 | 26 | 1.10 |
| 7 | **B. split + reparación** | 4,740.5 | **4,155.6** | **2,061.1** | **12** | 56 | **0.72** |
| 7 | C. split sin reparación | 6,528.3 | 6,515.8 | 3,565.5 | 17 | 7,277 | 0.25 |

**B frente a A** (el cambio de este paso):

- **Costo final 4.2–8.3 % menor** en las tres semillas, con 8.6–12.2 % menos km y
  los mismos camiones o uno menos.
- **Un tercio menos de tiempo por generación** (0.71–0.72 s frente a 1.07–1.12 s),
  porque la evaluación ya no recorre caminos. La reparación es ahora la parte
  más cara de la generación.
- Desde la generación 0 el costo ya es menor (4,740 frente a 4,953 USD con la misma
  población): el split corta mejor las mismas permutaciones.

**C (sin reparación)**: es la variante más rápida, pero el costo casi no baja
(−0.2 % a −0.6 % en 40 generaciones) y termina 50–60 % más cara que B. El split
decide los cortes, pero no reordena; sin la reparación, el cruce y las mutaciones
no logran ordenar a los clientes por sí solos. **La reparación se mantiene
activa por defecto** (`REPARAR = True`). Esto también indica que los operadores
genéticos aportan poco por sí mismos, lo que conviene revisar (D.4).

Es un grafo sintético en cuadrícula y una corrida corta; falta repetirlo en el
grafo común.

## 5b. Grafo común (25 oct)

Corridas del equipo con población 20, 30 generaciones y semilla 42 (detalle en
`16_aptitud_costo.md`, sección 5b).
Las dos corridas del 25 de octubre se hicieron con la versión de D.3 (commit
`7566e58`), **anterior al split**: ambas usan la decodificación heredada. Por eso
no miden todavía el efecto del split.

| Corrida | Aptitud | Decodificación | Camiones | Viajes | Km | CO2 (t) | Costo (USD) |
|---|---|---|---|---|---|---|---|
| 16 oct (programa corregido, antes de la fase 2) | heredada | heredada | 26 | — | 6,452.7 | 14.6 | 10,939 |
| 25 oct, `--aptitud heredada` | heredada | heredada | 26 | 38 | 6,411.1 | 14.5 | 10,898 |
| **25 oct, aptitud en costo** | **costo** | **heredada** | **17** | **30** | **3,320.8** | **7.5** | **6,278** |

**Corrida con el split (25 oct, versión actual).** `main.py` con los valores por
defecto: población 20, **50 generaciones** (no 30), semilla 42. Dos diferencias con
la corrida "aptitud en costo" de la tabla:

- **La demanda no es idéntica**: 318.9 t frente a 318.4 t. Los establecimientos se
  volvieron a descargar de OpenStreetMap y cambiaron entre corridas (restaurantes
  1,585 frente a 1,552; comercios 3,881 frente a 3,717). Ver el pendiente de fijar
  los establecimientos en un archivo (`TODO_MEJORAS.md`, Bloque A).
- **Más generaciones**; para comparar se usa la generación 30.

| | Corte heredado (D.3), gen. 29 | Split, gen. 30 | Split, gen. 49 (final) |
|---|---|---|---|
| Costo (USD) | 6,278 | 6,262.39 | **6,253.30** |
| Km | 3,320.8 | 3,305.3 | **3,295.96** |
| Camiones / viajes | 17 / 30 | 17 / — | **17 / 30** |
| CO2 (t) | 7.5 | — | 7.48 |

Desglose final: combustible 2,280.07 USD, mantenimiento 929.80, tripulación
3,043.43; 732.44 gal; 39 eventos; cobertura completa de los 10,586 puntos.

Lectura:

- **En el grafo común, el efecto del split sobre el costo es pequeño**: −0.24 % de
  costo y −0.47 % de km a igual número de generaciones, dentro de lo que puede
  explicar el cambio de demanda. En el grafo sintético fue 4–8 %. Una explicación
  plausible, no medida: en el grafo real casi todos los viajes salen llenos (11 de
  los 17 camiones hacen 2 o 3 viajes de ~12 t) y la jornada se agota; con tan poco
  margen, cortar en otro lugar ahorra poco.
- **El algoritmo genético casi no mejora la solución inicial**: −0.9 % en 50
  generaciones (6,311 → 6,253 USD). La mejor solución es, en la práctica, la
  población inicial reparada y cortada. Es la misma señal del grafo sintético
  (sección 5, variante C) y la evidencia principal para D.4.
- **Persiste el problema de orden**: 6 camiones hacen un solo viaje de 174.5 km en
  promedio, frente a 80.8 km por viaje en los camiones de varios viajes. El camión
  7 trabaja solo 4 h 14 min con 9.2 t: es el resto del final del cromosoma.
- **Tiempo**: 7.2 s por generación (1.2 min cada 10). La población inicial tomó
  12.5 min, casi todo vecino más cercano (B.6).

## 6. Limitaciones y pendientes

- Las descargas siguen la regla "al llenarse" (sección 2.3).
- El límite de flota sigue siendo una penalización: el split no limita el número de
  jornadas. Una variante con un índice extra por número de camiones lo haría
  exacto, a costo de multiplicar el cálculo por 28.
- La reparación usa sus propios cortes (sección 2.6).
- En el grafo común su efecto sobre el costo es pequeño (−0.24 %, sección 5b). Su
  utilidad principal es dar una evaluación más rápida y una base para mejorar el
  orden (D.4), que es lo que hoy limita la solución.

## Fuentes

- C. Prins, "A simple and effective evolutionary algorithm for the vehicle routing
  problem", *Computers & Operations Research*, 31(12), 1985–2002, 2004.
