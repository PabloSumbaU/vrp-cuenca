# Demanda en las esquinas, tasas con fuente y sin grandes generadores

**Noviembre de 2026**, para la entrega del 25 de noviembre. Cambia el paso 3
(demanda, `docs/13_demanda_poblacion.md`) y el paso 4 (compactación,
`docs/14_compactacion_v3.md`). Código: `src/esquinas.py` (nuevo), `src/demanda.py`,
`src/parametros_demanda.py`, `src/compactacion.py` (`compactar_esquinas`) y
`src/presentacion.py` (nuevo). Pruebas: `python -X utf8 tests\test_esquinas.py`
(41 pruebas).

Hay tres cambios, que responden a lo que pidió el ingeniero:

1. **La basura se pone en las esquinas.** La basura de cada calle se reparte entre
   las dos esquinas que la limitan, también en las calles largas.
2. **Se excluyen los grandes generadores**: mercados, universidades, escuelas y
   colegios, hospitales y similares, porque tienen su propio plan de recolección.
3. **Las tasas de los establecimientos que quedan tienen fuente.** Antes eran
   heredadas y no tenían ninguna.

El programa anterior se reproduce con
`main.py --ubicacion puntos --no-domiciliaria heredada`. La prueba 6 de
`tests/test_esquinas.py` verifica que da la misma demanda que el commit
`c8e3af4`, nodo por nodo.

Para presentar: `python -X utf8 src\presentacion.py --servir` genera
`resultados/presentacion/presentacion_demanda.html` y la abre en el navegador. En
`resultados/presentacion/capas/` deja las capas en GeoJSON para CARTO o QGIS.

La página tiene pestañas:
- **Mapa:** la zona urbana completa, con un panel de capas.
  - Puntos de OSM por clase y por basura asignada antes de llevarla a las esquinas.
  - Calles, esquinas por basura y reparto de cada establecimiento.
  - Establecimientos incluidos y grandes generadores excluidos.
  - Clientes finales, esquinas fusionadas y clientes de la compactación del
    26 de octubre.
  - Al hacer clic en cualquier elemento se ve su basura y a dónde va.
- **Pestañas de explicación:** nodos de OSM, basura total, reparto por población,
  establecimientos, esquinas, compactación, comparación con el reparto uniforme y
  fuentes. Cada una tiene un botón "Ver en el mapa" que activa las capas que le
  corresponden.

**Qué hay en cada esquina.** Al hacer clic en una esquina o en un cliente final,
la tarjeta muestra:
- Las calles que se cruzan ahí, con el nombre de OSM.
- Cada establecimiento que le aporta basura: su nombre, su tipo en español según
  la etiqueta de OSM (farmacia, panadería, ferretería, tienda de barrio…), la
  fracción de su basura que deja ahí y los kg que aporta.
- Aparte, los grandes generadores que están junto a esa esquina. No suman basura,
  pero se ubican en su calle para poder identificarlos.

La capa `esquinas.geojson` trae esas mismas listas en los campos `calles` y
`establecimientos`. La capa `establecimientos.geojson` trae `etiqueta_osm`,
`que_es` y `esquinas_id`.

Fondos del mapa:
- **Esri, gris claro:** el fondo por defecto. Carga siempre, sin clave.
- **CARTO (Voyager y claro):** desde el 25 de septiembre de 2026 exige una clave.
  Sin ella, el mapa muestra la marca "API KEY REQUIRED".
  - La clave es gratuita para uso no comercial, hasta 5 millones de solicitudes al
    mes. Se obtiene en <https://carto.com/basemaps/apikey>.
  - Se usa de dos formas: pegándola en el panel del mapa, donde queda guardada en
    ese navegador, o con `--carto-key`.
  - Con `--carto-key`, el script escribe `clave_carto.js` junto a la página. Ese
    archivo está en `.gitignore` y no llega al repositorio, pero quien reciba la
    carpeta de la presentación podrá ver la clave.
- **OpenStreetMap:** no pide clave, pero solo carga desde el servidor local
  (`--servir`).

---

## 1. Identificación de los nodos

El grafo común trae, del recorte (`src/recorte.py`), un `tipo_nodo` por nodo:

| Tipo | Qué es |
|---|---|
| `cliente` | Dentro del límite oficial de las 15 parroquias urbanas |
| `transito` | Fuera del límite; solo es parte del camino al relleno |
| `estacion`, `relleno` | Garaje y Pichacay |

