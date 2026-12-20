# Compactación: de esquinas a paradas del camión

`src/compactacion.py` hace tres cosas:
- agrupa en una sola **parada** (cliente) las esquinas que el camión atiende juntas;
- parte las paradas con más basura que la capacidad del camión;
- al final de la corrida, comprueba que la solución cubra todos los puntos.

`main.py` lo aplica en `preparar_instancia`, después de calcular la demanda.

## 1. Fusión de esquinas (`compactar_esquinas`)

**Regla:** dos esquinas se atienden en una sola parada si comparten el nombre de una
calle (atributo `name` de OSM) y están a ≤ `--fusion-m` metros (80 por defecto) por
la red **en ambos sentidos**. Su basura se suma.

**Cómo se calcula** (`identificar_lados_calle`):
- Hace **una búsqueda de Dijkstra por esquina, acotada al umbral**
  (`single_source_dijkstra_path_length(..., cutoff=umbral)`), y une los pares que se
  alcanzan mutuamente.
- El resultado es idéntico al de calcular dos Dijkstra completos por par, y mucho
  más rápido (`tests/test_compactacion.py`).

**Cómo se forman los grupos:**
- Por unión de conjuntos (*union-find*): el representante de cada grupo es el nodo
  de mayor ID.
- La unión es transitiva. Si A está a ≤ 80 m de B, y B a ≤ 80 m de C, las tres
  esquinas forman una sola parada, aunque A y C estén a más de 80 m.

**Opciones:**
- `--fusion-m 0`: cada esquina es su propia parada.
- `solo_un_sentido=True` (solo por código) aplica la regla únicamente a las calles
  de un sentido. Casi no fusiona: en una calle de un solo sentido, volver de *b* a
  *a* obliga a rodear la manzana.

**Qué devuelve:** además de las paradas, un mapa de cada nodo cliente original a su
parada, pasando por su esquina. Lo usan `validar_cobertura` y los reportes.

En el grafo común, con 80 m, quedan **4,255 paradas**. Las corridas compactan cada
zona por separado, así que la fusión no une esquinas de zonas distintas, y en total
quedan unas 4,320. El mapa de la portada las muestra con la casilla «Paradas de
recolección» ([06_reportes.md](06_reportes.md), sección 4.1).

`python src/compactacion.py` muestra en el grafo común cuántas paradas quedan con
umbrales de 0, 40, 80 y 120 m.

## 2. Entrega dividida (`dividir_demandas_grandes`)

**Problema:** si una parada tiene más basura que la capacidad del camión, ningún
viaje puede atenderla completa.

**Solución:**
- Una parada con demanda *d* > *Q* se reemplaza por *k* = ⌈*d*/*Q*⌉ clientes de
  *d*/*k* cada uno, en el mismo lugar.
- Cada cliente extra es un nodo virtual `"<nodo>_v<i>"`, unido al real por dos
  aristas de longitud 0, con el atributo `virtual_de`.
- Así, varios camiones, o varias vueltas del mismo, pueden atender esa parada sin
  que cambie ninguna otra parte del programa.

**Por qué los nodos virtuales no alteran las distancias:** su único vecino es el
nodo real, y un camino mínimo no repite nodos, así que nunca aparecen como nodo
intermedio. La distancia a un virtual es la misma que a su nodo real.

Se aplica **después** de la fusión. Con la demanda actual (unas decenas de kg por
esquina) no se activa; queda como protección. Si divide alguna parada, la consola
informa cuántas.

## 3. Cobertura (`validar_cobertura`)

Al final de cada corrida, `main.py` comprueba que **cada nodo cliente original**
quede cubierto por una parada visitada; un cliente virtual cuenta como visita a su
nodo real. Imprime `COMPLETA` o cuántos puntos faltan, y lo anota en el reporte
HTML.
