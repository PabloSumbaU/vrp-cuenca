# TODO / Checklist de Mejoras — De la Migración al Proyecto Final

**Meta final del proyecto**: que el algoritmo genético optimice rutas de
recolección para **toda la zona urbana de Cuenca**, con **parámetros realistas**
(demanda, flota y costos reales) y **resultados de buena calidad** (que converja a
soluciones razonables en un tiempo de cómputo viable).

Lo ya hecho está en `ESTADO_DEL_PROYECTO.md` y `CORRECCIONES_PUNTO3.md`. Este
documento es el plan de trabajo desde la entrega del 26 de octubre.

---

## Cronograma

| Fecha | Entregable | Estado |
|---|---|---|
| 19 oct | Funcionamiento del sistema y observación de la ejecución: errores e ineficiencias documentados (H1–H13) | **Entregado** |
| 26 oct | Correcciones y documentación del algoritmo corregido (pseudocódigo) | **Entregado** (informe integrado, `informes/informe_19oct.tex`, secciones 4 y 5) |
| **25 nov** | **Punto 4**: fase 2 (abajo) y comparación con el programa anterior con los mismos datos | Pendiente |
| ~dic | Aceleración (numba/C++) donde las mediciones lo justifiquen | Pendiente |

## Prioridades para el 25 de noviembre

Mismo orden que la sección 6 del informe: primero lo que define la calidad de las
rutas, después la velocidad.

| Orden | Qué | Bloque |
|---|---|---|
| 1 | ~~**Aptitud en costo y emisiones** (H4)~~ **hecho** (`16_aptitud_costo.md`); grafo común: costo −42 % | D.3 |
| 2 | ~~**Partición óptima del cromosoma** (*split*)~~ **hecho** (`17_split.md`); grafo común: −0.24 %, efecto pequeño Recolección al pasar: la hace la reparación (D.6) | D.5, D.6 |
| 3 | **Simulación única** del camión (H12) | I |
| 4 | **Rendimiento** (H7–H9), volviendo a perfilar sobre la instancia final | B, C |
| 5 | **Comparación** programa anterior vs. corregido con los mismos datos | J |
| 0 | ~~**Basura en las esquinas, tasas con fuente, sin grandes generadores**~~ **hecho** (`18_demanda_esquinas.md`); falta correrlo en el grafo común y presentar con `src/presentacion.py` | A |
| — | **Datos por confirmar**, en paralelo | A |
| — | **Sectorización** y solución inicial por sectores: **en pausa** hasta decidir el escenario o ver superposición de rutas en el grafo común | D.2, E |

---

## Decisiones de la reunión con el profesor (12 de octubre de 2026)

- **Grafo común**: `grafo_urbano_cuenca.graphml` (límite oficial) aceptado para
  todos los grupos. Descripción: `docs/GRAFO_URBANO_CUENCA.md`.
- **Libertad de diseño**: se puede modificar y rediseñar el algoritmo heredado.
- **Flota**: máximo **28 camiones** (implementado en la corrección 5).
- **Objetivo**: priorizar el **costo**, con cobertura de **toda** la zona urbana, y
  por ende las **emisiones**. También importan número de camiones y km. La aptitud
  debe medirse en dinero (combustible + tripulación por camión usado +
  mantenimiento), no en km con penalizaciones arbitrarias. Las emisiones son
  proporcionales al diésel consumido (factor de emisión de CO₂ por litro, de fuente
  citable, p. ej. IPCC).
- **Demanda**: estimar por **población**, solo de la parte urbana (implementado en la
  corrección 2).
- **Sectorización**: por parroquias es aceptable, pero **balanceada por carga**
  (toneladas, tiempo de trabajo), no por número de nodos.
- **Escenario** (un día completo vs. operación por sectores y días): a criterio del
  equipo; se pueden evaluar alternativas.
- **C++**: objetivo a ~2 meses como medio para ganar velocidad, justificado con
  mediciones.

