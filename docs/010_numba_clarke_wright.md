# Bloque B — Aceleración de Clarke & Wright con numba (`src/clarke_wright_numba.py`)

> **Integrado** en `main.py` y entregado como parte de la corrección 1 del informe.
> Las mediciones son de la instancia preliminar (polígono de OSM, 4,799 clientes).

## Estado
- **VALIDADO con datos reales** (`tests/test_cw_numba.py`): cromosoma IDÉNTICO al
  original con `randomness=0.0` en n=300 y n=1000, tanto con capacidad limitante (0.4 t)
  como con la real (12 t). Integrado en `main.py`.
- Pendiente opcional: `python tests\test_cw_numba.py --full-original` (~5 min) para
  confirmar la equivalencia también a n=4,799 (hoy solo probada hasta n=1000).

## Resultados medidos (máquina del equipo)
| Medición | Valor | Tipo |
|---|---|---|
| C&W original, n=1000 | 13.7 s | medido |
| C&W numba, n=1000 | 0.16 s (x81 a x89) | medido |
| C&W numba, n=4,799 | 4.7 s | medido |
| C&W original, n=4,799 | ~5.1 min por llamada | **extrapolado** (n²), no medido |
| Bucle de fusión del original | ~0 s | medido (todo el costo está en `calculate_savings`) |
| Vecino Más Cercano, n=1000 | 2.29 s -> ~0.9 min a n=4,799 | medido / extrapolado |

Ahorro esperado: ~25 min de arranque (5 llamadas), una sola vez por corrida.

## Contexto: dónde pesa realmente el tiempo
La inicialización (C&W + Vecino Más Cercano) cuesta decenas de minutos **una vez**. El
bucle del GA cuesta ~7-10 s por generación -> **~14 h** proyectadas a 2,500
generaciones y población 60. Por eso este paso, aunque correcto y útil, ataca la parte
chica del problema. El siguiente perfilado (`tests/test_profile_generacion.py`) mide
operador por operador el bucle a escala completa.

## Instalación
```powershell
pip install numba
```
Numba soporta Python 3.14 desde la versión 0.63.0 (diciembre de 2025); `pip` instalará
una versión compatible con tu entorno. Agregar `numba` a `requirements.txt`.

## Por qué NO se aceleró a ciegas
Una versión previa de `TODO_MEJORAS.md` decía que `calculate_savings` era el 90%+ de
la hora de arranque. Era una inferencia, no una medición, y además mal planteada: el
cronómetro de `main.py` corre desde el inicio del programa, así que los ~64 min hasta
la generación 0 incluyen también accesibilidad, demanda (descarga de POIs),
compactación y la matriz de `VRPSystem`, no solo la población inicial. Por eso el
orden es: **perfilar -> decidir qué acelerar -> validar -> integrar**, y `main.py`
ahora imprime el tiempo de cada etapa.

## Qué hace la versión numba (misma lógica, distinta implementación)
1. **Ahorros**: extrae UNA vez las matrices cliente-cliente y garaje-cliente como
   arrays numpy (desde la matriz scipy del paso 5) y un kernel compilado y paralelo
   calcula los ~11.5 M de ahorros. Orden estable por ahorro descendente = mismo
   desempate que `list.sort(reverse=True)` del original.
2. **Fusión**: rutas como listas enlazadas con demanda acumulada → cada candidato
   cuesta O(1) en vez de reconstruir listas y recalcular `sum(demanda)` de ambas rutas.
3. **randomness**: máscara numpy con semilla tomada de `random.getrandbits` → sigue
   siendo reproducible con `random.seed()` de `main.py`, pero **la secuencia aleatoria
   no coincide** con la del original. Solo `randomness=0.0` es idéntico bit a bit.
   Es una diferencia aceptable (esas variantes son diversidad genética, no un
   resultado fijo), pero queda documentada.

## Límites y precauciones
- **Memoria**: estimación aritmética (no medida) de ~0.7–1 GB de pico para n=4,799
  (matriz D de 184 MB + arrays de 11.5 M pares + índices de ordenamiento). El original
  también construía una lista de 11.5 M tuplas Python. Verificar en tu máquina.
- **Suma de demanda**: el original suma la demanda de la ruta de izquierda a derecha en
  cada candidato; la versión numba acumula incrementalmente. Pueden diferir en el
  último bit de coma flotante y, en teoría, cambiar una decisión que quede
  exactamente en el borde de la capacidad. Si `test_cw_numba.py` reporta diferencias,
  este es el primer sospechoso.
- **Acoplamiento**: `_distance_arrays()` lee atributos privados de `VRPSystem`
  (`_dist_matrix`, `_interest_pos`, `_node_to_idx`). Si cambia la estructura interna
  de `VRPSystem`, hay que actualizarla.
- **Distancias no finitas**: si hay pares sin ruta, el kernel lo avisa por consola; el
  original los trataba igual (inf/nan) pero en silencio.
- **Primera ejecución**: numba compila (unos segundos) y deja caché en `__pycache__`.

## Cómo ejecutar (en este orden)
```powershell
pip install numba
python tests\test_profile_inicializacion.py --n 1000    # 1) ¿qué pieza de la inicialización pesa? (hecho)
python tests\test_cw_numba.py                           # 2) ¿es idéntico con datos reales? (hecho)
python tests\test_cw_numba.py --full-original           # 3) opcional, ~5 min: confirma n completo
python tests\test_profile_generacion.py                 # 4) ¿qué operador del bucle pesa? (siguiente)
```

## Criterio para integrar a `main.py`
Solo si `test_cw_numba.py` termina con "TODO IDÉNTICO" **y** el perfilado confirma que
C&W es una parte significativa del arranque. La integración sería cambiar una línea
(`generate_cw_chromosome` → `generate_cw_chromosome_numba`) y dejar el original como
referencia de validación.

## Qué NO resuelve (siguiente en la lista)
- `create_nearest_neighbor_individual` sigue en Python puro (O(n²) con un `sort` por
  paso). Si el perfilado muestra que pesa, es el siguiente candidato (numba o C++).
- `repair_chromosome` / `evaluate_chromosome` usan `get_path`, diccionarios y sets de
  Python: numba no los acelera sin rediseñar sus estructuras de datos. Ahí es donde C++
  empieza a justificarse (Bloque C del `TODO_MEJORAS.md`).
- El problema de **calidad** (99.9% del fitness es penalización de deadheading,
  Bloque D) no cambia con ninguna de estas aceleraciones.
