# TODO / Checklist de Mejoras — De la Migración al Proyecto Final

**Meta final del proyecto**: que el algoritmo genético optimice rutas de
recolección para **toda la zona urbana de Cuenca**, con **parámetros realistas**
(basura diaria real, flota real) y **resultados de buena calidad** (no solo que
corra, sino que converja a soluciones razonables en un tiempo de cómputo viable).

Este documento es el plan de trabajo a partir de aquí. Lo ya hecho (migración del
proyecto piloto a la zona urbana completa) está en `ESTADO_DEL_PROYECTO.md`.

---

## Prioridades revisadas (octubre 2026)

Tras corregir el límite urbano y leer el código completo, el orden de trabajo cambia.
Las mediciones de rendimiento (Bloques B y C) se hicieron sobre una instancia que ya
no es la actual (polígono anterior, 60 t, demanda con el defecto H18) y sobre una
función de fitness que probablemente va a cambiar (Bloque D). Optimizar la velocidad
de ese código antes de corregir el modelo sería congelar sus defectos.

| Orden | Qué | Por qué primero |
|---|---|---|
| 1 | **Bloque H — Demanda** (H18 y reparto) | Hoy hay un cliente con demanda negativa y el 81% de la basura en 22 nodos: cualquier resultado del GA sobre estos datos no es interpretable. |
| 2 | **Bloque D — Modelo y fitness** | El fitness es ~99.8% penalización; el GA no está minimizando distancia. |
| 3 | **Bloque E — Sectorización** | Probable forma realista de operación y, a la vez, la mayor reducción de tiempo de cómputo. |
| 4 | **Bloque A — Parámetros** | En paralelo, según los datos que se consigan. |
| 5 | **Bloques B y C — Rendimiento** | **En pausa** hasta tener el modelo definido. Se vuelve a perfilar sobre la instancia final. |

---

## Decisiones de la reunión con el profesor (12 de octubre de 2026)

- **Grafo común**: `grafo_urbano_cuenca.graphml` (límite oficial) fue aceptado como
  el grafo de todos los grupos. Descripción: `docs/GRAFO_URBANO_CUENCA.md`.
- **Libertad de diseño**: se puede modificar y rediseñar el algoritmo heredado.
  Habilita D.3, D.5 y H.1.
- **Flota**: máximo **28 camiones**. Pasa a ser una restricción dura: hoy
  `evaluate_chromosome` abre camiones sin límite.
- **Objetivo**: priorizar el **costo**, con cobertura de **toda** la zona urbana, y
  por ende las **emisiones**. También importan número de camiones y km.
  Consecuencia: la función de aptitud debe medirse en dinero (combustible +
  tripulación por camión usado + mantenimiento), no en km con penalizaciones
  arbitrarias. Las emisiones son proporcionales al diésel consumido (factor de
  emisión de CO₂ por litro, de fuente citable, p. ej. IPCC).
- **Demanda**: estimar por **población**, solo de la parte urbana (H.1).
- **Sectorización**: por parroquias es aceptable (probablemente hay datos de
  población por parroquia), pero hay que **balancearla**, porque las parroquias son
  muy desiguales. El balance debe ser por **carga** (toneladas, tiempo de trabajo),
  no por número de nodos.
- **Escenario** (un día completo vs. operación por sectores y días): queda a
  criterio del equipo; se pueden evaluar alternativas.
- **C++**: objetivo a ~2 meses como medio para ganar velocidad. Se justificará con
  mediciones qué partes lo necesitan y cuáles no.

### Cronograma

| Fecha | Entregable |
|---|---|
| **19 oct** | Observar los resultados de la ejecución del programa y **documentar** los errores y problemas de implementación que lo hacen ineficiente. |
| **26 oct** | **Corregir** esos errores e ineficiencias, y documentar el algoritmo corregido de forma que cualquier programador pueda implementarlo en Python. |
| ~dic | Aceleración (numba/C++) donde las mediciones lo justifiquen. |

Para el 19: los hallazgos H1-H20 ya están documentados; falta una **corrida base**
del programa heredado sobre el grafo común (con su desglose de aptitud) para
respaldarlos con resultados, y consolidar todo en un solo informe.