---

## Ya resuelto en las entregas del 19 y 26 de octubre

Numeración del informe (H1–H13) y su equivalente interno. Detalle de cada
corrección en `CORRECCIONES_PUNTO3.md`.

| Informe | Hallazgos internos | Estado |
|---|---|---|
| H1 Reparación solo en el primer turno | H17 | **Corregido** (corrección 4: reparación por camión) |
| H2 Modelo de demanda | H4, H18, H23 | **Corregido** (corrección 2: demanda por población) |
| H3 Flota sin límite ni regreso | H19, H21 | **Corregido** (corrección 5) |
| H4 Aptitud no mide el objetivo | H22 | Pendiente: **fase 2, prioridad 1** |
| H5 Población inicial pierde calidad | H20 | Clarke & Wright **corregido** por el *split* (D.5); vecino más cercano pendiente |
| H6 Parámetros fijos o sin efecto | H11, H24 | **Corregido** (corrección 6) |
| H7 Distancias y caminos | H7 | **Corregido** en memoria (scipy); pendiente el costo de `get_path` |
| H8 Costo por generación | H26, M1 | Pendiente (Bloque B) |
| H9 Población inicial cuadrática | H9, H27 | Clarke & Wright **corregido** (numba); vecino más cercano pendiente |
| H10 Preparación redundante | H5, H13, H25 | **Corregido** (corrección 3: compactación en 0.7 s) |
| H11 Recorte de zona | H1, H2 | **Corregido** (corrección 1: `recorte.py`) |
| H12 Estructura del código | H3, H10, H12, H14, H16, N2 | Parcial: falta la **simulación única** (Bloque I) |
| H13 Fallos silenciosos | H6, H8, H15, H28, N1, N3 | **Corregido** (corrección 7) |

Hallazgos nuevos corregidos al implementar (no estaban en el informe del 19):
destino no-cliente de un callejón, entrega dividida para demandas mayores a la
capacidad, aristas paralelas en la matriz de distancias y verificación de cobertura.

---

## Bloque D — Calidad de la solución (fase 2, prioridad)

**Situación tras las correcciones.** La reparación por camión bajó los eventos de
deadheading un 93 %, pero en la corrida del programa corregido las penalizaciones
todavía son ~84 % de la aptitud: para quitar ~160 eventos el algoritmo agregó 8
camiones y ~2,660 km, y varios camiones salen casi vacíos (el último lleva 0.17 t).

- [x] **D.1 Reloj por camión en `repair`** (corrección 4).
- [x] **D.3 Aptitud en costo (H4)** — `src/costos.py`, detalle en
  `16_aptitud_costo.md`. Aptitud = 0.974 USD/km (diésel 3.113 USD/gal ÷ 4.5 km/gal
  + mantenimiento 0.282 USD/km) × km + 179.03 USD por camión (tripulación con cargas
  de ley); emisiones 2.269 kg CO2/km, reportadas. El deadheading deja de
  penalizarse (`PENALTY_DEADHEADING_USD = 0`); se conserva la penalización dominante
  por exceso de flota. `--aptitud heredada` reproduce exactamente la anterior. En el
  grafo sintético, con la misma población inicial: soluciones 32–38 % más baratas,
  39–46 % menos km, 4–5 camiones menos.
  - [x] Corrido en el grafo común (25 oct): costo −42 %, km −48 %, 26 → 17 camiones
    frente a `--aptitud heredada` (`16_aptitud_costo.md`, sección 5b).
  - [ ] Confirmar con la EMAC los parámetros menos confiables: mantenimiento por km
    (referencia de EE. UU.), rendimiento (4.5 km/gal heredado; medido 3.1–3.9 en
    EE. UU.) y salarios (heredados). Mientras tanto, análisis de sensibilidad.
