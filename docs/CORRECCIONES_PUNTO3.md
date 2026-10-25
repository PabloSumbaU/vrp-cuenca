# Registro de correcciones (punto 3)

Base del informe del punto 3, **entregado el 26 de octubre** (informe integrado,
`informes/informe_19oct.tex`, secciones 4 y 5). Cada corrección indica el hallazgo
del informe de observaciones (H1–H13) que atiende, qué cambió, por qué y cómo se
validó. Estado: **hecho** (código + prueba), **por validar en el grafo real**, o
**pendiente**.

En el informe, estas entradas se agruparon en siete correcciones:

| Informe | Entradas de este registro | Hallazgos |
|---|---|---|
| Corrección 1: migración y estructura | C7, C9, C10, C11, C12 | H7, H9, H11, H12, H13 |
| Corrección 2: demanda por población | C1, C2 | H2 |
| Corrección 3: compactación y entrega dividida | C3, C4, C5, C6, C8 | H10 |
| Corrección 4: reparación por camión | C13 | H1 |
| Corrección 5: flota limitada y regreso al garaje | C14 | H3 |
| Corrección 6: parámetros y selección | C15 | H6 |
| Corrección 7: robustez de la ejecución | C16 | H13 |

| # | Hallazgo | Corrección | Archivo | Validación | Estado |
|---|---|---|---|---|---|
| C1 | H2 (a, b, c) | Demanda por población: censo 2022 × GPC 0.576, repartida por parroquia (densidad × área) y por longitud de calle; establecimientos con tasas por tipo; mercados grandes y pequeños por área; sin mínimo de 1 kg; validaciones que detienen el programa. Detalle: `docs/13`. | `src/demanda.py`, `src/parametros_demanda.py` | 10 pruebas; grafo real: 318.4 t/día (65 % domiciliaria), mercados 25 % (antes 81 %), mínimo 0.14 kg (antes −1,711.79) | Hecho y validado |
| C2 | — (nuevo) | Grandes generadores (mercados, centros educativos) con servicio diario: no se multiplican por los días acumulados. | `src/demanda.py` | Prueba de días acumulados | Hecho |
| C3 | H10 | Compactación con búsqueda acotada a 80 m: mismo resultado, mucho menos cómputo. | `src/compactacion.py` | Grupos idénticos a Dijkstra completo por par (prueba); grafo real: 4,511 puntos, igual que antes, en 0.7 s frente a 22.8 min | Hecho y validado |
| C4 | — (nuevo) | El destino de un callejón debe ser un punto de recolección; si no, el callejón queda como su propio punto. | `src/compactacion.py` | Caso construido en la prueba; grafo real: 0 casos | Hecho (preventiva) |
| C5 | — (nuevo) | Entrega dividida: un punto con demanda mayor a la capacidad se reparte en varios clientes en el mismo lugar. El código heredado aceptaba camiones sobrecargados sin aviso. | `src/compactacion.py` | 4 pruebas + operadores del GA con clientes virtuales | Hecho |
| C6 | — (nuevo) | Verificación de cobertura de todos los puntos originales, al final de `main.py`. | `src/compactacion.py`, `main.py` | 2 pruebas | Hecho |
| C7 | — (nuevo, migración) | Aristas paralelas: se usa la más corta (antes `csr_matrix` sumaba las longitudes). | `src/vrp_problem.py` | Comparación con networkx; grafo real: 66 aristas paralelas corregidas | Hecho y validado |
| C8 | H10 | Verificación de accesibilidad fuera del flujo (redundante con el recorte: 0 excluidos). | `main.py` | Corrida del 15 oct | Hecho |
| C9 | H11 | Recorte con el límite oficial y componente fuertemente conexa. | `src/recorte.py` | Grafo común aceptado | Hecho |
| C10 | H7 | Matriz de distancias con scipy. | `src/vrp_problem.py` | Distancias iguales a networkx | Hecho |
| C11 | H9 | Clarke & Wright compilado con numba. | `src/clarke_wright_numba.py` | Cromosoma idéntico (n = 300, 1,000) | Hecho |
| C13 | H1 | Reparación con reloj y carga por camión, con las mismas reglas de corte que la evaluación. Detalle: `docs/15`. | `src/operators_genetic.py` | Grafo sintético: eventos −97 % / −99 %. Grafo real (C&W): eventos 4,932 → 341 (−93 %), km 4,227.6 → 3,586.9 (−15 %), camiones 19 → 17; aleatoria: 64,153 → 345 eventos, 30,382 → 10,810 km | Hecho y validado |
| C14 | H3 | Regreso al garaje de cada camión; límite de 28 camiones con penalización dominante. | `src/operators_genetic.py`, `src/config.py` | km de la aptitud = recorrido ruta por ruta; penalización exacta por camión extra | Hecho |
| C15 | H6 | Parámetros en `config.py`; élite y padres proporcionales a la población; `MUTATION_PROBABILITY` aplicada. | `main.py`, `src/config.py`, `src/operators_genetic.py` | Población 60 reproduce 10/30; sin constantes en el código corregido | Hecho |
| C16 | H13 | Salida UTF-8, puntos de control, una sola semilla. | `main.py` | Corrida redirigida a archivo (16 oct) terminó con reporte completo y checkpoint | Hecho y validado |
| C12 | H12 | Funciones con parámetros, argumentos de línea de comandos, código muerto retirado. | varios | — | Hecho |

