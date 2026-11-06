# Paso 4 (v3) — Compactación corregida (`src/compactacion.py`)

> **Actualizado (noviembre 2026).** Con la basura en las esquinas
> (`docs/18_demanda_esquinas.md`), la regla de callejones ya no hace falta: la
> basura de un callejón va a su esquina de entrada al ubicarla. Se mantiene la regla
> "misma calle, ≤ 80 m en ambos sentidos", ahora entre esquinas
> (`compactar_esquinas`). La entrega dividida (sección 4), la cobertura (5) y las
> aristas paralelas (6) siguen igual. La compactación descrita aquí se usa con
> `main.py --ubicacion puntos`.

**Entregado** como corrección 3 del informe integrado (26 oct).

Corrige parte del hallazgo **H10** (velocidad) y dos defectos no documentados
antes. Las reglas de compactación no cambian. Con
`compactar(..., exigir_destino_cliente=False)` se reproduce la v2 exactamente
(`main.py --demanda heredada` lo hace).

## 1. Velocidad: búsqueda acotada (H10)

- **Antes**: para cada par de puntos con el mismo nombre de calle, dos Dijkstra
  completos (ida y vuelta) para preguntar si la distancia es ≤ 80 m. Tiempo
  medido: **22.8 de 43.5 minutos** de la ejecución completa.
- **Ahora**: una búsqueda por punto, acotada a 80 m
  (`single_source_dijkstra_path_length(..., cutoff=80)`). Un par se fusiona si
  cada uno está en el alcance del otro.
- **Por qué el resultado es idéntico**: "b está en la búsqueda acotada desde a"
  es, por definición, "distancia(a, b) ≤ 80". El representante de cada grupo se
  elige con el mismo criterio que la v2.
- **Validación**: en el grafo sintético de prueba, los grupos coinciden con los de
  un cálculo independiente con Dijkstra completo por par (1,610 pares).
  **En el grafo real** (`python src\compactacion.py`, 16 oct): **10,586 → 4,511
  puntos**, igual que la v2 original, con los mismos 2,254 callejones y 3,821
  fusiones laterales, en **0.7 segundos** frente a **22.8 minutos** (unas 2,000
  veces más rápido).

## 2. Destino de un callejón que no es punto de recolección (nuevo)

- **Defecto**: la regla de callejones sigue la cadena hasta la primera
  intersección real, sea del tipo que sea. Si esa intersección es un nodo de
  tránsito (fuera del límite urbano), el garaje o el relleno, la basura del
  callejón se trasladaba a un nodo que no es punto de recolección, y ese nodo
  pasaba a tratarse como cliente: un punto fuera de la zona urbana o, en el peor
  caso, el propio garaje o relleno con demanda.
- **Corrección**: en ese caso, el callejón queda como su propio punto. El programa
  informa cuántos casos hubo.
- **Validación**: caso construido en la prueba (un callejón colgado de un nodo de
  tránsito): la v2 lo fusiona en el tránsito y la v3 lo conserva.
- **En el grafo real: 0 casos.** El defecto existe en el código pero no afecta al
  grafo común, porque el recorte deja muy pocos nodos de tránsito (64) y todos
  forman parte del corredor al relleno. La corrección se mantiene porque protege
  ante otro grafo o zona.

## 3. Regla "misma calle": de cualquier sentido o solo de un sentido

- La v2 junta los nombres de las calles de un sentido y de doble sentido, así que
  la regla aplica a cualquier calle. El grupo que trabaja el otro algoritmo genético
  usa solo calles de un sentido. **No se pudo verificar cuál era la regla del
  código original**: el archivo original no está en el repositorio.
- **Análisis**: la regla exige ≤ 80 m **en ambos sentidos**. En una calle de un solo
  sentido, volver de b a a obliga a rodear la manzana, que casi siempre supera los
  80 m, así que la regla restringida casi nunca fusiona nada. En el grafo de prueba,
  la variante "solo un sentido" deja 4,829 puntos frente a 3,219.
