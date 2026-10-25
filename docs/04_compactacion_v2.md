# Paso 4 — Compactación (`src/compactacion.py`) — v2, corregida

> **Reemplazado por la v3** (`14_compactacion_v3.md`, corrección 3 del informe):
> mismas reglas y mismo resultado (10,586 → 4,511), con búsqueda acotada (0.7 s
> frente a 22.8 min), destino válido de callejones y entrega dividida. La v2 se
> reproduce con `compactar(..., exigir_destino_cliente=False)`.

## Corrección importante sobre esta versión
Las primeras dos versiones de este paso fueron una **reconstrucción a ciegas**,
basada solo en la descripción de `explicacion_codigo.md`, por un error: se asumió
que no se tenía el código real de la Celda 2.5. **Sí se tenía** -- estaba en
`pipeline_compactación.py`, compartido al inicio de la conversación. Esta v2 es una
**migración fiel** de ese código real (`identificar_callejones`,
`identificar_lados_calle`, `compactar_clientes_operativos`), adaptada solo en forma
(funciones reutilizables, misma firma que las versiones anteriores) pero no en lógica.

## Qué hace (ahora sí, igual que el original)

### 1. Colapso de callejones (`identificar_callejones`)
Usa el grafo **dirigido** (no "grado 1" sobre el grafo no dirigido, como hacían las
versiones anteriores). Un nodo es candidato a colapsar si:
- tiene exactamente 1 predecesor y 1 sucesor, y son el **mismo nodo** (entras y sales
  por el mismo vecino -- un callejón real), o
- no tiene predecesores y tiene 1 sucesor (nodo fuente, típico donde una calle de
  sentido único "nace"), o
- tiene 1 predecesor y 0 sucesores (nodo sumidero).

Las cadenas de candidatos se siguen hasta la primera intersección real (un nodo que
no cumple ninguna de esas condiciones).

### 2. Fusión lateral (`identificar_lados_calle`)
Esta es la pieza que faltaba en las versiones anteriores y que causaba el
sobre-ajuste: **sí filtra por nombre de calle** (atributo `name` de OSM, vía
`_nombres_calles_oneway`). Solo compara pares de clientes que comparten nombre de
calle, y exige distancia de red (Dijkstra con caché, no aristas crudas) `<=80m` en
**ambos sentidos** (la red es dirigida). El agrupamiento queda naturalmente acotado a
lo largo de una misma vía -- es justo lo que faltaba para evitar el efecto cadena que
vimos en las versiones previas (1,353 → 330 clientes), sin necesidad de inventar un
BFS acotado por distancia.

## Por qué las versiones anteriores fallaban (resumen de la historia de esta sesión)
1. **v1**: Union-Find sobre distancia de arista directa, sin filtro de calle → efecto
   cadena (1,353 → 330).
2. **v1, bug de MultiGraph**: `Gu[actual][vecino].get('length', 1e9)` sobre un
   MultiGraph devolvía siempre el valor por defecto → 0 fusiones (1,353 → 1,353).
3. **v1 corregido pero sin filtro de calle**: BFS acotada por distancia desde una
   semilla, pero sin filtrar por calle → seguía fusionando a través de
   intersecciones hacia calles distintas (1,353 → 608), más razonable pero aún no
   coincidía con el ~950-1,000 esperado.
4. **v2 (esta versión)**: migración fiel del algoritmo real, con filtro de calle
   incluido. Debería reproducir el resultado conocido por construcción, ya que es
   el mismo algoritmo, no una aproximación.

## Entradas / Salidas
Sin cambios respecto a v1: recibe `G` (con `tipo_nodo` y, desde fuera, `dict_demandas`
ya calculado por el paso 3) y devuelve `(clientes_finales, dict_demandas_compactado)`.

## Checkpoint
Re-correr `tests/test_compactacion_piloto.py` tal cual (sin cambios, porque la firma
de `compactar()` no cambió) y confirmar que el resultado cae cerca de 950-1,000. Si
coincide, ya no es necesario el barrido de calibración (`test_calibrar_umbral.py`) --
se puede borrar, era una muleta para cuando no teníamos el algoritmo real.

## Lección para el resto del proyecto
Antes de reconstruir cualquier pieza "a ciegas", revisar primero si el código fuente
ya fue compartido en la conversación (aunque no esté visible en el contexto inmediato)
en vez de asumir que falta.