Pero un nodo `cliente` de OSM no es necesariamente una esquina. OSM agrega nodos en
medio de una calle para dibujar curvas y para marcar dónde cambia un atributo de
la vía (nombre, número de carriles, sentido). `src/esquinas.py` clasifica cada nodo
cliente por el número de **vecinos distintos** en la red no dirigida. Una calle de
doble sentido tiene dos aristas en el grafo dirigido, pero se cuenta una vez.

| Clase | Vecinos | Recibe basura |
|---|---|---|
| Esquina | 3 o más | Sí |
| Nodo de paso | 2 | No: su basura va a las esquinas de su calle |
| Fin de calle | 1 (fondo de una calle sin salida) | No: va a la esquina de entrada |

Una **calle** es la cadena de tramos entre dos nodos que no son de paso: esquinas,
fines de calle o nodos que no son clientes. Cada tramo de OSM pertenece a
exactamente una calle (prueba 1).

Los conteos en el grafo común se ven al correr `main.py` o `src/presentacion.py`.
El mapa de la sección 1 de la presentación permite revisar la clasificación barrio
por barrio.

## 2. Reglas de reparto a las esquinas

| Caso | Basura domiciliaria | Establecimiento a una fracción *t* del largo desde la esquina A |
|---|---|---|
| Calle entre dos esquinas A y B | 50 % a A y 50 % a B | (1 − *t*) a A y *t* a B |
| Calle con una sola esquina (callejón, o calle que termina en un nodo que no es cliente) | Toda a esa esquina | Todo a esa esquina |
| Calle sin esquinas (un callejón colgado de un nodo de tránsito) | Queda como punto propio, en su fondo | Igual |
| Ciclo formado solo por nodos de paso | Uno de sus nodos se toma como esquina | Igual |

La tercera regla es la corrección C4 de la compactación: la basura nunca va a un
nodo de tránsito, al garaje ni al relleno.

- **Por qué 50 % y 50 %:** a lo largo de una calle de una misma parroquia la basura
  domiciliaria es uniforme, porque se reparte por metro de calle. Si cada vecino
  lleva su basura a la esquina más cercana, la mitad de la calle va a cada lado.
- **Por qué los establecimientos según su posición:** un restaurante a 10 m de la
  esquina A no tiene por qué dejar la mitad de su basura en B. El reparto lineal
  es la versión continua de "a la esquina más cercana" y conserva la masa.
- **Masa:** cada tramo aporta L/2 × la tasa (kg por metro) de la parroquia de cada
  uno de sus dos nodos clientes. Es exactamente la masa del modelo por puntos, de
  modo que cada parroquia recibe población × GPC antes del traslado, y el traslado
  no crea ni pierde basura (prueba 5).
- **Cobertura:** cada punto original queda atendido por la esquina más cercana a lo
  largo de su calle (`stats['mapa_punto']`), y `validar_cobertura` lo comprueba al
  final de cada corrida.

## 3. Cuánta basura y de dónde sale

### 3.1 Total

| Paso | t/día | Fuente |
|---|---|---|
| Recolección de la EMAC, todo el cantón | 475.0 | EMAC EP, página del servicio de recolección |
| − Parte rural: 234,566 hab × 0.403 kg | −94.5 | INEC 2022; Fiallo (2020), UDA |
| = Zona urbana | 380.5 | |
| **Domiciliaria**: 596,101 × 60.64 % × 0.576 kg | **208.2** | INEC 2022; Cuenca Cómo Vamos 2025; EMAC, Plan Estratégico 2024-2053 |
| **Restaurantes, hoteles, bares y comercios** de OSM × tasa (3.2) | **≈ 15** | Sección 3.2 |
| Lo demás: grandes generadores (servicio aparte), barrido, locales que OSM no registra | ≈ 157 | — |

Con un día de generación, la basura que entra en las rutas es de **unas 223 t/día**.
La cifra exacta depende de los establecimientos que haya en OSM; con los conteos
del 16 de octubre: 1,552 restaurantes, 246 hoteles, 80 bares y ~3,700 comercios. El
programa la imprime al correr.

**Por qué baja de 318.4 t.** De la diferencia, unas 92 t eran los mercados
(79.8 t), las escuelas (7.6 t) y las universidades (4.1 t), que ahora se excluyen.
El resto viene del cambio de tasas de los demás establecimientos.

