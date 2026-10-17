# Estado del Proyecto — Optimización de Rutas VRP, Zona Urbana de Cuenca

## Estado al 16 de octubre de 2026 (para retomar)

**Entrega del 19 de octubre** (enunciado del ingeniero): puntos 1, 2 y 3.
1. Funcionamiento paso a paso de Clarke & Wright y del algoritmo genético
   (nuestro grupo solo trabaja el genético; Tabú lo trabaja otro grupo).
2. Observar la ejecución y documentar errores: `informes/informe2_observaciones.tex`
   (13 hallazgos H1–H13). Listo, falta revisión del equipo.
3. Corregir y documentar el algoritmo corregido "de forma que cualquier
   programador pueda implementarlo en Python".

Se harán 4 documentos: uno por punto y uno integrado. **Aún no redactados** (el
equipo quiere revisarlos con calma).

**Código del punto 3: fase 1 terminada y validada en el grafo común.** Índice de
correcciones con evidencia: `docs/CORRECCIONES_PUNTO3.md`. Detalle:
`docs/13_demanda_poblacion.md`, `docs/14_compactacion_v3.md`,
`docs/15_correcciones_ga_fase1.md`. Pruebas sin conexión:
`tests/test_demanda_compactacion_v3.py` (24) y `tests/test_correcciones_ga.py` (10).
Versión anterior a las correcciones: commit `0da275f`.

**Material para los documentos**:
- Punto 1: `docs/GUIA_DEL_CODIGO.md` (describe `0da275f`; actualizar 3.3, 3.4, 4.4, 4.5).
- Punto 3: falta el pseudocódigo del algoritmo corregido completo.

**Decisiones abiertas**: tasa de los mercados (supuesto más sensible, 25 % de la
demanda); capacidad real del camión (12 t heredado; 7.6–11.5 t estimado);
28 camiones por día o por turno; escenario (un día de toda la ciudad o por
frecuencias L-M-V / M-J-S con días acumulados); propuesta de demanda y compactación
comunes a todos los grupos (presentar en la próxima reunión).

**Fase 2** (antes del punto 4, 25 nov): aptitud en costo y emisiones (H4, la más
importante: la corrida corregida agregó 8 camiones y ~2,660 km para quitar ~160
eventos), representación con partición óptima (*split*), simulación única (H12),
rendimiento (H7–H9).

---

*Última actualización: síntesis de la sesión de migración y primeras pruebas a escala real.*

---

## 1. Objetivo

Adaptar un sistema heredado de optimización de rutas de recolección de basura
(Algoritmo Genético + red vial real, VRP) para que opere sobre **toda la zona
urbana de Cuenca**, en vez de la zona piloto reducida con la que trabajó el grupo
anterior. Meta final: que el método genético produzca resultados **realistas y de
buena calidad** para la ciudad completa, en un tiempo de cómputo razonable.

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
  geográfico (`greedy_subtour_crossover`) y dos mutaciones (swap cercano, 2-opt).

Se entregaron 9 archivos originales: `algoritmo_genético.py`, `clarke_wright.py`,
`config.py`, `exportar_area_delimitada.py`, `exporters.py`, `metrics.py`,
`operators_genetic.py`, `pipeline_compactación.py`, `vrp_problem.py`, más dos `.md`
de documentación (`explicacion_codigo.md`, `reporte_optimizacion.md`).

El código original trabajaba con una **zona piloto pequeña** (delimitada por 7
calles, ~1,487 clientes antes de compactar). Nunca se compartió el script que
generó ese recorte -- se reconstruyó en esta sesión.

## 3. Revisión de código: hallazgos principales

Se hizo una revisión completa del código heredado (ver el informe LaTeX ya
entregado, `informe_vrp.pdf`/`.tex`, con hallazgos H1-H16). Los más relevantes para
el trabajo que sigue:

- **H3**: `VRPSystem` calculaba todo como efecto colateral de un `import` --
  dificulta pruebas. *(Resuelto en la migración: ahora recibe los datos como
  parámetros.)*
