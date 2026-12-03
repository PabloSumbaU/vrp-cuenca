# Zonas de recolección de la EMAC: hallazgo y cómo usarlas

La EMAC publica el mapa de sus zonas de recolección urbana. Cada zona tiene días y
horario fijos. Con él, la división de la ciudad por días y horarios deja de ser un
supuesto. Este documento explica dónde está el mapa, qué contiene y cómo se puede
usar; cada grupo lo aplica en su modelo.

## 1. Dónde está

| Qué | Dónde |
|---|---|
| Página | <https://emac.gob.ec/mapa-zonas-de-recoleccion/> |
| Mapa (Google My Maps) | `mid=1pEmUUwoPnYQ9kcz8_V5rmIn0O6iGpQI` |
| Descarga en KML | <https://www.google.com/maps/d/kml?mid=1pEmUUwoPnYQ9kcz8_V5rmIn0O6iGpQI&forcekml=1> |
| Ya convertido a GeoJSON | `zonas_emac.geojson`, adjunto (WGS84; campos `zona`, `dias` (LMV o MJS), `hora_inicio`, `hora_fin` y `frec`, el texto original). Las zonas 5 y 8 se solapan en 0.06 km²; ese pedazo se dejó en la zona 5 |

## 2. Qué contiene

| Zona | Días | Horario | Área total (km²) | Área dentro del límite urbano (km²) |
|---|---|---|---|---|
| 1 | L-M-V | 08–12 | 5.76 | 5.76 |
| 2 | L-M-V | 13–17 | 7.02 | 7.02 |
| 3 | L-M-V | 15–19 | 29.31 | 18.15 |
| 4 | L-M-V | 20–24 (Centro Histórico) | 3.93 | 3.93 |
| 5 | M-J-S | 08–12 | 11.71 | 8.03 |
| 6 | M-J-S | 13–17 | 13.66 | 9.64 |
| 7 | M-J-S | 15–19 | 21.21 | 8.80 |
| 8 | M-J-S | 20–24 | 5.86 | 5.86 |

**Diferencias con el límite urbano oficial:**
- Las zonas 3, 5, 6 y 7 se extienden fuera del límite urbano (Ricaurte, Baños y
  otras), 31.3 km² en total.
- 4.6 km² del límite urbano (6.4 %) no tienen zona: la mitad de Monay, el 15 % de
  Hermano Miguel y el 11 % de Bellavista. Parecen ser cerros y parques.

## 3. Cómo usarlo (sugerencia)

Estas reglas son para que los resultados de los grupos se puedan comparar.

| Paso | Sugerencia |
|---|---|
| Alcance | Recortar las zonas al límite urbano. La parte rural queda como alternativa |
| Zona de cada punto | Cada punto de recolección toma la zona del polígono que lo contiene; si no cae en ninguno, la más cercana |
| Cantidad de basura | No la da el mapa: sigue saliendo de población × GPC (propuesta de parámetros). El mapa solo dice cuándo se recoge |
| Días acumulados | 3 el primer día de la semana (lunes o martes), porque el domingo no se recoge; 2 los demás |
| Corridas | Un problema de rutas por zona y por tipo de día: 8 × 2 = 16. Solo cambian los clientes; el camión puede usar todas las calles de la ciudad, también para ir al relleno |
| Ruta | Una tripulación en un turno: recolección de 4 h como máximo, dentro del horario de la zona, y turno de 8 h |
| Límite | 28 rutas por horario |
| Camiones por día | El mayor entre las rutas de la mañana (08–12) y la suma de las rutas de 13–17, 15–19 y 20–24. Un camión hace un turno de mañana y uno de tarde o de noche, porque los turnos de tarde y de noche se cruzan. Debe ser ≤ 28 |
| Costo de la semana | Por zona: primer día + 2 × otro día. Se suman las 8 zonas |
| Qué reportar | Por zona y día tipo: rutas, km, t y costo. Por día: camiones. Por semana: costo total |

## 4. Referencia: basura por zona

Desde la decisión D11 nuestro modelo usa esta tabla: el ingeniero pidió calcular la
basura primero por zona y después repartirla en partes iguales entre las esquinas de
la zona. Si un grupo reparte la basura de cada parroquia entre sus esquinas, sus
toneladas por zona serán algo distintas: en nuestro modelo, de −24 % a +16 % por
zona, con el mismo total. Conviene usar los polígonos oficiales de las parroquias:
una envolvente convexa de los nodos solapa parroquias vecinas y cuenta dos veces el
área. Se calculó así:
- la basura de cada parroquia (población × 0.566 kg/hab/día; 204.6 t/día en la zona
  urbana) se reparte entre las zonas según el área de la parroquia que cae en cada
  una;
- solo cuenta la parte de la parroquia que tiene zona.

| Zona | Días | Horario | t/día | Primer día (×3) | Otros días (×2) |
|---|---|---|---|---|---|
| 1 | L-M-V | 08–12 | 23.69 | 71.1 | 47.4 |
| 2 | L-M-V | 13–17 | 28.17 | 84.5 | 56.3 |
| 3 | L-M-V | 15–19 | 30.07 | 90.2 | 60.1 |
| 4 | L-M-V | 20–24 | 15.42 | 46.3 | 30.8 |
| 5 | M-J-S | 08–12 | 28.71 | 86.1 | 57.4 |
| 6 | M-J-S | 13–17 | 31.03 | 93.1 | 62.1 |
| 7 | M-J-S | 15–19 | 30.56 | 91.7 | 61.1 |
| 8 | M-J-S | 20–24 | 16.95 | 50.9 | 33.9 |
| | | **Total** | **204.60** | | |

En la semana se recogen 1,432.2 t (7 × 204.6): 292.1 t el lunes, 321.7 t el martes,
194.7 t el miércoles y el viernes, y 214.5 t el jueves y el sábado.