### 3.2 Tasas de los establecimientos que entran

**Fuente principal:** Municipalidad Provincial de Puno (2013), *Estudio de
caracterización física de residuos sólidos en el distrito de Puno*, cuadros 14 y
17, publicado en el SINIA del MINAM del Perú.
<https://sinia.minam.gob.pe/sites/default/files/siar-puno/archivos/public/docs/907.pdf>

**Por qué esa fuente:**
- Es un estudio de caracterización con la metodología oficial del MINAM, con
  muestreo de 8 días por tipo y por tamaño de local.
- Puno es una ciudad andina con una generación domiciliaria parecida a la de
  Cuenca: 0.53 frente a 0.576 kg/hab/día.
- Reporta todos los tipos que usa el modelo en un mismo estudio y con el mismo
  método.

La tasa es el promedio ponderado por número de locales: total kg/día del tipo
dividido entre el número de locales.

| Tipo (etiquetas de OSM) | Cálculo con los datos de Puno | Tasa (kg/día) | Rango en Puno por tamaño | Heredada |
|---|---|---|---|---|
| Restaurante (`restaurant`, `cafe`, `fast_food`) | 4,660.49 kg / 686 locales (24 muestras) | **6.79** | 4.15 – 24.80 | 8.50 |
| Hotel (`hotel`, `hostel`, `guest_house`) | 1,716.65 kg / 296 hospedajes (11 muestras) | **5.80** | 2.68 – 17.65 | 5.69 |
| Bar (`bar`, `pub`) | Bar, karaoke, video pub (1 muestra) | **5.32** | — | 4.06 |
| Panadería (`shop=bakery`, `pastry`) | (309.12 + 246.00) kg / 63 locales | **8.81** | 6.44 – 16.40 | 1.00 (como comercio) |
| Comercio (otro `shop=*`, y `amenity=pharmacy`) | Bodegas, cabinas, locutorios y peluquerías: 721.36 kg / 1,795 locales | **0.40** | 0.32 – 0.76 | 1.00 |

**Contraste con otros estudios:**

| Estudio | Restaurante | Comercio |
|---|---|---|
| Segunda Jerusalén, Perú, 2019 (SINIA) | 8.87 (9 locales) | 1.35 (bodegas, 22 locales) |
| Riobamba, Ecuador, 2025 (Saeteros-Hernández et al., *Biomass* 5(2):18) | 18.48 (13 restaurantes turísticos; todo el residuo) | — |
| Tasa heredada | 8.50 | 1.00 |

- Las tasas heredadas de restaurante, hotel y bar caen dentro de los rangos medidos,
  así que su magnitud era razonable aunque no tuviera fuente.
- La de comercio era 2.5 veces la de Puno, pero está dentro del rango si se
  considera también Segunda Jerusalén.
- Se adopta Puno por coherencia: un solo estudio, un solo método, todos los tipos.

**Estudios de Ecuador.** Se usan como contraste, no como base, porque no dan una
tasa por tipo de local:
- Riobamba 2025 midió solo 13 restaurantes turísticos: 18.48 kg/día por
  restaurante, frente a 6.79 de Puno.
- Quito 2012 da un total comercial por habitante.

Sensibilidad: si todos los restaurantes tuvieran la tasa de Riobamba, *E* subiría
≈ 18 t y el total pasaría de ≈ 223 a ≈ 241 t/día (+8 %). La presentación calcula
el valor exacto.

**Control de arriba hacia abajo.** EMASEO (Quito, 2012) midió una generación
comercial de 0.138 kg/hab/día, frente a 0.525 domiciliaria. Aplicado a Cuenca
serían unas 50 t/día de comercio. Los establecimientos de OSM suman ≈ 15 t, así
que **OSM no registra buena parte de los locales**: muchas tiendas de barrio no
están mapeadas. Esa diferencia queda en "no modelado".
- Como la basura domiciliaria es ~93 % de la de las rutas, el efecto sobre el
  reparto es pequeño.
- Si se quisiera completar, `modo_no_domiciliario='residual'` permite fijar el
  total y usar las tasas solo como pesos. No se recomienda: concentraría la basura
  de locales no mapeados en los locales mapeados.

### 3.3 Grandes generadores: excluidos

