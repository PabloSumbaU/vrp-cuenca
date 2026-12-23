# VRP Cuenca — rutas de recolección de basura en la zona urbana de Cuenca

Optimiza las rutas de los camiones recolectores en las 15 parroquias urbanas de
Cuenca con un **algoritmo genético** sobre la red vial real (OpenStreetMap).

Es un problema de ruteo de vehículos con capacidad (VRP), con estas condiciones:

- **Capacidad:** cada camión carga hasta 12 t. Cuando se llena, va al relleno de
  Pichacay a descargar y puede volver a la zona.
- **Jornada:** cada ruta es un turno de 8 h, con 6.8 h efectivas que incluyen el
  viaje final al relleno y el regreso al garaje. La recolección dura como máximo
  4 h, una ventana de la EMAC.
- **Flota:** hay como máximo 28 camiones.
- **Sentido de las calles:** el grafo es dirigido, así que ningún camión va contra
  el sentido de una vía.

El objetivo es el **costo de la operación en USD**: diésel y mantenimiento por km,
más la tripulación de cada camión usado. La solución debe atender todos los puntos
de la zona urbana.

La basura es la domiciliaria de la zona urbana: población del censo × generación
per cápita de la EMAC = 204.6 t/día. Se reparte por parroquia en partes iguales
entre sus esquinas.

Los parámetros de `src/config.py` son los valores por defecto. Para correr con
otros valores sin editar el código, hay escenarios: se arman en la pestaña
**Escenario** de la portada, abierta con `--servir`, o en un archivo JSON
([docs/09_escenarios.md](docs/09_escenarios.md)).

El modelo se está ajustando a la operación real (días, zonas y turnos), con
parámetros revisados y con fuente. El plan y su avance están en
[docs/PLAN.md](docs/PLAN.md).

## Flujo

```
src/recorte.py        red vial de OSM  ->  grafo de la zona urbana (se corre una vez)
       |
src/demanda.py        basura por esquina: población × GPC de cada parroquia, en partes iguales
       |
src/zonas.py          (con --zona) esquinas de una zona de la EMAC y días acumulados (3 o 2)
       |
src/compactacion.py   esquinas cercanas de la misma calle -> una parada; entrega dividida
       |
src/vrp_problem.py    distancias y caminos más cortos entre todos los puntos de interés
       |
main.py               población inicial -> bucle genético (reparar, split, costo, élite,
       |              cruce, mutación) -> mejor solución
       |
reportes              consola, JSON de la solución, reporte HTML con el mapa de rutas
       |
semana.py             las 16 corridas (8 zonas × 2 tipos de día) y el resumen semanal
       |              (--servir: la portada con la pestaña Escenario, que corre la semana
       |               con otros parámetros; src/escenario.py, src/servidor.py)
verificar_operacion.py revisa una semana ya corrida contra las reglas del modelo (Hito 10)
importar_resultados.py convierte las rutas de otro algoritmo (Clarke & Wright del otro
                      grupo) al formato común; semana.py --inicial-de las usa como
                      punto de partida del genético (Hito 12)
```

## Abrir el programa

En Windows, con todo instalado: doble clic en **`INICIAR.bat`**. Se abre en el navegador
el plan de la semana, en la vista **Usuario**. En otros sistemas:

```bash
python -X utf8 iniciar.py
```

Arriba a la derecha se cambia a la vista **Experto**, que agrega las fórmulas, los
parámetros con sus fuentes y el algoritmo. La carpeta de resultados (`cw_grupo`) debe
estar en `resultados/`; para calcular escenarios también hace falta el grafo. Las
palabras y los datos se explican en el
[diccionario del usuario](docs/11_diccionario_usuario.md) y en el
[diccionario del experto](docs/12_diccionario_experto.md).

## Instalación

Hace falta Python 3; está probado con 3.13.

```bash
pip install -r requirements.txt
```

Todos los comandos se corren desde la raíz del repositorio. En Windows conviene
agregar `-X utf8` para que la consola no falle con los acentos.

## Datos

| Archivo | Versionado | Qué es |
|---|---|---|
| `data/limite_urbano_oficial.json` | Sí | Límite de las 15 parroquias urbanas (GeoJSON, capa oficial del GAD Municipal) |
| `data/zonas_emac.geojson` | Sí | Las 8 zonas de recolección de la EMAC, con días y horario ([docs/propuesta_zonas.md](docs/propuesta_zonas.md)) |
| `data/grafo_urbano_cuenca.graphml` | No (pesado) | Red vial de la zona urbana, con cada nodo etiquetado. Se genera con `src/recorte.py` ([docs/01_grafo.md](docs/01_grafo.md)) |

