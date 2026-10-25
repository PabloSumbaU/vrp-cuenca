# Paso 3 — Distribución de demanda (`src/pipeline_demanda.py`)

> **Reemplazado (26 oct).** Este reparto heredado tenía los defectos del hallazgo H2
> del informe (meta arbitraria de 60 t, 81 % de la basura en 22 mercados, un nodo con
> −1,711.79 kg). El programa usa ahora el modelo por población (`src/demanda.py`,
> `docs/13_demanda_poblacion.md`, corrección 2 del informe). Este módulo se conserva
> solo para `main.py --demanda heredada`. Los pendientes de abajo quedaron resueltos
> en el modelo nuevo: dato real de la EMAC, mercados grandes y pequeños, y
> accesibilidad (garantizada por el recorte).

## Qué hace
Asigna a cada nodo-cliente una demanda de basura (kg/día), repartiendo
proporcionalmente una meta total (`CONFIG['MAX_BASURA_SUBGRAFO']`) según el tipo de
establecimiento (POI de OSM) más cercano a cada nodo. Es la migración de la "Celda 2"
del `pipeline_compactación.py` original.

## Entradas / Salidas
- **Entrada**: `data/grafo_zona_urbana.graphml` (salida del paso 1),
  `data/zona_urbana.geojson` (mismo polígono del paso 1), `CONFIG['MAX_BASURA_SUBGRAFO']`.
- **Salida**: el grafo con `demanda_kg` agregado a cada nodo-cliente, y un diccionario
  `nodo -> kg`.

## Diferencias respecto al original (y por qué)

### 1. Polígono real en vez de `convex_hull`
El original calculaba el área de búsqueda de POIs como el envolvente convexo de los
puntos cliente. Con la zona pequeña original esto era razonable (clientes agrupados en
una mancha compacta). Con la zona urbana completa, de forma cóncava (lóbulo oeste,
franja norte angosta, cola este), el convex hull rellena zonas rurales/cerros entre
esos brazos y pide a Overpass un área mucho mayor que la real — riesgo de que la
consulta falle o se corte silenciosamente, dejando todos los nodos con peso base 1.0
sin que se note. Se reemplazó por el polígono real de la zona urbana (el mismo
GeoJSON del paso 1), con un margen configurable (`MARGEN_BUSQUEDA_GRADOS`).

### 2. `nearest_nodes` vectorizado
El original llamaba `ox.distance.nearest_nodes()` una vez por cada POI (dentro del
`for`), reconstruyendo el índice espacial en cada llamada. Se reemplazó por una sola
llamada vectorizada con todos los POIs a la vez, mucho más eficiente al aumentar el
número de POIs (zona urbana completa = muchos más POIs que la zona piloto).

### 3. Ya no se necesita el `Transformer` UTM→WGS84
El original convertía coordenadas de UTM a WGS84 antes de armar el polígono de
búsqueda, porque el grafo vivía en UTM. En esta reestructuración, `recorte.py` (paso 1)
ya deja el grafo de zona en WGS84 desde el principio, así que ese paso de conversión
ya no es necesario aquí. El atributo `length` de las aristas (usado para distancias)
sigue en metros igual que antes — no depende del CRS de los nodos.

### 4. `mercado_pequeno` -- NO se corrigió, queda documentado
`PESOS_RESIDUO` define un peso para `mercado_pequeno` (1149.25), pero ninguna rama de
clasificación lo asigna: todo `amenity=marketplace` cae en `mercado_grande` (7208.96).
Esto es igual al original -- **no se cambió**, porque es una decisión de negocio, no
un bug de código. Con la zona piloto (pocos mercados) el impacto era bajo; con toda
la ciudad (más mercados de barrio pequeños) podría sobrestimar la demanda alrededor de
cada uno. Pendiente de decidir con el equipo si se diferencia por algún otro atributo
de OSM o se deja así conscientemente.

## Pendiente / decisiones abiertas
- **H4 del informe**: `total_basura_ton` sigue siendo un valor de configuración, no
  un dato medido. Reemplazar por la cifra real de la EMAC antes de resultados finales.
- La verificación de accesibilidad por cliente (Garaje↔Cliente↔Vertedero en ambos
  sentidos, presente en la Celda 1 del original) todavía no se migró a esta
  reestructuración. Hay que decidir si va en este paso o justo antes del paso 5
  (VRPSystem), ya que es ahí donde un nodo inalcanzable rompería el cálculo de
  distancias.
- Decisión de `mercado_pequeno` (punto 4 arriba).

## Checkpoint sugerido
Correr con un subconjunto chico de clientes primero (ver plan de pasos), confirmar que:
- `stats['total_basura_kg']` queda muy cerca de la meta configurada.
- La distribución de tipos de POI impresa en consola tiene sentido (no todo cae en
  "otros").
