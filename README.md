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
