# Estado del Proyecto — Optimización de Rutas VRP, Zona Urbana de Cuenca

## Estado al 11 de noviembre de 2026 (para retomar)

**Último avance: reporte HTML de resultados** (`docs/19_reporte_rutas.md`).
`main.py` escribe al terminar `resultados/reporte_rutas_seed<N>.html`: mapa con el
recorrido de cada camión, resumen de la solución (lo mismo que la consola), cuadro
de viajes y una pestaña con el modelo y el algoritmo genético (aptitud, variables,
valores y fuentes). Para una corrida ya guardada:
`python -X utf8 src\reporte_rutas.py --plan resultados\mejor_solucion_seed42.json`.
El JSON de resultados guarda ahora el historial por generación.

**Por hacer antes de las corridas finales:** actualizar `FUEL_PRICE_PER_GALLON` a
3.063 USD/gal (vigente del 12 de noviembre al 11 de diciembre de 2026).

## Estado al 5 de noviembre de 2026

**Último avance: demanda en las esquinas** (`docs/18_demanda_esquinas.md`), a pedido
del ingeniero para la entrega del 25 de noviembre:
- **Basura en las esquinas.** La basura de cada calle (cadena de tramos de OSM entre
  dos esquinas) se reparte 50 % y 50 % entre sus dos esquinas. Los callejones van a
  su esquina de entrada, y los establecimientos según su posición en la calle. Los
  nodos de paso de OSM (curvas, cambios de atributo) ya no reciben basura.
- **Grandes generadores excluidos**: mercados, universidades, escuelas, hospitales,
  centros comerciales y supermercados. Tienen servicio aparte de la EMAC.
- **Tasas con fuente** para restaurantes, hoteles, bares, panaderías y comercios:
  Puno 2013, con contraste de Segunda Jerusalén 2019 y Riobamba 2025. Total
  esperado: ~223 t/día, frente a 318.4.
- **Establecimientos fijados** en `data/pois_osm.geojson`.
- **Presentación**: `python -X utf8 src\presentacion.py --servir` genera un HTML con
  pestañas (un mapa central con todas las capas y una pestaña por paso del modelo),
  más capas GeoJSON para CARTO o QGIS.
- **Reparto equitativo** (propuesta del profesor): *B<sub>p</sub>* = *B* × *P<sub>p</sub>* /
  *P<sub>u</sub>* y *B<sub>p</sub>* / *Q<sub>p</sub>* por parroquia, en la página (selector y pestaña) y en `main.py --reparto equitativo`
  (`docs/18`, sección 5). Falta correr las rutas con las dos versiones en el grafo
  común y comparar costos.
- **Factibilidad del plan**: `src/evaluar_plan.py` evalúa un plan con otra demanda
  (viajes sobre 12 t, viajes extra, horas fuera de jornada; `docs/18`, sección 5.1).
  Falta correrlo en el grafo común.
- **Reproducibilidad**: con los mismos archivos (`grafo_urbano_cuenca.graphml`,
  `pois_osm.geojson`) y la misma `--seed`, dos corridas dan el mismo resultado
  (verificado el 6 de noviembre; `docs/18`, sección 7). Falta versionar
  `data/pois_osm.geojson`.
- **Pendiente**: correrlo en el grafo común y registrar las cifras reales
  (esquinas, clientes finales, t/día) en `docs/18`, secciones 1, 3 y 4.

El programa del 26 de octubre se reproduce con
`main.py --ubicacion puntos --no-domiciliaria heredada`.

## Estado al 25 de octubre de 2026

**Último avance (fase 2):** aptitud en costo (D.3) y partición óptima del
cromosoma (*split*, D.5) terminadas. En el grafo común (25 oct), la aptitud en costo
dio frente al programa del 16 de octubre **costo −43 %, km −49 %, 17 camiones en
vez de 26**. El split, corrido después, cambió poco el costo en el grafo común
(−0.24 %); lo que hoy limita la solución es el orden de los clientes (D.4): el
algoritmo genético mejora solo 0.9 % en 50 generaciones. Lo siguiente del plan es la simulación única
(Bloque I) y el rendimiento. **D.2 (solución inicial por sectores) queda en
pausa** hasta decidir el escenario o ver superposición de rutas en el grafo común
(`docs/TODO_MEJORAS.md`).

**Entregas del 19 y del 26 de octubre: cumplidas.** Se entregaron los cuatro
documentos (uno por punto y el integrado), con el pseudocódigo del algoritmo
corregido. La fuente del informe integrado es `informes/informe_19oct.tex`
(*Optimización de rutas de recolección de residuos en la zona urbana de Cuenca:
algoritmo genético*). Cubre:

| Punto del enunciado | Sección del informe |
|---|---|
| 1. Funcionamiento paso a paso (Clarke & Wright y algoritmo genético) | 2 |
| 2. Observar la ejecución y documentar los errores (13 hallazgos, H1–H13) | 3 |
| 3. Corregir y documentar el algoritmo corregido para que cualquier programador lo implemente | 4 (7 correcciones) y 5 (pseudocódigo: evaluación, reparación y bucle; tabla de parámetros) |

El borrador previo de los hallazgos, con más detalle de medición, es
`informes/informe2_observaciones.tex`. Las correcciones, con su evidencia, están en
`docs/CORRECCIONES_PUNTO3.md`.

**La demanda ya está corregida.** El programa usa por defecto el modelo por
población (`src/demanda.py`, detalle en `docs/13_demanda_poblacion.md`):
**318.4 t/día** (65 % domiciliaria, 25 % mercados), mínimo 0.14 kg por punto, sin
valores negativos. *(Desde el 5 de noviembre: esquinas, sin grandes generadores,
~223 t/día; ver arriba.)* El reparto heredado de 60 t (`src/pipeline_demanda.py`) solo se
usa con `main.py --demanda heredada`, para comparar con el programa anterior.

**Siguiente entrega: punto 4, 25 de noviembre.** Corresponde a la fase 2 (sección 6
del informe), en este orden:
1. **Aptitud en costo** (H4) — **hecho** (`src/costos.py`,
   `docs/16_aptitud_costo.md`): 0.974 USD/km (diésel + mantenimiento) + 179.03 USD
   por camión (tripulación); emisiones 2.269 kg CO2/km; el deadheading ya no se
   penaliza. Es la aptitud por defecto; `--aptitud heredada` reproduce la anterior.
   En el grafo común (25 oct): costo −42 %, km −48 % y 9 camiones menos frente a la
   aptitud heredada.
2. **Partición óptima del cromosoma** (*split*, H1 y H5) — **hecho** (`src/split.py`,
   `docs/17_split.md`): programación dinámica que elige dónde cortar las jornadas
   minimizando el costo; la reparación se mantiene para recoger al pasar. Es la
   decodificación por defecto; `--decodificacion heredada` conserva la anterior. En
   el grafo sintético: costo final 4–8 % menor y un tercio menos de tiempo por
   generación. En el grafo común (25 oct): −0.24 % de costo a igual número de
   generaciones, efecto pequeño (`docs/17_split.md`, sección 5b).
3. **Simulación única** del camión para evaluación y reportes (H12).
4. **Rendimiento** (H7–H9): caminos sin reconstruirlos en Python, vecinos
   precalculados, caché de la élite, vecino más cercano vectorizado; después,
   compilación de los operadores (numba o C++, objetivo ~diciembre).
5. **Comparación con el programa anterior con los mismos datos**: el informe la deja
   para esta etapa, porque la demanda pasó de 60 a 318 t y los resultados de las
   dos ejecuciones no son comparables (`main.py --demanda heredada`).

**Decisiones abiertas**: tasa de los mercados (supuesto más sensible, 25 % de la
demanda); capacidad real del camión (12 t heredado; 7.6–11.5 t estimado); si las 28
unidades trabajan uno o dos turnos; escenario (un día de toda la ciudad o por
frecuencias L-M-V / M-J-S con días acumulados); propuesta de demanda y compactación
comunes a todos los grupos.

El plan detallado está en `docs/TODO_MEJORAS.md`.

---

## 1. Objetivo

Adaptar un sistema heredado de optimización de rutas de recolección de basura
(algoritmo genético + red vial real, VRP) para que opere sobre **toda la zona
urbana de Cuenca**, en vez de la zona piloto reducida con la que trabajó el grupo
anterior. Meta final: que el método genético produzca resultados **realistas y de
buena calidad** para la ciudad completa, en un tiempo de cómputo razonable.

Nuestro grupo trabaja el algoritmo genético; otro grupo trabaja búsqueda tabú sobre
el mismo grafo.

## 2. Contexto heredado

El proyecto original (EMAC-VRP) resuelve un problema de ruteo de vehículos sobre la
red vial de Cuenca: dado un conjunto de clientes (puntos de generación de basura),
un garaje y el relleno sanitario Pichacay, busca minimizar la distancia recorrida
por una flota de camiones respetando capacidad, jornada laboral y sentido único de
las calles. Usa:
- Heurística **Clarke & Wright** (población inicial de élite).
- **Vecino más cercano** y aleatorios (resto de la población inicial).
- **Algoritmo genético** con reparación de cromosomas (`repair_chromosome`),
  evaluación de aptitud con lógica multi-viaje (`evaluate_chromosome`), cruce
  geográfico (`greedy_subtour_crossover`) y dos mutaciones (intercambio cercano, 2-opt).

