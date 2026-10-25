# Paso 10 — Perfilado del bucle del GA (a escala completa)

> **Medición preliminar**: instancia anterior (polígono de OSM, 4,799 clientes,
> demanda de 60 t) y reparación heredada. Hay que repetirla sobre la instancia final
> antes de decidir qué acelerar (`TODO_MEJORAS.md`, Bloque B). Con el programa
> corregido se midieron ~9.7 s por generación con población 20.

## Qué se midió
`tests/test_profile_generacion.py`, con los 4,799 clientes compactados reales.

| Operador | media (s) | máx (s) |
|---|---|---|
| `repair_chromosome` | 0.1818 | 0.1997 |
| `evaluate_chromosome` | 0.1541 | 0.1875 |
| `greedy_subtour_crossover` (k=30) | 0.0448 | 0.0559 |
| `mutate` | 0.0250 | 0.0307 |
| `smart_inversion_mutation` | 0.0129 | 0.0365 |

| Población | s/generación | repair | evaluate | cruce | mutación | 2,500 gens |
|---|---|---|---|---|---|---|
| 20 | 7.36 | 49.4% | 41.9% | 6.1% | 2.6% | 5.1 h |
| 60 | 23.35 | 46.7% | 39.6% | 9.6% | 4.1% | 16.2 h |

Validación del desglose: estimado/medido = 1.10 con población 20 (7.36 s estimados vs
~6.7 s medidos en `main.py`). El desglose es confiable.

## Conclusiones (derivadas de los números, no supuestas)
1. **Objetivo claro**: `repair` + `evaluate` = 91% (pob. 20) y 86% (pob. 60) de cada
   generación. El cruce y las mutaciones son el 9% y el 14%.
2. **Techo de Amdahl**: aunque `repair`+`evaluate` costaran 0, la generación solo se
   aceleraría ~11.5x (pob. 20) o ~7.3x (pob. 60). Para pasar de ahí hay que acelerar
   también cruce y mutaciones.
3. **Inicialización vs. bucle**: la inicialización cuesta decenas de minutos UNA vez; el
   bucle cuesta horas en CADA corrida. C&W numba ataca la parte pequeña.
4. **Por qué importa para la calidad**: con ~16 h por corrida no se puede iterar sobre
   el problema de deadheading (Bloque D). Acelerar el bucle es lo que hace viable
   experimentar con la calidad de la solución.

## Hipótesis abiertas (se miden con `tests/test_profile_detalle.py`)
- La migración a scipy (paso 5) cambió `get_path` de un `dict.get` a reconstruir el
  camino con la matriz de predecesores. Fue necesario para la memoria (H7), pero puede
  ser una parte grande del costo de `repair`/`evaluate`.
- Las 10 élites se reparan y evalúan de nuevo en cada generación. Si `repair` es
  idempotente, se pueden cachear (ahorro: ~46% con pob. 20, ~14% con pob. 60).
