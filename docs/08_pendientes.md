# Pendientes

Lista revisada contra el código actual. Los pendientes del modelo de la operación
real (zonas, días, turnos, parámetros con fuentes) están organizados por hitos en
[PLAN.md](PLAN.md). Aquí queda lo demás.

> **Para quien continúe.** La mejora con más efecto esperado es la búsqueda local entre
> rutas (sección 2; Hito 13 de [PLAN.md](PLAN.md)). El dato que más conviene medir es la
> permanencia en el relleno de Pichacay: hoy son 20 min tomados de rellenos de EE. UU.

## 1. Datos por confirmar

Están en [parametros.md](parametros.md), con la fuente, la confianza y la propuesta
de cada uno. Los menos confiables son el rendimiento, el mantenimiento, los salarios
y el tiempo en el relleno.

## 2. Calidad de la solución

El algoritmo genético mejora poco la población inicial ([04_algoritmo.md](04_algoritmo.md),
sección 9). Es lo que más limita la calidad.

- [ ] **Operadores más efectivos.**
  - `mutate` y `smart_inversion_mutation` deciden con la distancia en km, no con la
    aptitud.
  - Falta una búsqueda local sobre las rutas que da el split (2-opt dentro de una
    ruta, reubicar un cliente entre rutas), como en el algoritmo de Prins. Es el
    Hito 13 de [PLAN.md](PLAN.md): llevar la mejora entre rutas del grupo de C&W,
    que a ellos les baja el costo un 13 %.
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

- [x] **Caché de evaluaciones** (Hito 9, `src/evaluador.py`). La clave es el
  cromosoma que entra (no el reparado), así que no cambia nada aunque la reparación
  no sea idempotente: la élite se sigue reparando de nuevo y solo se evita repetir
  la misma cuenta. Ahorra del 27 al 42 % de las evaluaciones en el grafo sintético.
- [x] **Cromosomas como posiciones** (Hito 9). La reparación y el split reciben el
  arreglo sin convertir nodo por nodo, y las rutas solo se arman para la mejor
  solución.
- [ ] **Caminos sin reconstruirlos en Python.** `VRPSystem.get_path` recorre la
  matriz de predecesores en Python. Un perfilado anterior midió que las llamadas a
  `VRPSystem` eran ~85 % del tiempo de la reparación.
- [x] **Los k más cercanos sin ordenar todo** (Hito 9, `_k_menores`): el cruce y la
  mutación ordenan solo los candidatos, con el mismo orden estable.
- [x] **Corridas en paralelo** (Hito 9, `semana.py --paralelo N`).
- [ ] **Vecino más cercano vectorizado.** `create_nearest_neighbor_individual`
  ordena todos los no visitados en cada paso (O(n²) en Python) y es casi todo el
  tiempo de la población inicial.
- [ ] **Compilar el núcleo del bucle** (numba o C++). Antes de migrar, comparar
  numba con C++ sobre los mismos núcleos, y exigir que la salida sea exactamente
  igual a la versión en Python.

## 4. Estructura del código

- [ ] **`recorte.py`:** las rutas de entrada y salida están escritas en el bloque
  `__main__`. Podrían pasar a argumentos o a `CONFIG`.
- [ ] **`requirements.txt` sin versiones.** Conviene fijar al menos `osmnx`,
  `numba`, `scipy`, `geopandas` y `shapely`. Las pruebas se verificaron con osmnx
  2.2 y numba 0.68 en Python 3.13.
- [ ] **Pruebas:** no hay un ejecutor común (pytest). No hay perfiladores del bucle
  con la versión actual; si hacen falta (Hito 5), se escriben de nuevo.
- [ ] **Clarke & Wright compilado** lee atributos internos de `VRPSystem`, igual que
  `split.preparar`. Un método público en `VRPSystem` quitaría ese acoplamiento.

## 5. Escenarios (Hito 11)

[09_escenarios.md](09_escenarios.md), sección 6.

- [x] **Progreso de la corrida:** cuenta las corridas terminadas (Hito 15).
- [ ] **Validación entre parámetros:** hoy solo hay límites por parámetro (por
  ejemplo, no avisa si la recolección máxima supera la jornada efectiva).
- [ ] **Comparar escenarios:** una tabla con el costo, las rutas y los camiones de
  cada escenario frente a los valores por defecto.

## 6. Descartado (con evidencia)

- **Quitar la reparación:** sin ella, el costo final es 50–60 % mayor.
- **Split en dos niveles** (primero los viajes, después las jornadas): dio más
  camiones y mayor costo que llenar el camión mientras quepa.
- **Fusión solo en calles de un sentido:** casi no fusiona; en una calle de un
  sentido, la condición de ida y vuelta casi nunca se cumple.