Sin `data/grafo_urbano_cuenca.graphml`, `main.py` no corre. Para probar el
programa sin ese grafo, usa `python tests/humo_main_sintetico.py`. El programa no
necesita conexión a internet.

## Uso

```bash
python -X utf8 main.py                                   # corrida por defecto (población 20, 50 generaciones)
python -X utf8 main.py --population 60 --generations 2500 --export
python -X utf8 main.py --dias-acumulados 3               # cada visita recoge 3 días de basura
python -X utf8 main.py --zona 1 --dia primero            # zona 1 de la EMAC, lunes (3 días acumulados)

python -X utf8 semana.py --population 20 --generations 50 --seed 42   # las 16 corridas y el resumen
python -X utf8 semana.py --population 20 --generations 5000 --sin-mejora 1000 --semillas 1 2 3   # corridas finales
python -X utf8 semana.py ... --paralelo 4                               # 4 corridas a la vez (mismos resultados)
python -X utf8 semana.py --solo-resumen --seed 42                     # solo el resumen y la portada
python -X utf8 semana.py --solo-resumen --reportes --semillas 1 2 3 --carpeta resultados/final   # también las páginas de rutas
python -X utf8 semana.py --solo-resumen --semillas 1 2 3 --carpeta resultados/final --servir     # abrir con fondo de OpenStreetMap y la pestaña Escenario
python -X utf8 semana.py --parametros escenario.json --carpeta resultados/escenario ...           # la semana con otros parámetros (docs/09_escenarios.md)
python -X utf8 convergencia.py --zonas 1 3 --poblaciones 20 60 --generaciones 1000 --semillas 1 2 3
python -X utf8 verificar_operacion.py --carpeta resultados/cw_grupo --semillas 1 2 3   # viajes por ruta, camiones con las horas, mantenimiento
python -X utf8 importar_resultados.py "RUTA/Resultados_<fecha>" --salida resultados/cw_grupo/entrada   # rutas del C&W del otro grupo al formato común
python -X utf8 semana.py --inicial-de resultados/cw_grupo/entrada --carpeta resultados/cw_grupo ...      # la semana arrancando desde esas rutas (docs/10_interfaz_resultados.md)

python -X utf8 src/reporte_rutas.py --plan resultados/mejor_solucion_seed42.json --servir
```

### Argumentos de `main.py`

| Argumento | Por defecto | Qué hace |
|---|---|---|
| `--population`, `--generations` | 20, 50 | Tamaño de la población y número de generaciones (`CONFIG['POPULATION_SIZE']`, `CONFIG['GENERATIONS']`) |
| `--seed` | 42 | Semilla de `random` y `numpy`. Con los mismos datos de entrada, la misma semilla da el mismo resultado |
| `--fusion-m` | 80 | Distancia máxima (m) para unir dos esquinas de la misma calle en una parada. Con 0, cada esquina es un cliente |
| `--zona` | ninguna | Zona de la EMAC (1 a 8). Solo entran las esquinas de esa zona; el camión puede usar todas las calles. Sin `--zona`, la ciudad entera |
| `--dia` | `primero` | Con `--zona`: `primero` de la semana (lunes o martes, 3 días acumulados) u `otro` (2 días) |
| `--inicial` | ninguno | Uno o más planes de rutas de la misma zona: una corrida anterior (arranque en caliente; `semana.py` lo usa en el día `otro`) o las rutas de otro algoritmo en el formato común ([docs/10_interfaz_resultados.md](docs/10_interfaz_resultados.md)). Cada uno entra en la población inicial; sus nodos se traducen a nuestras paradas |
| `--reparto` | `zona` | Reparto de la basura: `zona` (habitantes de la zona por área, decisión D11) o `parroquia` (el anterior) ([docs/02_demanda.md](docs/02_demanda.md)) |
| `--dias-acumulados` | 3 o 2 con `--zona`; 1 sin ella | Días de basura que recoge cada visita ([docs/02_demanda.md](docs/02_demanda.md), sección 4) |
| `--reparar` | `si` | `no` apaga la reparación ("recoger al pasar"). Úsalo solo para experimentos |
| `--check-accesibilidad` | no | Verifica que cada cliente tenga ida y vuelta, y excluye los que no ([docs/01_grafo.md](docs/01_grafo.md)) |
| `--sin-mejora` | 0 | Parar si pasan tantas generaciones sin mejorar (0 = correr todas) |
| `--carpeta` | `resultados` | Carpeta del JSON y del reporte HTML de la corrida |
| `--export` | no | Al final, exporta mapas Folium, un GeoPackage y un JSON de las rutas |
| `--sin-reporte` | no | No genera el reporte HTML de resultados |
| `--parametros` | ninguno | Archivo JSON de un escenario: otros valores para los parámetros de `src/config.py` ([docs/09_escenarios.md](docs/09_escenarios.md)). `semana.py` acepta el mismo argumento y, si no se da, usa el `parametros.json` de la carpeta |

