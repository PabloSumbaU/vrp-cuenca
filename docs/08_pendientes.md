# Pendientes

Lista revisada contra el código actual. Los pendientes del modelo de la operación
real (zonas, días, turnos, parámetros con fuentes) están organizados por hitos en
[PLAN.md](PLAN.md). Aquí queda lo demás.

## 1. Datos por confirmar

Se revisan en el Hito 3 de [PLAN.md](PLAN.md):

| Dato | Valor actual | Observación |
|---|---|---|
| Capacidad del camión | 12 t (heredado) | Los recolectores de carga posterior de la EMAC tienen 19.11 m³. Con 400–600 kg/m³ serían 7.6–11.5 t |
| Turnos | 1 jornada de 8 h por camión | La EMAC publica ventanas de 4 h. ¿Uno o dos turnos por camión? |
| Velocidades y tiempo de parada | 50/10/40/50 km/h; 10 s + 0.122 s/kg | Recolección: 3.8 km/h. Traslados: ~14–20 km/h (GPS de la EMAC) |
| Rendimiento | 4.5 km/gal (heredado) | Medido en EE. UU.: 3.1–3.9 km/gal |
| Mantenimiento | 0.282 USD/km | Referencia de camiones pesados de EE. UU. |
| Salarios | 665 / 801 USD/mes (heredados) | Sin fuente |

## 2. Calidad de la solución

El algoritmo genético mejora poco la población inicial ([04_algoritmo.md](04_algoritmo.md),
sección 9). Es lo que más limita la calidad.

- [ ] **Operadores más efectivos.**
  - `mutate` y `smart_inversion_mutation` deciden con la distancia en km, no con la
    aptitud.
  - Falta una búsqueda local sobre las rutas que da el split (2-opt dentro de una
    ruta, reubicar un cliente entre rutas), como en el algoritmo de Prins.
- [ ] **Orden inicial espacialmente coherente** (curva de Hilbert, ángulo polar
  desde el garaje). Como el cruce y las mutaciones aportan poco, la población
  inicial pesa mucho.
  - El vecino más cercano, con `NN_RANDOMNESS = 0.2`, elige entre el 20 % de los no
    visitados y se parece a una permutación aleatoria.
- [ ] **Descargas óptimas en el split:** hoy el camión descarga al llenarse
  (`split._split_kernel`). Medir primero cuánto se gana en el grafo común.
- [ ] **Límite de flota exacto en el split:** hoy es una penalización en la
  aptitud. Se podría agregar un índice por número de camiones, a costo de
  multiplicar el cálculo por 28.
- [ ] **Reparar en varias pasadas.** Una segunda pasada bajó el costo 1.7–4.6 % en
  el grafo sintético. Medir si conviene repararlo hasta que deje de mejorar, por
  ejemplo en la población inicial.
- [ ] **Calibración:** `MUTATION_PROBABILITY` (1.0, heredado), tamaño de población
  y número de generaciones.
- [ ] **Fusión de esquinas transitiva:** la unión de grupos encadena esquinas de una
  calle (A–B y B–C a ≤ 80 m forman una sola parada aunque A–C supere 80 m)
  ([03_compactacion.md](03_compactacion.md)). Revisar en el mapa si da paradas
  demasiado largas.

## 3. Rendimiento

Hito 5 de [PLAN.md](PLAN.md), si las corridas por zona y día resultan lentas.

- [ ] **Caché de la élite.** `main.py` vuelve a reparar y evaluar a la élite en cada
  generación. Como la reparación no es idempotente, una caché cambiaría el
  resultado: hay que medir primero cuánto aporta reparar de nuevo
  ([04_algoritmo.md](04_algoritmo.md), sección 5).
- [ ] **Caminos sin reconstruirlos en Python.** `VRPSystem.get_path` recorre la
  matriz de predecesores en Python. Un perfilado anterior midió que las llamadas a
  `VRPSystem` eran ~85 % del tiempo de la reparación.
- [ ] **Vecinos precalculados.** El cruce y `mutate` ordenan las distancias a todos
  los clientes en cada llamada para usar solo 30 o 15.
- [ ] **Vecino más cercano vectorizado.** `create_nearest_neighbor_individual`
  ordena todos los no visitados en cada paso (O(n²) en Python) y es casi todo el
  tiempo de la población inicial.
- [ ] **Compilar el núcleo del bucle** (numba o C++). Antes de migrar, comparar
  numba con C++ sobre los mismos núcleos, y exigir que la salida sea exactamente
  igual a la versión en Python.

## 4. Estructura del código

- [ ] **Simulación del camión repetida (H12)**, Hito 2 de [PLAN.md](PLAN.md). Las
  mismas reglas de tiempo y distancia están escritas en:
  - `operators_genetic.repair_chromosome`;
  - `split._split_kernel`;
  - `metrics.calculate_detailed_route_metrics`;
  - `metrics.print_detailed_solution_analysis`;
  - `metrics.print_detailed_trips_table`;
  - `exporters.export_routes_to_json`;
  - `reporte_rutas.simular_camion`.

  Todas leen sus parámetros de `CONFIG`, y las pruebas comprueban que coinciden.
- [ ] **`recorte.py`:** las rutas de entrada y salida están escritas en el bloque
  `__main__`. Podrían pasar a argumentos o a `CONFIG`.
- [ ] **`requirements.txt` sin versiones.** Conviene fijar al menos `osmnx`,
  `numba`, `scipy`, `geopandas` y `shapely`. Las pruebas se verificaron con osmnx
  2.2 y numba 0.68 en Python 3.13.
- [ ] **Pruebas:** no hay un ejecutor común (pytest). No hay perfiladores del bucle
  con la versión actual; si hacen falta (Hito 5), se escriben de nuevo.
- [ ] **Clarke & Wright compilado** lee atributos internos de `VRPSystem`, igual que
  `split.preparar`. Un método público en `VRPSystem` quitaría ese acoplamiento.

## 5. Descartado (con evidencia)

- **Quitar la reparación:** sin ella, el costo final es 50–60 % mayor.
- **Split en dos niveles** (primero los viajes, después las jornadas): dio más
  camiones y mayor costo que llenar el camión mientras quepa.
- **Fusión solo en calles de un sentido:** casi no fusiona; en una calle de un
  sentido, la condición de ida y vuelta casi nunca se cumple.
