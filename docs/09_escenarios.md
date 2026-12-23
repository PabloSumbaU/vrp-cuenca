# Escenarios: los parámetros como variables

Desde el Hito 11 se puede correr la semana con otros valores de los parámetros sin
editar `src/config.py`. A un conjunto de valores lo llamamos **escenario**. Se arma
desde la pestaña **Escenario** de la portada, abierta con `--servir`, o con un
archivo JSON desde la línea de comandos.

Los valores de `src/config.py` son los **valores por defecto**. Un escenario guarda
solo los parámetros que cambian.

> **Hito 15.** La pestaña muestra primero 12 datos básicos y deja los demás en
> **Opciones avanzadas**. Los tiempos por parada (`STOP_TIME_SEC`, `SERVICE_SEC_PER_KG`)
> ya no se muestran: valen 0 porque la velocidad de recolección incluye las paradas. El
> archivo de parámetros los sigue aceptando. Los nombres en pantalla están en
> [12_diccionario_experto.md](12_diccionario_experto.md).

## 1. Uso desde la portada

1. Abrir el programa con `INICIAR.bat` (o `python -X utf8 iniciar.py`). También sirve
   abrir una portada con el servidor local:

   ```bash
   python -X utf8 semana.py --solo-resumen --semillas 1 2 3 --carpeta resultados/cw_grupo --servir
   ```

2. Ir a la pestaña **Escenario** (`http://127.0.0.1:8000/<portada>#escenario`).
3. Cambiar los campos que se quiera. Cada campo empieza con su valor por defecto,
   que también se ve en la columna «Por defecto». Los campos que cambian se
   resaltan y se cuentan arriba. Hay dos botones:
   - **Volver a los valores normales**: deja todos los campos como en `config.py`.
   - **Partir de los valores de esta portada**: solo aparece si la portada es de un
     escenario. Carga sus valores para hacer otro a partir de ese.
4. Poner el nombre, las zonas y el **detalle del cálculo**, que llena las opciones de
   la corrida (en Opciones avanzadas): Rápido (población 20, 50 generaciones, semilla
   1), Medio (1000 generaciones) o Completo (5000 generaciones, parar tras 1000 sin
   mejora, semillas 1 a 3, como las corridas finales).
   **Empezar desde las rutas del plan actual** (marcado) copia la mejor corrida de cada
   zona y día a `iniciales/` y la pasa con `--inicial-de`. Sin eso, un escenario sin
   cambios saldría más caro que el plan actual, que partió del C&W del otro grupo.
5. **Calcular escenario.** El servidor guarda el escenario y lanza `semana.py`. La
   sección **Estado** se actualiza cada 3 s con una barra de avance y el final del registro, en «Detalle técnico». Al terminar,
   muestra el enlace a la portada del escenario. **Detener el cálculo** la corta,
   con las corridas de `main.py` que haya lanzado.
6. **Escenarios anteriores** lista los escenarios de la carpeta, con sus cambios y el
   enlace a su portada.

Si la página se abre como archivo suelto, sin servidor, la pestaña muestra los
campos pero no puede correr. **Descargar parametros.json** sirve en los dos casos:
el archivo se corre después con `semana.py --parametros`.

La portada de un escenario tiene las mismas pestañas que cualquier otra. Su
subtítulo dice «escenario», y la pestaña Parámetros avisa qué valores cambiaron.
Allí, la columna «Cómo se obtuvo» describe el valor por defecto.

## 2. Qué se puede cambiar

Los parámetros editables están en `src/escenario.py` (`GRUPOS`), con su nombre, su
unidad y sus límites:

| Grupo | Parámetros |
|---|---|
| Vehículo y jornada | Capacidad, jornada, tiempo improductivo (%), recolección máxima por ruta, viajes al relleno por ruta, tiempo en el relleno (min), tiempo fijo por parada, tiempo de servicio por kg |
| Flota y camiones por día | Flota por horario, rutas por camión al día (1 o 2), holgura entre rutas de un camión (min) |
| Velocidades | Recolectando, traslado dentro de la zona, distancia de recolección (m), garaje o relleno → zona, zona → relleno, relleno → garaje |
| Combustible, mantenimiento y emisiones | Precio del diésel, rendimiento, mantenimiento y reparación, CO2 y CO por galón, precio del carbono |
| Personal | Choferes y recolectores por ruta, salarios, cargas del empleador (%), salario básico unificado, jornadas al mes |
| Algoritmo genético | Probabilidad de mutación, élite, grupo de padres, individuos de Clarke & Wright y su aleatoriedad, vecino más cercano y su aleatoriedad, paradas del barrio en el cruce |