- **H5**: se importaba `ThreadPoolExecutor` pero nunca se usaba (verificación de
  accesibilidad en serie). *(Resuelto: paralelizado en `accesibilidad.py`.)*
- **H7 (el más crítico)**: la matriz de distancias/caminos se guardaba en
  diccionarios Python por cada par de nodos -- con miles de clientes, esto es
  inviable en tiempo y memoria. *(Resuelto: migrado a `scipy.sparse.csgraph.dijkstra`
  sobre arrays numpy.)*
- **H9 (aún vigente)**: `calculate_savings` (Clarke & Wright) es O(n²) en pares de
  clientes (~11.5 M de pares con 4,799 clientes). Es sospechosa de pesar mucho en la
  construcción de la población inicial, pero **está pendiente de confirmar con
  perfilado** (`tests/test_profile_inicializacion.py`): ese tramo también incluye el
  bucle de fusión de C&W, el Vecino Más Cercano (también O(n²)) y la generación 0.
- **H4**: la meta de basura diaria era un número elegido por consola, no un dato
  real -- **ya identificado el dato real a usar** (ver sección 6).
- **H10/H12**: duplicación de la simulación física de rutas entre
  `operators_genetic.py` y `metrics.py` -- documentado, no corregido (deuda técnica
  aceptada por ahora).

## 4. Arquitectura del proyecto migrado

```
proyecto-vrp-cuenca/
├── data/
│   ├── cuenca_graph.graphml          # grafo raw (toda la ciudad + un poco de Cañar)
│   ├── zona_urbana.geojson           # polígono de la zona urbana de trabajo
│   └── grafo_zona_urbana.graphml     # salida del paso 1 (recorte)
├── src/
│   ├── config.py
│   ├── recorte.py
│   ├── accesibilidad.py
│   ├── pipeline_demanda.py
│   ├── compactacion.py
│   ├── vrp_problem.py
│   ├── clarke_wright.py
│   ├── operators_genetic.py
│   ├── metrics.py
│   └── exporters.py
├── tests/                            # scripts de prueba chicos, no producción
├── docs/                             # un .md por paso, documentando cada migración
└── main.py                           # orquestador final (reemplaza algoritmo_genético.py)
```

### Flujo de datos (orden real de ejecución)

```
recorte.py (paso 1)
  cuenca_graph.graphml + zona_urbana.geojson -> grafo_zona_urbana.graphml
  (etiqueta cada nodo: cliente / transito / estacion / relleno)
        |
accesibilidad.py (paso 3.5)
  filtra clientes sin ruta bidireccional Garaje<->Cliente<->Relleno
        |
pipeline_demanda.py (paso 3)
  descarga POIs de OSM dentro del polígono real de zona urbana,
  reparte una meta de basura total proporcionalmente por tipo de establecimiento
        |
compactacion.py (paso 4)
  colapsa callejones sin salida + fusiona nodos cercanos en la misma calle (<80m)
        |
vrp_problem.py (paso 5)
  construye la matriz de distancias/caminos (scipy) entre clientes compactados,
  garage y relleno
        |
clarke_wright.py + operators_genetic.py (paso 6)
  población inicial + bucle evolutivo (reparación, fitness, cruce, mutación)
        |
metrics.py + exporters.py (paso 7)
  reportes de auditoría en consola, mapas HTML, capas GIS
        |
main.py (paso 8)
  orquesta todo lo anterior, con argumentos de línea de comandos
  en vez de la consola interactiva del original
```

### Decisiones de diseño clave tomadas en esta migración

1. **El límite urbano es la capa oficial de parroquias urbanas del GAD Cuenca**
   (WFS del GeoServer `ide.cuenca.gob.ec`, capa `ide:limites_parroquias_urbanas`).
   Reemplaza al polígono de OSM usado antes, que incluía zonas rurales como
   Molinopamba. El recorte conserva solo la componente fuertemente conexa, por lo
   que `accesibilidad.py` ya no es necesario en el flujo (queda como chequeo
   opcional: `main.py --check-accesibilidad`).