| Tipo | Etiquetas de OSM |
|---|---|
| Mercado | `amenity=marketplace` |
| Universidad | `amenity=university` |
| Escuela y colegio | `amenity=school`, `college`, `kindergarten` |
| Hospital y clínica | `amenity=hospital`, `clinic` |
| Centro comercial | `shop=mall`, `department_store` |
| Supermercado | `shop=supermarket` |

**Fundamento:**
- Es la indicación del ingeniero.
- La EMAC atiende a los grandes generadores con un servicio aparte, todos los días
  y con contenedores en sus predios (página del servicio de recolección), así que
  los camiones de las rutas domiciliarias no los recogen.
- La ordenanza municipal de 2003 (art. 9) exige a los locales que generan
  cantidades significativas un espacio propio de almacenamiento. No define un
  umbral.

Se descargan igual de OSM, para contarlos y mostrarlos en el mapa como excluidos.
La lista está en `P.GRANDES_GENERADORES_EXCLUIDOS`.

**Farmacias.** En OSM son `amenity=pharmacy`, no `shop`, así que hasta el 5 de
noviembre no se descargaban. Ahora cuentan como comercio (0.40 kg/día). Para
incluirlas hay que volver a descargar los establecimientos una vez, con
`--actualizar-pois`. El modo heredado no las clasifica, así que su demanda no
cambia.

**Decisión a revisar: los supermercados.** En OSM, algunos locales pequeños
(minimercados) están etiquetados como `supermarket`. Si el equipo prefiere
contarlos como comercio, basta con quitar `'supermercado'` de la lista.

**Días acumulados.** Como los grandes generadores ya no entran, con
`--dias-acumulados 2` toda la demanda se multiplica por 2.

## 4. Compactación sobre las esquinas

**Esquina con basura y cliente no son lo mismo.** La esquina es donde se deja la
basura; el cliente es la parada del camión. Si dos esquinas de la misma calle
están a ≤ 80 m entre sí por la red, en ambos sentidos, el camión las atiende en
una sola parada. Su basura se suma. Para que cada esquina sea su propio cliente:
`main.py --fusion-m 0` (y `presentacion.py --fusion-m 0`).

`compactar_esquinas` aplica a las esquinas la regla 2 de la compactación v3: dos
esquinas de la **misma calle** a ≤ 80 m **por la red, en ambos sentidos**, se
atienden en una sola parada. La regla 1 (callejones) ya no hace falta, porque la
basura de un callejón quedó en su esquina de entrada.

El mapa que devuelve va de cada punto original del grafo a su cliente final,
pasando por su esquina, y lo usan `validar_cobertura` y los mapas. Después se
aplica la entrega dividida, igual que antes.

El número de clientes finales en el grafo común se sabrá al correrlo. Será menor
que los 10,586 puntos y, previsiblemente, del orden de los 4,511 de la
compactación anterior: los nodos de paso desaparecen, y las esquinas cercanas se
fusionan igual que antes.

## 5. Reparto equitativo (propuesta del profesor)

**Definición** (acordada el 6 de noviembre): el total de la ciudad se reparte entre
parroquias solo por población, y cada parroquia lo divide en partes iguales entre
sus esquinas:

*B<sub>p</sub>* = *B* × *P<sub>p</sub>* / *P<sub>u</sub>*  ·  *B<sub>A</sub>* = *B<sub>p</sub>* / *Q<sub>p</sub>*

- *B* es el total de la ciudad del modelo (≈ 224.5 t/día), para comparar las rutas
  con la misma carga total. No se usan los tipos de local: su basura entra en *B*,
  pero no influye en dónde se pone.
- *P<sub>p</sub>* y *P<sub>u</sub>* son la población de la parroquia y la urbana
  (pestaña "Reparto por parroquia").
- *Q<sub>p</sub>* es el número de esquinas con basura de la parroquia. Son las
  mismas esquinas que en el modelo, así que la compactación y la cobertura son
  iguales.

Se eligió repartir entre esquinas y no entre nodos de OSM porque la propuesta del
profesor no parte de OSM.

**Uso:**
- `calcular_demanda_poblacion(..., reparto='equitativo')`.
- `main.py --reparto equitativo` corre las rutas con esta demanda y guarda el
  resultado en `resultados/mejor_solucion_equitativo_seed{N}.json`, sin pisar el
  del modelo.
- En la presentación, el selector "Reparto de la basura" del mapa cambia entre las
  dos versiones. La pestaña "Esquinas: equitativo" muestra *B<sub>p</sub>* /
  *Q<sub>p</sub>* por parroquia.