### Salidas

| Archivo | Cuándo se genera |
|---|---|
| `resultados/mejor_solucion_seed<N>.json` (o `zona<Z>_<dia>_seed<N>.json` con `--zona`) | Cada 50 generaciones y al final. Guarda la mejor solución, el desglose de costos, los argumentos, las toneladas y el historial por generación |
| `resultados/reporte_rutas_seed<N>.html` (o `reporte_rutas_zona<Z>_<dia>_seed<N>.html`) | Al final, salvo que se use `--sin-reporte` |
| `resultados/convergencia.md` | Con `convergencia.py`: costo por generación, mejora y variación entre semillas (corridas en `resultados/conv_p<P>_g<G>/`) |
| `resultados/semana_seed<N>.html` | Con `semana.py`: portada para presentar la semana (mapa de las 8 zonas, cifras por día y por zona, contraste con datos de la EMAC, el modelo en breve y enlaces a la página de rutas de cada zona y día). Con `--reportes` se regeneran esas páginas |
| `resultados/semana_seed<N>.md` y `.json` (o `semana_seeds1-2-3` con `--semillas`) | Con `semana.py`: rutas (y mínimo por capacidad), km, toneladas y costo por zona y por día, camiones por día y costo de la semana. Con varias semillas, la de menor costo de cada zona y día |
| `rutas_optimizadas.html`, `rutas_optimizadas.json`, `solucion_gis.gpkg` | Con `--export`, en el directorio de trabajo |
| `<carpeta>/grafo_mapa.js` | Con `semana.py`, si existe el grafo: calles, nodos y paradas para las capas del mapa de la portada ([docs/06_reportes.md](docs/06_reportes.md), sección 4.1) |
| `<carpeta>/escenarios/<nombre>/` | Con la pestaña Escenario (`semana.py --servir`): el `parametros.json` del escenario, el registro `escenario.log`, sus corridas, su resumen y su portada |

La carpeta `resultados/` no se versiona. Detalle en
[docs/06_reportes.md](docs/06_reportes.md).

## Pruebas

```bash
python -X utf8 tests/test_demanda.py           # y el resto de la tabla de docs/07_pruebas.md
python -X utf8 tests/humo_main_sintetico.py    # main.py completo sobre un grafo sintético
```

Hay 17 scripts de prueba que corren sin conexión y sin el grafo común, con
338 verificaciones en total. Cada script se ejecuta por separado y termina con
`TODO OK: n/n pruebas`. El detalle está en [docs/07_pruebas.md](docs/07_pruebas.md).

## Documentación

| Documento | Contenido |
|---|---|
| [docs/PLAN.md](docs/PLAN.md) | Plan de trabajo de la etapa actual, por hitos, con las decisiones tomadas |
| [docs/01_grafo.md](docs/01_grafo.md) | Grafo de la zona urbana: cómo se genera, atributos, cifras, accesibilidad |
| [docs/02_demanda.md](docs/02_demanda.md) | Demanda: total de basura (cálculo), reparto por zona y por parroquia, comparación con WorldPop, esquinas, días acumulados y fuentes |
| [docs/03_compactacion.md](docs/03_compactacion.md) | De esquinas a paradas del camión; entrega dividida; cobertura |
| [docs/04_algoritmo.md](docs/04_algoritmo.md) | Distancias, cromosoma, población inicial, reparación, split, operadores y bucle |
| [docs/05_costos.md](docs/05_costos.md) | Función de aptitud en USD: parámetros y fuentes |
| [docs/06_reportes.md](docs/06_reportes.md) | Consola, JSON de la solución, reporte HTML de rutas y exportación |
| [docs/07_pruebas.md](docs/07_pruebas.md) | Scripts de prueba y prueba de punta a punta |
| [docs/parametros.md](docs/parametros.md) | Cada parámetro del modelo con su valor, fuente y confianza, y las propuestas de cambio |
| [docs/propuesta_parametros_comunes.md](docs/propuesta_parametros_comunes.md) | Parámetros propuestos para todos los grupos, con valor y fuente |
| [docs/propuesta_zonas.md](docs/propuesta_zonas.md) | Zonas oficiales de la EMAC: dónde están, cómo usarlas y basura de referencia |
| [docs/08_pendientes.md](docs/08_pendientes.md) | Pendientes verificados en el código, datos por confirmar y deuda técnica |
| [docs/09_escenarios.md](docs/09_escenarios.md) | Escenarios: la pestaña Escenario de la portada, `--parametros`, qué se puede cambiar, cómo llega a cada proceso y la API del servidor local |
| [docs/10_interfaz_resultados.md](docs/10_interfaz_resultados.md) | Interfaz para transferir resultados entre algoritmos: formato común de rutas, traducción a nuestras paradas, uso con el C&W del otro grupo y comparación |
| [docs/11_diccionario_usuario.md](docs/11_diccionario_usuario.md) | Diccionario del usuario: los datos que puede cambiar, qué incluye el mantenimiento y las palabras de las pantallas |
| [docs/12_diccionario_experto.md](docs/12_diccionario_experto.md) | Diccionario del experto: todos los parámetros editables, con clave, límites, uso y fuente, las fórmulas y los términos del algoritmo |
| [informes/](informes/) | Versión larga, en LaTeX: `diccionario_usuario.tex` (cómo leer cada pantalla), `diccionario_experto.tex` (todas las fórmulas) y `mantenimiento_que_incluye.tex` |