- [x] **D.5 Partición óptima (*split*)** — `src/split.py`, detalle en `17_split.md`.
  Programación dinámica que elige dónde cortar las jornadas minimizando la aptitud
  en costo; dentro de cada jornada se descarga al llenarse. Compilada con numba,
  ~4 ms por cromosoma. Nunca es peor que la decodificación heredada (validado) y es
  el óptimo exacto de su modelo (fuerza bruta). En el grafo sintético, dentro del
  GA: costo final 4–8 % menor, 9–12 % menos km y un tercio menos de tiempo por
  generación. `--decodificacion heredada` conserva la anterior.
  - [x] Corrido en el grafo común (25 oct): 6,253.30 USD, 17 camiones, 3,295.96 km.
    A igual generación, −0.24 % de costo frente al corte heredado: efecto pequeño en
    la instancia real (`17_split.md`, sección 5b).
  - [ ] Optimizar también el lugar de las descargas (programación dinámica anidada;
    ~2 × 10⁸ operaciones por evaluación a escala real, ver `17_split.md`, 2.3).
    Medir primero cuánto se gana en el grafo común.
  - [ ] Límite de flota exacto en el split (índice por número de camiones), si la
    penalización resulta insuficiente.
  - ~~Eliminar la reparación~~: **descartado por la medición**. Sin reparación el
    costo final es 50–60 % mayor; el split corta pero no reordena.
- [x] **D.6 Recolección al pasar**: la hace la reparación, que se mantiene activa
  con el split (`REPARAR = True`); el deadheading no se penaliza (D.3). Falta
  documentar en el informe que la recolección por calles completas es formalmente
  un problema de ruteo por arcos (CARP, Golden y Wong 1981) y que el modelo por
  nodos con recolección al pasar es una aproximación.
- [ ] **D.2 Solución inicial por sectores — EN PAUSA** (25 oct, decisión del
  equipo). Se propuso para bajar los eventos de deadheading "entre camiones"
  (98.9 % del residuo en la medición preliminar). Se pausa porque:
  1. Ese motivo ya no aplica: la medición fue con la aptitud heredada, la
     reparación vieja y el polígono anterior. Con la aptitud en costo los eventos
     no se penalizan (D.3), y la reparación corregida con el split los bajó a 6–56
     en la mejor solución del grafo sintético (`17_split.md`, sección 5).
  2. Depende del escenario (Bloque A y E), que no está decidido: sectorizar es
     necesario si se modela la operación por frecuencias (L-M-V / M-J-S, media
     ciudad por día) y opcional si se modela un día de toda la ciudad.
  3. No hay evidencia en la instancia real.

  **Se retoma si**: (a) se decide el escenario por frecuencias, o (b) al correr la
  versión actual en el grafo común, las rutas de camiones distintos se
  superponen en el mapa (`--export`) de forma que encarezca la solución. La parte
  de "orden inicial espacialmente coherente" (abajo) no queda en pausa: se evalúa
  junto con D.4.
- [ ] **D.4 Operadores más efectivos**: sin la reparación, el cruce y las mutaciones
  casi no mejoran la solución (−0.2 % a −0.6 % en 40 generaciones, `17_split.md`,
  sección 5). En el grafo común (25 oct), 7 de 17 camiones hacen un solo viaje de
  183 km en promedio, frente a 75 km por viaje de los demás: el final del
  cromosoma queda mal ordenado. Con el split (25 oct), igual: 6 camiones de un
  viaje con 174.5 km, y el algoritmo mejora solo 0.9 % en 50 generaciones.
  **Es la siguiente prioridad de calidad.** Que `smart_inversion_mutation` y `mutate` decidan con la misma medida
  que la aptitud, y considerar una búsqueda local sobre las rutas del split
  (2-opt, reubicar un cliente) como en el algoritmo de Prins.
- [ ] Probar un orden inicial espacialmente coherente (curva de Hilbert, ángulo polar
  desde el garaje). Va junto con D.4: como el cruce y las mutaciones aportan poco
  por sí solos, la calidad de la población inicial pesa mucho. Es independiente de
  la pausa de D.2 (no requiere sectorizar).
