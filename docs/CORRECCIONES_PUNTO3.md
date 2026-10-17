# Registro de correcciones (punto 3)

Base para el informe del punto 3. Cada corrección indica el hallazgo del informe de
observaciones (H1–H13) que atiende, qué cambió, por qué y cómo se validó.
Estado: **hecho** (código + prueba), **por validar en el grafo real**, o **pendiente**.

| # | Hallazgo | Corrección | Archivo | Validación | Estado |
|---|---|---|---|---|---|
| C1 | H2 (a, b, c) | Demanda por población: censo 2022 × GPC 0.576, repartida por parroquia (densidad × área) y por longitud de calle; establecimientos con tasas por tipo; mercados grandes y pequeños por área; sin mínimo de 1 kg; validaciones que detienen el programa. Detalle: `docs/13`. | `src/demanda.py`, `src/parametros_demanda.py` | 10 pruebas; grafo real: 318.4 t/día (65 % domiciliaria), mercados 25 % (antes 81 %), mínimo 0.14 kg (antes −1,711.79) | Hecho y validado |
| C2 | — (nuevo) | Grandes generadores (mercados, centros educativos) con servicio diario: no se multiplican por los días acumulados. | `src/demanda.py` | Prueba de días acumulados | Hecho |
| C3 | H10 | Compactación con búsqueda acotada a 80 m: mismo resultado, mucho menos cómputo. | `src/compactacion.py` | Grupos idénticos a Dijkstra completo por par (prueba); grafo real: 4,511 puntos, igual que antes, en 0.7 s frente a 22.8 min | Hecho y validado |
| C4 | — (nuevo) | El destino de un callejón debe ser un punto de recolección; si no, el callejón queda como su propio punto. | `src/compactacion.py` | Caso construido en la prueba; grafo real: 0 casos | Hecho (preventiva) |
| C5 | — (nuevo) | Entrega dividida: un punto con demanda mayor a la capacidad se reparte en varios clientes en el mismo lugar. El código heredado aceptaba camiones sobrecargados sin aviso. | `src/compactacion.py` | 4 pruebas + operadores del GA con clientes virtuales | Hecho |
| C6 | — (nuevo) | Verificación de cobertura de todos los puntos originales, al final de `main.py`. | `src/compactacion.py`, `main.py` | 2 pruebas | Hecho |
| C7 | — (nuevo, migración) | Aristas paralelas: se usa la más corta (antes `csr_matrix` sumaba las longitudes). | `src/vrp_problem.py` | Comparación con networkx | Hecho; por medir cuántas paralelas hay |
| C8 | H10 | Verificación de accesibilidad fuera del flujo (redundante con el recorte: 0 excluidos). | `main.py` | Corrida del 15 oct | Hecho |
| C9 | H11 | Recorte con el límite oficial y componente fuertemente conexa. | `src/recorte.py` | Grafo común aceptado | Hecho |
| C10 | H7 | Matriz de distancias con scipy. | `src/vrp_problem.py` | Distancias iguales a networkx | Hecho |
| C11 | H9 | Clarke & Wright compilado con numba. | `src/clarke_wright_numba.py` | Cromosoma idéntico (n = 300, 1,000) | Hecho |
| C13 | H1 | Reparación con reloj y carga por camión, con las mismas reglas de corte que la evaluación. Detalle: `docs/15`. | `src/operators_genetic.py` | Permutación válida; eventos −97 % (C&W) y −99 % (aleatoria) en el grafo sintético | Hecho; por medir en el grafo real |
| C14 | H3 | Regreso al garaje de cada camión; límite de 28 camiones con penalización dominante. | `src/operators_genetic.py`, `src/config.py` | km de la aptitud = recorrido ruta por ruta; penalización exacta por camión extra | Hecho |
| C15 | H6 | Parámetros en `config.py`; élite y padres proporcionales a la población; `MUTATION_PROBABILITY` aplicada. | `main.py`, `src/config.py`, `src/operators_genetic.py` | Población 60 reproduce 10/30; sin constantes en el código corregido | Hecho |
| C16 | H13 | Salida UTF-8, puntos de control, una sola semilla. | `main.py` | Por validar con una corrida redirigida a archivo | Hecho; por validar |
| C12 | H12 | Funciones con parámetros, argumentos de línea de comandos, código muerto retirado. | varios | — | Hecho |

**Modo heredado**: `main.py --demanda heredada` usa el reparto y la compactación
anteriores sin cambios, para comparar con el programa anterior (punto 4).

## Fase 2 (antes del punto 4)

- H4: aptitud en costo (combustible, tripulación, mantenimiento) y emisiones.
- H1/H5: representación "recorrido gigante + partición óptima" (*split*).
- H12: una sola simulación de camión para evaluación y reportes.
- H8/H9: listas de vecinos precalculadas, caché de élites, vecino más cercano vectorizado.
- Calibración: probabilidad de mutación, tamaños de población, capacidad real del camión.
