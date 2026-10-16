# Grafo vial de la zona urbana de Cuenca

## 1. Archivos

| Archivo | Qué es | ¿Necesario? |
|---|---|---|
| `grafo_urbano_cuenca.graphml` | La red vial de la zona urbana, con los nodos etiquetados | Sí |
| `limite_urbano_oficial.json` | El límite urbano usado para el recorte (GeoJSON, 15 polígonos de parroquias urbanas) | Recomendado (para mapas y para sectorizar) |
| `qa_nodos_zona.geojson` | Los nodos del grafo como puntos, con su etiqueta y parroquia | Opcional (para revisar visualmente en QGIS) |

## 2. Fuentes

- **Red vial**: OpenStreetMap (`cuenca_graph.graphml`: 18,875 nodos y 41,624 aristas, toda la ciudad).
- **Límite urbano**: capa oficial `ide:limites_parroquias_urbanas` del GeoServer
  del GAD Municipal de Cuenca (`https://ide.cuenca.gob.ec/geoserver/ide/wfs`)

## 3. Estructura

- **Tipo**: grafo **dirigido** (`networkx.MultiDiGraph`). Las calles de sentido
  único tienen una sola arista; las de doble sentido, una en cada dirección.
- **Sistema de coordenadas**: WGS84 (`EPSG:4326`). En cada nodo, `x` = longitud,
  `y` = latitud.
- **ID de los nodos**: el ID original de OpenStreetMap.
- **Aristas**: `length` (longitud en **metros**), además de los atributos estándar
  de OSMnx (`name`, `oneway`, `highway`, etc.).

### 4. Atributos de nodo agregados

| Atributo | Valores | Significado |
|---|---|---|
| `tipo_nodo` | `cliente` | Dentro del límite urbano: **punto candidato de recolección** |
| | `transito` | Fuera del límite, solo parte del corredor al relleno |
| | `estacion` | El garaje (1 nodo) |
| | `relleno` | Relleno sanitario de Pichacay (1 nodo) |
| `parroquia` | Nombres (p. ej. `YANUNCAY`) | Parroquia urbana del nodo. Solo en nodos `cliente`; vacío en los demás |

## 5. Cifras

| | Valor |
|---|---|
| Nodos totales | **10,652** |
| `cliente` | 10,586 |
| `transito` | 64 |
| `estacion` / `relleno` | 1 / 1 |
| Aristas | 23048 |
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

## 6. Qué NO incluye (lo decide cada grupo)

- **Demanda de basura**: los nodos no traen kg/día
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

## 8. Limitaciones

- La red es la de OpenStreetMap: puede faltar alguna calle o tener errores de
  sentido de circulación.
- El límite incluye un margen de 10 m. Un nodo en ese margen se asigna a la
  parroquia más cercana.
- Los 64 nodos `transito` están fuera de la zona urbana: no deben recibir servicio.
