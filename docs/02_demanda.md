# Modelo de demanda

`src/demanda.py` (`calcular_demanda_poblacion`) calcula cuántos kg/día de basura
hay que recoger en cada punto. Todos los datos de entrada, con su fuente, están en
`src/parametros_demanda.py`.

Hay dos componentes:

- **Domiciliaria:** la población urbana del censo por la generación per cápita,
  repartida a lo largo de las calles.
- **No domiciliaria:** los establecimientos de OSM, cada uno con una tasa en kg/día
  según su tipo.

## 1. Opciones

| Opción | Valores (por defecto en negrita) | Argumento de `main.py` |
|---|---|---|
| Ubicación de la basura | **`esquinas`**: la basura de cada calle va a sus dos esquinas · `puntos`: a los nodos de OSM | `--ubicacion` |
| Tasas no domiciliarias | **`fuentes`**: Puno 2013, sin grandes generadores · `heredada`: tasas heredadas, con mercados y centros educativos | `--no-domiciliaria` |
| Reparto entre esquinas | **`modelo`**: según calles y locales · `equitativo`: la basura de cada parroquia en partes iguales entre sus esquinas | `--reparto` |
| Días por visita | **1** | `--dias-acumulados` |
| Uso de las tasas | **`tasas`**: kg/día por local · `residual`: solo como pesos de un total fijo | Solo por código (`modo_no_domiciliario`) |

`--demanda heredada` ignora todo lo anterior: usa el reparto heredado de
`src/pipeline_demanda.py` (sección 9).

## 2. Basura domiciliaria

1. **Población urbana:** 596,101 hab (cantón Cuenca, censo 2022) × 60.64 % urbano
   = 361,476 hab. El 60.64 % corresponde a las 15 parroquias urbanas, que son
   exactamente el límite del grafo.
2. **Reparto entre parroquias** (`poblacion_por_parroquia`):
   - Es proporcional a *densidad × área*. La densidad es la del Municipio
     (2024, `DENSIDAD_HAB_HA_2024`); el área se calcula de la capa oficial.
   - La densidad solo fija la proporción, no la población absoluta.
   - Como control, densidad × área suma 378,333 hab, un 4.7 % más que el censo.
     Es coherente con que las densidades son dos años posteriores al censo.
3. **Tasa por metro de calle:** para cada parroquia, población × GPC ÷ metros de
   calle de la parroquia. Los metros de cada nodo (`longitud_cubierta`) son la
   mitad de cada tramo que llega a él. La ida y la vuelta de una calle de doble
   sentido se cuentan una vez, y entre aristas paralelas se usa la más corta.
4. **Generación per cápita (GPC):** 0.576 kg/hab/día (EMAC, promedio 2019-2022).

Resultado: **208.2 t/día**. Con 0.539 kg/hab/día (muestreo urbano de Fiallo, 2020)
serían 194.8 t/día, un 7 % menos.

A igual densidad, más calle significa más viviendas frente a ella, y la
recolección se hace a lo largo de las calles.

## 3. Ubicación de la basura

### 3.1 En las esquinas (por defecto, `src/esquinas.py`)

**Supuesto del modelo:** los vecinos sacan la basura a la esquina y el camión la
recoge ahí.

`construir_red` clasifica cada nodo cliente según cuántos **vecinos distintos**
tiene en la red no dirigida (una calle de doble sentido cuenta una vez):

| Clase | Vecinos | Recibe basura |
|---|---|---|
| Esquina | 3 o más | Sí |
| Nodo de paso | 2 | No. OSM lo usa para dibujar una curva o para marcar un cambio de atributo de la vía; su basura va a las esquinas de su calle |
| Fin de calle | 1 (el fondo de una calle sin salida) | No: su basura va a la esquina de entrada |

Una **calle** es la cadena de tramos entre dos nodos que no son de paso: esquinas,
fines de calle o nodos que no son clientes. Cada tramo de OSM pertenece a
exactamente una calle.

**Reglas de reparto** (`repartir_domiciliaria`, `ubicar_puntos`):

| Caso | Basura domiciliaria | Establecimiento a una fracción *t* del largo, desde la esquina A |
|---|---|---|
| Calle entre dos esquinas A y B | 50 % a A y 50 % a B | (1 − *t*) a A y *t* a B |
| Calle con una sola esquina (callejón, o calle que termina en un nodo que no es cliente) | Toda a esa esquina | Todo a esa esquina |
| Calle sin esquinas (p. ej., un callejón que cuelga de un nodo de tránsito) | Queda como un punto propio: en el fin de calle o, si no hay, en el nodo más cercano a la mitad | Igual |
| Ciclo formado solo por nodos de paso (p. ej., una rotonda aislada) | Uno de sus nodos se toma como esquina | Igual |
| Calle sin ningún nodo cliente (corredor al relleno) | No lleva basura | — |

