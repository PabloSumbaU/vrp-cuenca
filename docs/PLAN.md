# Plan de trabajo: modelo de la operación real y parámetros comunes

Este documento guía la etapa actual. Se actualiza al cerrar cada hito, para poder
retomar el trabajo desde cualquier conversación o máquina. El estado de cada hito
está en la tabla de la sección 3.

## 1. Objetivo

Modelar la recolección como opera realmente en la zona urbana de Cuenca: por días,
por zonas y por turnos, con parámetros realistas y con fuente. Después, proponer
esos parámetros y datos como base común para todos los grupos que trabajan el
mismo problema con otras heurísticas.

### Por qué

En la revisión de los resultados se señaló:

1. **Pocos camiones.** Recoger toda la zona urbana con 15 camiones no es realista.
   El modelo era optimista en todo:
   - un solo día para toda la ciudad;
   - jornada de 8 h;
   - traslados a 40–50 km/h;
   - recolección a 10 km/h;
   - descarga en el relleno sin tiempo.
2. **La operación real no es de un solo día.** El servicio se divide en días y en
   zonas.
3. **Velocidad de recolección.** Debe ser **3.8 km/h** mientras se recogen las
   bolsas.
4. **Resultados dispares entre grupos** (15, 21, 32 camiones). Hacen falta
   parámetros, datos y métricas comunes. Probablemente cada grupo cuenta distinto
   qué es un "camión": un vehículo, una jornada o un turno.
5. **Reparto de la basura.** Se adopta el reparto equitativo por parroquia. El
   modelo por calles y establecimientos se descarta.

### Restricción de datos

No hay convenio con la EMAC. Todos los datos salen de fuentes públicas en
internet, y cada uno queda documentado con su fuente y su nivel de confianza.
Cuando no hay dato, se documenta el supuesto y, si importa, se prueban
alternativas.

## 2. Cómo trabajamos

- **Una rama y un PR por hito.** El hito se cierra cuando:
  - las pruebas pasan;
  - la documentación de `docs/` está al día;
  - este plan está actualizado.
- **Las corridas con el grafo común las ejecuta el equipo en local** y comparte
  solo las cifras que se piden: los totales, la tabla de costo, la cobertura y los
  camiones por día y turno. El grafo (`data/grafo_urbano_cuenca.graphml`) no está en
  el repositorio.
- **Las pruebas sin conexión** (grafo sintético) se corren en cada cambio
  ([07_pruebas.md](07_pruebas.md)).
- **Cada parámetro nuevo o cambiado** va a `src/config.py` con su fuente en un
  comentario y a `docs/parametros.md` (Hito 3).

## 3. Hitos

| # | Hito | Estado |
|---|---|---|
| 0 | Decisiones iniciales | Hecho |
| 1 | Dejar solo el reparto equitativo y quitar el código heredado | Hecho |
| 2 | Una sola simulación del camión | Hecho |
| 3 | Parámetros con fuentes (`docs/parametros.md`) | Hecho |
| 4 | Modelo de la operación real: zonas, días y turnos | Hecho |
| 5 | Calidad del algoritmo: convergencia | Hecho |
| 6 | Presentación de resultados | Hecho (23 de noviembre de 2026) |
| 7 | Observaciones de la presentación | Hecho (3 de diciembre de 2026); resultados finales en `resultados/zona_cw` |
| 8 | Presentación de resultados y rutas | Hecho (4 de diciembre de 2026) |
| 9 | Rendimiento | Hecho (6 de diciembre de 2026) |
| 10 | Revisión de la última reunión: verificación de la operación y mantenimiento | Hecho (la propuesta de mantenimiento se llevó a los grupos en el Hito 11) |
| 11 | Revisión del 21 de diciembre: interfaz de parámetros (punto 2) y mantenimiento (punto 1) | Hecho (19 de diciembre de 2026); resultados finales en `resultados/final_2175` |
| 12 | Revisión del 21 de diciembre, punto 3: transferir resultados de Clarke & Wright a los otros algoritmos | Hecho (19 de diciembre de 2026); resultados finales en `resultados/cw_grupo` (41,419 USD por semana) |
| 13 | Siguiente iteración: búsqueda local entre rutas (la mejora del otro grupo) | No se hace en esta etapa: queda para quien continúe |
| 14 | Grafo y paradas en el mapa de la portada | Hecho (20 de diciembre de 2026) |
| 15 | Revisión del 21 de diciembre: programa para el personal de la EMAC, diccionarios y mantenimiento | Hecho (23 de diciembre de 2026); se presenta el 4 de enero de 2027 |
| 16 | Informe final, presentación y entrega | Pendiente (11 de enero de 2027) |

### Hito 0. Decisiones iniciales — hecho

- **D1. Total de basura.** *B* = población urbana × GPC = 596,101 × 0.6064 ×
  0.566 kg/hab/día = **204.6 t/día**. Es solo basura domiciliaria; no hay
  establecimientos ni grandes generadores. El cálculo completo está en
  [02_demanda.md](02_demanda.md). Otro grupo usa 200 t redondas; la diferencia se
  explica en la propuesta común.
- **D2. Reparto.** Equitativo: *B<sub>p</sub>* = población de la parroquia × GPC,
  repartida en partes iguales entre las esquinas de la parroquia.
- **D3. Sin código heredado.** Se quita todo lo que solo servía para comparar con el
  programa heredado: su demanda, la demanda por puntos, la aptitud heredada, la
  decodificación heredada y la reparación heredada. El código original y su informe
  se conservan fuera del repositorio.
- **D4. Zonas.** Al principio se pensó agrupar parroquias, porque no se conocía la
  asignación de barrios. Después apareció el mapa público de zonas de la EMAC, y es
  el que se usa (Hito 4). La agrupación por parroquias queda como alternativa.
- **D5. Turnos.** Resuelto en el Hito 3: una ruta es una tripulación en un turno,
  con una ventana de 4 h; un camión hace hasta 2 rutas al día.
- **D11. Reparto por zona** (Hito 7, diciembre de 2026). Lo pidió el ingeniero: la
  basura se calcula primero por zona y después se reparte entre las esquinas.
  *P<sub>z</sub>* = Σ<sub>p</sub> *P<sub>p</sub>* × *A*(p ∩ z) / *A*(p ∩ zonas), con
  los polígonos oficiales; *B<sub>e</sub>* = *P<sub>z</sub>* × GPC / *Q<sub>z</sub>*
  × días. Da la tabla común de `propuesta_zonas.md`. Reemplaza a D2 como reparto por
  defecto; D2 queda como `--reparto parroquia`.
- **D12. Un viaje al relleno por ruta** (Hito 10, diciembre de 2026).
  `MAX_VIAJES_POR_RUTA` = 1, en el split, la reparación y `simulacion.factible`. Es
  la regla común (3.6) y lo que ya decía D5; el código permitía descargar y seguir
  si cabía en la ventana. Varios viajes quedan para la sensibilidad.

### Hito 1. Dejar solo el reparto equitativo — hecho

**Se quita:**
- [x] Los establecimientos de OSM (descarga, clasificación, tasas, grandes
  generadores, `data/pois_osm.geojson`), el modo residual y la demanda por puntos.
- [x] El reparto por calles y establecimientos (`--reparto modelo`).
- [x] `src/pipeline_demanda.py` (demanda heredada) y la compactación por puntos
  (`compactar`, `identificar_callejones`).
- [x] La aptitud heredada, la decodificación heredada y `repair_chromosome_heredado`.
- [x] `src/evaluar_plan.py`: comparaba dos demandas, y ahora hay una sola.
- [x] La página de la demanda (`src/presentacion.py`): estaba construida sobre el
  modelo que se descarta. Se rehace en el Hito 4, con zonas y días. El servidor
  local que usa el reporte de rutas pasa a `src/servidor.py`.