- **En el grafo real**: la variante "solo un sentido" hace 716 fusiones laterales
  en lugar de 3,821 y deja **7,616 puntos en lugar de 4,511** (+69 %).
- **Decisión**: se conserva el comportamiento de la v2 (cualquier calle). La
  variante queda disponible (`solo_un_sentido=True`); con ella el problema crece
  un 69 % sin una justificación operativa clara, porque en calles de un sentido la
  condición de ida y vuelta casi nunca se cumple.

## 4. Entrega dividida para demandas mayores a la capacidad (nuevo hallazgo)

- **Defecto latente**: si un cliente tiene más demanda que la capacidad del camión,
  `evaluate_chromosome` no puede atenderlo con una descarga intermedia (exige
  demanda ≤ capacidad, `operators_genetic.py:190-194`), así que abre un camión nuevo
  y le asigna esa carga **aunque supere la capacidad, sin ningún aviso**. Con la
  meta heredada de 60 t no ocurría (máximo 4.6 t por nodo), pero con la demanda
  nueva un mercado grande (7.2 t) o un punto compactado con varios establecimientos
  puede superar la capacidad, y más con días acumulados.
- **Corrección** (`dividir_demandas_grandes`, se aplica después de compactar): un
  punto con demanda d > capacidad se reemplaza por k = ⌈d / capacidad⌉ clientes de
  d/k cada uno, en el mismo lugar. Cada cliente extra es un nodo virtual unido al
  real por dos aristas de longitud 0. Así varios camiones (o varias vueltas del
  mismo) pueden atender un mismo mercado, y **el resto del programa funciona sin
  cambios**.
- **Por qué los nodos virtuales no alteran las distancias**: su único vecino es el
  nodo real, y un camino mínimo no repite nodos, así que nunca aparecen como nodo
  intermedio. La distancia a un virtual es la misma que a su nodo real.
- **Validación**: 30 t con capacidad 12 t produce 3 clientes de 10 t; el total se
  conserva; la distancia coincide; ningún virtual aparece dentro de un camino;
  los operadores genéticos funcionan con los identificadores virtuales.

### Capacidad del camión: dato a confirmar

El límite usado es `MAX_CAPACITY = 12 t`, heredado. La flota de la EMAC tiene
**28 recolectores de carga posterior** (coincide con el límite de 28 camiones
indicado), además de 3 de carga posterior mecanizada y 8 de carga frontal. Los de
carga posterior adquiridos en 2022 tienen **19.11 m³** (25 yd³). Su capacidad en
toneladas depende de la densidad de la basura compactada: con 400 a 600 kg/m³
(rango de referencia, por confirmar con una fuente o con la EMAC) serían **7.6 a
11.5 t**. 12 t está en el extremo alto o por encima.

## 5. Verificación de cobertura (nuevo)

`validar_cobertura(rutas, mapa, G)` comprueba que **cada punto original** quede
cubierto por un cliente visitado (un virtual cuenta como visita a su nodo real).
Idea tomada del código del otro grupo que trabaja con el algoritmo genético.

## 6. Corrección relacionada: aristas paralelas en la matriz de distancias

Encontrado al escribir estas pruebas (`src/vrp_problem.py`). Cuando dos aristas
unen los mismos nodos en el mismo sentido (frecuente en OSM), `csr_matrix`
**suma** sus longitudes en lugar de quedarse con la menor. Así, la distancia por
ese tramo salía más larga que la real. El error se introdujo al migrar la matriz a
`scipy` (no estaba en el código heredado, que usaba networkx). **Corrección**: se
conserva la arista más corta de cada par antes de construir la matriz, y el
programa informa cuántas paralelas había. **Validación**: distancia por la
paralela igual a la de networkx; muestra de 225 pares sin diferencia.