- **Por qué 50 % y 50 %:** dentro de una parroquia, la basura domiciliaria es
  uniforme por metro de calle. Si cada vecino la lleva a la esquina más cercana, la
  mitad de la calle va a cada lado.
- **Por qué los establecimientos según su posición:** es la versión continua de "a
  la esquina más cercana" y conserva la masa.
- **Masa:** cada tramo aporta L/2 × la tasa de la parroquia de cada uno de sus dos
  nodos clientes. Es exactamente la masa del modelo por puntos, así que cada
  parroquia recibe población × GPC. El traslado a las esquinas no crea ni pierde
  basura.
- **La basura nunca va** a un nodo de tránsito, al garaje ni al relleno.
- **Cobertura:** `red['mapa_punto']` dice qué esquina atiende a cada punto original
  (la más cercana a lo largo de su calle). `validar_cobertura` lo usa al final de
  cada corrida.

`construir_red` imprime cuántas esquinas, nodos de paso, fines de calle, puntos
propios y calles hay. `src/presentacion.py` permite revisar la clasificación en el
mapa, barrio por barrio.

### 3.2 En los puntos de OSM (`--ubicacion puntos`)

- Cada nodo cliente recibe la basura domiciliaria de la mitad de los tramos que
  llegan a él.
- Cada establecimiento va completo al nodo cliente más cercano (un árbol k-d sobre
  coordenadas corregidas por la latitud), nunca a un nodo de tránsito, al garaje
  ni al relleno.
- Después se usa la compactación por puntos ([03_compactacion.md](03_compactacion.md)).

## 4. Basura no domiciliaria

### 4.1 Establecimientos de OSM

**Descarga** (`descargar_pois`):
- La unión de las 15 parroquias tiene más de 10,000 vértices, y Overpass rechaza
  una consulta así (HTTP 413).
- Por eso se consulta con el límite ampliado 100 m y simplificado a 50 m.
- Después se conservan solo los establecimientos cuyo centroide cae dentro del
  límite real más 10 m, el mismo margen del recorte. Así el resultado no depende
  de la simplificación.

**Caché** (`cargar_pois`):
- Los establecimientos están versionados en `data/pois_osm.geojson`
  (`CONFIG['POIS_PATH']`), y todas las corridas los leen de ahí. Si el archivo no
  existe, se descargan y se guardan.
- OSM cambia de un día a otro, y la demanda cambia con él: con el mismo archivo y
  la misma semilla, dos corridas dan el mismo resultado.
- `--actualizar-pois` los vuelve a descargar y reescribe el archivo. Después hay que
  subir el archivo nuevo, para que todos usen los mismos.

Etiquetas que se descargan (`TAGS_POI`):
- `amenity`: restaurant, cafe, fast_food, bar, pub, marketplace, school, college,
  university, kindergarten, hospital, clinic, pharmacy.
- `shop`: todas.
- `tourism`: hotel, hostel, guest_house.

### 4.2 Tasas con fuente (`--no-domiciliaria fuentes`, por defecto)

**Fuente:** Municipalidad Provincial de Puno (2013), *Estudio de caracterización
física de residuos sólidos en el distrito de Puno*, cuadros 14 y 17.

**Por qué esa fuente:**
- Usa la metodología oficial del MINAM del Perú, con muestreo por tipo y por tamaño
  de local.
- Puno es una ciudad andina con una generación domiciliaria parecida a la de Cuenca:
  0.53 frente a 0.576 kg/hab/día.
- Reporta todos los tipos que usa el modelo, en un solo estudio y con un solo
  método.

La tasa es el total del tipo en kg/día dividido entre el número de locales
(`TASAS_NO_DOMICILIARIAS`, con los datos de origen en `PUNO_2013`):

| Tipo | Etiquetas de OSM | Cálculo (Puno 2013) | Tasa (kg/día) | Rango en Puno por tamaño | Heredada |
|---|---|---|---|---|---|
| Restaurante | `restaurant`, `cafe`, `fast_food` | 4,660.49 kg / 686 locales | **6.79** | 4.15 – 24.80 | 8.50 |
| Hotel | `hotel`, `hostel`, `guest_house` | 1,716.65 kg / 296 locales | **5.80** | 2.68 – 17.65 | 5.69 |
| Bar | `bar`, `pub` | 1 muestra | **5.32** | — | 4.06 |
| Panadería | `shop=bakery`, `pastry` | 555.12 kg / 63 locales | **8.81** | 6.44 – 16.40 | 1.00 (como comercio) |
| Comercio | otro `shop=*` y `amenity=pharmacy` | bodegas, cabinas, locutorios y peluquerías: 721.36 kg / 1,795 locales | **0.40** | 0.32 – 0.76 | 1.00 |

