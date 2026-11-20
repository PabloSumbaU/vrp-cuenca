# Pendientes

Lista revisada contra el código actual. Cada punto indica dónde está en el código.

## 1. Configuración y datos de entrada

- [ ] **Actualizar el precio del diésel.** `config.py` tiene
  `FUEL_PRICE_PER_GALLON = 3.113`. El vigente desde el 12 de noviembre de 2026 es
  3.063 USD/gal, que da 0.963 USD/km ([05_costos.md](05_costos.md)). Cambia cada
  mes.
- [ ] **Versionar `data/pois_osm.geojson`.** No está en el repositorio, aunque
  `.gitignore` no lo excluye. Sin él, otra máquina descarga los establecimientos de
  nuevo y la demanda puede cambiar: las corridas solo se reproducen con el mismo
  archivo y la misma semilla.
- [ ] **Datos por confirmar con la EMAC:**

  | Dato | Valor actual | Observación |
  |---|---|---|
  | Capacidad del camión | 12 t (heredado) | Los recolectores de carga posterior de la EMAC tienen 19.11 m³. Con 400–600 kg/m³ serían 7.6–11.5 t |
  | Turnos | 1 jornada de 8 h por camión | ¿Las 28 unidades trabajan uno o dos turnos? Hoy cada "camión" es una jornada |
  | Escenario | Un día de toda la ciudad | O por frecuencias (L-M-V / M-J-S), con `--dias-acumulados 2` o `3` sobre la mitad de la ciudad. Requiere sectorizar (sección 2) |
  | GPC urbana | 0.576 kg/hab/día | ¿Es urbana o cantonal? |
  | Rendimiento | 4.5 km/gal (heredado) | Medido en EE. UU.: 3.1–3.9 km/gal |
  | Mantenimiento | 0.282 USD/km | Referencia de camiones pesados de EE. UU. |
  | Salarios | 665 / 801 USD/mes (heredados) | Sin fuente |
  | Velocidades y tiempo de parada | 50/10/40/50 km/h; 10 s + 0.122 s/kg | ¿Medidos o supuestos? |
  | Tasas no domiciliarias | Puno 2013 | Lo ideal sería un dato local |

- [ ] **Supermercados:** decidir si son grandes generadores (hoy están excluidos;
  `GRANDES_GENERADORES_EXCLUIDOS`) o comercio.
- [ ] **Revisar en el mapa** (`src/presentacion.py`) algunos barrios:
  - que las esquinas estén bien identificadas;
  - los nodos de paso en las curvas;
  - que cada establecimiento esté en la calle correcta.

## 2. Calidad de la solución

El algoritmo genético mejora poco la población inicial ([04_algoritmo.md](04_algoritmo.md),
sección 9). Es lo que más limita la calidad hoy.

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
- [ ] **El split no considera `PENALTY_DEADHEADING_USD`** al elegir los cortes, ni
  los eventos en el modo heredado: minimiza solo km y camiones, y los eventos se
  suman después. Hoy no importa, porque la penalización vale 0.
- [ ] **Calibración:** `MUTATION_PROBABILITY` (1.0, heredado), tamaño de población
  y número de generaciones.
- [ ] **Sectorización:** no está implementada.
  - Hace falta si se modela la operación por frecuencias (media ciudad por día), o
    si las rutas de camiones distintos se superponen en el mapa.
  - Opciones: por parroquias balanceadas por carga (son muy desiguales: de 53 a
    2,042 nodos), *clustering* balanceado, barrido angular desde el garaje o
    sectores con bordes compartidos.

## 3. Rendimiento

Hay que volver a perfilar con la demanda por defecto antes de decidir qué acelerar.
Los perfiladores de `tests/` usan el reparto heredado ([07_pruebas.md](07_pruebas.md)).

- [ ] **Caché de la élite.** `main.py` vuelve a reparar y evaluar a la élite en cada
  generación, y la reparación es idempotente. Validar que, con la misma semilla, la
  aptitud por generación sea idéntica con y sin caché.
- [ ] **Caminos sin reconstruirlos en Python.** `VRPSystem.get_path` recorre la
  matriz de predecesores en Python. Según el perfilado (`test_profile_detalle.py`),
  las llamadas a `VRPSystem` son ~85 % del tiempo de la reparación y de la
  evaluación heredada.
- [ ] **Vecinos precalculados.** El cruce y `mutate` ordenan las distancias a todos
  los clientes en cada llamada para usar solo 30 o 15.
- [ ] **Vecino más cercano vectorizado.** `create_nearest_neighbor_individual`
  ordena todos los no visitados en cada paso (O(n²) en Python) y es casi todo el
  tiempo de la población inicial.
- [ ] **Compilar el núcleo del bucle** (numba o C++ con `pybind11`). Antes de
  migrar, comparar numba con C++ sobre los mismos núcleos, y exigir que la salida
  sea exactamente igual a la versión en Python.

## 4. Estructura del código

- [ ] **Simulación del camión repetida (H12).** Las mismas reglas de tiempo y
  distancia están escritas en:
  - `operators_genetic.evaluate_chromosome` (decodificación heredada);
  - `operators_genetic.repair_chromosome`;
  - `split._split_kernel`;
  - `metrics.calculate_detailed_route_metrics`;
  - `metrics.print_detailed_solution_analysis`;
  - `metrics.print_detailed_trips_table`;
  - `exporters.export_routes_to_json`;
  - `reporte_rutas.simular_camion`.

  Habría que unificarlas en una sola función, usada por la evaluación y por los
  reportes.