- [x] Los scripts de prueba, experimentos y perfiladores que dependían de lo
  anterior.

**Se queda:**
- Las esquinas (`esquinas.construir_red`), porque el reparto equitativo divide la
  basura entre las esquinas.
- La fusión de esquinas cercanas, la entrega dividida y la cobertura.
- Los días acumulados.

**Cambia:** la GPC pasa de 0.576 a 0.566 kg/hab/día (EMAC, 2023).

**Verificación** (hecha):
- La demanda por esquina es la del reparto equitativo anterior × 0.566 / 0.576:
  mismas esquinas, diferencia máxima de 0.0008 kg (`tests/test_demanda.py`,
  prueba 4).
- Las 7 pruebas pasan (95 verificaciones).
- La corrida de humo termina con cobertura completa, también con
  `--dias-acumulados 3 --check-accesibilidad`.

### Hito 2. Una sola simulación del camión — hecho

Hoy las reglas de tiempo y distancia están repetidas en la reparación, el split,
`metrics.py`, `exporters.py` y `reporte_rutas.py`. El Hito 4 agrega reglas nuevas
(descarga en el relleno, tiempos fijos, ventanas horarias, velocidades por fase).

- [x] `src/simulacion.py`: `velocidad`, `servicio_h` y `simular_camion`. La usan la
  consola, el reporte HTML, el JSON de `--export` y la reparación. El split
  (compilado) se valida contra ella en `tests/test_split.py`.
- [x] **Verificación:** la corrida de humo da las mismas rutas, el mismo historial,
  el mismo desglose y la misma salida de consola que antes del cambio.

### Hito 3. Parámetros con fuentes — hecho

Cada parámetro está en [parametros.md](parametros.md) con valor, unidad, fuente y
confianza, y con la propuesta de cambio.

- [x] Investigación de fuentes. La más útil es el pliego de la licitación de flota
  de la EMAC (enero de 2026), con la capacidad, la tripulación y la jornada del
  vehículo.
- [x] `docs/parametros.md`.
- [x] D6–D9 decididas: todas las propuestas, con el tiempo en el relleno subido a
  20 min por viaje.
- [x] Propuesta para los demás grupos:
  [propuesta_parametros_comunes.md](propuesta_parametros_comunes.md). Adelanta parte
  del Hito 7.
- [x] Lo decidido está en `src/config.py`.
  - Parámetros nuevos: `SPEED_DEADHEAD`, `LANDFILL_TIME_H`, `OFF_ROUTE_FRACTION` y
    `MAX_COLLECTION_TIME`.
  - Entran en `src/simulacion.py` (`jornada_efectiva_h`, `factible`), en el split,
    en la reparación y en la página.
  - Pruebas: 109 verificaciones.
- [x] La corrida con los parámetros nuevos se hizo directamente por zonas (Hito 4):
  la ciudad entera en una sola corrida ya no cabe en 28 rutas de 4 h.

### Hito 4. Zonas, días y turnos — hecho

El diseño está en [propuesta_zonas.md](propuesta_zonas.md), que también se comparte con
los demás grupos.

- Decidido:
  - se usan las **8 zonas oficiales de la EMAC** (mapa público), guardadas en
    `data/zonas_emac.geojson`;
  - las zonas se recortan al límite urbano;
  - *B<sub>p</sub>* se reparte entre zonas por área;
  - el Centro Histórico es la zona 4.
- Antes se había propuesto agrupar parroquias completas. Queda como alternativa.
- [x] Código (PR `hito-4-zonas`):
  - `src/zonas.py`: zona de cada nodo (la del polígono o la más cercana) y días
    acumulados (3 o 2);
  - `main.py --zona Z --dia primero|otro`: solo las esquinas de la zona; la basura
    sigue siendo *B<sub>p</sub>* / *Q<sub>p</sub>* por esquina; el camión usa
    todas las calles; la fusión de esquinas no cruza zonas;
  - las reglas de la ruta son las del Hito 3 (4 h de recolección y turno de 8 h),
    con 28 rutas por corrida como máximo;
  - `semana.py` y `src/semana.py`: las 16 corridas y el resumen (camiones por día =
    máx(mañana, tarde + noche); costo de la semana = primero + 2 × otro);
  - `tests/test_zonas.py`: 19 verificaciones (128 en total).
- [x] Las 16 corridas en local con `semana.py` (población 20, 50 generaciones,
  semilla 42). Resultados en el registro de avance.
- [x] Página de zonas y demanda: es la portada de la semana (Hito 6).
- Alternativas de zona: descartadas (solo zona urbana; Hito 6).

### Hito 5. Calidad del algoritmo: convergencia — hecho

La primera corrida semanal usó población 20 y 50 generaciones. Antes de dar
números finales hay que saber cuánto mejora el costo con más búsqueda y cuánto
varía entre semillas.

- **Experimento** (`convergencia.py`, resumen en `src/convergencia.py`):
  - zonas 1 (limita la capacidad) y 3 (limita el tiempo), día `primero`;
  - poblaciones 20 y 60, con 1000 generaciones y semillas 1, 2 y 3;
  - el historial de cada corrida da el costo en las generaciones 0, 50, 100, 250,
    500 y 1000, sin repetir corridas.
- **Qué se mide:**
  - costo en cada corte y mejora sobre la población inicial;
  - rango entre semillas;
  - última generación con mejora;
  - rutas y minutos por corrida.
- **Decisión que sale de aquí:** la población y las generaciones de las corridas
  finales. Si el costo sigue bajando al final, se revisan los operadores, la
  búsqueda local y la calibración ([08_pendientes.md](08_pendientes.md)).
- [x] Código: `main.py --carpeta`, `semana.py --carpeta`, `convergencia.py` y
  `tests/test_convergencia.py` (5 verificaciones).
- [x] Corrida de prueba en local (zona 3, población 60, 1000 generaciones, semilla 1):
  25 min.
  - El costo bajó de 3,143 a 2,224 USD (−29 %) y de 10 a 8 rutas.
  - Seguía mejorando en la generación 990, así que no ha convergido: 2,500 USD en la
    generación 500 y 2,224 en la 1000.
  - Frente a la corrida semanal (población 20, 50 generaciones: 2,877 USD y 10
    rutas), es un 23 % más barato. Los números de la semana son pesimistas.
- [x] Velocidad: el perfil mostró que la reparación en Python se llevaba ~70 % del
  tiempo.
  - Ahora está compilada con numba, y el vecino más cercano, el cruce y las
    mutaciones usan numpy.
  - Dan exactamente el mismo resultado con la misma semilla, unas 10 veces más
    rápido.
- [x] Experimento de convergencia: zonas 1 y 3, día `primero`, poblaciones 20 y 60,
  3000 generaciones, semillas 1, 2 y 3. Tomó 42.6 min. La versión rápida dio el
  mismo costo en la generación 1000 que la anterior (2,224.19 USD), 13 veces más
  rápido.

  | Zona | Población | gen 0 | gen 500 | gen 1000 | gen 3000 | Rango entre semillas | Rutas | Min/corrida |
  |---|---|---|---|---|---|---|---|---|
  | 1 | 20 | 1,820 | 1,777 | 1,769 | 1,760 | 0.3 % | 7 | 1.7 |
  | 1 | 60 | 1,820 | 1,765 | 1,760 | 1,760 | 0.6 % | 7 | 4.3 |
  | 3 | 20 | 3,143 | 2,490 | 2,300 | 2,189 | 1.2 % | 8 | 2.1 |
  | 3 | 60 | 3,143 | 2,510 | 2,399 | 2,318 | 10.5 % | 8.3 | 5.3 |

  - **Zona 1** (limita la capacidad): mejora poco, un 3.3 %. Las 7 rutas ya son el
    mínimo por capacidad (82.4 t / 12 t). Solo se ganan km, y se estabiliza hacia la
    generación 1000–2000.
  - **Zona 3** (limita el tiempo): mejora un 26–30 %, a saltos, cada vez que el
    algoritmo logra eliminar una ruta. Sigue mejorando hasta el final. Con población
    60, una semilla se quedó en 9 rutas (de ahí el 10.5 % de rango).
  - Con las mismas generaciones, población 20 dio igual o mejor que 60, y tarda la
    mitad: rinden más las generaciones que la población.
