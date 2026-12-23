# Reportes y herramientas de salida

## 1. Consola de `main.py`

1. **Preparación.** Por cada etapa (demanda, compactación, `VRPSystem`, población
   inicial) imprime su tiempo y sus cifras: población, basura total, tabla por
   parroquia (*P<sub>p</sub>*, *B<sub>p</sub>*, *Q<sub>p</sub>*, *B<sub>A</sub>*),
   esquinas, paradas y entrega dividida.
2. **Parámetros efectivos.** Élite, padres, probabilidad de mutación, composición
   de la población inicial, flota y capacidad; costo por km, costo por camión y
   emisiones por km.
3. **Progreso.** Cada 10 generaciones: aptitud, camiones, km, eventos de
   deadheading y tiempo transcurrido.
4. **Resultados finales:**
   - la cobertura (`COMPLETA` o cuántos puntos faltan) y si la solución excede la
     flota;
   - el **costo de la operación** (`costos.imprimir_desglose`);
   - `metrics.print_detailed_solution_analysis`: km de recolección frente a
     traslado, viajes al relleno, combustible, costos y jornada de cada camión;
   - `metrics.print_detailed_trips_table`: un cuadro con cada viaje de cada camión,
     titulado con la basura que la solución recolecta de verdad.

En PowerShell 5, para que un archivo redirigido con `>` conserve los acentos, hay
que ejecutar antes `[Console]::OutputEncoding = [Text.Encoding]::UTF8`. `main.py`
ya reconfigura su salida a UTF-8.

## 2. JSON de la solución

`resultados/mejor_solucion_seed<N>.json` se escribe cada 50
generaciones y al final. Contiene:

| Campo | Contenido |
|---|---|
| `generacion`, `fitness`, `camiones`, `rutas` | La mejor solución: cada ruta es una lista de IDs de nodo, en texto, con el relleno intercalado en las descargas |
| `desglose` | `costos.desglose()` de la mejor solución |
| `semilla`, `poblacion`, `generaciones`, `reparar`, `fusion_m`, `dias_acumulados`, `zona`, `dia`, `reparto` | Los argumentos de la corrida, para poder reconstruir la instancia. Un JSON sin `reparto` es anterior a D11 y se reconstruye por parroquia |
| `toneladas` | Basura de la instancia |
| `inicial` | Archivo del arranque en caliente (`--inicial`), o `null` |
| `horas` | `simulacion.resumen_horas()`: horas en ruta, de recolección y en el relleno (sumadas), la ruta más larga y `[horas, horas de recolección]` de cada ruta |
| `historial` | `[generación, mejor aptitud, camiones, km]` por generación |
| `minutos` | Tiempo transcurrido |

## 3. Reporte HTML de rutas (`src/reporte_rutas.py`)

`main.py` lo escribe al terminar, junto al JSON:
`resultados/reporte_rutas_seed<N>.html`. `--sin-reporte` lo omite.

Para una corrida guardada:

```bash
python -X utf8 src/reporte_rutas.py --plan resultados/mejor_solucion_seed42.json
python -X utf8 src/reporte_rutas.py --plan resultados/mejor_solucion_seed42.json --servir
python -X utf8 src/reporte_rutas.py --plan resultados/mejor_solucion_seed42.json --solo-servir
python -X utf8 src/reporte_rutas.py --plan resultados/mejor_solucion_seed7.json --solo-servir --puerto 8001
python -X utf8 src/reporte_rutas.py --plan resultados/mejor_solucion_seed42.json --solo-servir --carto-key CLAVE
```

**Opciones:**
- **`--plan`:** reconstruye la instancia con los argumentos guardados en el JSON
  (`reconstruir`, que usa `main.preparar_instancia`) y dibuja ese plan, sin volver a
  optimizar.
  - Tarda un par de minutos con el grafo común.
  - Verifica que el plan tenga exactamente las mismas paradas. Si no coinciden,
    avisa: hacen falta el mismo grafo y la misma `--fusion-m`.
  - Se reconstruye con la demanda del código actual. Un JSON guardado con un
    modelo de demanda anterior se dibuja con las cargas de hoy, no con las de esa
    corrida.
