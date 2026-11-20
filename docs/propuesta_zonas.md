# Propuesta de zonas: días y horarios de recolección

Propuesta para que todos los grupos repartan la ciudad de la misma forma. Se usa con
[propuesta_parametros_comunes.md](propuesta_parametros_comunes.md).

## 1. Fuente: mapa oficial de la EMAC

La EMAC publica un mapa con **8 zonas de recolección** [1]. Cada zona tiene sus días y
su horario. El mapa se descargó como KML y está en el repositorio como
`data/zonas_emac.geojson` (WGS84, campos `zona` y `frec`).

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

**Diferencias entre el mapa y el límite urbano:**

| Diferencia | Valor | Regla propuesta |
|---|---|---|
| Partes de las zonas fuera del límite urbano (Ricaurte, Baños y otras) | 31.3 km², en las zonas 3, 5, 6 y 7 | Se recortan al límite urbano: la basura *B* y la red del modelo son solo urbanas |
| Partes del límite urbano sin zona | 4.6 km² (6.4 %). Sobre todo Monay (47 % de su área), Hermano Miguel (15 %) y Bellavista (11 %) | Se suponen sin viviendas (cerros, parques). La basura de la parroquia se reparte solo en su parte con zona. Una esquina que quede fuera de toda zona va a la zona más cercana |
| Solape entre las zonas 5 y 8 | 0.06 km² | Se asigna a la zona 5 |

## 2. Basura por zona

**Cálculo:**
1. La basura de cada parroquia es *B<sub>p</sub>* = población × 0.566 kg/hab/día
   (tabla en 2.6 de la propuesta de parámetros). Las 15 suman *B* = 204.6 t/día.
2. *B<sub>p</sub>* se reparte entre las zonas según el área de la parroquia que cae en
   cada una:
   *B<sub>p,z</sub>* = *B<sub>p</sub>* × área(*p* ∩ *z*) / área(*p* ∩ zonas).
3. La basura de la zona es la suma: *B<sub>z</sub>* = Σ<sub>p</sub> *B<sub>p,z</sub>*.
   Las 8 zonas suman 204.6 t/día.

Así, todos los grupos tienen las mismas toneladas por zona, aunque usen redes
distintas. Dentro de cada parte *p* ∩ *z*, cada grupo reparte *B<sub>p,z</sub>* entre
sus puntos de recolección; nosotros usamos partes iguales por esquina.

| Zona | Días | Horario | *B<sub>z</sub>* (t/día) | Primer día (×3) | Otros días (×2) | Parroquias (t/día) |
|---|---|---|---|---|---|---|
| 1 | L-M-V | 08–12 | 23.69 | 71.1 | 47.4 | Totoracocha 11.08, Canaribamba 6.45, Monay 4.33, Machángara 1.83 |
| 2 | L-M-V | 13–17 | 28.17 | 84.5 | 56.3 | El Vecino 12.70, Bellavista 7.46, Totoracocha 4.89, Hermano Miguel 3.12 |
| 3 | L-M-V | 15–19 | 30.07 | 90.2 | 60.1 | Machángara 17.24, Hermano Miguel 8.58, El Vecino 2.13, Bellavista 2.12 |
| 4 | L-M-V | 20–24 | 15.42 | 46.3 | 30.8 | San Blas 4.78, Gil Ramírez Dávalos 2.96, Bellavista 2.61, El Sagrario 2.55, San Sebastián 1.56, El Vecino 0.96 |
| 5 | M-J-S | 08–12 | 28.71 | 86.1 | 57.4 | Yanuncay 16.17, Monay 7.85, Huayna Cápac 3.61, El Batán 1.02 |
| 6 | M-J-S | 13–17 | 31.03 | 93.1 | 62.1 | San Sebastián 21.09, Bellavista 6.91, El Batán 3.02 |
| 7 | M-J-S | 15–19 | 30.56 | 91.7 | 61.1 | Yanuncay 22.27, San Sebastián 4.28, El Batán 4.01 |
| 8 | M-J-S | 20–24 | 16.95 | 50.9 | 33.9 | Sucre 8.56, Huayna Cápac 4.84, El Batán 2.41, San Sebastián 1.15 |
| | | **Total** | **204.60** | | | |

Primer día = lunes o martes: junta 3 días, porque el domingo no se recoge. Otros días:
2 días acumulados.

| Día | L | M | X | J | V | S | Semana |
|---|---|---|---|---|---|---|---|
| Zonas | 1–4 | 5–8 | 1–4 | 5–8 | 1–4 | 5–8 | |
| *B* de las zonas (t/día) | 97.35 | 107.25 | 97.35 | 107.25 | 97.35 | 107.25 | |
| t recogidas | 292.1 | 321.7 | 194.7 | 214.5 | 194.7 | 214.5 | 1,432.2 = 7 × 204.6 |

## 3. Cómo se corre y cómo se reporta

| Concepto | Regla |
|---|---|
| Problema de rutas | Uno por zona, con la parte urbana de la zona, el garaje y el relleno |
| Corridas | 8 zonas × 2 días tipo (×3 y ×2) = 16. Los otros dos días de la semana son iguales entre sí: se corre uno y se cuenta dos veces |
| Ruta | Una tripulación en un turno: recolección de 4 h como máximo, dentro del horario de la zona, y turno de 8 h |
| Límite por horario | 28 rutas |
| Turnos de personal | 06:00–14:30 (horario 08–12); 13:00–21:30 y 15:00–24:00 (horarios 13–17, 15–19 y 20–24) |
| Camiones por día | El mayor entre las rutas de la mañana y la suma de las rutas de 13–17, 15–19 y 20–24. Un camión hace un turno de mañana y uno de tarde o de noche; los turnos de tarde y de noche se cruzan. Debe ser ≤ 28 |
| Costo de la semana | Por zona: primer día + 2 × otro día. Se suman las 8 zonas |
| Qué reportar | Por zona y día tipo: rutas, km, t, horas y costo. Por día: camiones. Por semana: costo total |

## 4. Alternativas para comparar

| Alternativa | Cambio | Para qué |
|---|---|---|
| Incluir la parte rural de las zonas | Agregar la población de Ricaurte, Baños y las otras parroquias rurales dentro de las zonas 3, 5, 6 y 7 | Acercarse a la operación completa. Requiere la población rural de esas áreas y ampliar la red |
| Zonas por parroquias completas | Repartir las 15 parroquias entre LMV y MJS y entre horarios | Comparar con una división hecha solo con datos censales |

## Fuentes

1. EMAC EP, *Mapa zonas de recolección*, <https://emac.gob.ec/mapa-zonas-de-recoleccion/>
   (Google My Maps, `mid=1pEmUUwoPnYQ9kcz8_V5rmIn0O6iGpQI`).
