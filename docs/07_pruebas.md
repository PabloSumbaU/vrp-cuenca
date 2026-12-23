# Pruebas

Todo lo que está en `tests/` son scripts independientes, que se ejecutan uno por
uno desde la raíz del repositorio:

```bash
python -X utf8 tests/<script>.py
```

No hay un ejecutor común como pytest. Cada prueba termina con
`TODO OK: n/n pruebas` y devuelve un código distinto de 0 si algo falla. Ninguna
necesita conexión ni el grafo común.

## 1. Grafo sintético (`tests/grafo_sintetico.py`)

Es una cuadrícula de manzanas de ~130 m, construida dentro del límite urbano real,
con los mismos atributos que da OSMnx (`x`, `y`, `length`, `name`, `oneway`,
`tipo_nodo`, `parroquia`). Incluye:
- calles de un sentido;
- nodos de paso;
- una arista paralela;
- garaje y relleno;
- un nodo de tránsito con un callejón.

Tiene 4,851 nodos. Con la demanda por defecto quedan 3,822 esquinas y 204.6 t/día:
la población urbana es la misma que en el grafo común, porque usa el mismo límite.

## 2. Scripts de prueba

| Script | Verificaciones | Qué cubre |
|---|---|---|
| `test_demanda.py` | 24 | Clasificación de nodos y calles; esquina que atiende a cada punto; casos de borde; *B* = *P<sub>u</sub>* × GPC; *B<sub>p</sub>* por parroquia; partes iguales entre esquinas; días acumulados; igualdad con el reparto equitativo anterior escalado a la GPC nueva; fusión de esquinas |
| `test_compactacion.py` | 12 | Fusión de esquinas con búsqueda acotada igual a Dijkstra completo por par; variante de un sentido; entrega dividida; nodos virtuales; aristas paralelas; matriz de scipy igual a networkx; cobertura |
| `test_costos.py` | 12 | Parámetros de costo calculados a mano; aptitud igual a la fórmula exacta; km del recorrido completo; exceso de flota; precio del carbono; desglose; diésel, CO2 y CO |
| `test_reparacion.py` | 15 | La reparación devuelve una permutación, baja los eventos de deadheading y el costo, y reordena todo el cromosoma (un reloj por camión); élite y padres proporcionales; ninguna constante de negocio escrita en el código; la reparación compilada, el vecino más cercano, el cruce y las mutaciones con numpy dan lo mismo que sus versiones en Python; D12: con 1 y con 3 viajes por ruta, la reparación compilada = Python y respeta el límite |
| `test_split.py` | 15 | Factibilidad (jornada efectiva, ventana de recolección, capacidad, viajes por ruta), km y horas según `simulacion.simular_camion`; km y costo exactos; nunca peor que llenar el camión mientras quepa; óptimo frente a la fuerza bruta en instancias pequeñas, con 1 y con 3 viajes por ruta; D12: con un viaje no hay descargas intermedias, quitar viajes nunca abarata y `factible` rechaza una ruta de dos viajes |
| `test_cw_numba.py` | 7 | Clarke & Wright compilado da el mismo cromosoma que la versión en Python; reproducibilidad con la semilla |
| `test_simulacion.py` | 15 | Reglas de velocidad; tiempo de servicio; tiempo en el relleno; `simular_camion` igual a un simulador independiente (km, horas, horas de recolección, carga por viaje), también con otros parámetros; `metrics.py` y el JSON de `--export` salen de la simulación |
| `test_rendimiento.py` | 8 | Hito 9: el evaluador con posiciones y caché da la misma aptitud, cromosoma reparado y rutas; operadores sobre posiciones iguales a los anteriores (mismo hijo y mismo estado del generador); `_k_menores` igual a `argsort` estable; un bucle genético corto idéntico generación por generación; `semana.correr` en paralelo |
| `test_zonas.py` | 56 | Archivo de zonas; zona de cada nodo (polígono o la más cercana); reparto de esquinas entre zonas sin perder basura; días acumulados 3 y 2; `main.py --zona` (solo clientes de la zona, la fusión no cruza zonas, reconstrucción en `reporte_rutas`); camiones por día y costo semanal; con varias semillas, la de menor costo; rutas de un viaje; portada de la semana. Reparto por zona: habitantes por área iguales a la tabla común, partes iguales por esquina, mismo total, `--reparto`, reconstrucción de corridas viejas (por parroquia) y nuevas; horas, diésel, CO2, CO y habitantes en el resumen y la portada. Arranque en caliente: el individuo tiene todas las paradas, el día `otro` no cuesta más que el primero, semilla de menor costo. Portada: calendario, selector de día con las rutas, horario de un primer día; estadísticas por zona (semana, USD/t, costo = tripulación + diésel + mantenimiento); pestañas Basura, Resultados y Zonas; calendario de la semana, horario de los cuatro días distintos y llegadas al relleno |
| `test_convergencia.py` | 5 | Costo en cada corte de generaciones según el historial; última generación con mejora; promedio y rango entre semillas; tabla |
| `test_reporte_rutas.py` | 32 | Cifras por ruta de la página iguales a `metrics.py` (km por sección, horas, carga); codificación de la geometría; pestañas de la página; «Ruta» en vez de «Camión»; horario de cada ruta (tramos consecutivos, recolección desde el inicio del horario, hora pasada la medianoche); horas del día en Viajes; archivo `.rutas.json` (con los viajes y la salida y el regreso que usa la verificación); animación (el tiempo avanza y termina con la jornada, la carga se vacía en el relleno, estados en orden, codificación); reconstrucción desde el JSON |
| `test_verificacion.py` | 22 | Hito 10: rutas asignadas a camiones con las horas (casos a mano: cruces, holgura, hasta 2 rutas por camión, un caso donde asignar por orden de salida no da el mínimo); semana ficticia con horas conocidas: rutas de más de un viaje, camiones por día con la fórmula y con las horas, rutas que regresan después de medianoche, km de la semana y costo con otro mantenimiento; informe y aviso cuando faltan `.rutas.json` |
| `test_intercambio.py` | 17 | Hito 12: formato común de rutas (escribir y leer; corridas de `main.py` y secuencias del script de C&W); traducción de nodos a paradas (directos, traducidos, repetidos, ajenos y faltantes); conversión de una carpeta del script de C&W; `main.py --inicial` con dos planes sobre el grafo sintético (traducción completa, evaluación en la generación 0, el resultado no es peor que el mejor plan); tabla de comparación |
| `test_mapa_grafo.py` | 19 | Hito 14: capas del grafo del mapa sobre el grafo sintético. Calles sin repetir el sentido contrario (doble y un sentido); todos los nodos con su clase; las paradas iguales a las de `main.py` por zona, sin perder basura, esquinas ni nodos atendidos, y una línea por esquina fusionada; `grafo_mapa.js` con su clave, que se rehace si cambia el reparto; casillas de la portada |
| `test_escenario.py` | 47 | Hito 11: parámetros editables (defectos iguales a `config.py`, validación de tipos, enteros y límites en la unidad mostrada, cambios); el escenario llega a un proceso nuevo por `VRP_PARAMETROS` (y un archivo inexistente o con valores fuera de límites detiene el programa); el resumen nombra el escenario y avisa si alguna corrida se hizo con otros parámetros; `semana.py --solo-resumen` usa el `parametros.json` de la carpeta; pestaña Escenario de la portada (un campo por parámetro, con su valor por defecto); servidor con un proceso de prueba (validación, una corrida a la vez, estado, detener, escenarios anteriores, comando de `semana.py`); API HTTP (rechazo por origen, por `Host` y por tipo de contenido); `main.py --parametros` sobre el grafo sintético |
| `test_camiones.py` | 14 | Hito 10: rutas compatibles y rutas fuera del garaje a la vez; mínimo de camiones por emparejamiento igual a la fuerza bruta en 600 casos al azar y nunca menor que las rutas a la vez; en el resumen, horas del JSON de la corrida o del `.rutas.json`, fórmula por turnos con aviso si faltan, y efecto de la holgura |
| `test_diccionario.py` | 18 | Hito 15: cada parámetro tiene su entrada en los diccionarios y los documentos están al día; el diccionario del usuario no usa jerga; el mantenimiento suma lo de `config.py`; vistas Usuario y Experto; datos básicos, avanzados y ocultos; escenarios que parten del plan actual; avance; `iniciar.py` |

En total son 338 verificaciones; cada script tarda segundos o pocos minutos.

`test_demanda.py`, prueba 4, compara con `src/demanda.py` del commit `05d9cba`
leyéndolo con `git show`. En un clon superficial que no tenga ese commit, la prueba
se omite: `test_demanda.py` queda con una verificación menos, y el total también.

## 3. Prueba de punta a punta

```bash
python -X utf8 tests/humo_main_sintetico.py
python -X utf8 tests/humo_main_sintetico.py --dias-acumulados 3 --check-accesibilidad
python -X utf8 tests/humo_main_sintetico.py --zona 1 --dia primero
```

Corre `main.py` completo sobre el grafo sintético: demanda, compactación,
`VRPSystem`, población inicial, bucle, reportes, punto de control y reporte HTML.
- Acepta los mismos argumentos que `main.py`.
- Tarda menos de un minuto.
- La solución queda en `resultados/mejor_solucion_seed3.json`.

Conviene correrla después de cada cambio.