- ~~`repair_chromosome` en varias pasadas~~: **descartada** (la reparación es
  idempotente, 13/13 muestras).

## Bloque K — Demanda en las esquinas (noviembre 2026)

- [x] Basura en las esquinas (`src/esquinas.py`), fusión de esquinas cercanas
  (`compactar_esquinas`), grandes generadores excluidos y tasas de Puno 2013.
- [x] Presentación HTML y capas para CARTO (`src/presentacion.py`).
- [ ] Correr en el grafo común: `python -X utf8 src\presentacion.py` y `main.py`;
  anotar esquinas, clientes finales y t/día en `18_demanda_esquinas.md`.
- [ ] Revisar en el mapa algunos barrios: esquinas bien identificadas, nodos de paso
  en curvas y establecimientos asignados a la calle correcta.
- [ ] Decidir si los supermercados son grandes generadores (hoy excluidos).
- [ ] Volver a correr las comparaciones del grafo común (aptitud, split) con la
  nueva demanda: el número de clientes y las toneladas cambian.

## Bloque I — Simulación única del camión (H12)

- [ ] Una sola función que simule un camión (tiempos, carga, viajes al relleno,
  regreso) usada por la evaluación y por los reportes. Hoy la misma lógica está en
  `evaluate_chromosome`, `repair_chromosome` y cuatro funciones de `metrics.py`
  (`calculate_detailed_route_metrics`, `detailed_audit`, `detailed_trip_audit`,
  `print_detailed_trips_table`). Esa duplicación causó H1.
- [ ] Hoy las reglas de tiempo y distancia están en `evaluate_chromosome`
  (heredada), `repair_chromosome`, `src/split.py` (compilada) y `metrics.py`. Las
  fórmulas de costo ya están en un solo lugar (`src/costos.py`), y
  `tests/test_split.py` tiene un simulador independiente que comprueba que el split
  respeta las mismas reglas. Unificar en una función compilada que use también la
  reparación.
- [ ] Validar que los km y costos del reporte coinciden con los de la aptitud
  (hoy ya coinciden los km, por la corrección 5).

## Bloque J — Comparación con el programa anterior (punto 4)

- [ ] Correr el programa anterior y el corregido **con los mismos datos**:
  `main.py --demanda heredada` reproduce la demanda (60 t) y la compactación
  heredadas; el corregido con la demanda por población. Definir si se comparan
  ambos sobre la misma demanda (las dos variantes) para aislar el efecto del
  algoritmo del efecto de los datos.
- [ ] Mismas semillas, misma población y generaciones; reportar costo, km,
  camiones, eventos, cobertura y tiempo.

## Bloque A — Datos por confirmar

- [x] ~~Meta de basura diaria (60 t provisional)~~: reemplazada por el modelo por
  población (318.4 t/día; explica el 84 % de las ~380.5 t/día urbanas de la EMAC).
  `MAX_BASURA_SUBGRAFO` solo lo usa el modo heredado.
- [x] ~~**Tasa de los mercados**~~: los mercados y demás grandes generadores se
  excluyen (servicio aparte de la EMAC, indicación del ingeniero); las tasas de los
  demás establecimientos salen de Puno 2013 (`18_demanda_esquinas.md`, 3.2). Queda
  el texto original como referencia:
- [ ] *(histórico)* **Tasa de los mercados** (supuesto más sensible, 25 % de la demanda): las tasas
  por establecimiento son heredadas y sin fuente. Referencia: la EMAC compostó en
  2020 ~16 t/día de orgánicos de mercados, parques y grandes generadores juntos.
  Confirmar con la EMAC o con un estudio de caracterización. Revisar también las 37
  universidades (posibles facultades duplicadas en OSM) y el umbral de 2,000 m².
- [ ] **Capacidad real del camión**: 12 t heredado; los recolectores de carga
  posterior de 2022 tienen 19.11 m³, que serían 7.6–11.5 t con 400–600 kg/m³
  (densidad por confirmar).