## Corrida del programa corregido (16 oct)

`python -X utf8 main.py --population 20 --generations 30`, demanda por población
(318.4 t), 4,511 clientes, capacidad 12 t. Salida: `resultados/corrida_corregida.txt`
(local, no versionada).

| | Gen 0 | Gen 29 |
|---|---|---|
| Aptitud | 1,127,789.01 | 346,452.72 |
| Camiones | 18 | 26 (de 28) |
| Eventos de deadheading | ≈218 | 58 |
| Distancia (km) | ≈3,789 | 6,452.72 |

- Los componentes de la generación 29 se obtienen exactamente de la aptitud
  (346,452.72 − 2,000 × 25 = 296,452.72 = 5,000 × 58 + 6,452.72), y los 6,452.72 km
  coinciden con el total que reporta `metrics.py`: la aptitud y el reporte ya
  cuentan los mismos km (efecto de C14). En la generación 0 la descomposición es
  aproximada, porque con más de 5,000 km no es única; se usa el caso más cercano a
  la medición directa de Clarke & Wright (3,586.9 km).
- Cobertura completa (10,586 puntos), 26 camiones dentro de la flota de 28.
- **Evidencia para la fase 2 (H4)**: para eliminar ~160 eventos, el algoritmo agregó
  8 camiones y ~2,660 km. Con la reparación corregida la aptitud ya no es 99.9 %
  penalización (ahora ~84 %), pero las penalizaciones todavía deciden. Varios
  camiones salen casi vacíos (el último lleva 0.17 t). La aptitud en costo es la
  siguiente corrección necesaria.
- Tiempo: 13.7 min (población inicial 8.5 min, casi todo vecino más cercano;
  ~9.7 s por generación).
- Codificación: con `-X utf8` el reporte termina sin error. PowerShell 5 vuelve a
  codificar la salida al redirigirla con `>`, y los acentos aparecen alterados en el
  archivo (`OPTIMIZACI├ôN`). Para un archivo limpio, ejecutar antes
  `[Console]::OutputEncoding = [Text.Encoding]::UTF8`.

**Modo heredado**: `main.py --demanda heredada` usa el reparto y la compactación
anteriores sin cambios, para comparar con el programa anterior (punto 4).

## Fase 2 (antes del punto 4)

- H4: aptitud en costo (combustible, tripulación, mantenimiento) y emisiones. **Hecho**: `docs/16_aptitud_costo.md`.
- H1/H5: representación "recorrido gigante + partición óptima" (*split*). **Hecho**: `docs/17_split.md`.
- H12: una sola simulación de camión para evaluación y reportes.
- H8/H9: listas de vecinos precalculadas, caché de élites, vecino más cercano vectorizado.
- Calibración: probabilidad de mutación, tamaños de población, capacidad real del camión.
