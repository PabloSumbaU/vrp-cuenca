# Grafo de la zona urbana

Todo el programa trabaja sobre `data/grafo_urbano_cuenca.graphml`. Es la red vial
de las 15 parroquias urbanas, con cada nodo etiquetado según su rol. Este archivo
no se versiona porque es pesado. Se genera una vez con `src/recorte.py`.

## 1. Cómo se genera (`src/recorte.py`)

```bash
python src/recorte.py
```

**Entradas:**
- `data/cuenca_graph.graphml`: la red vial de OSM de toda la ciudad (18,875 nodos y
  41,624 aristas). No está en el repositorio.
- `data/limite_urbano_oficial.json`: la capa oficial `ide:limites_parroquias_urbanas`,
  descargada por WFS del GeoServer del GAD Municipal
  (`https://ide.cuenca.gob.ec/geoserver/ide/wfs`).

Las rutas de estos archivos están escritas en el bloque `__main__` del script.

**Pasos de `generar_grafo_zona`:**

1. **Límite.** `_cargar_poligono` une las 15 parroquias, repara la geometría y le
   agrega un margen de 10 m (en UTM 17S, EPSG:32717). El margen evita perder las
   calles que corren justo sobre el límite.
2. **Nodos dentro.** Entran los nodos que tocan el polígono (`intersects`).
3. **Garaje y relleno.** Se busca el nodo más cercano a cada coordenada conocida. Si
   queda a más de 150 m, el programa se detiene con un error.
4. **Corredor.** Se agregan los nodos de los caminos más cortos de ida y de vuelta
   entre el garaje y el relleno. El relleno está fuera de la zona urbana.
5. **Componente fuertemente conexa.** Se conserva solo la componente que contiene al
   garaje, y se exige que el relleno también esté en ella. Así se descartan los
   nodos a los que no se puede entrar o de los que no se puede salir sin pasar por
   fuera de la zona (58 nodos). Por construcción, desde cualquier nodo se puede ir a
   cualquier otro y volver.
6. **Etiquetas.** Cada nodo recibe su `tipo_nodo` (sección 2).
7. **Parroquia.** `_asignar_parroquia` asigna a cada cliente la parroquia que lo
   contiene. Si cae en el margen del borde, se le asigna la más cercana
   (`sjoin_nearest`).
8. Opcionalmente se escribe `data/qa_nodos_zona.geojson` con los nodos como
   puntos, para revisarlos en QGIS o CARTO.

## 2. Estructura

- **Tipo:** `networkx.MultiDiGraph` dirigido. Una calle de un solo sentido tiene
  una arista, y una de doble sentido tiene una en cada dirección.
- **Coordenadas:** WGS84 (`EPSG:4326`). En cada nodo, `x` es la longitud e `y` la
  latitud.
- **ID de los nodos:** el ID original de OpenStreetMap.
- **Aristas:** `length` en metros, más los atributos estándar de OSMnx (`name`,
  `oneway`, `highway`, `geometry`…).

Atributos de nodo que agrega el recorte:

| Atributo | Valores | Significado |
|---|---|---|
| `tipo_nodo` | `cliente` | Dentro del límite urbano: un lugar donde se puede recoger |
| | `transito` | Fuera del límite: solo forma parte del corredor al relleno |
| | `estacion` | El garaje (un nodo) |
| | `relleno` | El relleno sanitario de Pichacay (un nodo) |
| `parroquia` | Nombre en mayúsculas, p. ej. `YANUNCAY` | Solo en los nodos `cliente`; vacío en los demás |

Durante una corrida, el programa agrega otros atributos en memoria; ninguno se
guarda en el archivo:
- `demanda_kg` (en `demanda.py`);
- `demanda` y `demand`, en toneladas (en `VRPSystem`);
- `virtual_de`, en los clientes virtuales de la entrega dividida
  ([03_compactacion.md](03_compactacion.md)).

## 3. Cifras

| | Valor |
|---|---|
| Nodos totales | 10,652 |
| `cliente` | 10,586 |
| `transito` | 64 |
| `estacion` / `relleno` | 1 / 1 |
| Aristas | 23,048 |
| Área del límite urbano, con el margen de 10 m | 72.6 km² |
| Camino más corto garaje → relleno | 17.84 km |
| Aristas paralelas (mismo par de nodos y mismo sentido) | 66 |

| Nodo especial | ID | Coordenada de referencia (lon, lat) | Distancia al nodo |
|---|---|---|---|
| Garaje | `639837109` | (−78.9814250, −2.8758464) | 0 m |
| Relleno (Pichacay) | `6433377455` | (−78.930210, −2.965480) | 40 m |

**Clientes por parroquia:**

| Parroquia | Nodos | Parroquia | Nodos |
|---|---|---|---|
| Yanuncay | 2,042 | El Batán | 648 |
| San Sebastián | 1,393 | El Vecino | 567 |
| Machángara | 1,263 | Sucre | 486 |
| Bellavista | 806 | Cañaribamba | 318 |
| Huayna Cápac | 704 | San Blas | 192 |
| Totoracocha | 703 | El Sagrario | 71 |
| Hermano Miguel | 677 | Gil Ramírez Dávalos | 53 |
| Monay | 663 | | |

## 4. Cómo cargarlo

```python
import osmnx as ox

G = ox.load_graphml("data/grafo_urbano_cuenca.graphml")
clientes = [n for n, d in G.nodes(data=True) if d.get("tipo_nodo") == "cliente"]
garaje   = next(n for n, d in G.nodes(data=True) if d.get("tipo_nodo") == "estacion")
relleno  = next(n for n, d in G.nodes(data=True) if d.get("tipo_nodo") == "relleno")
```

Un nodo `cliente` es un lugar candidato de recolección, no un cliente real. La
demanda, la compactación y los parámetros operativos se calculan después
(`demanda.py`, `compactacion.py`, `config.py`).

## 5. Accesibilidad (`src/accesibilidad.py`, opcional)

`verificar_accesibilidad(G)` comprueba, en varios hilos, que cada cliente sea
alcanzable desde el garaje y que desde él se pueda llegar al relleno. Si un
cliente falla, se le cambia la etiqueta a `no_accesible`; el nodo no se borra.

No forma parte del flujo por defecto: la componente fuertemente conexa del recorte
ya lo garantiza, y en este grafo excluye 0 de 10,586 clientes. Se activa con
`main.py --check-accesibilidad`.

Si excluye algún cliente, `main.py` escribe el grafo con las etiquetas nuevas en un
archivo temporal y lo usa solo en esa corrida; el archivo original no se modifica.
`python src/accesibilidad.py` solo informa cuántos clientes se excluirían.

## 6. Limitaciones

- La red es la de OpenStreetMap: puede faltar alguna calle o haber errores de
  sentido de circulación.
- Un nodo que cae en el margen de 10 m se asigna a la parroquia más cercana.
- Los 64 nodos `transito` están fuera de la zona urbana y nunca reciben basura
  ([02_demanda.md](02_demanda.md), [03_compactacion.md](03_compactacion.md)).