- [ ] **Turnos**: si las 28 unidades trabajan uno o dos turnos (hoy cada "camión" de
  la evaluación es una jornada de 8 h).
- [ ] **Escenario**: un día de toda la ciudad, o por frecuencias (L-M-V / M-J-S) con
  `--dias-acumulados 2` o `3` sobre la mitad de la ciudad.
- [ ] **GPC urbana**: confirmar si 0.576 kg/hab/día (EMAC) es urbana o cantonal.
- [x] **Fijar los establecimientos de OSM en un archivo**: hecho, `data/pois_osm.geojson`
  (`demanda.cargar_pois`; `main.py --actualizar-pois` los renueva). Falta versionarlo
  cuando quede fijado. Texto original:
- [ ] *(histórico)* Fijar los establecimientos de OSM en un archivo (p. ej. `data/pois_osm.gpkg`)
  y reutilizarlo en todas las corridas, con reintentos y servidores alternativos
  solo para la primera descarga. Motivos: (a) Overpass falla con 502 cuando está
  saturado; (b) OSM cambia entre días y la demanda con él: las corridas del 25 oct
  dieron 318.4 y 318.9 t (restaurantes 1,552 frente a 1,585, comercios 3,717 frente
  a 3,881), así que dos corridas no son exactamente comparables.
- [ ] Velocidades operativas y tiempo de parada (`10 s + 0.122 s/kg`): ¿medidos por la
  EMAC o supuestos del grupo anterior?
- [x] ~~Precio del diésel~~: 3.113 USD/gal (ARCH, 12 oct – 11 nov 2026). Cambia cada
  mes: actualizar `FUEL_PRICE_PER_GALLON` antes de las corridas finales.
- [ ] **Mantenimiento por km** (0.282 USD/km, referencia de EE. UU.), **rendimiento**
  (4.5 km/gal) y **salarios** (665/801 USD, heredados): confirmar con la EMAC
  (`16_aptitud_costo.md`, sección 2.1).

## Bloque B — Rendimiento: medir, luego acelerar

**Las mediciones de abajo son de la instancia preliminar** (polígono de OSM, 4,799
clientes, demanda de 60 t, reparación heredada). La aptitud va a cambiar en la fase
2: hay que volver a perfilar sobre la instancia final antes de acelerar, para no
compilar código que se va a reemplazar.

| Medición (preliminar) | Resultado |
|---|---|
| Clarke & Wright original (extrapolado de n=1000) | ~5 min por llamada, ×5 por corrida |
| Clarke & Wright numba (medido) | 4.7 s, idéntico al original |
| Bucle: repair / evaluate / cruce / mutate / 2-opt | 0.182 / 0.154 / 0.045 / 0.025 / 0.013 s por llamada |
| `repair` + `evaluate` | **91 %** de la generación con pob. 20, **86 %** con pob. 60 |
| Proyección 2,500 generaciones | pob. 20: ~5.1 h; **pob. 60: ~16.2 h** |
| Programa corregido (16 oct, instancia final) | ~9.7 s por generación con pob. 20; población inicial 8.5 min, casi todo vecino más cercano |

- [x] **B.0 / B.0b** Perfilado de la inicialización y del bucle.
- [x] **B.1** Clarke & Wright con numba (integrado en `main.py`).
  - [ ] Opcional (~5 min): `python tests\test_cw_numba.py --full-original` para
    confirmar la equivalencia también con el tamaño completo.
- [x] **B.2** Diagnóstico de reparación y evaluación: las llamadas a `VRPSystem` son
  ~85 % del tiempo; `get_path` reconstruye el camino en Python (13.6 µs).
- [ ] **B.3 Caché de la élite**: la reparación es idempotente; las élites no
  necesitan repararse ni evaluarse de nuevo. Validar que la aptitud por generación
  sea idéntica con y sin caché (misma semilla).