---

### Numeración del informe entregado (19 oct)

El informe `informes/informe2_observaciones.tex` consolida los 28 hallazgos internos
(H1–H28, N1–N3, M1) en 13, numerados de nuevo. Equivalencias:

| Informe | Hallazgos internos |
|---|---|
| H1 Reparación solo en el primer turno | H17 |
| H2 Modelo de demanda | H4, H18, H23 |
| H3 Flota sin límite ni regreso | H19, H21 |
| H4 Aptitud no mide el objetivo | H22 |
| H5 Población inicial pierde calidad | H20 (+ aleatoriedad del vecino más cercano) |
| H6 Parámetros fijos o sin efecto | H11, H24 |
| H7 Distancias y caminos | H7 (+ costo de `get_path`) |
| H8 Costo por generación | H26, M1 |
| H9 Población inicial cuadrática | H9, H27 |
| H10 Preparación de datos redundante | H5, H13, H25 |
| H11 Recorte de zona | H1, H2 |
| H12 Estructura del código | H3, H10, H12, H14, H16, N2 |
| H13 Fallos silenciosos | H6, H8, H15, H28, N1, N3 |

### Hallazgos H21–H28 (corrida base del 15 oct, numeración interna)

- **H21** Límite de flota (28) no implementado: `evaluate` abre camiones sin tope.
- **H22** La aptitud no mide el objetivo: 99.86 % penalización; en 100 generaciones
  la aptitud bajó 9 % y la distancia SUBIÓ 8.5 % (3,247 → 3,524 km); aceptó un
  camión extra para evitar 4 eventos.
- **H23** Demanda concentrada: 81 % en 22 mercados (antes, "concentración" del Bloque H).
- **H24** Élite 10 y padres del top 30 fijos (con pob. 20 no hay presión selectiva);
  `MUTATION_PROBABILITY` no se usa en ninguna parte.
- **H25** Compactación: 22.8 de 43.5 min (52 %).
- **H26** repair+evaluate dominan la generación (6.8 s/gen con pob. 20); élites re-evaluadas.
- **H27** Población inicial: 8.8 min, casi todo vecino más cercano en Python.
- **H28** El reporte final falla al redirigir la salida en Windows (cp1252); usar `python -X utf8`.

## Bloque H — Demanda: hallazgos sobre el reparto heredado (NUEVO)

**Medido** (límite oficial, 10,586 clientes, meta 60 t; ver `docs/GUIA_DEL_CODIGO.md`,
sección 6, puntos 7 y 8):

- **H18 — Un cliente queda con demanda NEGATIVA (CONFIRMADO).** Demanda mínima
  **−1,711.79 kg**. Causa: el reparto proporcional da ~0.31 kg a un nodo de peso
  1.0, pero el piso `max(..., 1.0)` (`pipeline_demanda.py:158`) lo sube a 1 kg. Con
  **9,293 de 10,586 clientes (88%) en ese piso**, la suma excede la meta en varias
  toneladas, y todo el exceso se resta al nodo de mayor demanda (`:160-161`), que
  termina negativo. El total impreso cuadra exacto, por eso no se notaba. En el GA,
  una demanda negativa le "devuelve" capacidad al camión y da un tiempo de servicio
  negativo. Lógica heredada del original (`# igual que el original`, `:154`).
- **Concentración en mercados.** Con los conteos de la corrida, 22 nodos de
  `marketplace` reciben ~81% de los pesos (~48.6 t de 60 t; demanda máxima 4,601 kg).
  Todo lo residencial recibe ~5%. Causa: el peso base 1.0 es **por nodo** y no por
  hogar o habitante, y todo `marketplace` cuenta como "mercado grande".
- Categorías que casi no se activan: `universidad` y `hogar_urbano` (no se descargan
  esas etiquetas de OSM); `mercado_pequeno` nunca.

