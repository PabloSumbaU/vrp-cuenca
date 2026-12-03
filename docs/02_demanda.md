# Modelo de demanda

`src/demanda.py` (`calcular_demanda`) calcula cuántos kg de basura recoge el camión
en cada esquina. Todos los datos de entrada, con su fuente, están en
`src/parametros_demanda.py`.

Hay dos repartos: **por zona** (sección 1.1), el que usan las corridas desde la
decisión D11, y **por parroquia** (sección 1), el anterior, que queda para comparar
(`main.py --reparto parroquia`). El total de basura es el mismo en los dos; cambia
cuánto le toca a cada zona.

## 1. Reparto por parroquia (anterior)

```
B   = P_u × GPC                 total de la zona urbana (kg/día)
B_p = P_p × GPC                 total de la parroquia p (kg/día)
B_A = B_p / Q_p × días          basura de cada esquina A de la parroquia p (kg por visita)
```

| Símbolo | Qué es | Valor |
|---|---|---|
| *P<sub>u</sub>* | Población urbana | 361,476 hab (sección 2) |
| *P<sub>p</sub>* | Población de la parroquia | *P<sub>u</sub>* repartida en proporción a densidad × área (sección 2) |
| GPC | Generación per cápita urbana | 0.566 kg/hab/día (EMAC, 2023) [3] |
| *Q<sub>p</sub>* | Número de esquinas de la parroquia | Sale del grafo (sección 3) |
| días | Días de basura acumulados que recoge cada visita | `--dias-acumulados`, 1 por defecto (sección 4) |

**Qué incluye y qué no:**
- Es solo **basura domiciliaria**.
- Los grandes generadores (mercados, centros educativos, centros comerciales,
  industrias) no entran: la EMAC los atiende con un servicio aparte, de lunes a
  domingo [3].
- Los establecimientos no se modelan por tipo: su basura queda dentro de la GPC
  urbana o en ese servicio aparte.

**Por qué en partes iguales.** Dentro de una parroquia no hay un dato público de
cuánta basura genera cada calle. Repartirla en partes iguales entre las esquinas no
agrega supuestos que no se puedan respaldar.

## 1.1 Reparto por zona (por defecto, decisión D11)

El ingeniero pidió calcular la basura primero por zona de la EMAC, que es la unidad
operativa de la recolección, y después repartirla entre las esquinas:

```
P_p,z = P_p × A(p ∩ z) / A(p ∩ zonas)    habitantes de la parroquia p en la zona z
P_z   = Σ_p P_p,z                        habitantes de la zona z
B_z   = P_z × GPC                        basura de la zona (kg/día)
B_A   = B_z / Q_z × días                 basura de cada esquina A de la zona z
```

| Símbolo | Qué es |
|---|---|
| *A*(p ∩ z) | Área de la parroquia p que cae en la zona z: polígonos oficiales de las parroquias (`data/limite_urbano_oficial.json`) y zonas de la EMAC (`data/zonas_emac.geojson`) |
| *A*(p ∩ zonas) | Área de la parroquia que tiene zona. El 6.4 % del límite urbano no tiene zona (cerros y parques); su gente se reparte entre las zonas de su parroquia, así que Σ *P<sub>z</sub>* = *P<sub>u</sub>* |
| *Q<sub>z</sub>* | Esquinas de la zona: las que caen en su polígono o, fuera de todos, en la más cercana (`src/zonas.py`) |

`demanda.poblacion_por_zona` calcula *P<sub>p,z</sub>* y *P<sub>z</sub>*. Por área se
obtiene exactamente la tabla de referencia de
[propuesta_zonas.md](propuesta_zonas.md), sección 4, que se compartió con los demás
grupos (lo comprueba `tests/test_zonas.py`):

| Zona | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | Total |
|---|---|---|---|---|---|---|---|---|---|
| *P<sub>z</sub>* (hab) | 41,847 | 49,775 | 53,133 | 27,242 | 50,718 | 54,819 | 53,987 | 29,954 | 361,476 |
| *B<sub>z</sub>* (t/día) | 23.69 | 28.17 | 30.07 | 15.42 | 28.71 | 31.03 | 30.56 | 16.95 | 204.60 |

**Supuesto y límite.** Repartir por área supone que la densidad es uniforme dentro de
cada parroquia, también en las partes sin casas que sí tienen zona. Para medir cuánto
pesa, `diagnostico_poblacion.py` compara cuatro maneras de calcular los habitantes
por zona con el grafo común (diciembre de 2026):