Se entregaron 9 archivos originales: `algoritmo_genético.py`, `clarke_wright.py`,
`config.py`, `exportar_area_delimitada.py`, `exporters.py`, `metrics.py`,
`operators_genetic.py`, `pipeline_compactación.py`, `vrp_problem.py`, más dos `.md`
de documentación (`explicacion_codigo.md`, `reporte_optimizacion.md`). Trabajaba
sobre una zona piloto de ~1,500 puntos delimitada por 7 calles; el script del
recorte nunca se compartió y se reconstruyó (`src/recorte.py`).

## 3. Datos de trabajo: el grafo común

Aceptado como grafo de todos los grupos en la reunión del 12 de octubre
(descripción: `docs/GRAFO_URBANO_CUENCA.md`).

| | Valor |
|---|---|
| Fuente | OpenStreetMap, recortado con la capa oficial `ide:limites_parroquias_urbanas` del GAD Municipal |
| Zona | 15 parroquias urbanas, 72.6 km² |
| Nodos / puntos de recolección | 10,652 / 10,586 |
| Clientes tras compactar | 4,511 (2,254 callejones, 3,821 fusiones en la misma calle) |
| Distancia garaje → relleno | 17.84 km |

El recorte conserva solo la componente fuertemente conexa (se descartaron 58 nodos
aislados), así que todo cliente tiene ida y vuelta por construcción y la
verificación de accesibilidad quedó fuera del flujo (`main.py --check-accesibilidad`).

## 4. Arquitectura del código corregido

```
vrp-cuenca/
├── data/
│   ├── grafo_urbano_cuenca.graphml   # grafo común (no versionado, pesado)
│   └── limite_urbano_oficial.json    # 15 parroquias urbanas (GeoJSON)
├── src/
│   ├── config.py                     # todos los parámetros (CONFIG)
│   ├── recorte.py                    # genera el grafo común (se corre una vez)
│   ├── accesibilidad.py              # chequeo opcional
│   ├── parametros_demanda.py         # datos del modelo de demanda, con fuente
│   ├── demanda.py                    # demanda por población (por defecto)
│   ├── pipeline_demanda.py           # reparto heredado (solo --demanda heredada)
│   ├── esquinas.py                   # calles y esquinas; reparto de la basura a las esquinas
│   ├── compactacion.py               # compactación v3, fusión de esquinas, entrega dividida, cobertura
│   ├── presentacion.py               # página HTML con mapas y capas GeoJSON para presentar
│   ├── reporte_rutas.py              # reporte HTML de una corrida: rutas, resumen y modelo
│   ├── evaluar_plan.py               # un plan ejecutado con otra demanda
│   ├── vrp_problem.py                # matrices de distancias y predecesores (scipy)
│   ├── clarke_wright.py              # original, referencia de validación
│   ├── clarke_wright_numba.py        # versión usada por main.py
│   ├── operators_genetic.py          # reparación, evaluación, cruce, mutaciones
│   ├── costos.py                     # aptitud en costo (USD) y emisiones
│   ├── split.py                      # partición óptima del cromosoma en camiones
│   ├── metrics.py                    # reportes en consola
│   └── exporters.py                  # mapas HTML, GeoPackage, JSON
├── tests/                            # pruebas y perfilados (34 de las correcciones, 21 de la aptitud en costo, 17 del split)
├── docs/                             # un .md por paso y por corrección
├── informes/                         # fuentes LaTeX de los informes
└── main.py                           # programa principal (argumentos de línea de comandos)
```

### Flujo de `main.py`

```
demanda.py            demanda por población (o pipeline_demanda.py con --demanda heredada)
      |
compactacion.py       compactar() + dividir_demandas_grandes()
      |
vrp_problem.py        VRPSystem: distancias y caminos entre puntos de interés
      |
clarke_wright_numba.py + operators_genetic.py + split.py + costos.py
                      población inicial + bucle evolutivo (reparar, cortar en
                      camiones con el split, evaluar el costo, élite, cruce,
                      mutación) + guardado cada 50 generaciones
      |
compactacion.py       validar_cobertura() de la mejor solución
      |
metrics.py / exporters.py   reportes; mapas y capas GIS con --export
```

Uso:

```powershell
python -X utf8 main.py --population 20 --generations 30            # prueba rápida
python -X utf8 main.py --population 60 --generations 2500 --export # corrida completa
python -X utf8 main.py --demanda heredada --aptitud heredada --decodificacion heredada   # programa anterior
python -X utf8 main.py --dias-acumulados 2                         # una visita recoge 2 días
python -X utf8 tests/humo_main_sintetico.py                        # todo el programa, sin grafo común ni red
```

## 5. Resultados

### Fase 2 en el grafo común (25 oct)

`main.py --population 20 --generations 30`, semilla 42, demanda por población. Las
corridas del 25 de octubre son de la versión de D.3 (sin el split):

