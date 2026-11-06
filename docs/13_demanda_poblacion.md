# Paso 3 (v2) — Modelo de demanda por población (`src/demanda.py`)

> **Actualizado (noviembre 2026), `docs/18_demanda_esquinas.md`.** La población y
> la GPC (secciones 2.1 y 3) no cambian. Cambian tres cosas: la basura se ubica en
> las esquinas, los grandes generadores (mercados, universidades, escuelas,
> hospitales y similares) se excluyen porque tienen servicio aparte, y las tasas de
> los demás establecimientos tienen fuente (Puno 2013). Este documento describe la
> versión del 26 de octubre, que se reproduce con
> `main.py --ubicacion puntos --no-domiciliaria heredada`.

**Entregado** como corrección 2 del informe integrado (26 oct). Es el modelo que
usa el programa por defecto.

Corrige el hallazgo **H2** del informe de observaciones. El reparto heredado
(`src/pipeline_demanda.py`) se conserva sin cambios para poder reproducir el
programa anterior (`main.py --demanda heredada`).

## 1. Qué estaba mal en el reparto heredado

| Problema | Evidencia (grafo común, 10,586 puntos) |
|---|---|
| (a) La meta total (60 t) es un valor elegido a mano, no un dato de la ciudad. | `MAX_BASURA_SUBGRAFO = 60.0` |
| (b) Cada nodo pesa 1.0 sin importar cuánta gente vive cerca; un mercado pesa 7,208.96. | 22 mercados reciben el **81 %** de la basura; toda la zona residencial, ~5 %. |
| (c) El mínimo de 1 kg por nodo se compensa restando todo el exceso a un solo nodo. | Demanda mínima **−1,711.79 kg**; 9,293 nodos (88 %) en el mínimo. |

## 2. Modelo nuevo

```
demanda(nodo) = domiciliaria(nodo) × días_acumulados
              + no_domiciliaria_acumulable(nodo) × días_acumulados
              + grandes_generadores(nodo)
```

### 2.1 Domiciliaria

1. **Población urbana**: 596,101 hab (cantón, Censo 2022) × 60.64 % urbano =
   **361,476 hab**. El 60.64 % corresponde a las 15 parroquias urbanas, que son
   exactamente el límite del grafo común.
2. **Reparto entre parroquias**: proporcional a *densidad × área*. La densidad
   (hab/ha) es la del Municipio (2024); el área se calcula de la capa oficial.
   La densidad no se usa como población absoluta: solo como proporción.
   *Verificación cruzada*: densidad × área suma 378,333 hab, un 4.7 % más que el
   censo, coherente con que las densidades son de 2024 y el censo de 2022.
3. **Reparto dentro de la parroquia**: proporcional a la **longitud de calle que
   cubre cada nodo** (la mitad de cada tramo que llega a él; ida y vuelta se
   cuentan una vez). Justificación: la recolección se hace a lo largo de las
   calles, y a igual densidad, más calle significa más viviendas frente a ella.
4. **Generación per cápita**: **0.576 kg/hab/día** (EMAC, 2019-2022).

Resultado: **208.2 t/día** domiciliarias. Con 0.539 kg/hab/día (muestreo urbano
2018, Universidad del Azuay) serían 194.8 t/día: la elección de fuente cambia el
total en un 7 %.

### 2.2 No domiciliaria

Cada establecimiento de OpenStreetMap se clasifica por tipo y se asigna al
**nodo cliente** más cercano (nunca a un nodo de tránsito, al garaje ni al relleno).

| Tipo | Etiquetas de OSM | kg/día por establecimiento |
|---|---|---|
| Mercado grande | `amenity=marketplace`, polígono ≥ 2,000 m² | 7,208.96 |
| Mercado pequeño | `amenity=marketplace`, polígono menor o solo punto | 1,149.25 |
| Universidad | `amenity=university` | 111.19 |
| Escuela | `amenity=school`, `college` | 37.09 |
| Restaurante | `amenity=restaurant`, `cafe`, `fast_food` | 8.50 |
| Hotel | `tourism=hotel`, `hostel`, `guest_house` | 5.69 |
| Bar | `amenity=bar`, `pub` | 4.06 |
| Comercio | `shop=*` | 1.00 |