Población, generaciones, parar sin mejora y semillas son opciones de la corrida, no
parámetros del escenario.

**Lo que no se puede cambiar:**
- **La basura.** La población, la GPC, el reparto entre zonas y esquinas
  (`REPARTO`) y los días acumulados se calculan con los datos
  ([02_demanda.md](02_demanda.md)).
- **Las paradas.** La fusión de esquinas a ≤ 80 m (`--fusion-m`) cambia los
  clientes, y la portada supone 80 m.
- **Las rutas de archivos, la penalización por exceso de flota, la reparación y los
  puntos de control.** No son parámetros del modelo.

**Unidades.** El formulario muestra algunos valores en otra unidad que
`config.py`, para que sean más fáciles de leer: los minutos (`LANDFILL_TIME_H`,
`HOLGURA_CAMION_H` están en horas), los porcentajes (las fracciones), los metros
(`COLLECTING_THRESHOLD_KM`) y los g/gal de CO. El archivo del escenario siempre
guarda la unidad de `config.py`. La columna `escala` de cada parámetro dice cómo
convertir: valor mostrado = valor en `config.py` × escala.

**Límites.** Cada parámetro tiene un mínimo y un máximo en la unidad mostrada.
Solo evitan valores sin sentido, o que rompen el programa (por ejemplo, una
capacidad de 0 t). No son valores recomendados. Los enteros (flota, viajes,
personas, individuos) no aceptan decimales. Rutas por camión admite 1 o 2, porque
`src/camiones.py` solo cuenta esos dos casos.

## 3. Uso desde la línea de comandos

El archivo de escenario es un JSON con los parámetros que cambian, en las unidades
de `config.py`:

```json
{"parametros": {"MAINTENANCE_USD_PER_KM": 0.97, "FUEL_PRICE_PER_GALLON": 3.2}}
```

```bash
python -X utf8 semana.py --parametros mantenimiento.json --carpeta resultados/mantenimiento \
    --population 20 --generations 5000 --sin-mejora 1000 --semillas 1 2 3 --paralelo 3
python -X utf8 main.py --zona 3 --dia primero --parametros mantenimiento.json
```

- `semana.py --parametros` aplica el escenario a todas las corridas, al resumen y a
  la portada. Si la carpeta todavía no tiene un `parametros.json`, guarda una copia
  ahí.
- Si no se da `--parametros` y la carpeta tiene un `parametros.json`, `semana.py`
  usa ese. Así, `--solo-resumen` o `--reportes` sobre la carpeta de un escenario
  usan los mismos valores con los que se corrió.
- `main.py --parametros` sirve para una corrida suelta.

## 4. Cómo funciona

```
pestaña Escenario ──POST /api/correr──► src/servidor.py (Corredor)
                                            │ guarda <carpeta>/escenarios/<nombre>/parametros.json
                                            ▼
                     semana.py --parametros parametros.json --carpeta <carpeta>/escenarios/<nombre>
                                            │ aplica el escenario a su CONFIG y pone VRP_PARAMETROS
                                            ▼
                     main.py (16 corridas por semilla) y reporte_rutas.py (--reportes)
                                            │ src/config.py aplica VRP_PARAMETROS al importarse
                                            ▼
                     JSON de cada corrida con "parametros", resumen y portada del escenario
```

- **`src/escenario.py`** define los parámetros editables y sus límites. Valida los
  valores, los aplica y lee y escribe el archivo. No importa `src.config` al
  cargarse, porque `config.py` lo importa.
- **`src/config.py`** guarda los valores por defecto en `POR_DEFECTO`, antes de
  aplicar nada. Si la variable de entorno `VRP_PARAMETROS` apunta a un archivo, lo
  aplica al importarse, antes de que otro módulo lea `CONFIG`. Así, todos los
  procesos que lanza `semana.py` usan los mismos valores, sin pasar cada parámetro
  por la línea de comandos. Un archivo que no existe, o con valores fuera de
  límites, detiene el programa con el error.
- **Los kernels compilados** (split, reparación, Clarke & Wright) reciben los
  parámetros como argumentos en cada llamada. No guardan valores de `CONFIG` al
  compilarse, así que la caché de numba sirve igual para cualquier escenario.
- **Trazabilidad.** El JSON de cada corrida de `main.py` guarda en `parametros` los
  que difieren del valor por defecto (`{}` si ninguno). El resumen (`src/semana.py`)
  compara esos valores con los suyos. Si alguna corrida se hizo con otros, el
  `.md` y la portada lo avisan, porque las cifras no serían comparables. Las
  corridas anteriores al Hito 11 no tienen `parametros`, y cuentan como valores por
  defecto.