**Opciones** (a decidir; la primera es la que se propone):
- [ ] **H.1 Demanda residencial por población**: población por sector censal del
  INEC (censo 2022) × generación per cápita (kg/hab/día, de fuente citable), repartida
  entre los nodos de cada sector. Los POIs quedan solo como demanda **adicional** de
  comercios, con pesos en kg/día por establecimiento, no relativos al "hogar".
- [ ] **H.2 Arreglo mínimo** (si no hay tiempo para H.1): quitar el piso de 1 kg o
  re-normalizar después de aplicarlo, y validar que ninguna demanda sea ≤ 0. No
  corrige la concentración en mercados.
- [ ] **H.3 Validación obligatoria** en `pipeline_demanda.py`, sea cual sea el modelo:
  abortar si alguna demanda ≤ 0, e imprimir la proporción por categoría (residencial
  vs. comercial) para que una concentración anómala sea visible.
- [ ] **H.4 Diferenciar mercados**: separar los mercados municipales grandes (lista
  conocida) de ferias o mercados de barrio, o tomar su tamaño del área del polígono
  en OSM.

---

## Hallazgos adicionales de la lectura del código (NUEVO, sin medir)

Detalle y líneas en `docs/GUIA_DEL_CODIGO.md`, sección 6.

- [ ] **H19 — Los camiones intermedios no suman el regreso relleno→garaje** en
  `evaluate_chromosome` (solo el último lo suma). Subestima ~17.8 km por camión extra
  en el kilometraje. No afecta la factibilidad (el chequeo de tiempo sí lo incluye).
  Arreglo de una línea; cambia el fitness, así que va junto con las decisiones del
  Bloque D.
- [ ] **H20 — Clarke & Wright pierde su estructura de rutas**: construye rutas solo
  por capacidad, las concatena y `evaluate` las re-parte a su manera. Las semillas
  "de élite" no conservan las rutas que C&W diseñó. Se resuelve naturalmente con una
  representación con *split* (D.5).
- [ ] **Compactación lenta sin necesidad**: Dijkstra completo por cada par de clientes
  en la misma calle para preguntar si están a ≤80 m. Con un Dijkstra acotado a 80 m el
  resultado es idéntico y mucho más rápido. Cambio seguro: validar que da el mismo
  número de clientes (4,511).
- [ ] **Posible destino no-cliente en el colapso de callejones**: comprobar con los
  datos si algún representante de compactación es un nodo `transito`, el garaje o el
  relleno.
- [x] **`accesibilidad.py` fuera del flujo por defecto**: redundante con el recorte
  (0 excluidos de 10,586). Queda como `main.py --check-accesibilidad`.

---

## Bloque A — Parámetros realistas (bajo riesgo, alto impacto, hacer primero)

Esto no requiere optimizar nada de código -- es cambiar configuración, y afecta
directamente qué tan creíbles son los resultados que se presenten.

- [ ] **Confirmar y actualizar la meta de basura diaria**
  (`CONFIG['MAX_BASURA_SUBGRAFO']`, hoy en 60.0 ton, heredado de la zona piloto).
  Dato encontrado: **559.23 ton/día** (fuente: página oficial de la EMAC/Pichacay,
  según lo reportado). Corroborado de forma independiente por prensa (2025-2026):
  cifras entre 570-575 ton/día, población servida 628,740 habitantes. Decidir con
  el profesor si se usa el valor oficial tal cual, un promedio de varias fuentes, o
  si hace falta un dato más granular (ver preguntas, Bloque D).
- [ ] **Conseguir datos reales de la flota de la EMAC**: número de camiones
  disponibles, capacidad real por camión (hoy `MAX_CAPACITY = 12.0` ton sin
  verificar), tripulación por camión, jornada máxima real (hoy `MAX_SHIFT_TIME =
  8.0` h).
- [ ] **Revisar las velocidades operativas** (`SPEED_COLLECTING`,
  `SPEED_FULL_TO_LANDFILL`, etc.) y la fórmula de tiempo de parada por cliente
  (`10s + 0.122 x demanda_kg`) -- confirmar si son datos medidos por la EMAC o
  supuestos del grupo anterior sin validar.
