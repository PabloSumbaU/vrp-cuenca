# Interfaz para transferir resultados entre algoritmos

Punto 3 de la revisión del 21 de diciembre de 2026: definir cómo pasan los resultados
del algoritmo de Clarke & Wright a los otros algoritmos. Desde el Hito 12, las rutas de
cualquier algoritmo entran a nuestro algoritmo genético como un individuo de la
población inicial, en un **formato común**: un archivo JSON por zona y tipo de día.

No hace falta volver a implementar Clarke & Wright: se usan los resultados del otro
grupo tal como los produce su programa. Como el split vuelve a cortar su recorrido de
forma óptima y la élite conserva siempre al mejor individuo, **el resultado nunca es
peor que su plan evaluado en nuestro modelo**.

## 1. Formato común

Un archivo por zona y tipo de día, `zona<Z>_<dia>.json` (`src/intercambio.py`):

```json
{
  "formato": "vrp-cuenca/rutas-v1",
  "grupo": "Grupo Clarke & Wright",
  "algoritmo": "Clarke & Wright + mejora entre rutas",
  "zona": 1,
  "dia": "primero",
  "grafo": {"nodos": 10652, "aristas": 23048},
  "parametros": {"precio_diesel_usd_galon": 3.019, "mantenimiento_usd_km": 0.967},
  "resumen": {"rutas": 7, "km": 345.8, "costo_usd": 1955.53, "toneladas": 78.56},
  "rutas": [["10975893486", "1566365638", "..."], ["..."]]
}
```

| Campo | Obligatorio | Qué es |
|---|---|---|
| `rutas` | Sí | Una lista por ruta, con las paradas en el orden de visita, como ids de nodo de OpenStreetMap en texto. Sin garaje ni relleno: cada ruta sale del garaje, recoge, va al relleno y vuelve |
| `formato` | No | `vrp-cuenca/rutas-v1` |
| `grupo`, `algoritmo` | No | Quién produjo el plan y con qué |
| `zona`, `dia` | No | Zona EMAC (1 a 8) y tipo de día (`primero` u `otro`); también van en el nombre del archivo |
| `grafo` | No | Nodos y aristas del grafo usado. Debe ser el grafo común (10,652 nodos, 23,048 aristas) para que los ids coincidan |
| `parametros` | No | Los parámetros con que corrió, para comparar |
| `resumen` | No | Su resultado: rutas, km, costo y toneladas |

Además del formato común, `src/intercambio.leer` acepta el JSON de una corrida de
`main.py` (que tiene `rutas` igual) y los `Z<Z>_<tipo>_secuencias.json` del script de
Clarke & Wright del otro grupo.

## 2. Cómo entra al algoritmo genético

1. **Traducción a nuestras paradas.** Cada grupo agrupa las esquinas a su manera: el
   nodo que el otro grupo eligió como representante de una parada puede ser, para
   nosotros, una esquina más de otra parada. Cada nodo del plan se lleva a su parada
   con el mapa de compactación de `main.preparar_instancia`. Si dos nodos caen en la
   misma parada, cuenta la primera vez; los nodos que no son de la zona se saltan, y
   las paradas que el plan no visita van al final.
2. **Recorrido gigante.** Las rutas se encadenan en su orden y forman un cromosoma.
3. **Reparación y split.** Como cualquier individuo: el camión recoge al pasar, y el
   split corta el recorrido en rutas con nuestra basura y nuestras restricciones.
4. **Población inicial.** El individuo reemplaza a uno de los aleatorios. `main.py`
   guarda en `iniciales` su costo en nuestro modelo (generación 0) y cuántas paradas
   se tradujeron.

`main.py --inicial` acepta varios planes. `semana.py --inicial-de CARPETA` da a cada
zona y día el plan `zona<Z>_<dia>.json` de esa carpeta; el día `otro` recibe además
nuestro arranque en caliente (la mejor solución del primer día).

## 3. Uso con el script de Clarke & Wright del otro grupo

1. Correr su script (`Clarke_Wright_CodigoFuente_solo_CW.py`) con los parámetros
   comunes (3.019 USD/gal, 0.967 USD/km). Junto al script deben estar
   `MapeoCallesCiudad.graphml`, `zonas_emac.geojson` y `limites_parroquias_urbanas.json`
   (copia de `data/limite_urbano_oficial.json`). Escribe la carpeta `Resultados_<fecha>`.
2. Convertir su carpeta al formato común:
   ```bash
   python -X utf8 importar_resultados.py "C:/.../C&W/Resultados_20261219_215844" --salida resultados/cw_grupo/entrada
   ```
