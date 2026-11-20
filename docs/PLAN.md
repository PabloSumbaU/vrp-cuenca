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
| 3 | Parámetros con fuentes (`docs/parametros.md`) | Siguiente |
| 4 | Modelo de la operación real: zonas, días y turnos | Pendiente |
| 5 | Rendimiento (solo si hace falta) | Pendiente |
| 6 | Corridas, resultados y sensibilidad | Pendiente |
| 7 | Propuesta de parámetros y datos comunes | Pendiente |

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
- **D4. Zonas por parroquias.** La EMAC no publica qué barrios van en cada
  frecuencia. Se agrupan parroquias, y la agrupación se presenta como propuesta,
  probando alternativas.
- **D5. Turnos.** No se sabe si un camión hace uno o dos turnos de 4 h por día. Se
  busca en fuentes no oficiales (Hito 3); si no aparece, se modela como parámetro y
  se corren los dos casos.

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

### Hito 3. Parámetros con fuentes

Se revisa cada parámetro y se escribe `docs/parametros.md`: valor, unidad, fuente y
confianza.

| Parámetro | Hoy | Qué hay que resolver |
|---|---|---|
| Velocidad de recolección | 10 km/h (entre paradas a ≤ 250 m) | 3.8 km/h. El estudio de 2016 da 3.88 km/h de promedio en cuatro sectores. Hay que leer si ese promedio incluye las paradas: si las incluye, sumar tiempo de servicio aparte las cuenta dos veces |
| Velocidad garaje → zona | 50 km/h | ~13.9 km/h (f1, GPS de la EMAC, tesis de 2022). Varía mucho entre zonas |
| Velocidad zona → relleno | 40 km/h | ~20.4 km/h (f3). Hay que confirmar si el destino es el relleno o la planta |
| Velocidad relleno → garaje | 50 km/h | Sin dato todavía |
| Umbral de recolección | 250 m | Revisar si sigue teniendo sentido con las velocidades nuevas |
| Tiempo por parada | 10 s + 0.122 s/kg | Buscar fuente |
| Duración del turno | 8 h | Ventanas de 4 h de la EMAC; ¿uno o dos turnos por camión? |
| Tiempo de descarga en el relleno | No existe | Parámetro nuevo |
| Tiempos fijos (salida, lavado, inspección) | No existen | Parámetros nuevos; la EMAC lava la flota a diario en la planta |
| Capacidad | 12 t | 19.11 m³ × densidad compactada con fuente |
| Flota | 28 por día | 28 recolectores de carga posterior; ¿por turno o por día? |
| GPC | 0.566 (Hito 1) | Hecho |
| Costos (diésel, mantenimiento, salarios, rendimiento) | Con fuente parcial | Revisar con los cambios |
| Parámetros del algoritmo genético | Heredados | No son datos del problema; se documentan, pero no entran en la propuesta común |

### Hito 4. Modelo de la operación real

- **Zonas:**
  - las dos frecuencias, lunes-miércoles-viernes y martes-jueves-sábado, como
    grupos de parroquias balanceados por carga;
  - el Centro Histórico, lunes-miércoles-viernes de 20:00 a 24:00. Hay que definir
    su límite.
- **Basura por día:** cada visita recoge los días acumulados desde la anterior.
  Son 3 días el lunes y el martes (incluyen el domingo) y 2 días los demás.
- **Turnos:** ventanas de 4 h (08–12, 13–17, 15–19, 20–24), asignadas a las zonas.
- **Código:**
  - `main.py` corre una zona en un día y un turno;
  - un script corre la semana y suma los resultados;
  - una página nueva muestra las zonas, la demanda por día y las rutas.
- **Resultado:** camiones por día y por turno, comparados con los 28 disponibles.
  El lunes y el martes definen la flota necesaria.
- **Alternativas:** por lo menos dos agrupaciones de parroquias.

### Hito 5. Rendimiento (si hace falta)

Ahora habrá varias corridas por semana. Si son lentas: caché de la élite, vecino
más cercano vectorizado y vecinos precalculados ([08_pendientes.md](08_pendientes.md)).

### Hito 6. Corridas y resultados

- Corridas de la semana con cada agrupación de zonas.
- Sensibilidad a lo menos seguro: velocidad de recolección, capacidad, duración y
  número de turnos.
- Se registran las cifras de referencia en la documentación.

### Hito 7. Propuesta común

- `docs/propuesta_parametros_comunes.md`:
  - cada parámetro con su valor y su fuente;
  - el escenario (zonas, días, turnos);
  - la definición de "camión" y las métricas que reporta cada grupo.
- **Paquete de datos:** la demanda por esquina (CSV) y las zonas (GeoJSON), para
  que todos usen exactamente la misma basura.
- Se envía con los resultados del Hito 6.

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
| ¿Un camión hace uno o dos turnos de 4 h por día? ¿El límite de 28 es por turno o por día? | Hito 3; si no hay dato, se modelan los dos casos |
| ¿Cómo se agrupan las parroquias en las dos frecuencias? | Hito 4, con alternativas |
| ¿Qué límite tiene el Centro Histórico (qué parroquias o qué polígono)? | Hito 4; buscar la capa del GAD |
| ¿Los 3.88 km/h incluyen las paradas? | Hito 3 |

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