- [ ] Decidir si el **costo de combustible/mantenimiento** (`COST_PER_KM`) usa
  precios actuales de diésel en Ecuador (el heredado es de 2024-2025).

## Bloque B — Rendimiento: medir, luego acelerar (numba antes que C++)

**Estado medido (máquina del equipo, n=4,799 clientes compactados):**

| Medición | Resultado |
|---|---|
| C&W original (extrapolado de n=1000) | ~5 min por llamada, x5 por corrida |
| C&W numba (medido) | 4.7 s, idéntico al original |
| Bucle: repair / evaluate / cruce / mutate / 2-opt | 0.182 / 0.154 / 0.045 / 0.025 / 0.013 s por llamada |
| Generación con pob. 20 | ~7.4 s estimado (6.7 medido; cociente 1.10 = desglose confiable) |
| `repair` + `evaluate` | **91%** de la generación con pob. 20, **86%** con pob. 60 |
| Proyección 2,500 gens | pob. 20: ~5.1 h; **pob. 60: ~16.2 h** |

- [x] **B.0 Perfilar la inicialización**: C&W original ~5 min por llamada (todo en
  `calculate_savings`; el bucle de fusión cuesta ~0), Vecino Más Cercano ~0.9 min por
  individuo. *Corrección: antes se atribuía a C&W el 90%+ de los ~64 min hasta la gen 0;
  era una inferencia, y esos 64 min incluían el preprocesamiento (t0 corre desde el
  inicio del programa).*
- [x] **B.0b Perfilar el bucle a escala completa** (`tests/test_profile_generacion.py`):
  el cuello de botella es `repair_chromosome` + `evaluate_chromosome`.
- [x] **B.1 C&W con numba** (`src/clarke_wright_numba.py`): validado IDÉNTICO con datos
  reales (n=300 y 1000) e integrado en `main.py`. Ahorra ~25 min de arranque, una vez.
  - [ ] Opcional (~5 min): `python tests	est_cw_numba.py --full-original` para
    confirmar equivalencia también a n=4,799.
- [x] **B.2 Diagnóstico de repair/evaluate** (`tests/test_profile_detalle.py`): resultado: las
  llamadas a `VRPSystem` suman ~85% del tiempo (`get_dist_km` 5.0 µs, `get_path` 13.6 µs de ~9
  nodos; la migración a scipy encareció `get_path`, hipótesis confirmada); `repair` es
  idempotente (13/13); techo de Amdahl x10.6 (pob. 20) / x6.7 (pob. 60) si solo se
  acelera `repair`+`evaluate`.
- [ ] **B.3 Caché de élites** — idempotencia CONFIRMADA empíricamente (13/13 muestras, B.2); su
  ahorro dejará de importar si `repair`/`evaluate` se compilan. Las 10 élites se
  reparan y evalúan de nuevo en cada generación con el mismo resultado. Ahorra
  `10 x (repair + evaluate)` por generación: ~46% con pob. 20 (x1.8), ~14% con pob. 60
  (x1.17). Riesgo bajo, cambio pequeño en `main.py`. Validar que el fitness por generación
  sea idéntico con y sin caché (misma semilla).
- [ ] **B.4 Reescribir `repair` + `evaluate` sobre arrays numpy** — **ESPERAR la decisión sobre
  H17 (D.1)** antes de portar `repair`: si se porta y se valida como "idéntico al Python", se
  congela el defecto. Lo que NO depende de esa decisión: la capa de acceso compilada
  (caminos por predecesores + `idx_cliente`), el contador de eventos, cruce y mutaciones.
  Detalle: (numba o C++, ver
  Bloque C). Los datos que necesitan ya son numéricos: matriz de distancias, matriz de
  predecesores (para recorrer caminos), demandas, y un arreglo `idx_cliente[nodo]` para
  saber si un nodo intermedio es cliente. Validar con muchos cromosomas aleatorios que
  fitness y rutas son IDÉNTICOS al Python. Los individuos son independientes entre sí:
  también se pueden evaluar en paralelo (el aporte depende del número de núcleos del equipo).
