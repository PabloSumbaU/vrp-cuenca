# Paso 3.5 — Accesibilidad (`src/accesibilidad.py`)

> **Histórico.** La accesibilidad ya no está en el flujo por defecto: el recorte
> conserva solo la componente fuertemente conexa (0 excluidos de 10,586); queda como
> `main.py --check-accesibilidad`. La compactación descrita aquí (v1, reconstruida a
> ciegas) fue reemplazada por la v2 (`04_compactacion_v2.md`) y luego por la v3
> vigente (`14_compactacion_v3.md`).

## Qué hace
Verifica que cada nodo-cliente tenga ruta en la red dirigida en ambos sentidos
(Garaje→Cliente y Cliente→Vertedero). Si no, re-etiqueta ese nodo como
`'no_accesible'` (no lo borra, para dejar rastro).

## Por qué se agregó ahora, fuera de orden
Es parte de la Celda 1 del `pipeline_compactación.py` original, que se saltó por
error al migrar directo de `recorte.py` (paso 1) a `pipeline_demanda.py` (paso 3). El
orden correcto es: **recorte → accesibilidad → demanda → compactación**. No afectó la
prueba chica (80 nodos del centro, previsiblemente todos accesibles), pero puede
importar en la zona completa, que incluye sectores periféricos.

## Diferencia respecto al original
El original verifica accesibilidad en un bucle serial (4 llamadas Dijkstra por
cliente, una por una) a pesar de importar `ThreadPoolExecutor` sin usarlo (hallazgo
H5 del informe). Esta versión sí lo paraleliza con `ThreadPoolExecutor.map`/`as_completed`.

## Checkpoint
Correr sobre el grafo de zona real y confirmar que el número de excluidos es bajo
(el original excluía "usualmente menos de 10 nodos" en la zona piloto). Si salen
muchos excluidos, puede ser señal de un problema en el recorte (paso 1), no en este
paso.

---

# Paso 4 — Compactación (`src/compactacion.py`)

## Qué hace
Reduce el número de nodos-cliente fusionando:
1. **Callejones sin salida**: la demanda de toda la cadena se transfiere al nodo de
   entrada (primera intersección real que se encuentra al retroceder).
2. **Nodos muy próximos** (<80 m por defecto, conectados directamente en el grafo):
   se fusionan en un único nodo representante, sumando demandas.

## ⚠️ Advertencia importante
**No es una migración del código original.** La Celda 2.5 de `pipeline_compactación.py`
nunca se compartió en esta conversación — solo su descripción en
`explicacion_codigo.md`. Esta es una implementación nueva, escrita a partir de esa
descripción. Dos simplificaciones conscientes respecto a lo que el original
probablemente hacía:
- La fusión lateral (2) **no filtra por "misma calle"** (atributo `name` de OSM) --
  fusiona por distancia directa en el grafo. Se decidió así porque ya sabíamos que el
  atributo `name` es poco confiable para este tipo de lógica (hallazgo H2 del
  informe, visto al revisar `exportar_area_delimitada.py`).
- El colapso de callejones (1) usa grado del nodo (1 = hoja, ≥3 = intersección) sobre
  el grafo no dirigido completo, no solo sobre nodos-cliente.

## Cómo validar (hacer esto ANTES de confiar en el resultado para la zona completa)
Como no tenemos el original para comparar línea por línea, la validación es por
**resultado conocido**: el grupo anterior documentó que su compactación redujo de
~1,487 a ~950-996 clientes en la zona piloto (`explicacion_codigo.md` dice 1489→996;
`reporte_optimizacion.md` dice 1420→951 -- hay una pequeña inconsistencia entre esos
dos documentos del propio proyecto heredado, pero el orden de magnitud es el mismo).

Pasos para validar:
1. Correr `calcular_demanda()` + `compactar()` sobre el grafo de la zona PILOTO
   original (no la zona urbana completa) -- se puede usar el archivo viejo que ya
   tienes, filtrando por sus propios nodos `tipo_nodo='cliente'`.
2. Si el resultado cae cerca de 950-1000, la lógica es razonable.
3. Si se aleja mucho (muy por arriba o por abajo), ajustar `umbral_lateral_m` o
   revisar la lógica de `colapsar_callejones` antes de usarla con la zona completa.

## Pendiente / decisiones abiertas
- Confirmar el umbral de 80 m es el correcto para toda la ciudad (el original lo
  calibró para la zona piloto; en zonas de menor densidad podría no ser el ideal).
- Decidir si se reincorpora el filtro por nombre de calle en la fusión lateral, una
  vez que se tenga más confianza en la calidad de ese atributo en el grafo completo.