| Zona | Por esquinas (anterior) | Por área (D11) | WorldPop + esquinas | WorldPop directo |
|---|---|---|---|---|
| 1 | 27.47 | 23.69 (−14 %) | 26.11 (−5 %) | 22.82 (−17 %) |
| 2 | 27.13 | 28.17 (+4 %) | 28.98 (+7 %) | 24.36 (−10 %) |
| 3 | 28.35 | 30.07 (+6 %) | 27.80 (−2 %) | 34.54 (+22 %) |
| 4 | 16.82 | 15.42 (−8 %) | 17.07 (+2 %) | 16.61 (−1 %) |
| 5 | 30.46 | 28.71 (−6 %) | 29.01 (−5 %) | 28.33 (−7 %) |
| 6 | 32.05 | 31.03 (−3 %) | 31.03 (−3 %) | 29.78 (−7 %) |
| 7 | 23.13 | 30.56 (+32 %) | 25.96 (+12 %) | 25.20 (+9 %) |
| 8 | 19.19 | 16.95 (−12 %) | 18.64 (−3 %) | 22.97 (+20 %) |

t/día por zona; entre paréntesis, la diferencia con el reparto por esquinas.
- **WorldPop** 2022, 100 m, *constrained* (R2025A, CC BY 4.0) [4]: población del
  censo redistribuida en celdas con un modelo que usa las edificaciones. Dentro del
  límite urbano da 378,910 hab, un 4.8 % más que *P<sub>u</sub>*.
- "WorldPop + esquinas" asigna cada celda a la esquina más cercana de su parroquia
  y conserva *P<sub>p</sub>*. "WorldPop directo" suma las celdas de cada zona sin
  pasar por las parroquias.
- Frente a WorldPop + esquinas, el reparto por área sobrestima la zona 7 (+18 %) y
  subestima la 1 (−9 %); en las demás la diferencia es menor al 10 %.
- No se usa WorldPop en el modelo: es una estimación modelada, depende de un archivo
  externo y, esquina por esquina, deja al 38 % de las esquinas sin ninguna celda
  (celdas de 100 m contra esquinas cada 50–80 m).
- No hay población oficial por zona: la EMAC no la publica, y el INEC no publica la
  población 2022 por sector o manzana (solo la de 2010).

## 2. Total de basura: el cálculo

| Paso | Cálculo | Resultado | Fuente |
|---|---|---|---|
| Población del cantón | | 596,101 hab | INEC, censo 2022 [1] |
| Proporción urbana (15 parroquias urbanas) | | 60.64 % | *Cuenca Cómo Vamos 2025* [2] |
| Población urbana *P<sub>u</sub>* | 596,101 × 0.6064 | **361,476 hab** | |
| GPC urbana | | 0.566 kg/hab/día | EMAC, 2023 [3] |
| **Total *B*** | 361,476 × 0.566 | **204,595 kg/día = 204.6 t/día** | |

Si se redondea *B* a 200 t/día, la diferencia es de 2.3 %. Equivale a usar una GPC
de 0.553 kg/hab/día, o a 353,000 habitantes.

**Reparto entre parroquias** (`poblacion_por_parroquia`):
- *P<sub>p</sub>* = *P<sub>u</sub>* × (densidad<sub>p</sub> × área<sub>p</sub>) /
  Σ (densidad × área).
- La densidad (hab/ha) es la del Municipio, de 2024 [2]; el área se calcula de la
  capa oficial del límite urbano.
- La densidad solo fija la proporción, no la población absoluta.
- Como control, densidad × área suma 378,333 hab, un 4.7 % más que el censo. Es
  coherente con que las densidades son dos años posteriores al censo.

| Parroquia | *P<sub>p</sub>* (hab) | *B<sub>p</sub>* (t/día) | Parroquia | *P<sub>p</sub>* (hab) | *B<sub>p</sub>* (t/día) |
|---|---|---|---|---|---|
| Yanuncay | 67,915 | 38.44 | Hermano Miguel | 20,687 | 11.71 |
| San Sebastián | 49,612 | 28.08 | El Batán | 18,478 | 10.46 |
| Bellavista | 33,759 | 19.11 | Sucre | 15,226 | 8.62 |
| Machángara | 33,696 | 19.07 | Huayna Cápac | 14,929 | 8.45 |
| Totoracocha | 28,205 | 15.96 | Cañaribamba | 11,397 | 6.45 |
| El Vecino | 27,889 | 15.79 | San Blas | 8,444 | 4.78 |
| Monay | 21,500 | 12.17 | Gil Ramírez Dávalos | 5,238 | 2.96 |
| | | | El Sagrario | 4,501 | 2.55 |

**Contraste con la recolección total de la EMAC.**
- La EMAC recoge 475 t/día en todo el cantón [3]. Eso incluye la zona rural, los
  grandes generadores y el barrido.
- Las 204.6 t son solo la basura domiciliaria de la zona urbana, que es la que
  atienden las rutas que se modelan.

## 3. Esquinas (`src/esquinas.py`)

**Supuesto del modelo:** los vecinos sacan la basura a la esquina más cercana de su
calle, y el camión la recoge ahí. Así hay una parada por esquina, en lugar de una
por nodo de OSM.