- **Las tasas son las heredadas** (`PESOS_RESIDUO`). Sus magnitudes son plausibles
  como kg/día por establecimiento, pero el código heredado no documenta su fuente:
  **es un supuesto a confirmar**. Por eso hay dos modos:
  - `tasas` (por defecto): las tasas se usan como kg/día. La diferencia con lo que
    recolecta la EMAC se reporta como **demanda no modelada**.
  - `residual`: el total no domiciliario se fija en lo que la EMAC recolecta menos
    lo domiciliario, y las tasas solo reparten ese total.
- **Mercados diferenciados**: antes todo mercado era "grande". Ahora se usa el área
  de su polígono en OSM. El umbral de 2,000 m² es un supuesto documentado
  (`AREA_MERCADO_GRANDE_M2`).
- **Etiquetas retiradas**: `building=apartments/retail/commercial`. Los edificios de
  vivienda ya están representados por la población, y contarlos otra vez duplicaría
  la demanda domiciliaria.
- **Etiquetas añadidas**: `university`, `college`, `guest_house`. El código
  heredado clasificaba universidades, pero nunca las descargaba.

**Descarga.** La unión de las 15 parroquias tiene 10,676 vértices, y Overpass
rechaza la consulta (HTTP 413). Se consulta con el límite ampliado 100 m y
simplificado (209 vértices), y luego se conservan solo los establecimientos cuyo
centroide cae dentro del límite real (+10 m, el mismo margen del recorte). El
resultado no depende de la simplificación. El código heredado consultaba con un
margen de ~220 m y asignaba también los establecimientos de fuera de la zona.

**Contraste con la EMAC.** La EMAC recolecta en promedio **475 t/día** en todo el
cantón. La parte rural se estima en 234,566 hab × 0.403 kg/hab/día = 94.5 t/día,
así que la parte urbana sería **~380.5 t/día**, de las cuales 208.2 son
domiciliarias y ~172 no domiciliarias. El programa imprime cuánto cubre el modo
`tasas` y cuánto queda sin modelar (barrido de calles, industria, grandes
generadores que no están en OSM).

### 2.3 Días acumulados y grandes generadores

La EMAC recoge el área consolidada con **dos frecuencias**: lunes-miércoles-viernes
o martes-jueves-sábado. Cada calle se visita 3 veces por semana, de modo que una
visita recoge **2 días** de basura (miércoles, viernes, jueves, sábado) o **3 días**
(lunes y martes, que incluyen el domingo).

- `main.py --dias-acumulados 1` (por defecto): un día de generación.
- `--dias-acumulados 2` o `3`: escenario de un día real de recolección. En ese
  caso se debe correr solo la mitad de la ciudad (una de las dos frecuencias); esa
  división queda para la sectorización.
- **Los grandes generadores no se acumulan**: la EMAC atiende mercados, centros
  comerciales, industrias y centros educativos todos los días, con un servicio
  aparte y contenedores en sus predios. Su demanda se suma una sola vez.

## 3. Resultado con el grafo común (16 oct)

`python src\demanda.py`, 10,586 puntos, un día de generación:

| Componente | t/día | % |
|---|---|---|
| Domiciliaria | 208.2 | 65 |
| Mercados grandes (9) | 64.9 | 20.4 |
| Mercados pequeños (13) | 14.9 | 4.7 |
| Restaurantes (1,552) | 13.2 | 4.1 |
| Escuelas (205) | 7.6 | 2.4 |
| Universidades (37) | 4.1 | 1.3 |
| Comercio (3,717) | 3.7 | 1.2 |
| Hoteles (246) y bares (80) | 1.7 | 0.5 |
| **Total modelado** | **318.4** | 100 |
| Recolección EMAC urbana estimada | 380.5 | |
| No modelado (barrido, industria, otros) | 62.1 | 16 % de lo recolectado |