- [x] **Decisión para las corridas finales:**
  - población 20, hasta 5000 generaciones;
  - parar tras 1000 generaciones sin mejora (`--sin-mejora 1000`);
  - 3 semillas por zona y día, quedándose con la de menor costo (`semana.py
    --semillas 1 2 3`). Esto cubre el caso de una semilla que se queda con una ruta
    de más.
  - El resumen muestra el mínimo de rutas por capacidad, para ver qué tan cerca
    queda cada zona.
- [x] Corridas finales de la semana: 48 corridas en 142 min, en `resultados/final/`.
  Resultados en el registro de avance.
- 14 de las 16 instancias quedaron en el mínimo de rutas por capacidad. Las otras
  dos son días `otro` de zonas grandes:
  - zona 3: 7 rutas, con un mínimo de 5 por capacidad;
  - zona 8: 5 rutas, con un mínimo de 4.
  Como el tiempo de servicio es 0, el tiempo de recolección depende de los km de
  calle y no de las toneladas. La zona 8 usa 5 rutas los dos días, lo que indica que
  allí limitan las 4 h y no el algoritmo. Falta confirmarlo en los reportes HTML
  (horas de recolección por ruta).

### Hito 6. Presentación de resultados — cerrado (presentado el 23 de noviembre de 2026)

Los parámetros compartidos con los demás grupos **no se cambian**.

- [x] **Toneladas por zona:** para la presentación se mantuvo el reparto por
  esquinas. Después el ingeniero pidió el reparto por zona (D11, Hito 7).
- [x] **Alternativas de zona:** descartadas. Se trabaja solo la zona urbana, con el
  mapa oficial de la EMAC.
- [x] **Página de rutas** actualizada para las corridas por zona: título con zona,
  días y horario; explicación de zonas y días acumulados; toneladas de la visita;
  supuestos al día.
- [x] **Portada de la semana** (`src/pagina_semana.py`, generada por `semana.py`), en
  cuatro pestañas: Mapa, Basura, Parámetros y Resultados (cada cifra muestra cómo se
  calculó), con enlaces a las 16 páginas de rutas.