`construir_red` clasifica cada nodo cliente según cuántos **vecinos distintos**
tiene en la red no dirigida (una calle de doble sentido cuenta una vez):

| Clase | Vecinos | ¿Recibe basura? |
|---|---|---|
| Esquina | 3 o más | Sí |
| Nodo de paso | 2 | No. OSM lo usa para dibujar una curva o para marcar un cambio de atributo de la vía |
| Fin de calle | 1 (el fondo de una calle sin salida) | No: lo atiende la esquina de entrada |

Una **calle** es la cadena de tramos entre dos nodos que no son de paso: esquinas,
fines de calle o nodos que no son clientes. Cada calle tiene sus **receptores**:

| Caso | Receptores |
|---|---|
| Calle entre dos esquinas | Sus dos esquinas |
| Calle con una sola esquina (callejón, o calle que termina en un nodo que no es cliente) | Esa esquina |
| Calle sin esquinas (p. ej., un callejón que cuelga de un nodo de tránsito) | Un punto propio: el fin de calle o, si no hay, el nodo más cercano a la mitad |
| Ciclo formado solo por nodos de paso (p. ej., una rotonda aislada) | Uno de sus nodos se toma como esquina |
| Calle sin nodos cliente (corredor al relleno) | Ninguno |

- Los receptores son las esquinas que cuentan en *Q<sub>p</sub>*.
- La basura nunca va a un nodo de tránsito, al garaje ni al relleno.
- `red['mapa_punto']` dice qué esquina atiende a cada nodo cliente (la más cercana a
  lo largo de su calle). `validar_cobertura` lo usa al final de cada corrida.

`construir_red` imprime cuántas esquinas, nodos de paso, fines de calle, puntos
propios y calles hay. Después, la fusión de esquinas cercanas reúne en una sola
parada las esquinas de la misma calle a ≤ 80 m ([03_compactacion.md](03_compactacion.md)).
En el grafo común quedan 4,255 paradas.

Con estos datos, cada esquina recibe entre ~17 y ~62 kg/día, según la parroquia.

## 4. Días acumulados

La EMAC recoge el área consolidada con dos frecuencias [3]: lunes, miércoles y
viernes, o martes, jueves y sábado. Cada visita recoge la basura acumulada desde la
anterior:

| Día de recolección | Días acumulados |
|---|---|
| Lunes (frecuencia L-M-V) o martes (frecuencia M-J-S) | 3: incluye el domingo |
| Los demás días | 2 |

Con `--zona Z --dia primero` (u `otro`), `main.py` toma solo las esquinas de la zona
*Z* de la EMAC y multiplica su basura por 3 (o 2). La zona de una esquina es la del
polígono que la contiene, o la más cercana si no cae en ninguno (`src/zonas.py`).
Con el reparto por zona, la zona decide cuánta basura recoge cada esquina y cuándo;
con el reparto por parroquia, solo cuándo ([propuesta_zonas.md](propuesta_zonas.md)). `--dias-acumulados` fija otro
valor a mano.

## 5. Validaciones

El programa se detiene si:
- algún cliente no tiene parroquia;
- alguna parroquia con población no tiene esquinas, o hay esquinas en una parroquia
  sin población;
- algún punto original queda asignado a una esquina sin basura;
- alguna demanda es ≤ 0;
- el total difiere más de 0.1 % de Σ *B<sub>p</sub>* × días;
- los días acumulados no son positivos;
- con el reparto por zona: falta el archivo de zonas, alguna parroquia no tiene
  ninguna parte dentro de una zona, alguna zona con habitantes no tiene esquinas o
  alguna esquina no tiene zona.

Al correr, imprime la población estimada y su diferencia con el censo, el total, y
la tabla *P<sub>p</sub>*, *B<sub>p</sub>*, *Q<sub>p</sub>*, *B<sub>A</sub>* por
parroquia (o *P<sub>z</sub>*, *B<sub>z</sub>*, *Q<sub>z</sub>*, *B<sub>A</sub>* por
zona).

## Fuentes

1. INEC (2022). Censo de Población y Vivienda. <https://www.censoecuador.gob.ec/>
2. Universidad del Azuay (2025). *Cuenca Cómo Vamos 2025*, eje 1 Demografía:
   60.64 % urbano; densidad por parroquia urbana (Dirección de Planificación
   Territorial del GAD Municipal, 2024).
3. EMAC EP. Servicio de recolección de desechos y residuos sólidos: GPC urbana de
   0.566 kg/hab/día (2023), 475 t/día en el cantón, frecuencias, horarios y
   servicio a grandes generadores.
   <https://emac.gob.ec/servicio-de-recoleccion-de-desechos-y-residuos-solidos/>
4. WorldPop (2025). *Global 2015–2030 R2025A*, Ecuador 2022, 100 m, constrained
   (`ecu_pop_2022_CN_100m_R2025A_v1.tif`), CC BY 4.0.
   <https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2022/ECU/v1/100m/constrained/>
