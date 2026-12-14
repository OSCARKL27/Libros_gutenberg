# =====================================================================
# palabras.py  -  describir un libro con sus palabras
#
# Lee el vector de pesos que guarda similitudes.py (modelo/pesos/<libro>.json).
# Ese vector ya esta ordenado de mayor a menor peso, asi que las palabras
# mas representativas son simplemente las primeras n.
# =====================================================================

import json
import os

from similitudes import ARCHIVO_SIMILITUDES, CARPETA_PESOS


def libros_con_modelo():
    """Libros que ya tienen pesos calculados (para la lista desplegable)."""
    if not os.path.exists(ARCHIVO_SIMILITUDES):
        return []
    with open(ARCHIVO_SIMILITUDES, encoding="utf-8") as f:
        return json.load(f)["libros"]


def palabras_representativas(libro, n):
    """Regresa una lista [(palabra, peso), ...] con las n de mayor peso."""
    ruta = os.path.join(CARPETA_PESOS, libro + ".json")
    with open(ruta, encoding="utf-8") as f:
        vector = json.load(f)
    return vector[:max(1, n)]


# Prueba rapida:  python palabras.py
if __name__ == "__main__":
    libros = libros_con_modelo()
    if libros:
        print(libros[0], palabras_representativas(libros[0], 10))