- [x] Presentación hecha. El informe en LaTeX se entregó aparte y no se guarda en el
  repositorio (PR #19 cerrado sin unir).

**Sensibilidad (opcional).** Sirve para mostrar qué tanto cambiarían las conclusiones
si un dato estuviera mal; no cambia los parámetros. Opciones:

- **Barata:** recalcular el costo de las rutas que ya hay con otros km por galón,
  salarios, tripulación o tiempo improductivo. Una sola ventana por camión solo
  cambia cuántos camiones hacen falta.
- **Completa** (rangos de
  [propuesta_parametros_comunes.md](propuesta_parametros_comunes.md), sección 9):
  - velocidad de recolección: 2.93 a 5.13 km/h;
  - tiempo de servicio por parada: 10 s + 0.122 s/kg (por si los 3.8 km/h no
    incluyen las paradas);
  - capacidad: 10 a 14 t;
  - tiempo en el relleno: 15 a 30 min;
  - tiempo improductivo: 0 a 25 %;
  - tripulación 1 + 5 y salarios heredados;
  - rendimiento: 2.0 a 3.5 km/gal;
  - velocidad hacia el relleno y de regreso: 20.4 a 30 km/h.

### Hito 7. Observaciones de la presentación — hecho

Observaciones del profesor y datos que se pidieron en la presentación. Los parámetros
compartidos con los demás grupos **no se cambian**.

**1. Mejorar el algoritmo con Clarke & Wright — revisado** (PR
`hito-7-clarke-wright`; detalle en [04_algoritmo.md](04_algoritmo.md), sección 4).
- C&W ya está implementado: 5 de los 20 individuos iniciales (1 determinista y 4
  con azar), en la versión numba validada. Es el uso habitual con split (Prins).
- No hay margen para más: 13 de 16 instancias usan las rutas de un viaje y las 3
  restantes (días `otro` de las zonas 3, 5 y 8) limitan por las 4 h. El piso por
  tiempo, techo(horas de recolección ÷ 4), deja como mucho una ruta de más en la
  zona 3 (< 1 % de la semana). Un C&W con tiempo no ayuda porque el split ya
  controla el tiempo, y unir rutas no cabe en la ventana de 4 h.
- No se compara "C&W solo" con el genético: otro grupo trabaja con C&W puro.
- [x] **Arranque en caliente del día `otro`** con la mejor solución del primer día
  de la zona (`main.py --inicial`, `semana.py` lo hace solo). El día `otro` ya no
  puede salir más caro que el primero (la zona 8 salía 2 USD más cara).
- [x] Días `otro` de las 8 zonas repetidos con arranque en caliente en
  `resultados/zona_cw` (registro de avance). La semana baja 0.3 %; la zona 8 ya no
  sale más cara el día `otro` y la zona 3 sigue con 7 rutas.

**2. Reparto por zonas — hecho** (PR #23, decisión D11).
- La basura se calcula primero por zona: *P<sub>z</sub>* = Σ<sub>p</sub>
  *P<sub>p</sub>* × *A*(p ∩ z) / *A*(p ∩ zonas), con los polígonos oficiales, y
  *B<sub>e</sub>* = *P<sub>z</sub>* × GPC / *Q<sub>z</sub>* × días. Da la tabla común
  de `propuesta_zonas.md`. El reparto por parroquia queda como `--reparto parroquia`.
- El script de la presentación (`reparto_zonas.py`) no cambiaba el reparto: sumaba
  *P<sub>e</sub>* = *P<sub>p</sub>* ÷ *Q<sub>p</sub>* por zona. Se usó como base de la
  pestaña Basura.
- Se revisó el método de otro grupo (área con envolventes convexas de los nodos; zona
  7 con +55 %): es el mismo esquema, pero las envolventes se solapan. Con los
  polígonos oficiales, la zona 7 sube +32 %.
- No hay población oficial por zona ni censo 2022 por sector publicado. WorldPop 2022
  (`diagnostico_poblacion.py`, tabla en [02_demanda.md](02_demanda.md)) sirve de
  contraste: el área sobrestima la zona 7 (+18 %) y subestima la 1 (−9 %).
- [x] Corridas finales con el reparto por zona en `resultados/zona` (registro de
  avance).

**3. Cifras — hecho** (PR #23). Habitantes, horas en ruta y de recolección, diésel,
CO₂ y CO por zona, día y semana, en el resumen de `semana.py` y en la pestaña
Resultados, con su cálculo. Las horas se guardan en el JSON de cada corrida
(`simulacion.resumen_horas`).
- CO: `CO_KG_PER_GALLON` = 19.6 g/gal (EMEP/EEA 2023, camiones pesados diésel, 6.10
  g/kg de diésel; confianza C). Equivale a 7.8 g/km con 2.5 km/gal, cerca de los
  7.4 g/km del JRC que se usaron en la presentación.
- La columna "Mín. por capacidad" (techo de t ÷ 12) es una referencia, no un mínimo:
  una ruta puede hacer más de un viaje al relleno (zona 2, primer día: 7 rutas para
  84.5 t). Se renombró a "Rutas de un viaje".

### Hito 8. Presentación de resultados y rutas — hecho

Mostrar mejor los resultados sin cambiarlos (estilo limpio; no hay que repetir
corridas). PR `hito-8-presentacion`.
- [x] **«Ruta» en vez de «Camión»** en la página de cada zona: una ruta es un camión
  con su tripulación en un turno. Evita confundir las 12 rutas de una zona con los
  21 camiones del día de la portada.
- [x] **Horas del día.** Viajes: hora de salida, recolección (de qué hora a qué
  hora) y descarga; el regreso, con la llegada al garaje. Supuesto de presentación:
  cada ruta llega a su primera parada al inicio del horario de la zona.
- [x] **Horario de cada ruta** (Resumen): traslado, recolección, relleno y regreso
  sobre la ventana de la zona. Reemplaza el gráfico de jornada por camión.
- [x] **Portada:** selector de día que dibuja todas las rutas de ese día sobre la
  ciudad (de los `.rutas.json` que escribe cada página de rutas), y horario de un
  primer día por zona en Resultados.
- [x] **Revisión de las pestañas Modelo y Parámetros:** terminología de rutas, CO
  con su fuente, arranque en caliente, Clarke & Wright solo da el orden, parada
  sin mejora, generaciones corridas, supuestos nuevos (reparto por área, hora del
  día, CO).
- [x] Pruebas: 173 verificaciones.
- [x] PR #27 unido. Revisión del usuario con los datos reales: pidió las zonas
  primero en Basura, más gráficos y animaciones (PR `hito-8-visual`):
  - Basura: gráfico de habitantes por zona dividido por parroquia, fórmulas con la
    tabla de variables (valor y fuente) y el detalle por parroquia al final;
  - Resultados: costo de la semana por zona (gráfico) y la tabla plegada; llegadas
    al relleno por hora;
  - pestaña nueva **Zonas**: costo por tonelada (tripulación, diésel,
    mantenimiento), km por tonelada por tipo, indicadores con fórmulas y variables;
  - animación de cada ruta con reloj, estado y carga; animación de un día completo
    en la portada, con contadores;
  - corrige un error de JavaScript del PR #27 (la ficha de una ruta no abría) y el
    mapa de la portada cuando se abre en otra pestaña.
- [x] Animación del día: línea de tiempo por zona y estado de cada zona, para que
  se entienda por qué el día empieza a distinta hora (la primera salida depende de
  la distancia del garaje a la primera parada de cada ruta). PR
  `hito-8-linea-tiempo`.
- [x] Pruebas: 183 verificaciones.
- [x] Regenerado y revisado en local (PR #27, #28 y #29).

### Hito 9. Rendimiento — hecho

Bajar el tiempo de las corridas sin cambiar los resultados (mismas semillas, mismas
soluciones). PR `hito-9-rendimiento`; detalle en [04_algoritmo.md](04_algoritmo.md),
"Rendimiento".
- [x] Perfil en el grafo sintético: la reparación ya estaba compilada; el tiempo se
  iba en convertir cromosomas de nodos a posiciones, armar las rutas de cada
  individuo, repetir evaluaciones y ordenar todas las distancias en el cruce.
- [x] Cromosomas como posiciones, caché de evaluaciones, rutas solo para la mejor
  solución, los k más cercanos sin ordenar todo. Bucle unas 3 veces más rápido en
  el grafo sintético, con las mismas soluciones (`tests/test_rendimiento.py`).
- [x] `semana.py --paralelo N`: N corridas a la vez (y N páginas de rutas con
  `--reportes`), con la salida de cada una en `<carpeta>/registros/`.
- [x] Pruebas: 191 verificaciones.
- [x] Medido en local con el grafo real (zona 3, primer día, semilla 1, población
  20, 300 generaciones): **mismas rutas y mismo costo** que el código anterior; la
  corrida completa baja de 0.58 a 0.38 min. Sin la preparación (~13 s, igual en los
  dos), el algoritmo genético pasa de ~22 s a 9.8 s (32.6 ms por generación; unas
  2.2 veces más rápido) y el 43 % de las evaluaciones sale de la caché.
- `--paralelo` queda disponible y probado con el grafo sintético; no se midió con
  el grafo real (opcional).

### Hito 10. Revisión de la última reunión — hecho

Apuntes de la revisión con el profesor (diciembre de 2026) y resultados de otro grupo
(mismo problema y mismo algoritmo). Los parámetros compartidos **no se cambian**. PR
`hito-10-verificacion`.

**Apuntes:**
- *Clarke & Wright:* ya está integrado en el algoritmo (semilla de la población
  inicial, Hito 7). En la siguiente revisión cada grupo muestra sus resultados y se
  comparan; no hay que hacer una comparación aparte.
- *Tiempo total semanal, diésel, CO₂ y CO:* hechos en el Hito 7 (744.6 h en ruta,
  3,503.7 gal, 35.77 t CO₂, 68.7 kg CO).
- *Habitantes y toneladas por zona:* hecho (D11). Cada grupo calcula la población por
  zona a su manera porque no hay dato oficial; el otro grupo tiene un 6 % menos de
  basura en L-M-V y un 5.6 % más en M-J-S que la tabla común.
- *Mantenimiento:* investigado en
  [propuesta_mantenimiento.md](propuesta_mantenimiento.md). El presupuesto de la EMAC
  da ≈ 0.97 USD/km (0.282 hoy). Se propone a los grupos (Hito 11: adoptado, 0.967 USD/km).

**Comparación con el otro grupo:** mismos parámetros de costo (171.95 USD por ruta,
1.225 USD/km de diésel, 0.282 de mantenimiento) y mismo total de basura. Tienen 150
rutas (138 nosotros), 9,447 km (8,759), 40,031 USD (36,931) y 19 camiones en el peor
día (21). Los km por ruta son casi iguales (63.0 y 63.5): la diferencia está en el
número de rutas. Sus rutas hacen un solo viaje al relleno.

**Contradicciones del modelo y qué se recomienda:**

| # | Contradicción | Recomendación |
|---|---|---|
| C1 | La propuesta común (3.6) y `parametros.md` §3 dicen un viaje al relleno por turno, pero el split permite varios si caben en la ventana de 4 h (`split.py`, descarga intermedia). Al algoritmo le conviene: un segundo viaje cuesta ~45 USD en km y una ruta nueva 172 USD más sus km | Contarlos (`verificar_operacion.py`). Si hay rutas de 2 viajes, limitar a 1 viaje por ruta, porque es la regla común y la que usa el otro grupo; dejar varios viajes como sensibilidad. Requiere repetir las 48 corridas |
| C2 | Camiones por día = máx(mañana, tarde + noche) supone que un camión de la mañana sirve para cualquier ruta de la tarde; con las horas, uno de 08–12 no alcanza una de 13–17, y uno de 13–17 sí alcanza una de 20–24 | Contar los camiones con las horas de salida y regreso de cada ruta (solo depende de las ventanas oficiales y de la simulación). Si da distinto, cambiar el resumen |
| C3 | Las rutas de 20–24 recogen hasta las 24:00 y después van al relleno: regresan pasada la medianoche, fuera del turno de 15:00–24:00 | El turno sale solo de la entrevista (un chofer, sin fecha, de otro grupo; confianza B como mucho). No se usa como restricción: la ventana 20–24 es oficial (A) y la jornada de 8 h tiene otra fuente (gerencia de la EMAC). Se reporta la hora de regreso y se deja dicho que la EMAC cambia la tripulación con el camión lleno (entrevista); los km y el costo no cambian |
| C4 | El dato de contraste de km era de 2019 (2,670 km/día); en 2024 la EMAC reporta 2,946 km/día urbanos. El modelo da ~1,460 km/día | Actualizar la cifra. Parte de la diferencia es que la EMAC también recoge mercados e industrias (64 t/día) y sus rutas no están optimizadas |

**Qué depende solo de la entrevista** (no se cambia, porque son parámetros comunes,
pero se dice en la presentación): los turnos de personal y su horario, un viaje al
relleno por turno y la tripulación de 1 + 4. La capacidad de 12 t, el rendimiento y
la jornada de 8 h tienen además otra fuente.

- [x] `src/verificacion.py` y `verificar_operacion.py`: con los `.rutas.json` de
  `resultados/zona_cw` (sin repetir corridas) reportan las rutas con más de un viaje,
  los camiones por día con las horas (holgura de 0 y 30 min, hasta 2 rutas por
  camión) frente a la fórmula, las rutas que regresan después de medianoche y el
  costo con otros valores de mantenimiento.
- [x] [propuesta_mantenimiento.md](propuesta_mantenimiento.md) para los grupos.
- [x] `parametros.md`: km de la flota de 2024.
- [x] Pruebas: `tests/test_verificacion.py` (21) y una más en
  `test_reporte_rutas.py`; 213 verificaciones en total.
- [x] Correr en local: `python -X utf8 verificar_operacion.py --carpeta
  resultados/zona_cw --semillas 1 2 3` (si faltan los `.rutas.json`, antes
  `semana.py --solo-resumen --semillas 1 2 3 --carpeta resultados/zona_cw --reportes`).
- [x] Verificación corrida en local (`resultados/zona_cw/verificacion.md`):
  - C1: 1 ruta de 96 con 2 viajes (zona 2, primer día, 14.39 t);
  - C2: la fórmula da 19, 21, 15, 17, 15 y 17 camiones (L a S); con las horas
    (30 min de holgura) 15, 16, 12, 15, 12 y 15. El 16 del martes es el mínimo con
    estas rutas: a las 15:00 hay 16 rutas fuera del garaje (zonas 6 y 7). La
    asignación rápida no daba siempre el mínimo con 2 rutas por camión (lunes, sin
    holgura: 17); se corrige en el PR del conteo;
  - C3: en las zonas 4 y 8, 15 de 17 rutas regresan entre la 01:00 y las 02:08;
    todas caben en la jornada de 6.8 h. Se reporta y no se cambia nada.
- [x] **C1 → D12, un viaje por ruta** (PR `hito-10-un-viaje`): límite en el split,
  la reparación y `simulacion.factible`; `main.py` guarda en el JSON los viajes, la
  salida y el regreso de cada ruta (`horas.viajes`, `horas.horario`) y el límite
  usado. Textos de la página de rutas (Modelo) y de la portada al día. Pruebas: 219
  verificaciones.
- [x] Zona 2 repetida en local (6 de diciembre): primer día de 7 a 8 rutas; 0 rutas
  de 97 con más de un viaje. Semana: 139 rutas, 8,768.5 km, 37,117 USD (+186 USD,
  +0.5 %), 745.2 h en ruta, 3,507.4 gal, 35.81 t CO₂ y 68.7 kg CO.
- [x] **C2, camiones con las horas** (PR `hito-10-camiones`, `src/camiones.py`):
  mínimo exacto por emparejamiento (camiones = rutas − pares compatibles; igual a
  la fuerza bruta), hasta 2 rutas por camión y 30 min de holgura
  (`HOLGURA_CAMION_H`, en `parametros.md` §3). Las horas salen del JSON de cada
  corrida (`horas.horario`) o del `.rutas.json` en las corridas anteriores; si faltan,
  la fórmula por turnos con aviso. El resumen y la portada muestran las dos cifras
  y el supuesto. `verificacion.py` usa el mismo conteo. Con los resultados de la
  verificación: 16, 16, 12, 15, 12 y 15 camiones (L a S) frente a 20, 21, 15, 17, 15
  y 17 por turnos. 16 es el mínimo con estas rutas: el martes a las 15:00 hay 16
  rutas fuera del garaje. Sin camiones de reserva.
- [x] Llevar la propuesta de mantenimiento a los grupos (Hito 11).

### Hito 11. Escenarios: los parámetros como variables — hecho

Para la revisión del lunes 21 de diciembre de 2026, el profesor pidió tres puntos:

1. Parámetros de mantenimiento de los recolectores.
2. Interfaz gráfica para el ingreso de los parámetros del sistema informático.
3. Definición de la interfaz para transferir los resultados de Clarke & Wright a
   los otros algoritmos.

**Esta iteración cubre solo el punto 2.** Los puntos 1 y 3 quedan para otras
iteraciones. El punto 1 ya tiene la propuesta del Hito 10 (0.89–0.97 USD/km), y
con esta interfaz su efecto se puede correr como escenario sin editar `config.py`.

La interfaz es una pestaña más de la portada que se abre con `--servir`, con los
parámetros como variables. Los valores actuales de `config.py` son los valores por
defecto. La basura, que se calcula con los datos, no cambia. PR
`hito-11-escenarios`. Detalle en [09_escenarios.md](09_escenarios.md).

- [x] `src/escenario.py`: 38 parámetros editables en 6 grupos, con nombre, unidad,
  límites y escala de la unidad mostrada (min, %, m). Valida, aplica, compara con
  el defecto y lee y escribe el archivo de escenario.
- [x] `src/config.py`: guarda `POR_DEFECTO` y aplica el escenario de
  `VRP_PARAMETROS` al importarse, para que todos los procesos usen los mismos
  valores.
- [x] `main.py --parametros` y `semana.py --parametros`. `semana.py` usa el
  `parametros.json` de la carpeta si no se da el argumento. Cada corrida guarda
  sus `parametros`, y el resumen avisa si alguna se hizo con otros.
- [x] Pestaña **Escenario** de la portada: campos con su valor por defecto, cambios
  resaltados, opciones de la corrida, estado con el registro, escenarios
  anteriores y descarga del `parametros.json`.
- [x] `src/servidor.py`: API `/api/estado`, `/api/correr` y `/api/detener`
  (solo con `semana.py --servir`). Una corrida a la vez, en
  `<carpeta>/escenarios/<nombre>/`, y solo peticiones de la misma página.
- [x] Pruebas: `tests/test_escenario.py` (47); 281 verificaciones en total.
  Prueba de punta a punta con el grafo sintético, desde el servidor hasta la
  portada del escenario.
- [x] Probado en local con el grafo común (18 de diciembre de 2026): un escenario
  chico y la semana completa con 0.97 USD/km de mantenimiento (139 rutas, 43,149 USD;
  las rutas no cambian frente a 0.282).

**Punto 1, mantenimiento** (PR `hito-11-mantenimiento`):
- [x] Fuentes verificadas en los PDF originales. La atribución del 0.282 a ATRI era
  errónea (0.404 USD/mi es la compra del camión y el remolque; la reparación y el
  mantenimiento son 0.215 USD/mi). Detalle en
  [propuesta_mantenimiento.md](propuesta_mantenimiento.md), sección 1.
- [x] `MAINTENANCE_USD_PER_KM` = 0.967 USD/km (presupuesto 2024 de la EMAC ÷ km de
  recolección), valor común propuesto a los grupos. Considerados y no incluidos:
  lavado, llantas aparte, lubricantes y mantenimiento por hora (sección 6).
- [x] `FUEL_PRICE_PER_GALLON` = 3.019 USD/gal (ARCH, 12 de diciembre de 2026 al 11
  de enero de 2027). Costo por km: 1.208 + 0.967 = 2.175 USD/km.
- [x] Propuesta enviada a los grupos (18 de diciembre de 2026): aceptada sin objeciones.
- [x] Corridas finales repetidas con los valores nuevos (`resultados/final_2175`,
  población 20, hasta 5000 generaciones, parar tras 1000 sin mejora, semillas 1 a 3):
  139 rutas, 8,773.8 km, 42,979 USD (30.01 USD/t), frente a 37,117 USD con los
  valores anteriores (+15.8 %). El número de rutas por zona y día es el mismo; los
  camiones del jueves y el sábado pasan de 15 a 16 (sigue dentro de la flota).
- [x] Punto 3 (transferir resultados de Clarke & Wright): Hito 12.

### Hito 12. Interfaz para transferir resultados entre algoritmos — hecho

Punto 3 de la revisión del 21 de diciembre: los resultados de Clarke & Wright del
otro grupo como punto de partida de nuestro genético. Detalle en
[10_interfaz_resultados.md](10_interfaz_resultados.md). PR `hito-12-intercambio`.

- [x] Formato común (`src/intercambio.py`): un JSON por zona y día con las rutas como
  listas ordenadas de nodos del grafo común, más grupo, algoritmo, parámetros y
  resumen.
- [x] `main.py --inicial` acepta varios planes, traduce los nodos a nuestras paradas
  con el mapa de compactación y guarda el costo de cada plan en la generación 0.
- [x] `importar_resultados.py`: convierte la carpeta `Resultados_<fecha>` del script de
  C&W y, con `--comparar`, arma la tabla por zona y día.
- [x] `semana.py --inicial-de CARPETA`: cada zona y día arranca desde su plan.
- [x] El otro grupo corrió su script con los parámetros comunes sobre el mismo grafo
  (10,652 nodos): 149 rutas, 8,670.7 km, 44,476 USD por semana (C&W base: 175
  rutas, 51,367 USD). Nosotros: 139 rutas, 42,979 USD.
- [x] Pruebas: `tests/test_intercambio.py` (17); 298 verificaciones en total.
- [x] Semana corrida desde sus rutas (`resultados/cw_grupo`): 137 rutas, 8,214.4 km,
  **41,418.60 USD** (28.92 USD/t), −3.6 % frente a nuestro genético solo (42,979 USD)
  y −6.9 % frente a su resultado (44,476 USD). Camiones por día: 16, 16, 11, 14, 11, 14.
  Mejora en 14 de las 16 zonas y días.
- [x] `resultados/cw_grupo` pasa a ser el resultado final del proyecto
  (`verificar_operacion.py`, README y docs apuntan ahí).

### Hito 13. Búsqueda local entre rutas — para quien continúe

Decisión del 23 de diciembre de 2026: no se hace en esta etapa. Obligaría a repetir las
corridas finales a pocos días de la entrega, y no se pidió en la revisión.

Siguiente iteración. El genético mejora poco su punto de partida: arrancar desde el
C&W del otro grupo bajó la semana 3.6 % (Hito 12). Su mejora entre rutas les baja el
costo un 13 % (51,367 → 44,476 USD). La idea es llevar esa mejora a nuestro
genético, sobre las rutas que da el split.

- [ ] Leer su mejora en `Clarke_Wright` (vaciar rutas pequeñas, reubicar una parada
  en otra ruta, intercambiar paradas entre dos rutas) y anotar sus reglas de
  aceptación.
- [ ] Implementarla sobre nuestras rutas, con nuestro modelo de costo (2.175 USD/km
  + 171.95 USD por ruta, carga, 4 h de recolección y 6.8 h de turno). Respetar las
  descargas al relleno y el límite de flota por franja.
- [ ] Decidir dónde se aplica: al mejor individuo de cada generación, cada cierto
  número de generaciones, o solo al final. Medir el tiempo en el grafo real.
- [ ] Devolver las rutas mejoradas al cromosoma (gran tour), para que el genético
  siga desde ahí.
- [ ] Pruebas: la mejora nunca empeora el costo ni rompe la factibilidad.
- [ ] Comparar con `resultados/cw_grupo` (41,418.60 USD), con y sin sus planes como
  punto de partida.

También queda para después el mantenimiento por hora (ralentí y compactador): cambia
la función de costo de todos los grupos y requiere acordarlo con ellos.

### Hito 14. Grafo y paradas en el mapa — hecho

Pedido en una reunión anterior: ver en el mapa los nodos o puntos de recolección y
las aristas (calles) del grafo. Se agrega a la portada que ya existe, en el mapa de
la pestaña Mapa, como capas que se encienden. Así se ven junto a las zonas y a las
rutas del día. Detalle en [06_reportes.md](06_reportes.md), sección 4.1.

- [x] `src/mapa_grafo.py`: calles (doble sentido y un sentido), nodos por clase y
  paradas por zona como las arma `main.py`, con las esquinas fusionadas en cada una.
- [x] `grafo_mapa.js` junto a la portada; se carga al encender una capa y se rehace si
  cambia el grafo, el reparto o la fusión.
- [x] Portada: casillas Calles, Nodos, Paradas y Esquinas fusionadas, con conteos y
  leyenda. Cada parada muestra su zona, su basura y lo que fusiona.
- [x] Probado en el grafo común (convertido a coordenadas geográficas): 14,302
  tramos de calle, 10,652 nodos y 4,317 paradas.
- [x] Pruebas: `tests/test_mapa_grafo.py` (19); 317 verificaciones en total.

### Hito 15. Programa para el personal de la EMAC — hecho

Revisión del 21 de diciembre: el programa debe estar pensado para que lo use el personal
de la EMAC. Para el lunes 4 de enero se pidió un diccionario del usuario final, un
diccionario de expertos y especificar qué incluye el mantenimiento. Las notas de la
reunión agregan mejores nombres en la pestaña Escenario, ocultar el tiempo por parada y
dejar lo técnico en opciones avanzadas. **Los resultados finales no cambian**
(`resultados/cw_grupo`).

- [x] `src/diccionario.py`: única fuente de los textos. Genera la ayuda, la pestaña Ayuda,
  [11_diccionario_usuario.md](11_diccionario_usuario.md) y
  [12_diccionario_experto.md](12_diccionario_experto.md).
- [x] Mantenimiento: qué incluye, qué no y qué no se sabe. Se quitó «y llantas» de los
  nombres, porque la EMAC no tiene partida propia para ellas.
- [x] Vistas Usuario y Experto (`src/vista.py`): lo técnico se oculta, no se quita.
- [x] Pestaña Escenario: 12 datos básicos, Opciones avanzadas, detalle del cálculo y avance.
- [x] Los escenarios parten del plan actual, para que su costo se pueda comparar.
- [x] «Permanencia en el relleno (pesaje, espera y descarga)». Los 20 min no
  convencieron en la revisión, pero se aceptaron por ahora: falta medirlos en Pichacay.
- [x] `INICIAR.bat` e `iniciar.py`: abrir el programa sin escribir comandos.
- [x] Pruebas: `tests/test_diccionario.py` (18); 338 verificaciones en total.
- [x] Primera revisión en local (23 de diciembre): mapa, Resultados, Zonas, Ayuda y colores
  ([06_reportes.md](06_reportes.md), sección 4).
- [x] Documentos en LaTeX para la revisión (`informes/`): los dos diccionarios y qué
  incluye el mantenimiento.
- [x] Revisado en local con el grafo común y `resultados/cw_grupo`
  (`python -X utf8 iniciar.py --actualizar` rehace también las páginas de rutas).

### Hito 16. Informe final, presentación y entrega — pendiente

- [ ] Informe final (11 de enero de 2027; sin formato ni plantilla).
- [ ] Presentación final.
- [ ] Entrega a quien continúe: guía de instalación y uso, el grafo y
  `resultados/cw_grupo` (no están en el repositorio) y los pendientes.

### Después de esta etapa

Mejoras de calidad del algoritmo que no cambian el modelo: operadores, búsqueda
local, orden inicial y calibración ([08_pendientes.md](08_pendientes.md)).

## 4. Datos públicos de la EMAC

Página del servicio de recolección
(<https://emac.gob.ec/servicio-de-recoleccion-de-desechos-y-residuos-solidos/>):

| Dato | Valor |
|---|---|
| Frecuencias del área consolidada | Lunes-miércoles-viernes o martes-jueves-sábado |
| Centro Histórico | Lunes, miércoles y viernes, de 20:00 a 24:00 |
| Horarios del área consolidada | Según la zona: 08:00–12:00, 13:00–17:00, 15:00–19:00 o 20:00–24:00 |
| Recolección total | 475 t/día en el cantón (promedio 2023) |
| GPC urbana | 0.566 kg/hab/día (2023) |
| Flota | 43 unidades: 28 recolectores de carga posterior, 3 de carga posterior mecanizada, 8 de carga frontal, 2 volquetas y 2 de apoyo al reciclaje |
| Grandes generadores | Servicio aparte, de lunes a domingo |
| Lo que no publica | Rutas, capacidades de los vehículos, personal por camión (salvo carga mecanizada), qué zona tiene cada frecuencia u horario |

Estudios de velocidad que hay que revisar en el Hito 3:
- *Análisis de rutas de recolección de residuos sólidos domiciliarios en el cantón
  Cuenca* (2016, con la EMAC): velocidad de recolección de 2.93 a 5.13 km/h en
  cuatro sectores; promedio de 3.88 km/h.
- P. I. Orellana Capelo (2022), *Localización de una Estación de Transferencia de
  Residuos Sólidos para el cantón Cuenca*, Universidad de Cuenca. Usa GPS de la
  EMAC de julio de 2020 a junio de 2021, con 172 días y 3,984 reportes:
  - f1 (planta → sector, vacío): 13.88 km/h en promedio;
  - f3 (sector → planta, lleno): 20.36 km/h;
  - tabla 10, por zona.

## 5. Preguntas abiertas

| Pregunta | Dónde se resuelve |
|---|---|
| ¿Un camión hace uno o dos turnos de 4 h por día? ¿El límite de 28 es por turno o por día? | Resuelto: una ruta por turno, hasta 2 por camión al día y 28 por horario ([parametros.md](parametros.md), sección 3) |
| ¿Cómo se agrupan las parroquias en las dos frecuencias? | Resuelto: zonas oficiales de la EMAC ([propuesta_zonas.md](propuesta_zonas.md)) |
| ¿Qué límite tiene el Centro Histórico (qué parroquias o qué polígono)? | Resuelto: zona 4 del mapa de la EMAC |
| ¿Los 3.88 km/h incluyen las paradas? | Decisión D6 ([parametros.md](parametros.md)); la tesis de 2016 no se pudo leer completa |

## 6. Registro de avance

- **Hito 0:** decisiones D1–D5 tomadas.
- **Hito 1:** cerrado.
  - La demanda es solo el reparto equitativo: *B* = 204.6 t/día, con GPC 0.566.
  - Se quitaron los establecimientos (y `data/pois_osm.geojson`), la demanda y la
    compactación heredadas, la aptitud y la decodificación heredadas, la
    reparación heredada, `evaluar_plan.py` y la página de la demanda.
  - El reporte de rutas ahora acepta `--carto-key`.
  - Las pruebas se reescribieron sobre el grafo sintético; ninguna necesita el
    grafo común.
  - **Hallazgo:** la reparación **no es idempotente**. Una segunda pasada baja el
    costo 1.7–4.6 % en el grafo sintético. La documentación anterior decía lo
    contrario. Afecta a la caché de la élite (Hito 5) y abre una mejora posible
    ([08_pendientes.md](08_pendientes.md)).
  - **Línea base en el grafo común** (`main.py` con los valores por defecto:
    población 20, 50 generaciones, semilla 42; parámetros todavía sin revisar):
    - 7,908 esquinas → 4,255 paradas; 204.6 t;
    - 14 camiones, 2,865.0 km, 5,264.65 USD, 6.5 t de CO2, cobertura completa;
    - 9.7 min en total (5.8 min de población inicial).
    - Se repite el problema de orden: 5 de los 14 camiones hacen un solo viaje,
      con 140–200 km de recolección cada uno.
- **Hito 2:** cerrado.
  - Las reglas de tiempo y distancia están en `src/simulacion.py`.
  - Se quitaron cuatro simulaciones repetidas: dos en `metrics.py`, una en
    `exporters.py` y una en `reporte_rutas.py`.
  - Nueva prueba `tests/test_simulacion.py` (107 verificaciones en total).
  - Se corrigió un error heredado de `--export`: el área de recolección trataba las
    coordenadas en grados como si fueran metros.
  - No cambia ningún resultado: no hace falta volver a correr en local.
- **Hito 3:** código listo (PR `hito-3-codigo`); falta la corrida de comparación en local.
  - `docs/parametros.md` con todos los parámetros, fuentes y propuestas.
  - Hallazgos principales:
    - pliego de la EMAC: caja de 15.29 m³ y 0.595 t/m³ como mínimo, carga útil de
      10 t, cabina para 1 + 5, vehículo hasta 12 h al día con 8 h de recolección,
      unos 120 km al día;
    - en 2019 la flota urbana recorría 2,670 km al día.
  - Sin datos públicos: tiempo de descarga en Pichacay, rendimiento y salarios de la
    EMAC. Se usan referencias de manual o pisos legales.
- **Hito 4:** código listo (PR `hito-4-zonas`, sobre el del Hito 3).
  - Zonas de la EMAC en `main.py --zona`, `semana.py` para las 16 corridas y su
    resumen.
  - Falta correrlo en local con el grafo común.
- **Hito 4, primera corrida** (`semana.py`, población 20, 50 generaciones, semilla 42):

  | Indicador | Resultado | Referencia |
  |---|---|---|
  | Toneladas en la semana | 1,432.2 t | 7 × 204.6 = 1,432.2 t |
  | Rutas por día | 23–32 (159 en la semana) | — |
  | Camiones por día | 18–22 (máx. tarde + noche) | ≤ 28 |
  | Personal en el día más cargado | 32 rutas × 5 = 160 | 190 trabajadores de recolección |
  | km por camión y día | 84–110 | 95 (2019) a ~120 (pliego) |
  | Carga por ruta | 6.3–11.8 t | 12–12.5 t (lunes y martes) y 6–8 t (resto), según el chofer |
  | Costo de la semana | 44,448 USD (31.0 USD/t) | — |

  - Toneladas por zona frente a la tabla de referencia por área de
    `propuesta_zonas.md`: de −24 % (zona 7) a +16 % (zona 1). La diferencia viene de
    repartir *B<sub>p</sub>* por esquina y no por área.
  - En las zonas compactas la capacidad limita (≈ 11–12 t por ruta). En las zonas
    grandes y lejanas del relleno (3, 5 y 7) limita el tiempo: 6–9 t por ruta y
    70–86 km por ruta.
- **Hito 5, corridas finales** (`semana.py`, población 20, hasta 5000 generaciones,
  `--sin-mejora 1000`, mejor de las semillas 1, 2 y 3):

  | Indicador | Primera corrida (pob. 20, 50 gen.) | Final | Referencia |
  |---|---|---|---|
  | Rutas en la semana | 159 | 137 | — |
  | Rutas por día | 23–32 | 20–28 | — |
  | Camiones por día | 18–22 | 15–20 | ≤ 28 |
  | Personal en el día más cargado | 160 | 28 × 5 = 140 | 190 |
  | km en la semana | 11,350.8 | 8,755.9 (−23 %) | — |
  | km por camión y día | 84–110 | 76–96 | 95 (2019) a ~120 (pliego) |
  | Carga por ruta | — | 11.1–11.2 t (L y M); 10.0 t (resto) | 12–12.5 t (L y M) y 6–8 t (resto), según el chofer |
  | Costo de la semana | 44,448 USD | 36,754 USD (−17 %); 25.7 USD/t | — |

  - El costo se reparte en 36 % por km (13,195 USD) y 64 % de tripulación
    (23,557 USD).
  - Los días de menos basura, el modelo usa menos rutas y casi llenas (10 t). Según
    el chofer, la EMAC recorre los mismos sectores todos los días con 6–8 t. La
    diferencia sugiere un ahorro posible si las rutas se ajustan a la basura del día.
- **Portada en cuatro pestañas** (`src/pagina_semana.py`): Mapa (las 8 zonas a pantalla
  completa, con su ficha y el enlace a las rutas), Basura (fórmulas de la población a
  cada esquina, una parroquia paso a paso, las 15 parroquias y el aporte de cada
  parroquia a cada zona; con el grafo), Parámetros (cada valor con su cálculo
  o fuente) y Resultados (cada cifra de la semana abre cómo se calculó: costo =
  c<sub>km</sub> × km + c<sub>ruta</sub> × rutas, Σ zonas de primer día + 2 × otro día,
  camiones = máx(mañana, tarde + noche) por día y la cadena población → toneladas).
- **Hito 6, presentación** (23 de noviembre de 2026): se pidieron en vivo las horas
  totales de recorrido, los galones de diésel, el CO₂ y el CO (se calcularon con
  comandos; quedan como tarea en el Hito 7) y el reparto por zonas con habitantes.
  Observaciones del profesor: mejorar con Clarke & Wright y hacer el reparto por
  zonas (Hito 7).
- **Hito 7, corridas con el reparto por zona** (`resultados/zona`, población 20,
  hasta 5000 generaciones, `--sin-mejora 1000`, mejor de las semillas 1, 2 y 3):

  | Indicador | Por parroquia (`resultados/final`) | Por zona (D11) |
  |---|---|---|
  | Rutas en la semana | 137 | 138 |
  | Rutas por día | 20–28 | 19–29 |
  | Camiones por día | 15–20 | 15–21 (≤ 28) |
  | km en la semana | 8,755.9 | 8,836.1 (+0.9 %) |
  | Costo de la semana | 36,754 USD | 37,047 USD (+0.8 %); 25.9 USD/t |
  | Horas en ruta | — | 744.9 h (5.4 h por ruta); 402.1 h de recolección |
  | Diésel | — | 3,534 gal (10,826 USD) |
  | Emisiones | — | 36.09 t CO₂; 69.3 kg CO |

  - El total casi no cambia: la basura se mueve entre zonas (sube la 7, baja la 1),
    pero la ciudad es la misma.
  - Por encima de las rutas de un viaje quedan los días `otro` de las zonas 3 (7 de
    6), 5 (6 de 5) y 8 (5 de 3). Allí limitan las 4 h de recolección: la zona 8 usa
    las mismas 5 rutas y casi los mismos km los dos días, y su día `otro` sale 2 USD
    más caro que el primero, con menos basura. El algoritmo no encontró la solución
    del primer día, que también sirve para el otro. Es el punto de partida del
    trabajo con Clarke & Wright.
- **Hito 7, arranque en caliente del día `otro`** (`resultados/zona_cw`: días
  `primero` de `resultados/zona`, días `otro` repetidos; mismos parámetros):

  | Zona, día `otro` | Sin arranque (USD) | Con arranque (USD) | Diferencia |
  |---|---|---|---|
  | 1 | 1,051.45 | 1,055.00 | +3.55 |
  | 2 | 1,292.62 | 1,284.75 | −7.87 |
  | 3 | 1,960.01 | 1,957.57 | −2.44 (7 rutas) |
  | 4 | 777.87 | 783.55 | +5.68 |
  | 5 | 1,639.31 | 1,612.91 | −26.40 |
  | 6 | 1,670.19 | 1,640.06 | −30.13 |
  | 7 | 1,642.57 | 1,646.58 | +4.01 |
  | 8 | 1,322.94 | 1,318.68 | −4.26 (primer día: 1,320.90) |

  - Semana: 36,931.32 USD (−115.78; −0.3 %), 8,759.3 km, 138 rutas, 15–21
    camiones por día, 744.6 h en ruta, 3,503.7 gal, 35.77 t CO₂, 68.7 kg CO.
  - Mejoran 5 zonas y empeoran 3, por menos de 6 USD (< 0.7 %). Es la variación
    entre corridas: el arranque garantiza no superar el costo del primer día, no
    el de otra corrida del día `otro`.
  - Ningún día `otro` cuesta ya más que su primer día. La zona 3 sigue con 7 rutas:
    la ruta que podía sobrar no se quitó, y su piso por tiempo es aproximado.
  - Resultados finales del proyecto: `resultados/zona_cw` (un solo método: reparto
    por zona y arranque en caliente en todos los días `otro`).
- **Hito 10, revisión de la última reunión** (código listo; PR `hito-10-verificacion`):
  - Apuntes: C&W ya está integrado; horas, diésel, CO₂, CO y reparto por zona ya
    estaban hechos. Lo nuevo es el mantenimiento: el presupuesto de la EMAC da
    0.89–0.97 USD/km frente a 0.282 (con las mismas rutas, la semana subiría un
    14–16 %). Se propone a los grupos.
  - Resultados del otro grupo: mismos parámetros de costo; 12 rutas más, mismos km
    por ruta, toneladas por día distintas de la tabla común y un viaje por ruta.
  - Revisión del modelo: cuatro contradicciones (C1–C4 en el Hito 10). La
    verificación (`verificar_operacion.py`) mide C1–C3 con los resultados que ya hay.
- **Hito 10, un viaje por ruta (D12)** (PR `hito-10-un-viaje`): la verificación dio 1
  ruta de 96 con 2 viajes (zona 2, primer día). Se limita a un viaje en el split, la
  reparación y `simulacion.factible`; `main.py` guarda los viajes, la salida y el
  regreso de cada ruta. Falta repetir la zona 2 en local.
- **Hito 10, camiones con las horas** (PR `hito-10-camiones`): zona 2 repetida
  (semana: 139 rutas, 37,117 USD). Camiones por día = mínimo exacto con las horas
  de salida y regreso (emparejamiento, 30 min de holgura): 12–16 frente a 15–21 por
  turnos. La fórmula queda como respaldo y cota superior.
- **Hito 11, escenarios** (PR `hito-11-escenarios`, 14 de diciembre de 2026): pestaña
  Escenario en la portada servida, para correr la semana con otros parámetros. Los
  de `config.py` quedan como valores por defecto, y la basura no se edita. Código y
  pruebas listos (281 verificaciones); falta la prueba con el grafo común.
- **Hito 11, mantenimiento** (PR `hito-11-mantenimiento`, 18 de diciembre de 2026):
  mantenimiento 0.967 USD/km (EMAC 2024) y diésel 3.019 USD/gal (ARCH, diciembre);
  costo por km 2.175 USD/km. Con 0.97 la semana no cambia de rutas y sube un 16.3 %.
  Se corrige la fuente atribuida a ATRI. Propuesta aceptada por los grupos.
- **Hito 11, resultados finales** (`resultados/final_2175`, 19 de diciembre de 2026):
  139 rutas, 8,773.8 km, 42,979 USD (30.01 USD/t); camiones por día 16, 16, 12, 16,
  12, 16. Reemplazan a `resultados/zona_cw` como resultados finales del proyecto.
- **Hito 12, interfaz de resultados** (PR `hito-12-intercambio`, 19 de diciembre de
  2026): formato común de rutas; el C&W del otro grupo entra como individuo inicial.
  Arrancando desde sus rutas: 137 rutas, 8,214.4 km, 41,418.60 USD (−3.6 %).
  `resultados/cw_grupo` pasa a ser el resultado final del proyecto.
- **Hito 14, grafo en el mapa** (PR `hito-14-mapa-grafo`, 20 de diciembre de 2026):
  capas de calles, nodos y paradas en el mapa de la portada (`src/mapa_grafo.py`).