- **`--servir`:** abre la página desde un servidor local en `127.0.0.1`. El fondo de
  OpenStreetMap no carga desde un archivo suelto. Si el puerto está ocupado, prueba
  los siguientes.
- **`--solo-servir`:** abre un reporte ya generado sin volver a calcularlo.
- **`--puerto`:** permite abrir dos reportes a la vez, cada uno en su puerto.
- **`--salida`:** cambia el nombre del archivo HTML.
- **`--carto-key`:** guarda la clave de CARTO junto al reporte (sección 3.1).

| Pestaña | Contenido |
|---|---|
| **Mapa de rutas** | Un color por ruta (un camión con su tripulación en un turno), que cambia de trazo cada 8 rutas (continuo, guiones, puntos). Traslados al relleno, paradas, garaje y relleno. Al elegir una ruta: sus cifras, su jornada (de qué hora a qué hora), la carga y el horario de recolección de cada viaje, y la **animación con su horario**: el camión recorre las calles con el tiempo de la simulación, con reloj, estado (recolectando, hacia el relleno, descargando…), barra de carga (0 a 12 t), pausa y velocidad. Al hacer clic en una parada: su orden, viaje, basura y hora de llegada |
| **Resumen** | Costo, rutas, km, toneladas, viajes, jornada y recolección más largas, diésel, CO2 y CO, km improductivos y cobertura. Desglose del costo, km por sección, **horario de cada ruta** (traslado, recolección, relleno y regreso sobre la ventana de la zona), carga por viaje, detalle por ruta, convergencia y parámetros de la corrida (con el reparto y el arranque) |
| **Viajes** | Cada viaje con la hora de salida, la recolección (de qué hora a qué hora) y la hora de descarga en el relleno; el regreso, con la hora de llegada al garaje |
| **Modelo y algoritmo** | El problema, los datos de la instancia, la función de aptitud con sus variables y fuentes, el costo por km y de tripulación, las emisiones (CO2 y CO), los tiempos y restricciones, la demanda (según el reparto), la representación, la población inicial (con el arranque en caliente), los operadores, el ciclo (con la parada sin mejora), los parámetros y los supuestos por confirmar |
| **Fuentes** | Lista numerada, con enlaces |

**Cómo se calcula:**
- **Simulación de cada camión:** `simulacion.simular_camion`, la misma que usan la
  consola y el JSON de `--export` ([04_algoritmo.md](04_algoritmo.md), sección 1).
  `tests/test_reporte_rutas.py`
  comprueba que km, horas y carga coinciden.
- **Costo:** `costos.desglose()`.
- **Parámetros:** la pestaña Modelo lee `config.py` y `costos.py` al generar la
  página.
- **Geometría:** el camino más corto de cada tramo, con la forma de cada arista de
  OSM, simplificada a ~1 m y codificada en enteros con diferencias para que la
  página pese poco.
- **Horas del día:** la simulación mide el tiempo desde la salida del garaje. Para
  mostrar horas del día se supone que cada ruta llega a su primera parada al inicio
  del horario de la zona (`desfase_h`); el modelo solo exige que la recolección dure
  como mucho 4 h. Pasada la medianoche, la hora lleva "(+1)".
- **Archivo para la portada:** junto a cada página se escribe
  `reporte_rutas_….rutas.json` (`exportar_rutas`): las líneas de recolección de
  cada ruta (simplificadas a ~6 m), su hora de salida y de regreso, sus km por
  tipo, viajes, carga y costo, y su pista para la animación.
- **Pista de la animación** (`pista_ruta`): el recorrido por las calles con el
  tiempo de la simulación; cada tramo con su forma (recolección a ~6 m, traslados a
  ~20 m) y el tiempo repartido según la distancia; en cada parada y en el relleno
  el camión se queda el tiempo de servicio o de descarga. También los estados y la
  carga en el tiempo. Se codifica en enteros (1e-5 grados y segundos).

### 3.1 Fondos del mapa

