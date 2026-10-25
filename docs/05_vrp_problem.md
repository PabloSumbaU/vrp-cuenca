# Paso 5 — VRPSystem (`src/vrp_problem.py`)

> **Vigencia (26 oct).** Corrección posterior: cuando dos aristas unen los mismos
> nodos en el mismo sentido, `csr_matrix` sumaba sus longitudes; ahora se usa la más
> corta (66 casos en el grafo común). Ver `14_compactacion_v3.md`, sección 6.

## Qué hace
Construye la matriz de distancias y caminos físicos entre garage, relleno y clientes
compactados, usada por el resto del algoritmo (Clarke & Wright, operadores
genéticos, reparación de cromosomas).

## Diferencias respecto al original
1. **Sin efecto colateral de `import`** (hallazgo H3): el original calculaba todo
   dentro de `__init__` como consecuencia de `import pipeline_compactación as pc`.
   Esta versión recibe `G`, `clientes`, `dict_demandas`, `garage` y `landfill` como
   parámetros explícitos -- ya calculados por los pasos 1-4. Esto permite probar
   `VRPSystem` de forma aislada (con datos de prueba chicos) sin disparar todo el
   pipeline de POIs/compactación cada vez.
2. **scipy en vez de diccionarios Python** (hallazgo H7): la matriz de distancias y
   caminos se calcula con `scipy.sparse.csgraph.dijkstra` sobre arrays numpy, en vez
   de un diccionario por cada par `(origen, destino)`. Con los ~998 clientes del
   piloto esto ya es una mejora; con los ~7,000-11,000 que se esperan de la zona
   urbana completa, es la diferencia entre que el proyecto corra o no en una laptop
   normal (ver hallazgo H7 del informe).
3. **Falla rápido, no en silencio** (hallazgo H8): si Garage y Relleno no están
   conectados, se lanza una excepción en vez de solo imprimir una advertencia y
   seguir.

## Entradas / Salidas
- **Entrada**: salida de los pasos 1 (grafo de zona) y 3+4 (clientes compactados +
  demanda).
- **Salida**: objeto `VRPSystem` con `get_dist_km(u, v)` y `get_path(u, v)` -- misma
  interfaz que el original, así que `clarke_wright.py` y `operators_genetic.py` se
  pueden migrar sin cambios en su lógica interna.

## Pendiente / decisiones abiertas
- El original recalculaba `length`/`speed_kph`/`travel_time` por arista tras
  reproyectar a UTM (Celda 1, no migrada). Se decidió no migrar ese paso por ahora
  porque `evaluate_chromosome` (en `operators_genetic.py`) calcula sus propias
  velocidades por umbral de distancia, no lee esos atributos de arista
  directamente. Falta confirmar si `exporters.py`/`metrics.py` sí dependen de
  `speed_kph`/`travel_time` al migrarlos -- si es así, habría que agregar este paso.

## Checkpoint sugerido
Correr `python src\vrp_problem.py` con la zona piloto compactada (998 clientes) y
confirmar que `get_dist_km()` da un valor finito y razonable entre garage y un
cliente cualquiera, y que el tiempo de cálculo de la matriz es notoriamente menor
que lo que tardaría el enfoque de diccionarios del proyecto original.