- [ ] **Constantes escritas en el código (error latente).**
  - `metrics.py` (4 funciones) y `exporters.export_routes_to_json` usan `0.25` y
    `0.122` fijos, en lugar de `CONFIG['COLLECTING_THRESHOLD_KM']` y
    `CONFIG['SERVICE_SEC_PER_KG']`.
  - Hoy coinciden con `config.py`. Si se cambian esos parámetros, la consola,
    `evaluar_plan.py` y `--export` dejarán de coincidir con la aptitud.
  - `test_reporte_rutas.py` no lo detecta, porque compara con los valores por
    defecto.
- [ ] **Código sin uso:**
  - en `metrics.py`: `calculate_real_physics`, `detailed_audit`,
    `detailed_trip_audit` y `detailed_audit_initial`;
  - en `exporters.py`: `export_initial_solution_to_html`;
  - en `config.py`: `GARAGE_NODE` y `LANDFILL_NODE`, que nadie lee ni completa.
- [ ] **Docstrings rotas o desactualizadas:**
  - las de `operators_genetic.py` y `clarke_wright.py` empiezan a media frase;
  - la de `main.py` describe el flujo antiguo (accesibilidad al inicio, "pasos
    1-7");
  - varias funciones dicen "Sin cambios", aunque se corrigieron.
- [ ] **Referencias a documentos que ya no existen.** Los comentarios, las ayudas de
  `argparse` y las páginas HTML citan los documentos anteriores:

  | Referencia en el código | Documento actual |
  |---|---|
  | `docs/03_demanda.md`, `docs/13_demanda_poblacion.md`, `docs/13`, `docs/18_demanda_esquinas.md`, `docs/18` | `docs/02_demanda.md` |
  | `docs/14_compactacion_v3.md`, `docs/14` | `docs/03_compactacion.md` |
  | `docs/16_aptitud_costo.md`, `docs/16` | `docs/05_costos.md` |
  | `docs/17_split.md`, `docs/17`, `docs/GUIA_DEL_CODIGO.md` | `docs/04_algoritmo.md` |
  | `TODO_MEJORAS` | `docs/08_pendientes.md` |

- [ ] **Referencias a personas y a informes.** Los comentarios del código y los
  textos de las páginas HTML (`presentacion.py`, `reporte_rutas.py`) mencionan "el
  profesor", "el ingeniero", "el informe" o "la entrega". Conviene reemplazarlas
  por la justificación técnica.
- [ ] **`--check-accesibilidad` sobrescribe el grafo** (`main.py`,
  `accesibilidad.py`). Debería trabajar sobre una copia en memoria.
- [ ] **`recorte.py`:** las rutas de entrada y salida están escritas en el bloque
  `__main__` (hay un `# TODO: Ajustar rutas de archivos`). Podrían pasar a
  argumentos o a `CONFIG`.
- [ ] **`requirements.txt` sin versiones.** Conviene fijar al menos `osmnx`,
  `numba`, `scipy`, `geopandas` y `shapely`. La documentación se verificó con
  osmnx 2.2 y numba 0.68 en Python 3.13.
- [ ] **Pruebas:**
  - no hay un ejecutor común (pytest);
  - mezclan pruebas, experimentos y perfilados en la misma carpeta;
  - `test_compactacion_piloto.py` y `test_demanda.py` necesitan grafos que no están
    en el repositorio: habría que retirarlos o versionar esos grafos;
  - los scripts del grafo común usan el reparto heredado (sección 3).
- [ ] **Clarke & Wright compilado** lee atributos internos de `VRPSystem`, igual que
  `split.preparar`. Un método público en `VRPSystem` quitaría ese acoplamiento.

## 5. Corridas por hacer

- [ ] **Comparar con el programa heredado usando los mismos datos.**
  - `main.py --demanda heredada --aptitud heredada --decodificacion heredada`
    reproduce el programa anterior.
  - Comparar contra la versión actual con las mismas semillas, población y
    generaciones, sobre la misma demanda, para separar el efecto del algoritmo del
    efecto de los datos.
  - Reportar costo, km, camiones, eventos, cobertura y tiempo.
- [ ] **Repetir con la demanda por defecto** las comparaciones de la aptitud y del
  split ([04_algoritmo.md](04_algoritmo.md), sección 9). Se hicieron con la demanda
  por puntos (4,511 clientes, 318 t).
- [ ] **Varias semillas** para cada comparación (modelo frente a equitativo, aptitud,
  split). Con una sola semilla, diferencias menores al ~1 % no son concluyentes.
- [ ] **Una corrida larga en el grafo común** (población 60, muchas generaciones)
  para registrar las cifras de referencia de la versión actual.

## 6. Descartado (con evidencia)

- **Quitar la reparación:** sin ella, el costo final es 50–60 % mayor.
- **Reparar en varias pasadas:** la reparación es idempotente.
- **Split en dos niveles** (primero los viajes, después las jornadas): dio más
  camiones y mayor costo que la decodificación heredada.
- **Compactación solo en calles de un sentido:** deja 69 % más clientes sin una
  justificación operativa ([03_compactacion.md](03_compactacion.md)).
