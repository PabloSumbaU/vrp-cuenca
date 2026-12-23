# Diccionario del usuario

Para el personal de la EMAC que usa el programa: qué significa cada dato que puede cambiar y cada palabra que ve en pantalla. Los mismos textos están en la pestaña **Ayuda**.

<!-- Generado por src/diccionario.py: python -X utf8 -m src.diccionario. No editar a mano. -->

## Palabras que usa el programa

| Palabra | Qué significa |
|---|---|
| Garaje | La Planta de Operaciones de la EMAC, en el Parque Industrial. De allí salen y allí regresan los camiones. |
| Relleno | El relleno sanitario de Pichacay, donde los camiones descargan la basura. |
| Tripulación y turno | La tripulación es el equipo de un camión: un chofer y cuatro recolectores. El turno es su jornada de trabajo, de 8 horas. |
| Zona | Una de las 8 zonas de recolección de la EMAC. Cada una tiene sus días y su horario. |
| LMV y MJS | Los días de recolección: lunes, miércoles y viernes (zonas 1 a 4), o martes, jueves y sábado (zonas 5 a 8). |
| Horario de la zona | Las 4 horas en que se recoge la basura. El camión sale antes del garaje para llegar a tiempo, y después va al relleno y regresa. |
| Ruta | El trabajo de un camión con su tripulación en un turno: sale del garaje, recoge la basura, descarga en Pichacay y vuelve al garaje. Un camión puede hacer hasta dos rutas en un día. |
| Parada | Una esquina, o varias esquinas cercanas de la misma calle, donde el camión recoge la basura. |
| Primer día | El lunes o el martes. Se recoge la basura de 3 días, porque el domingo no hay recolección. |
| Otro día | Cualquier otro día de recolección. Se recoge la basura de 2 días. |
| Viaje al relleno | Cada vez que el camión va a descargar en Pichacay. En el plan, cada ruta hace uno. |
| Traslado | Kilómetros que el camión recorre sin recoger: del garaje a la zona, al relleno y de regreso. |
| Costo de la semana | Personal, diésel y mantenimiento de todas las rutas, de lunes a sábado. No incluye la compra de camiones, los seguros ni los gastos administrativos. |
| Costo por tonelada | El costo de la semana dividido para las toneladas recogidas. Permite comparar zonas de distinto tamaño. |
| Kilómetros por tonelada | Cuánto recorren los camiones por cada tonelada. Un valor alto indica que la zona está lejos o que tiene poca basura en cada calle. |
| Porcentaje recolectando | De todos los kilómetros recorridos, la parte que se hizo recogiendo basura. |
| Horas en ruta | El tiempo desde que los camiones salen del garaje hasta que regresan, sumado para todas las rutas. |
| Camiones del día | Los camiones distintos que hacen falta ese día. No cuenta camiones de reserva. |
| Flota | Los 28 camiones recolectores de la EMAC. En los gráficos es la línea punteada. |
| Cobertura | Indica si todos los puntos de la zona quedaron atendidos. Debe decir «Completa». |
| Ruta más larga | La que más tiempo toma. Se compara con las 6.8 horas que quedan del turno después de revisar el camión, hacer pausas y lavarlo. |
| Escenario | Un plan de prueba: usted cambia uno o más datos y el programa calcula las rutas de nuevo. El plan actual no se modifica. |
| CO2 y CO | Gases que salen del escape de los camiones: dióxido y monóxido de carbono. Se calculan con el diésel gastado. |
| Unidades | t: toneladas (1,000 kg). gal: galones. h: horas. USD: dólares. |

## Datos que puede cambiar

### Camiones y turnos

| Dato | Qué es | Valor normal | Qué pasa si cambia |
|---|---|---|---|
| Capacidad del camión | Toneladas de basura que lleva un camión, como máximo, antes de ir al relleno. | 12 t | Con más capacidad pueden bastar menos rutas. Con menos, hacen falta más. |
| Camiones disponibles en cada horario | Camiones recolectores que se pueden usar a la vez en un mismo horario. | 28 camiones | Si es menor que las rutas que necesita una zona, la flota no alcanza para ese plan. |
| Duración del turno | Horas de trabajo de una tripulación en un turno, incluidos los traslados y las pausas. | 8 h | Un turno más corto deja menos tiempo para recoger y puede exigir más rutas. |
| Velocidad mientras recoge | Velocidad promedio del camión mientras recoge la basura. Ya incluye las paradas para cargar. | 3.8 km/h | Si el camión recoge más despacio, cada ruta cubre menos calles y pueden hacer falta más rutas. |
| Permanencia en el relleno (pesaje, espera y descarga) | Minutos que pasa el camión dentro del relleno de Pichacay en cada viaje: pesaje al entrar y al salir, espera y descarga. No incluye el viaje de ida ni el de regreso. | 20 min por viaje | Si sube, cada turno dura más. Si el turno ya está lleno, pueden hacer falta más rutas. |

### Personal

| Dato | Qué es | Valor normal | Qué pasa si cambia |
|---|---|---|---|
| Choferes por ruta | Choferes que van en cada camión en un turno. | 1 persona | Cambia el costo del personal de cada ruta. |
| Recolectores por ruta | Trabajadores que cargan la basura en cada camión, sin contar al chofer. | 4 personas | Cambia el costo del personal. El programa no cambia la velocidad de recolección por su cuenta. |
| Salario del chofer | Sueldo mensual de un chofer, sin los beneficios de ley. El programa los suma aparte. | 722.44 USD/mes | Si sube, sube el costo de cada ruta. |
| Salario del recolector | Sueldo mensual de un recolector, sin los beneficios de ley. El programa los suma aparte. | 482 USD/mes | Si sube, sube el costo de cada ruta. |

### Diésel y mantenimiento

| Dato | Qué es | Valor normal | Qué pasa si cambia |
|---|---|---|---|
| Precio del diésel | Lo que cuesta un galón de diésel. Cambia cada mes: revíselo antes de hacer un plan. | 3.019 USD/gal | Si sube, sube el costo de cada kilómetro. |
| Rendimiento del camión | Kilómetros que recorre un camión con un galón de diésel. | 2.5 km/gal | Si el camión rinde más, gasta menos diésel y baja el costo. |
| Mantenimiento y reparación de los camiones | Costo promedio de mantener y reparar los camiones, repartido por cada kilómetro recorrido. | 0.967 USD/km | Si sube, sube el costo de cada kilómetro. |

## Qué incluye el costo de mantenimiento

| Incluye | Presupuesto 2024 de la EMAC |
|---|---|
| Mantenimiento y reparación de vehículos | 802,554.54 USD al año |
| Repuestos y accesorios | 517,859.65 USD al año |

| No incluye | Por qué |
|---|---|
| Diésel | se calcula aparte, con el precio del galón y el rendimiento |
| Aceites y lubricantes | están en la partida de combustibles (73.08.03), que no los separa |
| Sueldos del taller de la EMAC | no están en estas partidas |
| Compra o desgaste (depreciación) del camión | no es mantenimiento |

| No se sabe con certeza | Por qué |
|---|---|
| Llantas | no tienen partida propia; si se compran como repuestos, ya están incluidas |
| Lavado de los camiones | no tiene partida propia |

Es el presupuesto de 2024 para todos los vehículos de la EMAC, no el gasto real de los camiones recolectores. Para afinarlo haría falta el gasto ejecutado por tipo de vehículo.