**Comparación** (pestaña "Comparación"):
- Dos esquinas reales de la misma parroquia, con lo que les da cada versión.
- Un gráfico de cuántas esquinas reciben, con el modelo, menos de la mitad, algo
  parecido o más de 1.5 veces lo que les da el reparto equitativo.
- Las toneladas que cambian de esquina al pasar de una versión a otra.
- Una capa del mapa con la diferencia en cada esquina.

Los costos de las rutas se comparan corriendo `main.py` y
`main.py --reparto equitativo` con la misma semilla. Con `--reparto equitativo`, la
consola imprime además la tabla *P<sub>p</sub>*, *B<sub>p</sub>*, *Q<sub>p</sub>*,
*B<sub>A</sub>* por parroquia.

**Comparación de rutas** (grafo común, 6 de noviembre, `--seed 42 --population 20
--generations 30`, 4,255 clientes, 224.51 t en las tres corridas):

| | Modelo | Equitativo (*B<sub>p</sub>* por población) | Equitativo (*B<sub>p</sub>* del modelo, definición anterior) |
|---|---|---|---|
| Costo total | 5,588.88 USD | 5,536.51 USD (−0.9 %) | 5,587.89 USD |
| Camiones | 15 | 15 | 15 |
| Distancia | 2,981.4 km | 2,927.6 km (−1.8 %) | 2,980.4 km |
| Deadheading | 29 eventos | 13 eventos | 15 eventos |
| Basura por esquina | según calles y locales | 17.5 a 62.6 kg | — |

Los camiones son los mismos en las tres. El costo varía menos del 1 %, una
diferencia del mismo orden que la variación del algoritmo con 20 individuos y 30
generaciones: las dos versiones equitativas difieren entre sí 51 USD solo por mover
unas 16 t entre parroquias. Para afirmar que una versión es más barata hay que
correr varias semillas y comparar promedios.

**Comparación anterior (reparto uniforme por nodo de OSM, entre parroquias).**
Con la misma basura en cada nodo, el 9 % de la basura cambiaba de parroquia y el
27 % de esquina (grafo común, 6 de noviembre). Las mayores diferencias por
parroquia eran Gil Ramírez Dávalos (−75 %) y Huayna Cápac (+41 %). Se reemplazó por
la definición de arriba.

### 5.1 ¿Se puede cumplir el plan si la basura real es otra?

Las rutas se planifican con una demanda supuesta y se ejecutan con la basura que
de verdad hay en cada esquina. `src/evaluar_plan.py` toma un plan ya optimizado
(el JSON que guarda `main.py`) y lo evalúa con otra demanda, sin volver a
optimizar. Usa las mismas reglas de distancia, velocidad y tiempo de servicio que
el reporte de `main.py`: evaluado con su propia demanda, da el mismo costo que
`main.py` (comprobado).

```powershell
python -X utf8 src\evaluar_plan.py      # plan equitativo (seed 42) con la basura del modelo
python -X utf8 src\evaluar_plan.py --plan resultados\mejor_solucion_seed42.json --real equitativo
```

Hace dos evaluaciones:
1. **Plan tal cual:** mismas paradas, en el mismo orden y con las mismas descargas.
   Cuenta los viajes que pasan de 12 t y los camiones que pasan de 8 h.
2. **Operación ajustada:** el camión descarga cuando la siguiente parada no cabe.
   Cuenta los viajes al relleno de más o de menos, los km extra y las horas fuera
   de la jornada.

**Resultado en el grafo común** (6 de noviembre, planes de `--seed 42
--population 20 --generations 30`, 15 camiones y 22 viajes cada uno):

| | Plan equitativo con la basura del modelo | Plan del modelo con la basura equitativa |
|---|---|---|
| Viajes que pasan de 12 t (plan tal cual) | 6 de 22 | 7 de 22 |
| Exceso total / mayor exceso en un viaje | 4,126 kg / 1,587 kg | 3,512 kg / 1,437 kg |
| Camiones fuera de jornada (tal cual) | 0 | 2 |
| Viajes al relleno (ajustado) | 25 (+3) | 24 (+2) |
| Distancia y costo extra (ajustado) | +135.3 km, +131.74 USD (+2.4 %) | +128.3 km, +124.91 USD (+2.2 %) |
| Camiones fuera de jornada (ajustado) | 5 (1 h 13 min en total) | 7 (1 h 03 min en total) |