## Estructura

```
vrp-cuenca/
├── INICIAR.bat                abre el programa con doble clic (Windows)
├── iniciar.py                 abre el plan en el navegador
├── main.py                    programa principal (una corrida)
├── semana.py                  las 16 corridas de la semana y su resumen
├── importar_resultados.py     rutas de otro algoritmo al formato común, y comparación
├── convergencia.py            experimento de convergencia del algoritmo genético
├── diagnostico_poblacion.py   habitantes por zona de cuatro maneras (con WorldPop; no cambia el modelo)
├── requirements.txt
├── data/                      límite urbano y zonas de la EMAC (el grafo es local)
├── src/
│   ├── config.py              todos los parámetros (CONFIG): los valores por defecto
│   ├── escenario.py           parámetros editables, sus límites y el archivo de escenario
│   ├── diccionario.py         textos de los dos diccionarios y de la ayuda
│   ├── vista.py               vistas Usuario y Experto de las páginas
│   ├── intercambio.py         formato común de rutas entre algoritmos y traducción a paradas
│   ├── recorte.py             genera el grafo de la zona urbana
│   ├── accesibilidad.py       verificación opcional de ida y vuelta
│   ├── parametros_demanda.py  población y GPC, con su fuente
│   ├── demanda.py             reparto de la basura entre las esquinas (por zona o por parroquia)
│   ├── zonas.py               zonas de la EMAC: zona de cada nodo, días acumulados
│   ├── semana.py              resumen semanal: camiones por día y costo
│   ├── pagina_semana.py       portada HTML de la semana
│   ├── convergencia.py        resumen del experimento de convergencia
│   ├── esquinas.py            calles y esquinas; qué esquina atiende a cada punto
│   ├── compactacion.py        fusión de esquinas, entrega dividida y cobertura
│   ├── vrp_problem.py         VRPSystem: matriz de distancias y caminos
│   ├── clarke_wright.py       Clarke & Wright en Python (referencia de validación)
│   ├── clarke_wright_numba.py Clarke & Wright compilado (el que usa main.py)
│   ├── operators_genetic.py   reparación, evaluación, población inicial, cruce, mutaciones
│   ├── reparacion_numba.py    reparación compilada (la que usa main.py)
│   ├── simulacion.py          reglas de tiempo y distancia; simulación de un camión
│   ├── split.py               partición óptima del cromosoma en camiones
│   ├── costos.py              aptitud en USD y emisiones
│   ├── metrics.py             reportes en consola
│   ├── exporters.py           mapas Folium, GeoPackage y JSON (--export)
│   ├── reporte_rutas.py       reporte HTML de una corrida
│   ├── pagina_semana.py       portada de la semana (mapa, pestañas y cifras)
│   ├── mapa_grafo.py          capas del grafo para el mapa de la portada (calles, nodos, paradas)
│   └── servidor.py            servidor local para abrir las páginas; clave de CARTO; corridas de la pestaña Escenario
├── tests/                     pruebas (scripts independientes)
├── docs/                      documentación técnica
└── informes/                  fuentes LaTeX (diccionarios de usuario y de expertos, mantenimiento)
```