- **Esri gris claro:** es el fondo por defecto y carga sin clave.
- **CARTO (Voyager y claro):**
  - Exige una clave gratuita para uso no comercial, que se obtiene en
    <https://carto.com/basemaps/apikey>.
  - La clave se puede pegar en el panel del mapa, donde queda guardada en ese
    navegador, o pasar con `--carto-key` o con la variable `CARTO_API_KEY`.
  - Con `--carto-key` se escribe `clave_carto.js` junto a la página. Está en
    `.gitignore`, pero quien reciba la carpeta podrá ver la clave
    (`src/servidor.py`).
- **OpenStreetMap:** no pide clave, pero solo carga desde el servidor local
  (`--servir`).

### 3.2 Corridas por zona

Con `--zona`, el título dice la zona, sus días, su horario y el tipo de día. La
pestaña «Modelo y algoritmo» explica las zonas y los días acumulados, y la tabla de
la instancia muestra las toneladas de esa visita (con 3 o 2 días acumulados), no
toneladas por día. El archivo se llama `reporte_rutas_zona<Z>_<dia>_seed<N>.html`.

### 3.3 Vistas Usuario y Experto (`src/vista.py`, Hito 15)

La portada y las páginas de rutas se abren en la vista **Usuario**, para el personal de
la EMAC. El botón de arriba a la derecha cambia a **Experto**. No se quitó contenido: lo
técnico lleva la clase `solo-experto` y la vista Usuario lo oculta. El navegador recuerda
la vista, y `?vista=experto` en la dirección la fija.

| Página | Solo en la vista Experto |
|---|---|
| Portada | Pestañas Basura y Parámetros; cálculo de cada cifra; fórmulas y variables de Zonas; «Rutas de un viaje»; nodos y esquinas fusionadas del mapa; diccionario del experto; contraste con datos de la EMAC |
| Rutas | Pestañas Modelo y algoritmo, y Fuentes; semilla, convergencia, parámetros de la corrida y eventos de deadheading |

## 4. Portada de la semana (`semana.py`, `src/pagina_semana.py`)

**Cambios del Hito 15** (la tabla de abajo describe el contenido completo):
- **Mapa.** El panel cambia de ancho al arrastrar su borde (o con las flechas; doble clic
  lo restablece) y se puede ocultar. Una zona se suelta con otro clic, con «Todas las
  zonas», con un clic fuera o con Esc. El color de las zonas sale siempre de
  `estiloZona`, según la zona, el día y las capas encendidas. Las explicaciones y las
  capas están plegadas.
- **Resultados.** «En qué se gasta», «La semana de un vistazo» (zonas × días, por
  toneladas, rutas, km o costo) y «Un día por dentro» (horario y número de camiones que
  llegan al relleno, para los cuatro días distintos). Las tablas están plegadas.
- **Zonas.** Una tarjeta por zona con su costo por tonelada frente al promedio.
- **Diseño.** Paleta pastel (azul `#5C85AD`, ámbar `#C89B63`, salvia `#5F8575`) sobre
  fondo `#F5F6F3`; Plus Jakarta Sans en títulos y cifras, Inter en el texto y JetBrains
  Mono en las claves. Los tres pasteles no llegan al contraste AA como texto: se usan
  de relleno, y los enlaces y botones llevan un tono más oscuro (`--domo-txt`,
  `--ocre-txt`, `#4C7061`). Los colores de los gráficos están en `COLOR` y
  `TONOS_CLAROS` (`src/pagina_semana.py`).
- **Cifras plegadas.** Quedan a la vista las principales; las demás se abren con «Ver
  cifras», «Más datos» u «Horas, diésel y emisiones».
- **Ayuda.** El usuario ve primero las palabras del programa. El experto tiene enlaces a
  las fuentes.

`semana.py` genera, junto al resumen en Markdown, `semana_seed<N>.html` (o
`semana_seeds1-2-3.html` con varias semillas). Es la página para presentar:

| Sección | Contenido |
|---|---|
| Cifras | Costo de la semana (y USD/t), rutas, camiones del día de más trabajo, km y toneladas |
| Zonas de recolección | Mapa de las 8 zonas de la EMAC recortadas al límite urbano, con garaje y relleno. Al hacer clic en una zona: días, horario, toneladas, rutas, km, costo y enlace a sus rutas |
| Rutas del día (mapa) | Selector de día (lunes a sábado): dibuja la recolección de todas las rutas de ese día sobre la ciudad, con el color de su zona, y **reproduce el día**: todas las rutas se mueven con un reloj común, dejan su estela, y se cuentan las rutas trabajando, las que descargan en Pichacay y las toneladas recogidas. Velocidad y barra para ir a cualquier hora. Debajo del reloj, una línea de tiempo con una fila por zona (tramo claro: de la primera salida al último regreso; oscuro: el horario de recolección; cursor en la hora actual; clic para saltar) y el estado de cada zona en palabras (aún no sale, en camino, recolectando, terminó). Explica por qué el día empieza antes de las 08:00 y a distinta hora cada día: cada ruta sale con el tiempo justo para llegar a su primera parada al inicio del horario. Usa los `.rutas.json` de las páginas de rutas; sin ellos, la portada indica cómo generarlos (`--reportes`) |
| Grafo de calles (mapa) | Cuatro casillas en el panel del mapa: **calles** (las aristas del grafo; en rojo las de un solo sentido), **nodos del grafo** (con un color por clase: esquina, fin de calle, punto intermedio, punto propio, tránsito, garaje y relleno), **paradas de recolección** (las que usa cada corrida, con su tamaño según la basura; al pasar el ratón: zona, kg por día, kg del primer día y de los otros, esquinas fusionadas y nodos atendidos) y **esquinas fusionadas** (una línea de cada esquina a su parada). Debajo, cuántos nodos, aristas y paradas hay, por zona y por clase. Los datos están en `grafo_mapa.js` (sección 4.1) |
| Basura | Primero las zonas: habitantes de cada zona divididos por parroquia (gráfico), las fórmulas, qué es cada variable con su valor y su fuente, y la tabla por zona. Al final, desplegable, el detalle por parroquia |
| Zonas | Estadísticas por zona en la semana: costo por tonelada dividido en tripulación, diésel y mantenimiento; km por tonelada divididos por tipo; tabla de indicadores (USD/t, km/t, t por ruta y por viaje, % recolectando, USD por habitante al mes, kg CO2/t), con sus fórmulas y variables |
| Por día | Camiones por día frente a la flota (gráfico), tabla de rutas, camiones, km, toneladas, horas, diésel, CO2, CO y costo, el **horario de un primer día** (por zona, de la primera salida al último regreso y la ventana de recolección) y las **llegadas al relleno por hora** de cada tipo de día |
| Por zona y tipo de día | Costo de la semana por zona (primer día y los otros dos, gráfico) y la tabla completa, plegada |
| Por zona y tipo de día | Toneladas, rutas, mínimo por capacidad, km, costo y enlace a la página de rutas de la semilla elegida |
| Contraste con datos de la EMAC | Toneladas, camiones, personal, km por camión y carga por ruta frente a las referencias |
| El modelo en breve | Resumen; la explicación completa está en la página de rutas |
| Escenario | Los parámetros de `src/config.py` como campos editables, con su valor por defecto. Con `--servir`, corre la semana con esos valores en `escenarios/<nombre>/` y enlaza su portada; sin servidor, descarga el `parametros.json` para `semana.py --parametros`. Detalle en [09_escenarios.md](09_escenarios.md) |

**Fondo del mapa.** Hay tres opciones:

| Fondo | Cómo se habilita |
|---|---|
| Gris claro (Esri) | Funciona siempre, también abriendo el archivo directamente |
| OpenStreetMap | Sin clave, pero OpenStreetMap no entrega su mapa a una página abierta como archivo suelto. Hay que abrirla desde un servidor local con `semana.py --servir` |
| CARTO Voyager | Requiere una clave de CARTO (`--carto-key`), que se guarda en `clave_carto.js` |