- [ ] **B.4 Caminos sin reconstruirlos en Python**: capa de acceso sobre la matriz de
  predecesores y un arreglo `idx_cliente[nodo]`; base para compilar la evaluación.
- [ ] **B.5 Cruce y mutaciones con vecinos precalculados**: hoy ordenan las
  distancias a todos los clientes en cada llamada para usar solo 15 o 30.
- [ ] **B.6 Vecino más cercano vectorizado** (~8.5 min de la población inicial).
  Revisar además si aporta: con `randomness=0.2` elige entre el 20 % más cercano de
  los no visitados y se parece a una permutación aleatoria (H5).

## Bloque C — Migración a C++ (objetivo ~diciembre)

No es "pasar todo el proyecto a C++": solo el núcleo numérico del bucle evolutivo.
Lo geoespacial (OSM, grafo, compactación, exportadores) queda en Python.

- [ ] Decidir qué migrar con el perfilado de la instancia final (Bloque B): previsiblemente
  la decodificación/aptitud (*split*), luego cruce y mutaciones.
- [ ] Herramienta: `pybind11` (módulo `vrp_core` importable desde Python; la matriz de
  distancias y las demandas cruzan como arreglos numpy sin copiar; el grafo de
  `networkx` no cruza).
- [ ] Validación obligatoria: misma entrada por la versión Python y la C++,
  resultado **exactamente igual**; un `.md` por función migrada.
- [ ] Mantener un respaldo en Python puro para equipos sin compilador.
- [ ] Antes, medir numba sobre los mismos núcleos: para bucles numéricos suele
  rendir parecido con menos riesgo. Presentar la comparación al profesor.

## Bloque E — Sectorización (en pausa, ver D.2)

Depende del escenario elegido (Bloque A). Si se modela la operación por
frecuencias, la ciudad debe dividirse al menos en dos mitades.

| Opción | Ventaja | Riesgo / costo |
|---|---|---|
| **Por parroquias** (15, ya en cada nodo) | Fácil de justificar; aceptado por el profesor | Muy desiguales (2,042 a 53 puntos): hay que balancear por carga, partiendo las grandes y uniendo las chicas |
| **Clustering balanceado** por carga | Sectores parejos | Límites sin sentido administrativo |
| **Barrido angular desde el garaje** | Clásico en VRP | La ciudad es cóncava |
| **Híbrido** (sectores con bordes compartidos) | No pierde eficiencia en los límites | Mucho más complejo |

- [ ] Averiguar si la EMAC publica macro-rutas o sectores por frecuencia.
- [ ] Prototipar con 2–4 sectores balanceados por toneladas y tiempo; medir costo y
  tiempo de cómputo contra la ciudad completa.
- [ ] Decidir cómo se reparte la flota entre sectores.

## Bloque F — Coordinación con otros grupos

- [x] Grafo común definido y aceptado.
- [ ] Presentar la demanda por población y la compactación como base común para
  todos los grupos (el otro grupo del genético fusiona solo en calles de un sentido:
  7,616 clientes frente a 4,511, ver `14_compactacion_v3.md`).

---

## Preguntas para la próxima reunión

1. **Tasa de los mercados**: ¿hay un dato de la EMAC? Es el supuesto más sensible.
2. **Capacidad y turnos**: ¿12 t o la capacidad de los recolectores actuales? ¿Las 28
   unidades trabajan uno o dos turnos?
3. **Escenario**: ¿un día de toda la ciudad o la operación por frecuencias?
4. **Costos**: ¿hay valores de referencia de la EMAC para tripulación y mantenimiento?
5. **C++**: ¿requisito del curso o medio para ganar velocidad? Si es medio, proponemos
   comparar primero con numba.
6. **Demanda común**: ¿se adopta el modelo por población para todos los grupos?
7. **Formato final**: ¿hojas de ruta por camión, mapas, algún formato que use la EMAC?