**Contraste con otros estudios** (`REFERENCIAS_TASAS`):
- **Segunda Jerusalén, Perú, 2019:** 8.87 kg/día por restaurante y 1.35 por bodega.
- **Riobamba, Ecuador, 2025:** 18.48 kg/día por restaurante. Solo midió 13
  restaurantes turísticos y cuenta todo el residuo.
- **Las tasas heredadas** de restaurante, hotel y bar caen dentro de los rangos de
  Puno. La de comercio era 2.5 veces la de Puno, pero queda dentro del rango si se
  incluye Segunda Jerusalén.
- **Sensibilidad:** con la tasa de Riobamba para todos los restaurantes, el total
  pasaría de ≈ 223 a ≈ 241 t/día (+8 %).

**Control de arriba hacia abajo:**
- EMASEO (Quito, 2012) midió 0.138 kg/hab/día de generación comercial, frente a
  0.525 de domiciliaria. Aplicado a Cuenca serían unas 50 t/día de comercio.
- Los establecimientos de OSM suman ≈ 15 t, así que OSM no registra buena parte de
  los locales; esa diferencia queda como "no modelado".
- Como la basura domiciliaria es ~93 % de la que entra en las rutas, el efecto
  sobre el reparto es pequeño.

**Grandes generadores excluidos** (`GRANDES_GENERADORES_EXCLUIDOS`):

| Tipo | Etiquetas de OSM |
|---|---|
| Mercado | `amenity=marketplace` |
| Universidad | `amenity=university` |
| Escuela y colegio | `amenity=school`, `college`, `kindergarten` |
| Hospital y clínica | `amenity=hospital`, `clinic` |
| Centro comercial | `shop=mall`, `department_store` |
| Supermercado | `shop=supermarket` |

- La EMAC los atiende con un servicio aparte, todos los días y con contenedores en
  sus predios, así que no entran en las rutas domiciliarias.
- La ordenanza municipal de 2003 (art. 9) exige a los grandes generadores un
  espacio propio de almacenamiento.
- Se clasifican igual, para contarlos y mostrarlos en el mapa junto a su esquina,
  pero no suman basura.
- Algunos minimercados están etiquetados en OSM como `supermarket`. Para contarlos
  como comercio, basta con quitar `'supermercado'` de la lista.

### 4.3 Tasas heredadas (`--no-domiciliaria heredada`)

Son las tasas del código heredado (`PESOS_NO_DOMICILIARIOS`). No tienen fuente
documentada:

| Tipo | Etiquetas de OSM | kg/día |
|---|---|---|
| Mercado grande | `amenity=marketplace` con polígono ≥ 2,000 m² (`AREA_MERCADO_GRANDE_M2`) | 7,208.96 |
| Mercado pequeño | `amenity=marketplace` con polígono menor, o solo un punto | 1,149.25 |
| Universidad | `amenity=university` | 111.19 |
| Escuela | `amenity=school`, `college` | 37.09 |
| Restaurante | `amenity=restaurant`, `cafe`, `fast_food` | 8.50 |
| Hotel | `tourism=hotel`, `hostel`, `guest_house` | 5.69 |
| Bar | `amenity=bar`, `pub` | 4.06 |
| Comercio | `shop=*` | 1.00 |

- En este modo, mercados, universidades y escuelas (`GRANDES_GENERADORES`) sí entran
  en las rutas.
- Su basura **no** se multiplica por los días acumulados, porque la EMAC los
  atiende todos los días.
- Este modo no clasifica las etiquetas `kindergarten`, `hospital`, `clinic` ni
  `pharmacy`; se cuentan como descartadas.

### 4.4 Modo residual

Con `modo_no_domiciliario='residual'`, el total no domiciliario se fija en lo que
recolecta la EMAC, menos lo domiciliario urbano y lo rural, y las tasas solo
reparten ese total.

No se recomienda: concentraría en los locales mapeados la basura de los que OSM no
registra.

## 5. Totales

