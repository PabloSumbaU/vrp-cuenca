# Compactación: de puntos con basura a paradas del camión

`src/compactacion.py` agrupa en un solo **cliente** los puntos que el camión
atiende en la misma parada; la demanda del cliente es la suma de la del grupo.
Después parte los clientes que superan la capacidad del camión y, al final de la
corrida, comprueba que la solución cubra todos los puntos.

Qué función se usa depende de los argumentos de `main.py`
(`preparar_instancia`):

| Corrida | Compactación | Entrega dividida |
|---|---|---|
| Por defecto (`--ubicacion esquinas`) | `compactar_esquinas` (sección 1) | Sí |
| `--ubicacion puntos` | `compactar` (sección 2) | Sí |
| `--demanda heredada` | `compactar(..., exigir_destino_cliente=False)`: la compactación del código heredado | No |

## 1. Fusión de esquinas (`compactar_esquinas`, por defecto)

- **Regla:** dos esquinas con basura se atienden en una sola parada si comparten el
  nombre de una calle (atributo `name` de OSM) y están a ≤ `--fusion-m` metros
  (80 por defecto) por la red **en ambos sentidos**. Su basura se suma.
- **No hace falta una regla de callejones:** la basura de un callejón ya quedó en
  su esquina de entrada al ubicarla ([02_demanda.md](02_demanda.md), sección 3.1).
- **Representante:** cada grupo se forma por unión de conjuntos (*union-find*), y su
  representante es el nodo de mayor ID.
- **`--fusion-m 0`:** cada esquina es su propio cliente.
- **Qué devuelve:** además de los clientes, un mapa de cada punto original del grafo
  a su cliente final, pasando por su esquina. Lo usan `validar_cobertura` y los
  mapas.

En el grafo común, con 80 m, quedan **4,255 clientes**.

## 2. Compactación por puntos (`compactar`, `--ubicacion puntos`)

Aplica dos reglas, en este orden.

**Regla 1. Callejones** (`identificar_callejones`):
- **Qué cuenta como callejón**, sobre el grafo dirigido:
  - un punto al que se entra y del que se sale por el mismo vecino (1 predecesor y
    1 sucesor, el mismo nodo);
  - un nodo fuente (0 predecesores, 1 sucesor);
  - un nodo sumidero (1 predecesor, 0 sucesores).
- **Dónde se atiende:** la cadena se sigue hasta la primera intersección real, y el
  punto se atiende desde ahí; los recolectores caminan el tramo.
- **Destino válido** (`exigir_destino_cliente=True`, por defecto): si esa
  intersección no es un cliente (un nodo de tránsito, el garaje o el relleno), el
  callejón queda como su propio punto.
  - Sin esta regla, la basura iría a un nodo fuera de la zona o al propio garaje o
    relleno.
  - En el grafo común no hay ningún caso. La regla protege ante otro grafo.

**Regla 2. Misma calle** (`identificar_lados_calle`):
- Dos puntos que comparten el nombre de una calle y están a ≤ 80 m por la red en
  ambos sentidos se fusionan.
- Se hace **una búsqueda de Dijkstra por punto, acotada a 80 m**
  (`single_source_dijkstra_path_length(..., cutoff=80)`), y se unen los pares que
  se alcanzan mutuamente.
- El resultado es idéntico al de calcular dos Dijkstra completos por par, como hacía
  el código heredado, y tarda 0.7 s en lugar de 22.8 min.

**Resultado en el grafo común:** 10,586 → **4,511 clientes**, con 2,254 callejones
y 3,821 fusiones laterales.

**Variante `solo_un_sentido=True`.** Aplica la regla 2 solo a las calles de un
sentido:
- Hace 716 fusiones en lugar de 3,821 y deja **7,616 clientes** (+69 %).
- En una calle de un solo sentido, volver de *b* a *a* obliga a rodear la manzana,
  así que la condición de ida y vuelta casi nunca se cumple.
- Por eso, por defecto la regla se aplica a calles de cualquier sentido.

`python src/compactacion.py` compara en el grafo común la compactación heredada, la
de por defecto y la de un solo sentido, con demanda unitaria.

## 3. Entrega dividida (`dividir_demandas_grandes`)

**Problema:**
- Si un cliente tiene más demanda que la capacidad del camión, la decodificación no
  puede atenderlo con una descarga intermedia, porque exige demanda ≤ capacidad.
- El código heredado le abría un camión nuevo y le asignaba esa carga aunque
  superara la capacidad, sin avisar.

**Corrección:**
- Un cliente con demanda *d* > *Q* se reemplaza por *k* = ⌈*d*/*Q*⌉ clientes de
  *d*/*k* cada uno, en el mismo lugar.
- Cada cliente extra es un nodo virtual `"<nodo>_v<i>"`, unido al real por dos
  aristas de longitud 0, con el atributo `virtual_de`.
- Así, varios camiones, o varias vueltas del mismo, pueden atender ese punto sin que
  cambie ninguna otra parte del programa.

**Por qué los nodos virtuales no alteran las distancias:** su único vecino es el
nodo real, y un camino mínimo no repite nodos, así que nunca aparecen como nodo
intermedio. La distancia a un virtual es la misma que a su nodo real.

Debe llamarse **después** de compactar: un nodo virtual cumple la regla de callejón
y la compactación lo volvería a fusionar.

Importa sobre todo con `--no-domiciliaria heredada`, donde un mercado grande suma
7.2 t, y con días acumulados. Cuando divide algún punto, la consola informa
cuántos fueron y cuántos clientes virtuales agregó.

## 4. Cobertura (`validar_cobertura`)

Al final de cada corrida, `main.py` comprueba que **cada punto original** del grafo
quede cubierto por un cliente visitado; un cliente virtual cuenta como visita a su
nodo real. Imprime `COMPLETA` o cuántos puntos faltan, y lo anota en el reporte
HTML.
