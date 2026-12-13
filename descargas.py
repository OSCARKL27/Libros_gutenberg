# =====================================================================
# descargas.py  -  descarga los libros del Top 100 de Gutenberg
#
# Aqui NO se usa PySpark, solo:
#   - requests      -> para pedir las paginas web
#   - BeautifulSoup -> para leer el HTML y encontrar los links
# =====================================================================

import os
import re
import time

import requests
from bs4 import BeautifulSoup

URL_BASE = "https://www.gutenberg.org"
URL_TOP100 = URL_BASE + "/browse/scores/top"

# Carpeta donde se guardan los libros (junto a este archivo)
CARPETA = os.path.dirname(os.path.abspath(__file__))
CARPETA_LIBROS = os.path.join(CARPETA, "libros")

# Gutenberg pide que nos identifiquemos
HEADERS = {"User-Agent": "ProyectoPySpark-Escolar/1.0""(estudiante UAS; contacto: windedwriter@gmail.com)"}


def obtener_top100():
    """Lee la pagina del Top 100 y regresa una lista de (id, titulo)."""
    pagina = requests.get(URL_TOP100, headers=HEADERS, timeout=30)
    soup = BeautifulSoup(pagina.text, "html.parser")

    # La pagina tiene varias listas; usamos "Top 100 EBooks yesterday"
    titulo = soup.find("h2", id="books-last1")
    lista = titulo.find_next("ol")

    libros = []
    for enlace in lista.find_all("a"):
        href = enlace["href"]                     # ejemplo: /ebooks/1342
        if href.startswith("/ebooks/"):
            id_libro = href.split("/")[-1]
            texto = enlace.text                   # "Pride and Prejudice by Jane Austen (5000)"
            texto = re.sub(r"\s*\(\d+\)$", "", texto)   # quitamos "(5000)"
            nombre = texto.split(" by ")[0]             # quitamos el autor
            libros.append((id_libro, nombre))
    return libros


def link_txt(id_libro):
    """Entra a la pagina del libro y busca el link de la version .txt"""
    pagina = requests.get(f"{URL_BASE}/ebooks/{id_libro}", headers=HEADERS, timeout=30)
    soup = BeautifulSoup(pagina.text, "html.parser")

    # El link del txt tiene el atributo type="text/plain; charset=utf-8"
    enlace = soup.find("a", type=re.compile("^text/plain"))
    if enlace is None:
        return None
    return URL_BASE + enlace["href"]


def nombre_archivo(id_libro, nombre):
    """Windows no acepta estos simbolos en los nombres: \\ / : * ? " < > |"""
    limpio = re.sub(r'[\\/:*?"<>|]', "", nombre).strip()[:80]
    return f"{id_libro}_{limpio}.txt"


def descargar_libros(n):
    """
    Descarga los primeros n libros (que tengan .txt) del Top 100.
    Regresa la lista de libros nuevos que se descargaron.
    """
    os.makedirs(CARPETA_LIBROS, exist_ok=True)
    n = max(1, min(n, 100))

    nuevos = []
    contador = 0
    for id_libro, nombre in obtener_top100():
        if contador == n:
            break

        ruta = os.path.join(CARPETA_LIBROS, nombre_archivo(id_libro, nombre))

        # Si ya lo teniamos, no lo volvemos a bajar (pero si cuenta)
        if os.path.exists(ruta):
            contador += 1
            continue

        url = link_txt(id_libro)
        if url is None:
            print("No tiene version txt:", nombre)
            continue

        texto = requests.get(url, headers=HEADERS, timeout=60).text
        with open(ruta, "w", encoding="utf-8") as archivo:
            archivo.write(texto)

        print("Descargado:", nombre)
        nuevos.append(nombre)
        contador += 1
        time.sleep(1)   # esperamos 1 segundo para no saturar a Gutenberg

    return nuevos


def libros_descargados():
    """Lista de libros que hay en la carpeta (sin el .txt)."""
    if not os.path.exists(CARPETA_LIBROS):
        return []
    return sorted(f[:-4] for f in os.listdir(CARPETA_LIBROS) if f.endswith(".txt"))


# Prueba rapida:  python descargas.py
if __name__ == "__main__":
    print(descargar_libros(100))
