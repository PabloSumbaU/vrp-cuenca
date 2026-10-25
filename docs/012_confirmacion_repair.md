# Paso 11 — Confirmación de H17 (`repair_chromosome` y el reloj acumulado)

> **Corregido.** H17 es el hallazgo **H1** del informe integrado. La corrección 4
> (reparación por camión, `15_correcciones_ga_fase1.md`) lo resolvió: sobre Clarke &
> Wright, eventos 4,932 → 341 en el grafo común. Las cifras de abajo son de la
> instancia preliminar (4,799 clientes).

Script: `tests/test_confirmar_repair.py` (réplica instrumentada de `repair`, verificada
IDÉNTICA a la real antes de medir; contrafactual con funciones de producción sin
modificar). Datos reales, 4,799 clientes compactados.

## Hipótesis
`repair_chromosome` no reinicia `current_time` por camión; una vez que el reloj
acumulado supera las 8 h (`MAX_SHIFT_TIME`) ya no inserta nada.

## Resultados — A) el reloj
| Medición | Valor |
|---|---|
| Candidatos hallados en un camino | 5,539 |
| Insertados / rechazo por tiempo / rechazo por capacidad | 379 / 5,160 / 0 |
| Reloj acumulado final | 114.3 h (14.3 turnos) |
| Posición donde el reloj supera 8 h | 546 (11.4% del cromosoma) |
| Última inserción | posición 530, reloj 7.14 h |
| Candidatos con el reloj > 8 h | 4,993 de 5,539 (90.1%) |

Por decil: el decil 1 tiene 344 inserciones y el 2 solo 35; del decil 3 al 10, **0
inserciones** y 4,194 rechazos por tiempo. Individuo aleatorio: 455 inserciones, la
última en la posición 469, reloj final 752 h. Criterios 1 y 2: CUMPLEN.

Coherencia con mediciones previas: 4,799 - 4,420 llamadas a `get_path` = 379
inserciones; los 5,160 rechazos por tiempo = los 5,160 eventos de deadheading medidos
antes (el contador reproduce exactamente ese valor).

## Resultados — B) contrafactual (`repair` real por camión, reloj en 0)
| iter | fitness | camiones | eventos | mismo camión | entre camiones | en fronteras* |
|---|---|---|---|---|---|---|
| base | 25,833,303 | 16 | 5,160 | 1,434 | 3,726 | 105 |
| 1 | 18,238,176 | 16 | 3,641 | 287 | 3,354 | 54 |
| 2 | 17,043,144 | 16 | 3,402 | 35 | 3,367 | 77 |
| 5 | 17,023,152 | 16 | 3,398 | 39 | 3,359 | 87 |

\* "fronteras" (cambio de camión o ida al relleno) es un subconjunto de las otras dos
columnas, no una tercera categoría aditiva.

- Reducción de eventos: **34.1%** ("parte importante, pero no todo").
- Distancia real derivada con `fitness = km + 5000*eventos + 2000*(camiones-1)`:
  base 3,303 km; tras el contrafactual ~3,152 km.
- **Residuo: 98.9% "entre camiones".**

## Interpretación
1. Es un defecto de `repair` (H17), heredado, que explica ~un tercio del deadheading.
2. El grueso restante es de **asignación**: los caminos de un camión atraviesan
   clientes de otros camiones. Reparar dentro de cada camión no puede arreglarlo.
3. El contrafactual es una **cota inferior** de la ganancia posible: un `repair`
   correcto sobre todo el cromosoma podría traer clientes de otros camiones, y eso no
   se midió.
4. El defecto menor de `evaluate` (penalizar pares que el camión no recorre) pesa ~2%:
   prioridad baja.
5. El fitness sigue siendo ~99.8% penalización tras corregir el reloj.

## Qué NO se concluye
- No se mide cuánto afectó H17 a los resultados del grupo anterior.
- No se demostró que la sectorización resuelva los eventos "entre camiones"; es una
  hipótesis plausible que hay que medir.
- El tiempo de cómputo no cambia con este hallazgo (se trata en el Bloque B).
