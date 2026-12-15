# =====================================================================
# app.py  - Pagina fastapi
# Para abrirla (dentro de la carpeta del proyecto):
#     uvicorn app:app --reload
# y en el navegador entra a:  http://127.0.0.1:8000
#
# Como funciona:
#   - GET  /            -> muestra la pagina (templates/index.html)
#   - Cada boton de la pagina es un <form> que hace un POST a una ruta.
#   - La ruta llama a la funcion de Python que corresponde y vuelve a
#     mostrar la pagina con el resultado.
# =====================================================================

import os

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from descargas import descargar_libros, libros_descargados
from similitudes import calcular_modelo
from palabras import libros_con_modelo, palabras_representativas
from recomendaciones import recomendar

CARPETA = os.path.dirname(os.path.abspath(__file__))

app = FastAPI(title="Proyecto PySpark - Libros de Gutenberg")
app.mount("/static", StaticFiles(directory=os.path.join(CARPETA, "static")), name="static")
plantillas = Jinja2Templates(directory=os.path.join(CARPETA, "templates"))


def mostrar_pagina(request, **datos):
    """Dibuja index.html con los datos que le pasemos."""
    datos["descargados"] = libros_descargados()
    datos["libros_modelo"] = libros_con_modelo()
    return plantillas.TemplateResponse(request, "index.html", datos)


@app.get("/", response_class=HTMLResponse)
def inicio(request: Request):
    return mostrar_pagina(request)


# ---------------- llama a descargar libros ----------------
@app.post("/descargar", response_class=HTMLResponse)
def descargar(request: Request, n: int = Form(...)):
    try:
        nuevos = descargar_libros(n)
        mensaje = f"Listo: se descargaron {len(nuevos)} libros nuevos."
    except Exception as error:
        mensaje = f"Error al descargar: {error}"
    return mostrar_pagina(request, mensaje_descarga=mensaje)


# ---------------- llama a calcular la matriz de similitudes ----------------
@app.post("/calcular", response_class=HTMLResponse)
def calcular(request: Request):
    try:
        total = calcular_modelo()
        mensaje = f"Listo: se calcularon los pesos y la matriz de {total} libros."
    except Exception as error:
        mensaje = f"Error: {error}"
    return mostrar_pagina(request, mensaje_calculo=mensaje)


# ---------------- llama a describir un libro ----------------
@app.post("/describir", response_class=HTMLResponse)
def describir(request: Request, libro: str = Form(...), n: int = Form(...)):
    palabras = palabras_representativas(libro, n)
    return mostrar_pagina(request, libro_descrito=libro, palabras=palabras)


# ---------------- llama a recomendar libros ----------------
@app.post("/recomendar", response_class=HTMLResponse)
def recomendar_libros(request: Request, libro: str = Form(...), n: int = Form(...)):
    recomendados = recomendar(libro, n)
    return mostrar_pagina(request, libro_gusta=libro, recomendados=recomendados)


# Tambien se puede abrir con:  python app.py
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
