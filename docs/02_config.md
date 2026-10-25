# Paso 2 — Configuración (`src/config.py`)

> **Vigencia (26 oct).** Documento de la migración. Después, la corrección 6 del
> informe integrado movió a `config.py` todos los parámetros que estaban escritos en
> el código (umbral de recolección, tiempo por kg, penalizaciones, proporciones de la
> población inicial, élite y padres como fracciones) y agregó `MAX_TRUCKS = 28`.
> `MAX_BASURA_SUBGRAFO` (60 t) **ya no es la meta de la demanda**: solo la usa
> `main.py --demanda heredada`; el programa calcula la demanda por población
> (`docs/13_demanda_poblacion.md`). Ver `docs/15_correcciones_ga_fase1.md`.
> En la fase 2 se agregaron los parámetros de la aptitud en costo (`APTITUD`,
> diésel, mantenimiento, emisiones, cargas de ley) y se retiró `COST_PER_KM`, que no
> se usaba: ver `docs/16_aptitud_costo.md`. Para el split se agregaron
> `DECODIFICACION` y `REPARAR` (`docs/17_split.md`).

## Qué hace
Centraliza todos los parámetros operativos, salariales y de ejecución del proyecto
en un único diccionario `CONFIG`, igual en espíritu al `config.py` original.

## Diferencias respecto al original
1. **Sin consola interactiva por ahora.** La función `request_config_from_console()`
   del original se quitó temporalmente; los valores se editan directamente en el
   diccionario. Se puede volver a agregar al final, cuando el resto del pipeline ya
   esté estable — no bloquea nada mientras tanto, y permite correr el proyecto en
   bucle sin tener que teclear valores cada vez.
2. **Rutas de archivo centralizadas**: se agregaron `GRAFO_ZONA_PATH` y
   `POLIGONO_ZONA_PATH`. En el original, cada script tenía su propia ruta
   hardcodeada (p. ej. `"data/grafo_limpio.graphml"` escrito directo dentro de
   `pipeline_compactación.py`). Ahora todo el que necesite el grafo lee
   `CONFIG['GRAFO_ZONA_PATH']` — si se cambia de zona de trabajo, se edita en un
   solo lugar.
3. **`POPULATION_SIZE` y `GENERATIONS` reducidos** (20 y 50, contra 60 y 2500 del
   original). Es a propósito, para que las pruebas durante el desarrollo (pasos 5-7)
   corran en segundos. Se suben a los valores de producción recién cuando el pipeline
   completo ya funciona de punta a punta con la zona urbana real.
4. **`MAX_BASURA_SUBGRAFO` queda marcado como provisional** (60.0 t). Es el mismo
   valor del original, pero documentado como pendiente: no es un dato medido, es un
   número de referencia. Hay que reemplazarlo por la cifra real de toneladas/día que
   reporta la EMAC antes de presentar resultados definitivos para toda la ciudad
   (ver hallazgo H4 del informe de revisión de código).

## Entradas / Salidas
No carga ni genera archivos — es solo un módulo de constantes que importan los demás
pasos.

## Pendiente / decisiones abiertas
- Confirmar con la EMAC el dato real de toneladas/día para reemplazar
  `MAX_BASURA_SUBGRAFO`.
- Decidir si la interfaz de consola interactiva se reincorpora al final, o si se
  reemplaza por argumentos de línea de comandos (más cómodo para pruebas
  automatizadas — ver plan de escalamiento, Prioridad 5 del informe).