- [ ] **B.5 Cruce y mutaciones** — por la ley de Amdahl, acelerar solo `repair`+`evaluate`
  tiene techo: **x11.5 con pob. 20 y x7.3 con pob. 60**. Para pasar de ahí hay que
  vectorizar `greedy_subtour_crossover` (ordenar `D[c,:]+D[:,c]` con numpy en vez de
  2n llamadas a `get_dist_km`), `mutate` y `smart_inversion_mutation`.
- [ ] **B.6 Vecino Más Cercano** (~21 min, una vez, con pob. 60): menor prioridad.
  Nota de calidad: con `randomness=0.2` elige al azar entre el 20% más cercano de los
  no visitados (cientos de nodos al inicio), lo que lo acerca más a un recorrido
  aleatorio que a un vecino más cercano real. Revisar si aporta algo a la población.

## Bloque C — Migración a C++ (si numba no alcanza, o en paralelo)

**No es "pasar todo el proyecto a C++"** -- es mover solo el núcleo numérico puro
del bucle evolutivo. Todo lo geoespacial (descarga de OSM, grafo, compactación,
exportadores) se queda en Python.

### C.1 — Qué migrar (en orden de prioridad medida)
- [ ] `calculate_savings` (`clarke_wright.py`) -- prioridad 1, mayor impacto medido.
- [ ] `evaluate_chromosome` (`operators_genetic.py`) -- se llama una vez por
  individuo, por generación.
- [ ] `repair_chromosome` (`operators_genetic.py`).
- [ ] `mutate`, `smart_inversion_mutation`, `greedy_subtour_crossover` -- evaluar
  si hace falta tras medir el impacto de los anteriores.

### C.2 — Herramienta: `pybind11`
- [ ] Instalar toolchain: compilador de C++ (Visual Studio Build Tools en
  Windows), `pip install pybind11`.
- [ ] Crear carpeta `cpp/` en el proyecto con un `setup.py`/`CMakeLists.txt`
  mínimo para compilar el módulo.
- [ ] `pybind11` expone las funciones C++ como un módulo Python normal
  (`import vrp_core`) -- no hace falta IPC, sockets, ni archivos intermedios entre
  Python y C++.
- [ ] Definir la interfaz de datos que cruza Python <-> C++: matriz de distancias
  (numpy array, `pybind11` la recibe como buffer sin copiar), arreglo de demandas
  (numpy array), cromosoma (lista de IDs enteros -> `std::vector<int>`), constantes
  de `CONFIG` (capacidad, velocidades -- argumentos simples). El grafo de
  `networkx` y los metadatos de calles **no cruzan** -- eso se queda en Python.

### C.3 — Validación (obligatoria antes de confiar en la versión C++)
- [ ] Para cada función migrada: correr la MISMA entrada (mismo cromosoma, misma
  matriz) por la versión Python y la versión C++, y comparar que el resultado sea
  **exactamente igual** (no "parecido"). Esta lógica tiene muchas ramas (multi-trip,
  capacidad, tiempo de turno) -- un bug sutil de traducción es fácil de introducir
  y difícil de detectar sin esta comparación.
- [ ] Documentar cada función migrada con su propio `.md` en `docs/`, igual que el
  resto del proyecto (qué cambió, cómo se validó).

### C.4 — Integración
- [ ] Decidir si `operators_genetic.py` importa `vrp_core` directamente, o si se
  mantiene un *fallback* a la versión Python pura (útil para desarrollo en una
  máquina sin el compilador configurado).

## Bloque D — Calidad: el deadheading domina el fitness (H17 CONFIRMADA)

**Medido (`tests/test_confirmar_repair.py`, datos reales, n=4,799):**

- **H17 — `repair_chromosome` no reinicia el reloj por camión.** `current_time` acumula
  a lo largo de TODO el cromosoma (114.3 h = 14.3 turnos de 8 h), y solo inserta si
  `reloj + ... <= 8 h`. El reloj supera las 8 h en la posición 546 (11.4% del
  cromosoma): las 379 inserciones ocurren todas antes (la última en la posición 530,
  reloj 7.14 h) y en el 88.6% restante NO se inserta nada (4,993 de 5,539 candidatos
  caen con el reloj agotado). Es comportamiento heredado del original, no de la
  migración. Un individuo aleatorio muestra el mismo patrón (455 inserciones, la última
  en la posición 469).