2. **El recorte conserva el grafo vial completo dentro del polígono + el corredor
   vial hacia Pichacay** (no solo los nodos-cliente), para que las rutas físicas
   reales sean correctas.
3. **`VRPSystem` usa `scipy`** en vez de diccionarios Python -- necesario para que
   la matriz de distancias sea viable con miles de clientes.
4. **La compactación es una migración fiel del código original**
   (`identificar_callejones`, `identificar_lados_calle`, filtro por nombre de
   calle), validada empíricamente contra el resultado documentado del grupo
   anterior (reprodujo 998 clientes sobre la zona piloto, contra los ~950-1,000
   esperados).
5. **`main.py` usa argumentos de línea de comandos**, no consola interactiva, para
   poder automatizar pruebas.

## 5. Resultados actuales (datos reales, ya corridos)

**Actualizado con el límite urbano oficial** (capa `ide:limites_parroquias_urbanas`
del GeoServer municipal, 15 parroquias, 72.6 km²). Las cifras del polígono de OSM
anterior quedan como referencia; **todo lo medido más abajo en esta sección
(perfilados, H17, primera corrida) se hizo con el polígono anterior**.

| Etapa | Polígono OSM (anterior) | Límite oficial (actual) |
|---|---|---|
| Nodos en el grafo raw | 18,875 | 18,875 |
| Nodos dentro del polígono | 11,496 | 10,645 |
| Descartados por quedar aislados tras el recorte | — | 58 |
| Clientes | 11,298 (tras excluir 197) | 10,586 (0 excluidos) |
| **Clientes tras compactación** | **4,799** | **4,511** |
| Distancia Garage -> Relleno | 17.84 km | 17.84 km |

Clientes por parroquia (antes de compactar): Yanuncay 2,042 · San Sebastián 1,393 ·
Machángara 1,263 · Bellavista 806 · Huayna Cápac 704 · Totoracocha 703 ·
Hermano Miguel 677 · Monay 663 · El Batán 648 · El Vecino 567 · Sucre 486 ·
Cañaribamba 318 · San Blas 192 · El Sagrario 71 · Gil Ramírez Dávalos 53.

**Primera corrida completa de prueba** (`main.py --population 20 --generations 30`,
NO representativa de la calidad final, solo valida que el pipeline corre de punta a
punta):
- 17 camiones, 3,920 km de flota, 60 ton recolectadas (con la meta provisional de
  60 ton/día -- ver sección 6), ~133 h acumuladas de turno.
- **Tiempo de la corrida: 67.5 minutos**, de los cuales **~64 minutos transcurrieron
  desde el inicio del programa hasta imprimir la generación 0**. Ese tramo incluye
  TODO el preprocesamiento (accesibilidad, demanda con descarga de POIs, compactación,
  matriz de VRPSystem) además de la población inicial; `main.py` ya cronometra cada
  etapa. Perfilado a n=1000 extrapolado a n=4799: C&W original ~5 min por llamada (x5),
  Vecino Más Cercano ~0.9 min por individuo; las 30 generaciones restantes tomaron
  ~3.5 min (~7 seg/generación). **El bucle de 2,500 generaciones (~14 h) pesa mucho
  más que la inicialización (decenas de minutos, una sola vez).**

### Perfilado del bucle a escala completa (n=4,799), ya medido
| Operador | s por llamada | % de la generación (pob. 20) |
|---|---|---|
| `repair_chromosome` | 0.182 | 49% |
| `evaluate_chromosome` | 0.154 | 42% |
| `greedy_subtour_crossover` | 0.045 | 6% |
| `mutate` / `smart_inversion_mutation` | 0.025 / 0.013 | 3% |