Sigue siendo una página HTML: `--servir` levanta un servidor en
`http://127.0.0.1:8000` con la carpeta de resultados. Desde ahí también se abren
las páginas de rutas, con los mismos fondos. Desde el Hito 11, ese servidor también
atiende la pestaña Escenario: guarda el escenario, lanza `semana.py` y muestra el
avance ([09_escenarios.md](09_escenarios.md), sección 5). Sin servidor, la pestaña
no puede correr.

```
python -X utf8 semana.py --solo-resumen --semillas 1 2 3 --carpeta resultados/final --servir
```

Las páginas de rutas enlazadas tienen que estar en la misma carpeta. `main.py` las
genera al terminar cada corrida, salvo con `--sin-reporte`. Para regenerarlas sin
volver a correr el algoritmo:

```
python -X utf8 semana.py --solo-resumen --reportes --semillas 1 2 3 --carpeta resultados/final
```

### 4.1 Capas del grafo en el mapa (`src/mapa_grafo.py`, Hito 14)

Si existe el grafo (`data/grafo_urbano_cuenca.graphml`), `semana.py` escribe
`grafo_mapa.js` junto a la portada, con las calles, los nodos y las paradas. La
portada lo carga solo al encender una capa, así que no se vuelve más pesada (el
archivo pesa unos 0.8 MB). Es un `.js` y no un `.json` para que funcione también al
abrir la portada sin `--servir`.

- **Calles:** cada tramo una vez, sin repetir el sentido contrario. En el grafo común
  son 23,048 aristas dirigidas y unos 14,300 tramos.
- **Nodos:** los 10,652 nodos, en la clase que les da `src/esquinas.construir_red`.
- **Paradas:** se arman como en `main.py` (`preparar_instancia`): basura de un día por
  esquina, filtro por zona y fusión de esquinas a ≤ 80 m de la misma calle. Como la
  fusión se hace dentro de cada zona, no une esquinas de zonas distintas. Por eso hay
  algunas paradas más que al compactar toda la ciudad junta: unas 4,320 frente a
  4,255 ([03_compactacion.md](03_compactacion.md)).
- El archivo guarda con qué grafo (tamaño y fecha), reparto y umbral de fusión se
  hizo. Si alguno cambia, `semana.py` lo vuelve a escribir; si no, lo reutiliza.
  Sin el grafo, la portada sale igual y el panel indica que faltan esas capas.

**Cifras nuevas (Hito 6).** El resumen (`.md` y `.json`) y la portada traen, por zona
y tipo de día, por día y por semana: habitantes de la zona (toneladas ÷ (GPC ×
días)), horas en ruta y de recolección, diésel, CO2 y CO. La pestaña Resultados
agrega las cifras "horas", "diésel" y "emisiones" con su cálculo, y la pestaña
Basura muestra el reparto de las corridas (por zona: *P<sub>p,z</sub>*,
*P<sub>z</sub>*, *B<sub>z</sub>*, *Q<sub>z</sub>*). Si las corridas mezclan repartos,
o alguna no guardó las horas, la portada lo avisa.

**Escenarios (Hito 11).** El resumen dice con qué parámetros se hizo: los de
`src/config.py`, o los que cambian en el escenario. Si alguna corrida de la carpeta
se hizo con otros parámetros, el `.md` y la portada lo avisan. La portada de un
escenario lo dice en el subtítulo y en la pestaña Parámetros.

## 5. Exportación (`--export`, `src/exporters.py`)

Escribe en el directorio de trabajo:

| Archivo | Función | Contenido |
|---|---|---|
| `rutas_optimizadas.html` | `export_routes_to_html` | Mapa Folium con animación temporal de los camiones |
| `rutas_optimizadas.json` | `export_routes_to_json` | Rutas y métricas por camión |
| `solucion_gis.gpkg` | `save_solution_to_gpkg`, `export_area_recoleccion`, `export_full_network` | Capas para QGIS: rutas (también una por camión), trayectoria en puntos, área de recolección (envolvente convexa con 50 m de margen) y red vial completa |

Es lenta con el grafo común, porque reproyecta el grafo completo. Si falla, el
error se imprime y la corrida termina igual.
