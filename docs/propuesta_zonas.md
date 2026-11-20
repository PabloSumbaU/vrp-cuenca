# Propuesta de zonas: días y horarios de recolección

Propuesta para que todos los grupos repartan la ciudad de la misma forma. Se usa con
[propuesta_parametros_comunes.md](propuesta_parametros_comunes.md).

## 1. Qué se sabe y qué se supone

| Dato | Valor | Fuente |
|---|---|---|
| Frecuencias | Cada vivienda: lunes, miércoles y viernes (LMV) o martes, jueves y sábado (MJS) | EMAC [1]; El Mercurio [2] |
| Centro Histórico | LMV, de 20:00 a 24:00 | EMAC [1] |
| Ventanas de recolección | 08–12, 13–17, 15–19, 20–24 | EMAC [1] |
| Asignación de barrios a días y horarios | **No es pública** | — |
| Organización real | Sectores ("cuadrantes") limitados por avenidas, uno por tripulación | Entrevista a un chofer de la EMAC |

**Supuesto:** la unidad de reparto es la **parroquia urbana completa**. Cualquier
grupo puede reproducir la división con la capa oficial del límite urbano.

## 2. Basura por parroquia

Basura generada *B* = 204.6 t/día en la zona urbana (2.5 de la propuesta de parámetros).
Cada parroquia recibe la parte que le toca por población:
*B<sub>p</sub>* = población de la parroquia × 0.566 kg/hab/día.

La basura de un grupo o de un horario es la **suma** de la de sus parroquias. Los dos
grupos suman 102.34 + 102.26 = 204.6 t/día.

## 3. Reparto propuesto

| Grupo | Horario | Parroquia | Población (hab) | *B<sub>p</sub>* (t/día) |
|---|---|---|---|---|
| LMV | 08–12 | Yanuncay | 67,915 | 38.44 |
| LMV | 08–12 | Sucre | 15,226 | 8.62 |
| LMV | 15–19 | San Sebastián | 49,612 | 28.08 |
| LMV | 15–19 | El Batán | 18,478 | 10.46 |
| LMV | 15–19 | Canaribamba | 11,397 | 6.45 |
| LMV | 20–24 (Centro Histórico) | El Sagrario | 4,501 | 2.55 |
| LMV | 20–24 (Centro Histórico) | Gil Ramírez Dávalos | 5,238 | 2.96 |
| LMV | 20–24 (Centro Histórico) | San Blas | 8,444 | 4.78 |
| MJS | 08–12 | Bellavista | 33,759 | 19.11 |
| MJS | 08–12 | El Vecino | 27,889 | 15.79 |
| MJS | 08–12 | Totoracocha | 28,205 | 15.96 |
| MJS | 15–19 | Hermano Miguel | 20,687 | 11.71 |
| MJS | 15–19 | Huayna Cápac | 14,929 | 8.45 |
| MJS | 15–19 | Machángara | 33,696 | 19.07 |
| MJS | 15–19 | Monay | 21,500 | 12.17 |
| | | **Total** | **361,476** | **204.60** |

**Cómo se eligió:**

| Paso | Regla | Resultado |
|---|---|---|
| 1. Centro Histórico | El Sagrario, Gil Ramírez Dávalos y San Blas, en LMV de 20 a 24 h [1] | 10.29 t/día |
| 2. Grupos LMV y MJS | Se probaron todas las divisiones de las 15 parroquias en dos grupos, cada uno en una sola pieza en el mapa y con el Centro en LMV. Se eligió la de basura más pareja | LMV 102.34 · MJS 102.26 t/día (diferencia 0.08 t) |
| 3. Horarios de día | Se probaron todas las divisiones de cada grupo en mañana y tarde, y se eligió la más pareja. Un horario no tiene que ser una sola pieza: cada ruta queda dentro de una zona | Diferencia de 2.07 t (LMV) y 0.54 t (MJS) |
| 4. Horas | Mañana 08–12 y tarde 15–19. El modelo no tiene tráfico por hora, así que la hora solo importa para combinar los turnos de los camiones | — |

## 4. Basura por día de recolección

Basura recogida = *B* del horario × días acumulados. El primer día de la semana
(lunes o martes) junta 3 días, porque el domingo no se recoge; los demás días juntan 2.

| Grupo | Horario | *B* (t/día) | Primer día (×3) | Otros días (×2) |
|---|---|---|---|---|
| LMV | 08–12 | 47.06 | 141.2 t | 94.1 t |
| LMV | 15–19 | 44.99 | 135.0 t | 90.0 t |
| LMV | 20–24 | 10.29 | 30.9 t | 20.6 t |
| MJS | 08–12 | 50.86 | 152.6 t | 101.7 t |
| MJS | 15–19 | 51.40 | 154.2 t | 102.8 t |

| Día | L | M | X | J | V | S | Semana |
|---|---|---|---|---|---|---|---|
| Grupo | LMV | MJS | LMV | MJS | LMV | MJS | |
| t recogidas | 307.0 | 306.8 | 204.7 | 204.5 | 204.7 | 204.5 | 1,432.2 = 7 × 204.6 |

## 5. Cómo se corre y cómo se reporta

| Concepto | Regla |
|---|---|
| Problema de rutas | Uno por fila de la tabla de la sección 4: sus parroquias, el garaje y el relleno |
| Corridas | 5 horarios × 2 días tipo (×3 y ×2) = 10. El miércoles y el viernes (y el jueves y el sábado) son iguales: se corren una vez y se cuentan dos |
| Ruta | Una tripulación en un turno: recolección de 4 h como máximo y turno de 8 h |
| Límite por horario | 28 rutas |
| Camiones por día | El mayor entre las rutas de la mañana y la suma de las rutas de la tarde y de la noche. Un camión hace la mañana y la tarde; la tarde (turno de 13:00 a 21:30) y la noche (de 15:00 a 24:00) se cruzan. Debe ser ≤ 28 |
| Costo de la semana | Por grupo: primer día + 2 × otro día. Se suman los dos grupos |
| Qué reportar | Por horario y día tipo: rutas, km, t, horas y costo. Por día: camiones. Por semana: costo total |

## 6. Alternativas para comparar

| Alternativa | Cambio | Para qué |
|---|---|---|
| Sectores más chicos que la parroquia | Agrupar esquinas cercanas en sectores con la misma basura | Parroquias grandes (Yanuncay tiene 38.4 t) hacen el reparto grueso. Requiere compartir un archivo de mapa (GeoJSON) |
| Un horario por grupo | Todo el grupo en un solo horario de 4 h | Ver si alcanzan 28 rutas por horario |
| Horario de la tarde 13–17 | En vez de 15–19 | No cambia el costo; sí cómo se combinan los turnos |

## Fuentes

1. EMAC EP, *Recolección de desechos y residuos sólidos*,
   <https://emac.gob.ec/servicio-de-recoleccion-de-desechos-y-residuos-solidos/>.
2. El Mercurio, *Especial Día Mundial del Ambiente*, 5 de junio de 2023 (cuándo sacar
   las fundas según la frecuencia),
   <https://elmercurio.com.ec/wp-content/uploads/2023/06/especial-ambiente-5-jun-1.pdf>.
