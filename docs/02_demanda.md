# Modelo de demanda

`src/demanda.py` (`calcular_demanda`) calcula cuántos kg de basura recoge el camión
en cada esquina. Todos los datos de entrada, con su fuente, están en
`src/parametros_demanda.py`.

## 1. Reparto equitativo por parroquia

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
La cantidad de basura sigue saliendo de la parroquia; la zona solo decide cuándo se
recoge ([propuesta_zonas.md](propuesta_zonas.md)). `--dias-acumulados` fija otro
valor a mano.

## 5. Validaciones

El programa se detiene si:
- algún cliente no tiene parroquia;
- alguna parroquia con población no tiene esquinas, o hay esquinas en una parroquia
  sin población;
- algún punto original queda asignado a una esquina sin basura;
- alguna demanda es ≤ 0;
- el total difiere más de 0.1 % de Σ *B<sub>p</sub>* × días;
- los días acumulados no son positivos.

Al correr, imprime la población estimada y su diferencia con el censo, el total, y
la tabla *P<sub>p</sub>*, *B<sub>p</sub>*, *Q<sub>p</sub>*, *B<sub>A</sub>* por
parroquia.

## Fuentes

1. INEC (2022). Censo de Población y Vivienda. <https://www.censoecuador.gob.ec/>
2. Universidad del Azuay (2025). *Cuenca Cómo Vamos 2025*, eje 1 Demografía:
   60.64 % urbano; densidad por parroquia urbana (Dirección de Planificación
   Territorial del GAD Municipal, 2024).
3. EMAC EP. Servicio de recolección de desechos y residuos sólidos: GPC urbana de
   0.566 kg/hab/día (2023), 475 t/día en el cantón, frecuencias, horarios y
   servicio a grandes generadores.
   <https://emac.gob.ec/servicio-de-recoleccion-de-desechos-y-residuos-solidos/>