| Corrida | Aptitud | Decodificación | Camiones | Viajes | Km | CO2 (t) | Costo (USD) |
|---|---|---|---|---|---|---|---|
| 16 oct (programa corregido, antes de la fase 2) | heredada | heredada | 26 | — | 6,452.7 | 14.6 | 10,939 |
| 25 oct, `--aptitud heredada` | heredada | heredada | 26 | 38 | 6,411.1 | 14.5 | 10,898 |
| **25 oct, aptitud en costo** | **costo** | **heredada** | **17** | **30** | **3,320.8** | **7.5** | **6,278** |

Con la aptitud en costo: **costo −43 %**, **km −49 %** y **9 camiones menos** que el
programa corregido del 16 de octubre, con cobertura completa. Con el split
(versión actual, 50 generaciones): 17 camiones, 3,295.96 km, **6,253.30 USD**,
7.48 t CO2. El split aporta poco en el grafo real (−0.24 % a igual generación).
Detalle e interpretación: `docs/16_aptitud_costo.md`, sección 5b. Queda un problema
de orden: 7 camiones de un solo viaje recorren 183 km por viaje, frente a 75 km de
los demás (D.4).

### Programa corregido (16 oct, con la demanda por población)

`main.py --population 20 --generations 30`, 4,511 clientes, capacidad 12 t:

| | Gen 0 | Gen 29 |
|---|---|---|
| Aptitud | 1,127,789 | 346,453 |
| Eventos de deadheading | ≈218 | 58 |
| Distancia (km) | ≈3,789 | 6,452.7 |
| Camiones | 18 | 26 (de 28) |

- 13.7 min en total; la preparación de datos bajó de 23.1 min a 0.3 min.
- Cobertura completa de los 10,586 puntos originales, flota dentro del límite.
- Las penalizaciones aún pesan ~84 % de la aptitud: para quitar ~160 eventos, el
  algoritmo agregó 8 camiones y ~2,660 km, y algunos camiones salen casi vacíos.
  Es el motivo de la aptitud en costo (fase 2).

Efecto de la reparación corregida sobre Clarke & Wright: eventos 4,932 → 341
(−93 %), 4,227.6 → 3,586.9 km (−15 %), 19 → 17 camiones
(`tests/test_reparacion_grafo_real.py`).

### Programa heredado (15 oct, diagnóstico del informe)

Población 20, 100 generaciones, semilla 42, meta heredada de 60 t: 43.5 min, de los
cuales 22.8 fueron compactación. La aptitud bajó 9 % mientras la distancia subió
8.5 % (3,247 → 3,524 km); el 99.86 % de la aptitud inicial era penalización; el
reporte final terminó con error de codificación.

### Mediciones preliminares (instancia anterior)

Los perfilados de rendimiento y la confirmación de H1 se midieron antes de adoptar el
límite oficial, con el polígono de OSM (4,799 clientes compactados) y la demanda de
60 t. Sirven como orden de magnitud; hay que repetirlos sobre la instancia final
antes de decidir qué acelerar.

| Medición | Documento |
|---|---|
| Clarke & Wright con numba: 4.7 s frente a ~5 min, cromosoma idéntico | `docs/010_numba_clarke_wright.md` |
| Perfilado del bucle: reparación + evaluación = 86–91 % de la generación; ~16 h con población 60 y 2,500 generaciones | `docs/011_perfilado_bucle.md` |
| Reparación heredada: solo actúa sobre el primer ~11 % del cromosoma (H1 del informe) | `docs/012_confirmacion_repair.md` |

## 6. Historial de documentos

| Documento | Contenido |
|---|---|
| `01_recorte.md` … `09_main.md` | Migración paso a paso del código heredado a la zona urbana |
| `010`, `011`, `012` | Aceleración de Clarke & Wright, perfilado del bucle y confirmación del defecto de la reparación |
| `13_demanda_poblacion.md` | Modelo de demanda por población (corrección 2 del informe) |
| `14_compactacion_v3.md` | Compactación acotada y entrega dividida (corrección 3) |
| `15_correcciones_ga_fase1.md` | Reparación por camión, flota, parámetros y robustez (correcciones 4–7) |
| `16_aptitud_costo.md` | Fase 2, D.3: aptitud en costo y emisiones |
| `17_split.md` | Fase 2, D.5: partición óptima del cromosoma |
| `18_demanda_esquinas.md` | Basura en las esquinas, tasas con fuente, grandes generadores excluidos, presentación |
| `CORRECCIONES_PUNTO3.md` | Índice de correcciones con su evidencia |
| `GUIA_DEL_CODIGO.md` | Cómo funciona el código corregido, con referencias a líneas |
| `GRAFO_URBANO_CUENCA.md` | Descripción del grafo común |
| `TODO_MEJORAS.md` | Plan de trabajo |