Estimado 7.36 s/gen vs 6.7 medido (cociente 1.10: desglose confiable). Proyección a
2,500 generaciones: **5.1 h con población 20, 16.2 h con población 60**. `repair` +
`evaluate` son el 91% (pob. 20) / 86% (pob. 60) del tiempo; acelerar solo esos dos
tiene un techo de x11.5 / x7.3 (ley de Amdahl). Detalle y plan en `TODO_MEJORAS.md`,
Bloque B.

### H17 — `repair_chromosome` solo repara el primer turno (CONFIRMADO)
`repair` nunca reinicia el reloj por camión (acumula 114.3 h en un cromosoma de 17
turnos) y solo inserta si el reloj acumulado es <= 8 h: repara únicamente el primer
~11% del cromosoma (379 inserciones, todas antes de la posición 546). Los 5,160 eventos
de deadheading del C&W reparado coinciden exactamente con los 5,160 rechazos por tiempo
de `repair`. Contrafactual con el reloj en 0 por camión: eventos -34% (5,160 -> 3,398),
fitness 25.8 M -> 17.0 M, distancia real ~3,303 -> ~3,152 km. **El 98.9% del residuo
(3,359 de 3,398 eventos) es "entre camiones"**: las rutas de camiones distintos se
solapan, un problema de asignación que apunta a la sectorización. El fitness sigue
siendo ~99.8% penalización. Detalle: `docs/11_confirmacion_repair.md` y
`TODO_MEJORAS.md`, Bloque D. Comportamiento heredado del original, no de la migración.

### Hallazgo de calidad de solución (no solo de velocidad)
En una prueba previa con 100 generaciones (población 40), el fitness bajó solo
~15% y la curva se iba aplanando. Diagnóstico: **~99.9% del fitness es penalización
de "deadheading"** (rutas que pasan de largo por clientes aún no visitados), no
distancia real (la distancia real fue de solo 3,302 km, razonable). Los operadores
de mutación/cruce actuales (`smart_inversion_mutation`, `mutate`,
`greedy_subtour_crossover`) **deciden solo por distancia física**, nunca por
reducción de deadheading -- la única función que ataca ese problema directamente es
`repair_chromosome`, y solo logra arreglarlo cuando capacidad/tiempo lo permiten en
una única pasada. Esto es un hallazgo algorítmico, no un bug de la migración (ver
`TODO_MEJORAS.md`).

## 6. Parámetros pendientes de volver realistas

- **Meta de basura diaria**: actualmente `CONFIG['MAX_BASURA_SUBGRAFO'] = 60.0`
  (heredado de la zona piloto, un valor elegido por consola). El dato real de
  Pichacay, según la página oficial, es **559.23 toneladas/día** gestionadas por la
  EMAC EP (corroborado por prensa independiente, que reporta cifras entre 570-575
  ton/día en 2025-2026, y una población servida de 628,740 habitantes). Hay que
  decidir si se usa tal cual o se ajusta (ver preguntas para el profesor).
- **Capacidad y número de camiones reales de la EMAC**: no se tiene el dato --
  actualmente `CONFIG['MAX_CAPACITY'] = 12.0` toneladas es heredado sin verificar
  contra la flota real.
- **El grafo vial final**: pendiente de acuerdo con el otro grupo de trabajo sobre
  cuál será el grafo definitivo de la zona urbana. No bloquea el trabajo de
  optimización en sí (la arquitectura ya está desacoplada: cualquier grafo
  compatible con el formato esperado por `recorte.py` puede sustituir al actual sin
  cambiar el resto del pipeline), pero sí puede cambiar las cifras finales de
  clientes/distancias.

## 7. Qué sigue

El trabajo de **migración** (heredar el proyecto piloto a la zona urbana completa)
está terminado y validado de punta a punta. El trabajo que sigue es de
**optimización y mejora real** -- ver `TODO_MEJORAS.md` para el detalle completo:
rendimiento (C++/numba), posible sectorización de la zona urbana, parámetros
realistas, y mejora algorítmica para atacar el deadheading.