3. Correr la semana arrancando desde sus planes:
   ```bash
   python -X utf8 semana.py --inicial-de resultados/cw_grupo/entrada --carpeta resultados/cw_grupo --population 20 --generations 5000 --sin-mejora 1000 --semillas 1 2 3 --paralelo 3 --reportes
   ```
4. Comparar por zona y día, frente a nuestros resultados finales:
   ```bash
   python -X utf8 importar_resultados.py --comparar resultados/cw_grupo/entrada --carpeta resultados/cw_grupo --base resultados/final_2175 --semillas 1 2 3
   ```
   Escribe `resultados/cw_grupo/comparacion_cw.md`.

## 4. Resultados del otro grupo (19 de diciembre de 2026)

Su script, con los parámetros comunes, sobre el mismo grafo (10,652 nodos y 23,048
aristas):

| | Su C&W base | Su C&W + mejora entre rutas | Nuestro genético solo (`resultados/final_2175`) | **Nuestro genético desde su C&W (`resultados/cw_grupo`)** |
|---|---|---|---|---|
| Rutas por semana | 175 | 149 | 139 | **137** |
| km por semana | — | 8,670.7 | 8,773.8 | **8,214.4** |
| Costo de la semana | 51,366.77 USD | 44,475.93 USD | 42,978.85 USD | **41,418.60 USD** |
| Costo por tonelada | 35.87 USD/t | 31.05 USD/t | 30.01 USD/t | **28.92 USD/t** |
| Camiones por día (L a S) | — | 20, 19, 17, 17, 17, 17 | 16, 16, 12, 16, 12, 16 | **16, 16, 11, 14, 11, 14** |

- Sus 16 corridas son factibles (carga, 4 h de recolección y 6.8 h de turno).
- Usan más paradas que nosotros (5,696 frente a 4,255): su compactación fusiona menos
  esquinas. La traducción las lleva a nuestras paradas.
- **Su basura por zona difiere de la nuestra** (reparten la población de cada
  parroquia por densidad × área); la de la semana es la misma (1,432.2 t). Por eso,
  su plan evaluado en nuestro modelo no da exactamente su costo.
- Su mejora entre rutas (vaciar rutas pequeñas, mover e intercambiar paradas entre
  rutas) baja su costo un 13 %. Es la búsqueda local que a nuestro genético le falta
  ([08_pendientes.md](08_pendientes.md)).

## 5. Resultado: su C&W como punto de partida de nuestro genético

Semana corrida con `--inicial-de` (19 de diciembre de 2026; población 20, hasta 5000
generaciones, parar tras 1000 sin mejora, semillas 1 a 3), comparada con
`importar_resultados.py --comparar` (`resultados/cw_grupo/comparacion_cw.md`):

- Su plan evaluado en nuestro modelo cuesta 43,558.27 USD por semana: más que nuestro
  resultado sin sus planes (42,978.85 USD).
- Arrancando desde él, nuestro genético llega a **41,418.60 USD (−3.6 %)**, con 137
  rutas, 8,214.4 km (−6.4 %) y menos camiones el miércoles, el viernes, el jueves y el
  sábado. Mejora en 14 de las 16 zonas y días; solo la zona 5 queda entre 2 y 26 USD
  peor. La zona 3 da dos tercios de la mejora (−1,031 USD por semana; el día `otro`
  pasa de 7 a 6 rutas).
- **Por qué:** su plan tiene otra estructura que la de nuestro C&W, y nuestro genético
  mejora poco su punto de partida, así que el punto de partida pesa mucho. Confirma la
  debilidad de [08_pendientes.md](08_pendientes.md): falta búsqueda local entre rutas.
- **Decisión:** `resultados/cw_grupo` pasa a ser el resultado final del proyecto.
  Tomar la mejor de las dos corridas en cada zona y día ahorraría solo 29 USD más.

## 6. Pruebas

`tests/test_intercambio.py` (17 verificaciones):
- escribir y leer el formato común, las corridas de `main.py` y las secuencias de C&W;
- traducción de nodos a paradas (directos, traducidos, repetidos, ajenos y faltantes);
- conversión de una carpeta del script de C&W;
- `main.py --inicial` con dos planes sobre el grafo sintético, uno con las paradas
  nombradas por otros nodos: se traducen todas, cada plan se evalúa en la generación 0
  y el resultado no es peor que el mejor de ellos;
- la tabla de comparación.
