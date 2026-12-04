"""
src/evaluador.py
=================
Evaluación de la población del algoritmo genético sin trabajo repetido (Hito 9).

El algoritmo trabaja con cromosomas como arreglos de posiciones en la matriz de
distancias (split.preparar(vrp)['pos']), en vez de listas de nodos del grafo. Así la
reparación y el split reciben el arreglo directamente, sin convertir nodo por nodo
en cada evaluación.

  - Caché: un cromosoma ya evaluado en esta generación o en la anterior no se vuelve
    a reparar ni a evaluar (la élite que no cambia y los hijos repetidos). La
    reparación y el split son deterministas, así que el resultado es el mismo.
  - Las rutas (listas de nodos) solo se arman para la mejor solución.

Da exactamente las mismas soluciones que la evaluación anterior
(repair_chromosome + evaluate_chromosome); lo comprueba tests/test_rendimiento.py.
"""
import numpy as np

from src.costos import aptitud
from src.reparacion_numba import repair_posiciones
from src.split import decodificar_pos, preparar, rutas_pos


class Evaluador:
    def __init__(self, vrp, reparar=True):
        self.vrp = vrp
        self.reparar = reparar
        d = preparar(vrp)
        self.pos, self.nodos = d['pos'], d['nodos']
        self._actual, self._anterior = {}, {}
        self.evaluados = 0
        self.repetidos = 0

    def a_posiciones(self, individuo):
        """Lista de nodos -> arreglo de posiciones."""
        return np.fromiter((self.pos[n] for n in individuo), np.int64, len(individuo))

    def a_nodos(self, perm):
        return [self.nodos[i] for i in perm]

    def nueva_generacion(self):
        """La caché guarda la generación actual y la anterior."""
        self._anterior, self._actual = self._actual, {}

    def evaluar(self, perm):
        """(aptitud, reparado, km, rutas, ji, descarga) del cromosoma `perm`
        (posiciones). `reparado` es el cromosoma que pasa a la siguiente generación."""
        clave = perm.tobytes()
        r = self._actual.get(clave)
        if r is None:
            r = self._anterior.get(clave)
            if r is None:
                rep = repair_posiciones(perm, self.vrp) if self.reparar else perm
                km, ji, descarga = decodificar_pos(rep, self.vrp)
                n = len(ji) - 1
                r = (aptitud(km, n), rep, km, n, ji, descarga)
                self.evaluados += 1
            else:
                self.repetidos += 1
            self._actual[clave] = r
        else:
            self.repetidos += 1
        return r

    def rutas(self, r):
        """Rutas (nodos del grafo) de un resultado de evaluar()."""
        return rutas_pos(r[1], r[4], r[5], self.vrp)
