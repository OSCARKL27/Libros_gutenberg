# =====================================================================
# recomendaciones.py  -  recomendar libros parecidos
#
# Lee la matriz de similitudes que guarda similitudes.py
# (modelo/similitudes.json). La fila del libro elegido dice que tanto
# se parece a cada uno de los demas; ordenamos y tomamos los n mejores.
# =====================================================================

import json

from similitudes import ARCHIVO_SIMILITUDES


def recomendar(libro, n):
    """Regresa una lista [(libro, similitud), ...] con los n mas parecidos."""
    with open(ARCHIVO_SIMILITUDES, encoding="utf-8") as f:
        datos = json.load(f)

    libros = datos["libros"]
    fila = datos["matriz"][libros.index(libro)]

    # Juntamos cada libro con su similitud, quitando el mismo libro
    parecidos = [(otro, sim) for otro, sim in zip(libros, fila) if otro != libro]
    parecidos.sort(key=lambda x: x[1], reverse=True)
    return parecidos[:max(1, n)]


# Prueba rapida:  python recomendaciones.py
if __name__ == "__main__":
    with open(ARCHIVO_SIMILITUDES, encoding="utf-8") as f:
        primero = json.load(f)["libros"][0]
    print(primero, recomendar(primero, 5))