**Lectura:**
- Las dos demandas tienen el mismo total y llevan a planes de costo casi igual,
  pero son lo bastante distintas esquina por esquina como para que un plan hecho
  con una no se pueda cumplir con la otra. Cerca de un tercio de los viajes se
  pasa de la capacidad, con excesos de hasta 1.6 t.
- Ajustar sobre la marcha cuesta unos 125 a 132 USD más por jornada (+2.2 a
  2.4 %), con 2 o 3 viajes extra al relleno y varios camiones que terminan
  fuera de las 8 h.
- El efecto es simétrico: no demuestra cuál demanda es la correcta. Demuestra
  que la elección de la demanda importa para que el plan sea ejecutable. Por eso
  conviene planificar con la demanda que tenga más sustento en datos, que es el
  modelo.

## 6. Uso

```powershell
python -X utf8 main.py                                   # esquinas + tasas con fuente (por defecto)
python -X utf8 main.py --reparto equitativo              # propuesta del profesor (sección 5)
python -X utf8 main.py --ubicacion puntos --no-domiciliaria heredada   # programa del 26 de octubre
python -X utf8 main.py --actualizar-pois                 # volver a descargar los establecimientos
python -X utf8 src\presentacion.py --servir              # página y capas; la abre en el navegador
python -X utf8 src\presentacion.py --solo-servir         # abrir la página ya generada
python -X utf8 src\presentacion.py --solo-servir --carto-key TU_CLAVE   # con el fondo de CARTO
python -X utf8 tests\test_esquinas.py                    # 41 pruebas, sin conexión
```

**Establecimientos guardados.** La primera corrida descarga los establecimientos y
los guarda en `data/pois_osm.geojson` (`CONFIG['POIS_PATH']`). Las siguientes
corridas los leen de ahí, así que dos corridas ya no difieren porque OSM cambió
entre días (pendiente del Bloque A). Conviene versionar ese archivo cuando quede
fijado.

## 7. Reproducibilidad

Dos corridas dan el mismo resultado si usan los mismos datos de entrada y la misma
semilla.

| Qué | Cómo queda fijo |
|---|---|
| Red vial | `data/grafo_urbano_cuenca.graphml` (archivo local, no se vuelve a descargar) |
| Establecimientos | `data/pois_osm.geojson`; solo cambia con `--actualizar-pois` |
| Demanda y compactación | No tienen azar: con los mismos archivos dan lo mismo |
| Algoritmo genético y Clarke & Wright | `main.py --seed N` (42 por defecto) |

**Verificado el 6 de noviembre de 2026**, con el grafo sintético: dos corridas
completas con `--seed 3`, en procesos separados y con distinto `PYTHONHASHSEED`,
dieron el mismo JSON de resultados. Con `--seed 4` el resultado cambia.

Para fijar la propuesta:
1. Versionar `data/pois_osm.geojson`. No está en `.gitignore`.
2. Correr siempre con la misma semilla, por ejemplo
   `python -X utf8 main.py --seed 42`.
3. Anotar la semilla en el informe. El JSON de resultados ya la guarda en el campo
   `semilla`.

Correr varias semillas sirve para mostrar cuánto varía el algoritmo, pero el
resultado que se presenta es el de una semilla fija.

## 8. Limitaciones

- Poner la basura en las esquinas es un supuesto pedido por el ingeniero. En Cuenca
  el camión recoge a lo largo de la calle.
- Las tasas son de Puno, no de Cuenca. Lo ideal sería un dato de la EMAC o un
  estudio de caracterización local.
- La tasa de bares se basa en una sola muestra (efecto mínimo: ~0.4 t/día).
- OSM no registra todos los locales (sección 3.2).

## Fuentes

1. INEC (2022). Censo de Población y Vivienda. <https://www.censoecuador.gob.ec/>
2. Universidad del Azuay (2025). *Cuenca Cómo Vamos 2025*, eje 1 Demografía.
3. EMAC EP. *Plan Estratégico 2024-2053*.
   <https://emac.gob.ec/wp-content/uploads/2025/07/plan_estraegico_2024_2053_Final.pdf>
4. EMAC EP. Página del servicio de recolección (consultada en octubre de 2026). <https://emac.gob.ec/>
5. Fiallo, R. (2020). Generación per cápita y composición de residuos en Cuenca.
   Universidad del Azuay.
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