- **Los 5,160 eventos de deadheading del C&W reparado SON exactamente los 5,160
  rechazos por tiempo de `repair`** (0 por capacidad): todo el deadheading residual es
  reparación agotada por el reloj.
- **Contrafactual** (aplicar el `repair` real a cada camión por separado, reloj en 0):
  eventos 5,160 -> 3,398 (**-34.1%**); fitness 25.8 M -> 17.0 M; distancia real
  ~3,303 -> ~3,152 km (derivada de `fitness = km + 5000*eventos + 2000*(camiones-1)`).
  Converge en ~2 iteraciones. Es una **cota inferior de la ganancia**, no el óptimo: en
  ese experimento un camión no puede traer clientes de otro.
- **Residuo tras el contrafactual: 3,398 eventos, de los cuales 3,359 (98.9%) son
  "entre camiones"** (el camino de un camión atraviesa clientes asignados a otro) y solo
  39 "dentro del mismo camión". Las rutas de camiones distintos se solapan en el
  espacio. Eso es un problema de **asignación**, no de reparación -> conecta con la
  sectorización (Bloque E). Las "fronteras" (87-105 eventos, ~2%) son un subconjunto de
  esos eventos y un defecto menor de `evaluate` (penaliza pares que el camión no recorre).
- Tras corregir el reloj, **el fitness sigue siendo ~99.8% penalización** (3,398 x 5,000
  = 16.99 M de 17.02 M). La distancia real (~3,150 km) casi no interviene en lo que el GA
  optimiza.

**Opciones a decidir con el equipo** (no hay nada decidido):
- [ ] **D.1 Reloj por camión en `repair`**: que replique el reinicio de tiempo/carga que
  ya hace `evaluate`. Cambia el comportamiento; se valida por mejora de fitness (no por
  igualdad con el código previo). Reportar a la reunión como H17. Se puede probar sin
  reescribir todo: primero como experimento aparte, comparando contra el actual.
- [ ] **D.2 Construir la solución inicial por sectores** (Bloque E): si cada camión opera
  en un territorio compacto, los eventos "entre camiones" bajan por construcción.
  Hipótesis plausible, **pendiente de medir** (por ejemplo: partir los clientes en k
  sectores, correr C&W + `repair` por sector y contar eventos con
  `contar_deadheading`).
- [ ] **D.3 Revisar el modelo de penalización**: hoy 5,000 por evento frente a ~3,150 km
  de distancia total; el GA minimiza eventos, no kilómetros. Opción de modelado a
  discutir: que el camión *atienda* los clientes que encuentra a su paso (como en la
  operación real) en vez de penalizarlos. Es una decisión de modelo, no de código.
- [ ] **D.4 `smart_inversion_mutation` consciente del deadheading**: sigue siendo válido,
  pero cada evaluación de eventos cuesta llamadas a `get_path` (13.6 µs c/u); depende de
  tener antes la capa de acceso compilada (Bloque B/C).
- ~~`repair_chromosome` itere varias pasadas~~ **DESCARTADA por la medición**: la segunda
  pasada ve el mismo reloj agotado y no cambia nada (13/13 muestras idempotentes).
- [ ] Probar un orden inicial más coherente espacialmente (curva de Hilbert, ángulo polar
  desde el garaje) antes de entrar al GA; se solapa con D.2.
- [ ] **D.5 Representación "tour gigante + split" (propuesta, NUEVO)**. El cromosoma
  sigue siendo una permutación de todos los clientes (cruce y mutaciones actuales
  sirven), pero se decodifica con el procedimiento *split* (Prins, 2004, *A simple
  and effective evolutionary algorithm for the vehicle routing problem*, Computers &
  Operations Research): programación dinámica que corta la permutación de forma
  **óptima** en viajes que respetan capacidad, jornada y viajes al relleno. Elimina
  la necesidad de `repair` (y con ella H17), resuelve H20 y deja un fitness de km
  reales sin penalizaciones artificiales. Combinable con D.3 ("atender al pasar").
  Prototipar en un sector chico (p. ej. una parroquia) y comparar contra el GA actual
  con las mismas semillas y métricas (km reales, camiones, tiempo).
