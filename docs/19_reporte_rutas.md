# Reporte HTML de resultados (`src/reporte_rutas.py`)

Muestra en una página lo que antes solo salía en la consola: el recorrido de cada
camión en un mapa, el resumen de la solución, la tabla de viajes y una pestaña con
el modelo y el algoritmo genético (función de aptitud, variables, valores y fuentes).

Pruebas sin conexión: `python -X utf8 tests\test_reporte_rutas.py` (18 pruebas).

## 1. Cómo se genera

`main.py` lo escribe al terminar, junto al JSON de la mejor solución:

```powershell
python -X utf8 main.py --population 20 --generations 30
# -> resultados\mejor_solucion_seed42.json y resultados\reporte_rutas_seed42.html
```

`--sin-reporte` lo omite. Para una corrida ya guardada (por ejemplo, las del 6 de
noviembre), se reconstruye la instancia con los mismos argumentos que guardó
`main.py` y se dibuja ese plan, sin volver a optimizar:

```powershell
python -X utf8 src\reporte_rutas.py --plan resultados\mejor_solucion_seed42.json
python -X utf8 src\reporte_rutas.py --plan resultados\mejor_solucion_equitativo_seed42.json --servir
```

La reconstrucción calcula la demanda, la compactación y la matriz de distancias
(un par de minutos con el grafo común) y verifica que el plan tenga exactamente las
mismas paradas. Si no coinciden, avisa: hace falta el mismo
`data/pois_osm.geojson` y la misma `--fusion-m` de la corrida.

Para abrir un reporte ya generado sin volver a calcular: `--solo-servir`. Para tener
dos reportes abiertos a la vez (modelo y equitativo), cada uno con su puerto:

```powershell
python -X utf8 src\reporte_rutas.py --plan resultados\mejor_solucion_seed42.json --solo-servir
python -X utf8 src\reporte_rutas.py --plan resultados\mejor_solucion_equitativo_seed42.json --solo-servir --puerto 8001
```

`--servir` abre la página desde un servidor local (el fondo de OpenStreetMap no
carga desde un archivo suelto). La clave de CARTO se pega en el panel del mapa y
queda en el navegador, como en la página de la demanda.

## 2. Qué muestra

| Pestaña | Contenido |
|---|---|
| **Mapa de rutas** | Un color por camión (1 a 8 con línea continua, 9 a 16 con guiones, 17 a 24 con puntos), traslados al relleno en línea fina, paradas, garaje y relleno. Al elegir un camión: sus cifras, su jornada frente a las 8 h, la carga de cada viaje frente a las 12 t, y un botón que recorre su ruta en orden. Clic en una parada: su orden, su viaje, su basura y la hora de llegada. |
| **Resumen** | Costo, camiones, km, toneladas, viajes, jornada promedio y máxima, diésel, CO2, km improductivos y cobertura; desglose del costo con la fórmula; km por sección; jornada de cada camión; carga de cada viaje; tabla por camión; convergencia del algoritmo; parámetros de la corrida. |
| **Viajes** | El cuadro de viajes por camión de la consola (paradas, carga, km, diésel, costo y duración de cada viaje, y el regreso al garaje). |
| **Modelo y algoritmo** | El problema; datos de la instancia; función de aptitud con sus variables, valores reemplazados y fuente; costo por km; costo de tripulación; emisiones; tiempo y restricciones; demanda; cromosoma y split; población inicial; reparación; selección, cruce y mutación; ciclo; parámetros; supuestos por confirmar. Cada valor dice de dónde sale y qué tan confiable es. |
| **Fuentes** | Lista numerada, con enlace cuando existe. |

Los valores de la pestaña Modelo se leen de `src/config.py` y `src/costos.py` al
generar la página. Si los parámetros de costo cambiaron después de la corrida, el
Resumen avisa que el costo guardado no coincide.

## 3. Cómo se calcula

- **Simulación de cada camión** (`simular_camion`): mismas reglas que
  `metrics.calculate_detailed_route_metrics` (velocidad por tramo, umbral de
  250 m, 10 s + 0.122 s/kg por parada, viaje final al relleno y regreso al
  garaje). La prueba compara km totales, km por sección, horas y carga: coinciden
  hasta el redondeo de punto flotante.
- **Costo**: `costos.desglose(km, camiones)`, el mismo de la consola.
- **Geometría**: camino más corto de cada tramo (`VRPSystem.get_path`), con la forma
  de cada arista de OSM cuando el grafo la trae; se simplifica a ~1 m y se guarda
  como enteros con diferencias para que la página pese poco.
- **Convergencia**: `main.py` guarda ahora en el JSON la mejor aptitud de cada
  generación (`historial`). Las corridas guardadas antes de este cambio no lo
  tienen, y la página lo indica.

## 4. Cambios en `main.py`

- La demanda y la compactación pasaron a `preparar_instancia(args)`, que también
  usa el reporte para reconstruir una corrida.
- El JSON de resultados guarda además `generaciones`, `decodificacion`, `reparar`,
  `fusion_m`, `dias_acumulados`, `minutos` e `historial`.
- Al final se genera el reporte (`--sin-reporte` lo omite).

## 5. Pendiente

- Actualizar `FUEL_PRICE_PER_GALLON`: desde el 12 de noviembre de 2026 el diésel
  cuesta 3.063 USD/gal (Decreto 531; El Universo, 2026). Con ese precio, el costo
  por km baja de 0.974 a 0.963 USD/km. La página lo advierte en la sección de
  costo por km.
- Registrar aquí las cifras del reporte de la corrida final en el grafo común.