| Paso | t/día | Fuente |
|---|---|---|
| Recolección de la EMAC, todo el cantón | 475.0 | EMAC EP, página del servicio de recolección |
| − Parte rural: 234,566 hab × 0.403 kg | −94.5 | INEC 2022; Fiallo (2020) |
| = Zona urbana estimada | 380.5 | |
| **Domiciliaria** | **208.2** | Sección 2 |
| **Establecimientos con tasas con fuente** | **≈ 15** | Sección 4.2 |
| **Total en las rutas (por defecto)** | **≈ 223** | Con el archivo de establecimientos actual: 224.5 t |
| No modelado: grandes generadores (servicio aparte), barrido, locales que OSM no registra | ≈ 157 | — |

El total exacto depende de los establecimientos de `data/pois_osm.geojson`; el
programa lo imprime en cada corrida.

**Con `--ubicacion puntos --no-domiciliaria heredada`** el total es 318.4 t/día:

| Componente | t/día | % |
|---|---|---|
| Domiciliaria | 208.2 | 65 |
| Mercados grandes (9) | 64.9 | 20.4 |
| Mercados pequeños (13) | 14.9 | 4.7 |
| Restaurantes (1,552) | 13.2 | 4.1 |
| Escuelas (205) | 7.6 | 2.4 |
| Universidades (37) | 4.1 | 1.3 |
| Comercio (3,717) | 3.7 | 1.2 |
| Hoteles (246) y bares (80) | 1.7 | 0.5 |

En ese modo, la demanda por punto va de 0.14 kg (tramos de calle muy cortos) a
8,421.5 kg (un punto con un mercado grande).

De la diferencia entre los dos modos, unas 92 t son los mercados, las escuelas y
las universidades, que el modo por defecto excluye. El resto viene del cambio de
tasas.

## 6. Días acumulados

La EMAC recoge el área consolidada con dos frecuencias:
- lunes, miércoles y viernes;
- martes, jueves y sábado.

Cada calle se visita 3 veces por semana, así que una visita recoge 2 o 3 días de
basura.

Con `--dias-acumulados 2` o `3` se multiplica la demanda:
- **Con `fuentes`:** se multiplica toda, porque los grandes generadores ya están
  excluidos.
- **Con `heredada`:** se multiplica toda menos la de los grandes generadores.

Ese escenario debería correrse sobre la mitad de la ciudad que se atiende cada día.
La división en sectores no está implementada ([08_pendientes.md](08_pendientes.md)).

## 7. Reparto equitativo (`--reparto equitativo`)

Sirve como alternativa de comparación al modelo:

*B<sub>p</sub>* = *B* × *P<sub>p</sub>* / *P<sub>u</sub>*   ·   *B<sub>A</sub>* = *B<sub>p</sub>* / *Q<sub>p</sub>*

- *B* es el total de la ciudad que da el modelo. Se usa el mismo para comparar
  rutas con la misma carga total. El tipo de local no influye en dónde se pone la
  basura.
- *P<sub>p</sub>* y *P<sub>u</sub>* son la población de la parroquia y la población
  urbana (sección 2).
- *Q<sub>p</sub>* es el número de esquinas con basura de la parroquia. Son las
  mismas esquinas del modelo, así que la compactación y la cobertura no cambian.

**Uso:**
- `main.py --reparto equitativo` imprime la tabla *P<sub>p</sub>*,
  *B<sub>p</sub>*, *Q<sub>p</sub>*, *B<sub>A</sub>* por parroquia.
- Guarda el resultado en `resultados/mejor_solucion_equitativo_seed<N>.json`, sin
  pisar el del modelo.
- Requiere `--ubicacion esquinas` y `--demanda poblacion`.

**Comparación de rutas.** Grafo común, `--seed 42 --population 20 --generations 30`,
4,255 clientes y 224.51 t en ambas corridas:

| | Modelo | Equitativo |
|---|---|---|
| Costo total | 5,588.88 USD | 5,536.51 USD (−0.9 %) |
| Camiones | 15 | 15 |
| Distancia | 2,981.4 km | 2,927.6 km (−1.8 %) |
| Eventos de deadheading | 29 | 13 |
| Basura por esquina | Según calles y locales | 17.5 a 62.6 kg |

La diferencia de costo es menor al 1 %, del mismo orden que la variación del
algoritmo con 20 individuos y 30 generaciones. Para afirmar que una versión es más
barata hay que correr varias semillas y comparar promedios.

`src/evaluar_plan.py` mide si un plan hecho con una demanda se puede cumplir con la
otra ([06_reportes.md](06_reportes.md)).

## 8. Validaciones