- [ ] **D.6 Modelo de servicio por calles (a evaluar)**. La recolección real sirve
  calles completas (ambos lados), lo que en la literatura es un problema de ruteo
  por arcos (CARP). El enfoque por nodos con "atender al pasar" (D.3) es una
  aproximación razonable; documentar la decisión y su justificación en el informe.

## Bloque E — Sectorización de la zona urbana (sugerencia del profesor, a evaluar)

El profesor sugirió dividir la zona urbana en sectores más chicos para optimizar
tiempos de cómputo y posiblemente mejorar resultados. Es una sugerencia real con
fundamento -- reduce directamente el costo O(n²) de Clarke & Wright por sector, y
permite correr sectores en paralelo (multiprocessing). **No está decidido cómo
hacerlo** -- estas son las opciones a evaluar, cada una con trade-offs:

| Opción | Ventaja | Riesgo / costo |
|---|---|---|
| **Por parroquias administrativas** (15, ya asignadas a cada nodo por `recorte.py` con `campo_parroquia`) | Fácil de justificar operativamente ante la EMAC; coincide con unidades reales de planificación urbana | **Medido: muy desiguales** -- de 2,042 clientes (Yanuncay) a 53 (Gil Ramírez Dávalos), antes de compactar. El centro tiene pocos nodos pero probablemente mucha demanda. Probablemente haya que partir las grandes y unir las chicas |
| **Cuadrícula geométrica** | Simple de implementar | Puede cortar zonas densas de forma arbitraria, sin sentido operativo |
| **Clustering balanceado** (k-means u otro, sobre los clientes ya compactados) | Sectores de tamaño/carga más parejos -- más eficiente computacionalmente | Los límites no coinciden con nada administrativo, más difícil de explicar en el reporte final |
| **Barrido angular desde el garaje** (heurística clásica de sectorización en VRP) | Pensado específicamente para VRP, tiende a dar sectores "en cuña" naturales para rutas | Depende de la ubicación del garaje, puede no adaptarse bien a la forma real (cóncava) de Cuenca |
| **Híbrido**: correr el GA por sector en paralelo, pero permitir que camiones sirvan zonas de borde entre sectores | Evita perder eficiencia en los límites | Mucho más complejo de implementar; prácticamente un segundo proyecto |

Checklist si se decide avanzar con sectorización:
- [ ] Elegir un método concreto (tabla de arriba) con el equipo/profesor.
- [ ] Averiguar si la EMAC publica sus macro-rutas, sectores o frecuencias de
  recolección (días y turnos por zona). Si existen, son la sectorización más
  realista y la más fácil de justificar.
- [ ] Prototipar con 2-4 sectores sobre los 4,511 clientes ya compactados y medir:
  tiempo de cómputo total vs. sin sectorizar, y calidad de fitness por sector vs.
  el resultado global actual.
- [ ] Decidir cómo se reparte la flota entre sectores (¿número fijo de camiones por
  sector, o un pool compartido?).
- [ ] Confirmar que el corredor Garage<->Relleno sigue siendo válido para todos los
  sectores (ya lo es en el grafo actual, no debería cambiar).

## Bloque F — Dependencia externa (no bloqueante)

- [ ] Coordinar con el otro grupo la definición final del grafo vial de la zona
  urbana. **No detiene el trabajo de optimización** -- la arquitectura ya separa
  claramente el grafo (paso 1) del resto del pipeline, así que cualquier grafo
  final compatible puede sustituir al actual sin rehacer nada más. Si el grafo
  final cambia el número de clientes, hay que volver a correr pasos 3-5
  (demanda, compactación, VRPSystem) con el nuevo archivo.

---

## Bloque G — Preguntas para la próxima reunión con el profesor

### Agenda priorizada (reunión de octubre 2026)