- Población por parroquia: de 67,915 (Yanuncay) a 4,501 (El Sagrario).
- Demanda por punto: mínimo 0.14 kg (tramos de calle muy cortos), máximo
  8,421.5 kg (un punto con un mercado grande). Ningún punto supera la capacidad
  con un día de generación; tras compactar o con días acumulados puede ocurrir,
  y lo resuelve la entrega dividida.
- **Comparación con el reparto heredado**: los mercados pasan del 81 % al 25 % de la
  basura, y lo domiciliario del ~5 % al 65 %. La demanda mínima pasa de
  −1,711.79 kg a 0.14 kg.

**Supuesto más sensible: la tasa de los mercados.** Los 9 mercados grandes suman
65 t/día con la tasa heredada de 7.2 t por mercado. Como referencia, la EMAC llevó
a compostaje 5,800 t en 2020 de residuos orgánicos de mercados, parques y grandes
generadores juntos, unas 16 t/día (Rendición de Cuentas 2020). Es solo la fracción
orgánica que se compostó, no todo lo que generan los mercados, pero sugiere que la
tasa heredada podría sobrestimar. Conviene confirmarla con la EMAC. Las 37
universidades también parecen muchas (en OSM, varias facultades de un mismo campus
pueden estar etiquetadas por separado), aunque su efecto es pequeño (1.3 %).

## 4. Validaciones (el programa se detiene si fallan)

- Todo cliente tiene parroquia y longitud de calle > 0.
- **Ninguna demanda ≤ 0** (imposible por construcción, pero se comprueba).
- El total coincide con domiciliaria + no domiciliaria.
- Hay al menos un establecimiento clasificado.
- Se imprimen: población estimada y su diferencia con el censo, total por
  componente, toneladas y porcentaje por tipo de establecimiento, demanda mínima y
  máxima por nodo, y lo que queda sin modelar respecto a la EMAC.

Pruebas sin conexión: `python tests\test_demanda_compactacion_v3.py`. Las pruebas
de esta parte verifican la población × GPC por parroquia, la suma de tasas, la
clasificación de mercados, el descarte de establecimientos sin tipo, la longitud de
calle, los días acumulados y el modo residual.

## 5. Mercados y capacidad del camión

Los mercados se mantienen: son generadores reales y grandes. Un mercado grande
(7.2 t/día), o un punto compactado que reúna varios establecimientos, puede
acercarse o superar la capacidad de un camión. El código heredado no lo manejaba
(ver `docs/14_compactacion_v3.md`, sección "Entrega dividida").

## 6. Supuestos abiertos

| Supuesto | Valor actual | Cómo cerrarlo |
|---|---|---|
| Tasas por establecimiento (sobre todo mercados: 25 % del total) | Heredadas, sin fuente | Fuente del grupo anterior, estudio de caracterización o dato de la EMAC |
| Umbral mercado grande/pequeño | 2,000 m² | Revisar los mercados municipales en el mapa |
| GPC urbana | 0.576 (EMAC 2019-2022) | Confirmar si es urbana o cantonal |
| Capacidad del camión | 12 t | Ver doc 14 |

## Fuentes

- INEC, Censo de Población y Vivienda 2022 (cantón Cuenca: 596,101 hab).
- Universidad del Azuay, *Cuenca Cómo Vamos 2025 – Eje 1 Demografía*: 60.64 % urbano;
  densidad por parroquia urbana (Dirección de Planificación Territorial, 2024).
- EMAC EP, *Plan Estratégico 2024-2053*: generación per cápita 0.576 kg/hab/día.
- EMAC EP, Rendición de Cuentas 2020: 5,800.40 t compostadas (mercados, parques, grandes generadores).
- EMAC EP, página del servicio de recolección: 475 t/día, frecuencias, flota y
  servicio a grandes generadores.
- Fiallo, R. (2020). Generación per cápita y composición de residuos en Cuenca.
  Universidad del Azuay: 0.539 (urbana) y 0.403 (rural) kg/hab/día, muestreo 2018.