El programa se detiene si:
- algún cliente no tiene parroquia o tiene 0 m de calle cubierta;
- el archivo de establecimientos está vacío;
- con `esquinas`, algún punto original queda asignado a una esquina sin basura;
- alguna demanda es ≤ 0;
- el total difiere más de 0.1 % de domiciliaria + no domiciliaria;
- en el modo residual, el total no domiciliario resulta negativo;
- con `equitativo`, alguna parroquia con población no tiene esquinas con basura.

También imprime:
- la población estimada y su diferencia con el censo;
- los totales por componente, y las toneladas y el porcentaje por tipo de
  establecimiento;
- los grandes generadores excluidos y los establecimientos descartados;
- la demanda mínima y máxima;
- lo que queda sin modelar respecto de la EMAC.

## 9. Reparto heredado (`--demanda heredada`)

`src/pipeline_demanda.py` (`calcular_demanda`) conserva el reparto del código
heredado. Solo sirve para reproducir el programa anterior con sus mismos datos:

- **Cómo reparte:** una meta fija de 60 t (`CONFIG['MAX_BASURA_SUBGRAFO']`) se
  reparte en proporción a pesos: 1 por nodo, más el peso del establecimiento más
  cercano (`PESOS_RESIDUO`). Agrega ±5 % de ruido, con su propia semilla (40).
- **Mínimo de 1 kg:** cada nodo recibe al menos 1 kg, y el exceso se resta al nodo
  de mayor demanda. En el grafo común, eso deja **un nodo con −1,711.79 kg**.
- **Concentración:** el 81 % de la basura queda en 22 mercados. Todo
  `amenity=marketplace` cuenta como mercado grande.
- **Con qué se combina:** `main.py` lo usa con la compactación por puntos sin la
  corrección de destino (`exigir_destino_cliente=False`) y sin entrega dividida.

## 10. Supuestos y limitaciones

- Poner la basura en las esquinas es un supuesto del modelo: hoy en Cuenca el camión
  recoge a lo largo de la calle.
- Las tasas son de Puno, no de Cuenca. Lo ideal sería un dato de la EMAC o un
  estudio de caracterización local.
- La tasa de los bares sale de una sola muestra; su efecto es de ~0.4 t/día.
- OSM no registra todos los locales (sección 4.2).
- Falta confirmar si la GPC de 0.576 kg/hab/día es urbana o cantonal.

## Fuentes

1. INEC (2022). Censo de Población y Vivienda. <https://www.censoecuador.gob.ec/>
2. Universidad del Azuay (2025). *Cuenca Cómo Vamos 2025*, eje 1 Demografía:
   60.64 % urbano; densidad por parroquia urbana (Dirección de Planificación
   Territorial, 2024).
3. EMAC EP. *Plan Estratégico 2024-2053*: GPC 0.576 kg/hab/día.
   <https://emac.gob.ec/wp-content/uploads/2025/07/plan_estraegico_2024_2053_Final.pdf>
4. EMAC EP. Página del servicio de recolección: 475 t/día, frecuencias, flota y
   servicio a grandes generadores. <https://emac.gob.ec/>
5. Fiallo, R. (2020). Generación per cápita y composición de residuos en Cuenca.
   Universidad del Azuay: 0.539 (urbana) y 0.403 (rural) kg/hab/día, muestreo 2018.
6. Municipalidad Provincial de Puno (2013). Estudio de caracterización física de
   residuos sólidos en el distrito de Puno.
   <https://sinia.minam.gob.pe/sites/default/files/siar-puno/archivos/public/docs/907.pdf>
7. Municipalidad Distrital de Elías Soplín Vargas (2019). Estudio de
   caracterización de residuos sólidos municipales (Segunda Jerusalén).
   <https://sinia.minam.gob.pe/sites/default/files/sial-rioja/archivos/public/docs/estudio_de_caracterizacion_de_residuos_solidos_municipales_2019.pdf>
8. Saeteros-Hernández, A. et al. (2025). Quantitative and Qualitative
   Characterization of Food Waste for Circular Economy Strategies in the
   Restaurant Sector of Riobamba, Ecuador. *Biomass*, 5(2), 18.
   <https://doi.org/10.3390/biomass5020018>
9. Castillo, M. para EMASEO EP (2012). Estudio de caracterización de residuos
   sólidos urbanos domésticos y asimilables a domésticos en el DMQ.
   <https://www.emaseo.gob.ec/documentos/pdf/Caracterizacion_residuos.pdf>
10. Concejo Cantonal de Cuenca (2003). Ordenanza que regula la gestión integral de
    los desechos y residuos sólidos en el cantón Cuenca, art. 9.