Las preguntas detalladas de más abajo siguen vigentes; estas son las que deciden el
rumbo y conviene hacer primero.

1. **Libertad de diseño**: ¿conservamos el algoritmo del grupo anterior y lo
   mejoramos, o podemos rediseñar partes (representación, función de aptitud) si
   encontramos fallas de fondo? *Decide D.5 y D.3.*
2. **Escenario**: ¿modelamos un día típico de toda la ciudad, o la operación por
   sectores y días de recolección como la EMAC? *Decide si E es obligatorio.*
3. **Demanda**: ¿podemos estimar la basura domiciliaria con población del censo y
   generación per cápita, en lugar del reparto heredado? ¿Usamos las 559 t/día de
   Pichacay o solo la fracción urbana? *Decide H.1.*
4. **Métrica principal**: menos km, menos camiones, menor costo o menor tiempo de
   cómputo.
5. **Grafo común**: ¿cuándo se define el grafo que usarán todos los grupos?
6. **C++**: ¿requisito del curso o medio para ganar velocidad?

Avances para presentar: límite urbano oficial (15 parroquias, 10,586 → 4,511
clientes); H17 (la reparación solo actúa en el primer ~11% de cada solución); el
fitness es ~99.8% penalización; H18 (demanda negativa y 81% de la basura en 22
mercados).

### Sobre el alcance de C++
- Al sugerir "pasar el proyecto a C++", ¿la idea era migrar todo, o está de
  acuerdo con el enfoque de migrar solo el núcleo numérico del GA (Clarke &
  Wright, fitness, operadores) y dejar el resto en Python? (Nuestra recomendación
  actual es esto último -- confirmar si coincide con lo que el profesor tenía en
  mente.)

- Los datos que cruzarían a C++ son arreglos numéricos (matrices y vectores), y para ese
  tipo de bucles numba suele alcanzar un rendimiento comparable al de C++ con mucho menos
  esfuerzo y riesgo. ¿Es C++ un **requisito** del trabajo (objetivo académico) o un
  **medio** para ganar velocidad? Si es medio, proponemos medir primero numba.

### Sobre los parámetros realistas
- ¿La cifra de **559.23 ton/día** de Pichacay es la que debemos usar como meta de
  recolección, o hace falta una cifra más específica (por ejemplo, solo la
  fracción de esa basura que corresponde a la zona urbana modelada, descontando
  industrial/rural)?
- ¿Existe variación conocida por día de la semana (fin de semana vs. entre semana)
  que debiéramos modelar, o se asume un promedio diario constante?
- ¿Hay datos oficiales de la EMAC sobre número de camiones recolectores,
  capacidad real por unidad, y tripulación, o hay que estimarlos?

### Sobre la sectorización
- ¿Tiene una preferencia entre las opciones del Bloque E (parroquias
  administrativas, clustering, barrido angular), o prefiere que el equipo decida y
  justifique la elección?
- ¿La sectorización es solo para optimizar tiempo de cómputo, o también espera que
  mejore la calidad de las rutas (menos deadheading, por ejemplo)?

### Sobre qué cuenta como "buen resultado"
- ¿Qué métrica se prioriza al comparar soluciones: menor costo total, menor número
  de camiones, menor tiempo de cómputo, o un balance? Esto afecta cómo diseñar la
  función de fitness y cómo se reporta el resultado final.
- ¿El resultado final debe entregarse en un formato específico que use la EMAC
  operativamente (hojas de ruta por camión, por ejemplo), más allá de los reportes
  de consola y mapas que ya genera el sistema?

### Sobre el grafo final
- ¿Hay una fecha estimada para que el otro grupo defina el grafo definitivo? Afecta
  cuándo podemos correr los resultados "finales" vs. seguir iterando con el grafo
  actual como aproximación de trabajo.

### Otras dudas abiertas
- El hallazgo de que ~99.9% del fitness actual es penalización de "deadheading"
  (Bloque D) -- ¿el profesor quiere que se investigue/corrija como parte de este
  trabajo, o es aceptable dejarlo como limitación conocida y enfocar el esfuerzo en
  rendimiento (C++) y parámetros realistas?
