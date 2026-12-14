# Proyecto PySpark: libros de Gutenberg

Aplicación web hecha con **FastAPI** que descarga libros del Top 100 de
[Project Gutenberg](https://www.gutenberg.org/), calcula sus vectores de pesos
(TF-IDF) y su matriz de similitudes con **PySpark**, describe cada libro con sus
palabras más representativas y recomienda libros parecidos.

## Requisitos

- Python 3.10 o más nuevo
- Java 17 o más nuevo (lo necesita Spark). Revisa con `java -version`.

## Instalar

```
pip install -r requirements.txt
```

## Correr la página

```
uvicorn app:app --reload
```

Abre <http://127.0.0.1:8000> en el navegador y usa los botones en orden.

## Partes del proyecto

### Parte 1: descargar libros (`descargas.py`)
Con `requests` y `BeautifulSoup` se lee la página del Top 100, se toma la
lista "Top 100 EBooks yesterday" y, por cada libro, se entra a su página para
encontrar el link de la versión `.txt`. Los libros se guardan en `libros/`.
No usa PySpark.

### Parte 2: matriz de similitudes (`similitudes.py`)
Con DataFrames de PySpark:
1. Todo a minúsculas, se quitan los signos de `string.punctuation` y las
   stopwords en inglés de `nltk`.
2. `TF = veces que sale la palabra / total de palabras del libro`
3. `IDF = ln(N / DF + 1)` donde `N` es el número de libros y `DF` en cuántos
   libros aparece la palabra.
4. `peso = TF * IDF` (vector de pesos de cada libro).
5. Similitud coseno entre cada par de libros: `(A · B) / (|A| |B|)`.

Se guarda en disco:
- `modelo/pesos/<libro>.json`: el vector de pesos del libro, de mayor a menor.
- `modelo/similitudes.json`: la lista de libros y la matriz N x N.

### Parte 3: describir un libro (`palabras.py`)
Lee `modelo/pesos/<libro>.json` y regresa las primeras `n` palabras (las de
mayor peso).

### Parte 4: recomendar libros (`recomendaciones.py`)
Lee `modelo/similitudes.json`, toma la fila del libro elegido, quita el mismo
libro y regresa los `n` con mayor similitud.
