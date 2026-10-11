# Paso 1 — Recorte de zona (`src/recorte.py`)

## Qué hace
Toma el grafo vial completo (`cuenca_graph.graphml`, toda la ciudad) y produce un
nuevo grafo (`grafo_zona_urbana.graphml`) donde cada nodo queda etiquetado según su
rol, usando el atributo `tipo_nodo`:

| `tipo_nodo` | Significado |
|---|---|
| `cliente` | Cae dentro del polígono de zona urbana → punto de recolección |
| `transito` | Fuera del polígono, pero parte del camino Garage↔Relleno → el camión pasa, no recoge |
| `estacion` | El garage (1 solo nodo) |
| `relleno` | Pichacay (1 solo nodo) |

El grafo **no se reduce** en cantidad de nodos de forma arbitraria: se conserva
completo (zona + corredor de acceso a Pichacay), solo cambia el etiquetado. Esto es
intencional — las rutas reales de los camiones necesitan ese corredor para llegar al
relleno, que está fuera del área urbana.

## Entradas / Salidas
- **Entrada**: `data/cuenca_graph.graphml` (raw), `data/zona_urbana.geojson` (polígono
  de la zona urbana, obtenido de la relación de límite en OpenStreetMap).
- **Salida**: `data/grafo_zona_urbana.graphml`.

## Diferencias respecto al flujo heredado
- El proyecto original **no incluía** este paso — el archivo equivalente
  (`grafo_limpio.graphml`) ya venía pre-recortado, sin que supiéramos cómo se generó.
  Este script reconstruye ese paso faltante.
- A diferencia de descargar un grafo nuevo de OSM (lo que se consideró y se descartó),
  este script hace un **subset** del mismo `cuenca_graph.graphml` que ya se tenía,
  preservando IDs de nodo, atributos y direccionalidad exactos.
- Se valida explícitamente que garage y relleno caigan cerca de sus coordenadas
  conocidas (tolerancia 150 m) y que exista conectividad entre ambos — si algo falla,
  el script se detiene con un error claro en vez de continuar silenciosamente.

## Checkpoint (ya validado)
```
Raw: 18875 nodos, 41624 aristas
Nodos dentro del polígono: 11496 / 18875
Estación (Garage): nodo 639837109 a 0 m
Relleno (Pichacay): nodo 6433377455 a 40 m
Zona: 18875 nodos totales | 11495 clientes potenciales
Garage -> Relleno: 17.84 km
```

## Pendiente / decisiones abiertas
- El polígono incluye zonas periféricas de baja densidad (Racar, Ochoa León). Falta
  decidir con el equipo si la operación de la EMAC cubre esas zonas o si se debe
  recortar más.