**Carpeta de un escenario** (`<carpeta>/escenarios/<nombre>/`):

| Archivo | Qué es |
|---|---|
| `parametros.json` | Los parámetros que cambian, las opciones de la corrida y la fecha |
| `escenario.log` | Comando y salida de `semana.py` |
| `zona<Z>_<dia>_seed<N>.json` | Cada corrida, con `parametros` |
| `semana_seed<N>.md`, `.json`, `.html` | Resumen y portada del escenario |
| `reporte_rutas_zona<Z>_<dia>_seed<N>.html` | Página de rutas de la semilla elegida de cada zona y día |
| `registros/` | Salida de cada corrida, con corridas a la vez > 1 |

El servidor lanza `semana.py` con `--sin-reporte --reportes`: solo se genera la
página de rutas de la semilla elegida. Si existe, copia `clave_carto.js` a la
carpeta del escenario para que su portada tenga los mismos fondos.

## 5. API del servidor local

Solo con `semana.py --servir`. Las páginas de rutas (`reporte_rutas.py --servir`)
no la tienen.

| Petición | Qué hace |
|---|---|
| `GET /api/estado` | `{estado, nombre, minutos, registro, pagina, anteriores}`. `estado` puede ser `libre`, `corriendo`, `terminado`, `fallo` o `detenido`. `registro` son las últimas 40 líneas, y `pagina` es la portada del escenario, relativa a la carpeta servida |
| `POST /api/correr` | Cuerpo: `{"nombre", "parametros": {clave: valor en unidades de config.py}, "corrida": {"poblacion", "generaciones", "sin_mejora", "semillas": [...], "zonas": [...], "paralelo", "desde_actual"}}`. Responde 200 con el estado, 400 con la lista de errores o 409 si ya hay una corrida |
| `POST /api/detener` | Detiene la corrida en curso y los `main.py` que lanzó |

- **Una corrida a la vez.** Cada `main.py` carga el grafo, y varias corridas
  juntas compiten por la memoria.
- **Nombres.** Hasta 40 caracteres: letras sin tilde, números, `-` o `_`. Un nombre
  que ya existe se rechaza, para no mezclar las corridas de dos escenarios en la
  misma carpeta.
- **Seguridad.** El servidor escucha solo en `127.0.0.1`. Las peticiones a `/api/`
  deben traer el `Host` del servidor. Las `POST` también deben traer un `Origin`
  propio, si lo hay, y `Content-Type: application/json`. Así, otra página abierta
  en el navegador no puede lanzar corridas: una `POST` con JSON desde otro origen
  necesita un permiso (CORS) que el servidor no da. Además, todo pasa por la
  validación de `src/escenario.py`, y el comando se arma como una lista de
  argumentos, sin pasar por la consola.
- **Al cerrar el servidor** (Ctrl+C), la corrida en curso se detiene. Si no, sus
  procesos seguirían trabajando sin que nadie los vea.

## 6. Límites conocidos

- **Duración.** Una corrida desde la pestaña es la semana completa (16 corridas por
  semilla), y con el grafo común puede durar horas si la población y las
  generaciones son las de las corridas finales. Para probar, conviene usar pocas
  generaciones o una o dos zonas.
- **El progreso** cuenta las corridas terminadas, no el avance dentro de cada una.
- **Sin parámetros cruzados.** No se valida la relación entre parámetros. Por
  ejemplo, una recolección máxima mayor que la jornada efectiva es válida, pero no
  tiene efecto, porque la jornada limita antes.
- **La pestaña Parámetros de la portada de un escenario** muestra los valores del
  escenario, pero sus fuentes son las del valor por defecto.

## 7. Pruebas

`tests/test_escenario.py` (47 verificaciones) cubre:
- la validación y los cambios;
- el escenario en un proceso nuevo por `VRP_PARAMETROS`;
- el resumen y el aviso de parámetros distintos;
- `semana.py --solo-resumen` con el `parametros.json` de la carpeta;
- la pestaña Escenario de la portada;
- el servidor, con un proceso de prueba en lugar de `semana.py`: validación, una
  corrida a la vez, detener y escenarios anteriores;
- la API HTTP, incluidos los rechazos por origen y por tipo de contenido;
- `main.py --parametros` sobre el grafo sintético.

También se probó a mano, de punta a punta, con el grafo sintético en el lugar del
grafo común. Se lanzó un escenario desde el servidor (capacidad 10 t, diésel
3.5 USD/gal, zonas 1 y 5). La corrida terminó, generó la portada y las páginas de
rutas, y cada JSON guardó sus parámetros. La pestaña se revisó en el navegador.
