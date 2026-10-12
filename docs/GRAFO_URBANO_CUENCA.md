# Grafo vial de la zona urbana de Cuenca — `grafo_urbano_cuenca.graphml`

Grafo común acordado para todos los grupos del proyecto de optimización de rutas
de recolección. Este documento describe qué contiene, cómo se generó y cómo usarlo.

## 1. Archivos

| Archivo | Qué es | ¿Necesario? |
|---|---|---|
| `grafo_urbano_cuenca.graphml` | La red vial de la zona urbana, con los nodos etiquetados | Sí |
| `limite_urbano_oficial.json` | El límite urbano usado para el recorte (GeoJSON, 15 polígonos de parroquias urbanas) | Recomendado (para mapas y para sectorizar) |
| `qa_nodos_zona.geojson` | Los nodos del grafo como puntos, con su etiqueta y parroquia | Opcional (para revisar visualmente en QGIS) |

## 2. Fuentes

- **Red vial**: OpenStreetMap, descargada con OSMnx por el grupo anterior del
  proyecto (`cuenca_graph.graphml`: 18,875 nodos y 41,624 aristas, toda la ciudad).
- **Límite urbano**: capa oficial `ide:limites_parroquias_urbanas` del GeoServer
  del GAD Municipal de Cuenca (`https://ide.cuenca.gob.ec/geoserver/ide/wfs`),
  descargada en octubre de 2026. Es el mismo límite que muestra el visor de mapas
  de la Alcaldía.

## 3. Cómo se generó

Script: `src/recorte.py`.

1. Se unen los 15 polígonos de parroquias urbanas en uno solo y se amplía **10 m**,
   para no perder las calles que corren justo sobre el límite.
2. Se toman los nodos de la red vial que caen dentro de ese polígono.
3. Se agrega el **corredor Garaje↔Relleno**: los nodos del camino más corto, de ida
   y de vuelta, entre el garaje y el relleno sanitario de Pichacay, que está fuera
   de la zona urbana.
4. Se conserva solo la **componente fuertemente conexa** que contiene al garaje y
   al relleno. Es decir: desde cualquier nodo del grafo se puede llegar a cualquier
   otro, y volver, respetando el sentido de las calles. Se descartaron 58 nodos que
   quedaban aislados tras el corte.
5. Cada nodo se etiqueta con su rol y, si es un punto de recolección, con su
   parroquia.

## 4. Estructura

- **Tipo**: grafo **dirigido** (`networkx.MultiDiGraph`). Las calles de sentido
  único tienen una sola arista; las de doble sentido, una en cada dirección.
- **Sistema de coordenadas**: WGS84 (`EPSG:4326`). En cada nodo, `x` = longitud,
  `y` = latitud.
- **ID de los nodos**: el ID original de OpenStreetMap.
- **Aristas**: `length` (longitud en **metros**), además de los atributos estándar
  de OSMnx (`name`, `oneway`, `highway`, etc.).

### Atributos de nodo agregados

| Atributo | Valores | Significado |
|---|---|---|
| `tipo_nodo` | `cliente` | Dentro del límite urbano: **punto candidato de recolección** |
| | `transito` | Fuera del límite, solo parte del corredor al relleno: el camión **pasa pero no recoge** |
| | `estacion` | El garaje (1 nodo) |
| | `relleno` | Relleno sanitario de Pichacay (1 nodo) |
| `parroquia` | Nombre en mayúsculas (p. ej. `YANUNCAY`) | Parroquia urbana del nodo. Solo en nodos `cliente`; vacío en los demás |

## 5. Cifras

| | Valor |
|---|---|
| Nodos totales | **10,652** |
| `cliente` | 10,586 |
| `transito` | 64 |
| `estacion` / `relleno` | 1 / 1 |
| Aristas | ⟨completar⟩ |
| Área del límite urbano (con margen de 10 m) | 72.6 km² |
| Distancia más corta Garaje → Relleno | 17.84 km |

**Nodos especiales:**

| | ID de nodo | Coordenada de referencia (lon, lat) |
|---|---|---|
| Garaje | `639837109` | (−78.9814250, −2.8758464) — nodo a 0 m |
| Relleno (Pichacay) | `6433377455` | (−78.930210, −2.965480) — nodo a 40 m |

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

Ojo: es un conteo de **nodos** (intersecciones y puntos de la red), no de viviendas
ni de habitantes. Las parroquias del centro tienen pocos nodos pero mucha actividad.

## 6. Qué NO incluye (lo decide cada grupo)

- **Demanda de basura**: los nodos no traen kg/día. Cada grupo define su modelo.
- **Compactación o agrupación** de nodos cercanos.
- **Parámetros operativos**: flota, capacidad, velocidades, jornada.

Un nodo `cliente` es un **lugar donde se puede recoger**, no un cliente real.

## 7. Cómo cargarlo

```python
import osmnx as ox

G = ox.load_graphml("data/grafo_urbano_cuenca.graphml")

clientes = [n for n, d in G.nodes(data=True) if d.get("tipo_nodo") == "cliente"]
garaje   = next(n for n, d in G.nodes(data=True) if d.get("tipo_nodo") == "estacion")
relleno  = next(n for n, d in G.nodes(data=True) if d.get("tipo_nodo") == "relleno")
```

Con `networkx` puro también se puede (`nx.read_graphml`), pero los atributos
numéricos se leen como texto; OSMnx los convierte al tipo correcto.

## 8. Verificación (para confirmar que todos usan la misma versión)

```python
import osmnx as ox, networkx as nx
from collections import Counter

G = ox.load_graphml("data/grafo_urbano_cuenca.graphml")
print(G.number_of_nodes(), G.number_of_edges())            # 10652  ⟨aristas⟩
print(Counter(d.get("tipo_nodo") for _, d in G.nodes(data=True)))
print(nx.is_strongly_connected(G))                         # True
```

Huella SHA-256 del archivo: `⟨completar⟩`

## 9. Limitaciones conocidas

- La red es la de OpenStreetMap: puede faltar alguna calle o tener errores de
  sentido de circulación.
- El límite incluye un margen de 10 m. Un nodo en ese margen se asigna a la
  parroquia más cercana.
- Los 64 nodos `transito` están fuera de la zona urbana: no deben recibir servicio.
