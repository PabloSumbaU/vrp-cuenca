# Paso 7b — `exporters.py`

## Qué hace
Genera los entregables visuales y GIS finales: mapas Folium interactivos (HTML, con
animación temporal de camiones), capas GeoPackage para QGIS (rutas, red vial de
fondo, área de cobertura), y el JSON estructurado de rutas optimizadas.

## Diferencias respecto al original
**Ninguna en la lógica de las 9 funciones migradas.** Se corrigieron solo los
imports (`src.config`, `src.metrics`).

**Se omitieron 2 funciones a propósito**: `animate_routes()` y
`create_forced_random_solution()`. Se confirmó con `grep` sobre todos los archivos
originales que ninguna de las dos se importa ni se usa en ningún otro punto del
proyecto heredado (hallazgo N2 del informe: código muerto). Al quitarlas, también se
pudieron quitar los imports de `matplotlib.pyplot`/`matplotlib.animation` (solo los
usaba `animate_routes`) y `random` (solo lo usaba `create_forced_random_solution`),
reduciendo dependencias del proyecto sin perder funcionalidad real.

## Funciones migradas
- `densify_path`, `get_route_latlon_coords`, `get_route_projected_coords` --
  utilidades de geometría para las exportaciones.
- `export_initial_solution_to_html` / `export_routes_to_html` -- mapas Folium
  interactivos.
- `export_area_recoleccion` -- polígono de cobertura (convex hull con buffer de 50m).
- `save_solution_to_gpkg` -- capas GeoPackage para QGIS (rutas, trayectoria, área).
- `export_full_network` -- red vial de fondo para contexto visual en QGIS.
- `export_routes_to_json` -- JSON estructurado de rutas y métricas.

## Entradas / Salidas
Todas reciben `(vrp, routes, ...)` -- misma interfaz de `VRPSystem` usada en todo el
proyecto migrado. Escriben archivos (`.html`, `.gpkg`, `.json`) al directorio de
trabajo.

## Pendiente / notas
- `save_solution_to_gpkg` depende de que `vrp.city_graph.graph.get('crs', ...)` esté
  bien declarado para reproyectar correctamente a WGS84 al guardar -- verificar que
  nuestro grafo de zona (paso 1) preserva ese atributo `crs` al guardarse/cargarse
  con `ox.save_graphml`/`ox.load_graphml` (no se ha probado explícitamente en esta
  migración).
- Si en algún momento se decide recuperar `animate_routes()` (por ejemplo, para una
  presentación visual), está disponible en el `exporters.py` original -- no se borró
  del proyecto heredado, solo no se migró a la nueva estructura por no tener uso
  real.

## Checkpoint sugerido
Con las rutas del mini-GA (`tests/test_mini_ga.py`), correr
`export_routes_to_json(vrp, best_routes, filename="data/_prueba_rutas.json")` (el
más simple de validar) y confirmar que el archivo se genera y abre correctamente.
Los mapas HTML y GeoPackage son más costosos de generar (descargan/reproyectan el
grafo completo) -- probarlos después, no como primer checkpoint.
