# =====================================================================
# similitudes.py  -  vectores de pesos y matriz de similitudes
#
# Usa PySpark (DataFrames) para:
#   1. Limpiar los libros: minusculas, sin string.punctuation, sin stopwords
#   2. Calcular el vector de pesos (TF-IDF) de cada libro
#   3. Calcular la matriz de similitudes (similitud coseno)
# y guarda los resultados en la carpeta "modelo" para describir y recomendar.
#
# Formulas (las mismas que en la tarea del buscador):
#   TF  = veces que sale la palabra en el libro / total de palabras del libro
#   IDF = ln(N / DF + 1)     N = numero de libros, DF = libros con esa palabra
#   peso = TF * IDF
#   similitud(A, B) = (A . B) / (|A| * |B|)
# =====================================================================

import json
import os
import string
import sys

import nltk
from nltk.corpus import stopwords

CARPETA = os.path.dirname(os.path.abspath(__file__))
CARPETA_LIBROS = os.path.join(CARPETA, "libros")
CARPETA_MODELO = os.path.join(CARPETA, "modelo")
CARPETA_PESOS = os.path.join(CARPETA_MODELO, "pesos")
ARCHIVO_SIMILITUDES = os.path.join(CARPETA_MODELO, "similitudes.json")


def obtener_stopwords():
    """Stopwords en ingles de nltk. La primera vez hay que descargarlas."""
    try:
        return stopwords.words("english")
    except LookupError:
        nltk.download("stopwords")
        return stopwords.words("english")


def iniciar_spark():
    # En Windows Spark necesita saber cual Python usar
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable

    from pyspark.sql import SparkSession
    spark = SparkSession.builder.appName("ProyectoPySpark") \
        .master("local[*]") \
        .config("spark.driver.memory", "2g") \
        .getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def calcular_modelo():
    """Calcula pesos y similitudes con PySpark y los guarda en disco."""
    from pyspark.sql import functions as F

    archivos = sorted(f for f in os.listdir(CARPETA_LIBROS) if f.endswith(".txt")) \
        if os.path.exists(CARPETA_LIBROS) else []
    if len(archivos) < 2:
        raise ValueError("Primero descarga al menos 2 libros.")

    # Leemos cada libro: una fila por libro -> (libro, texto)
    filas = []
    for archivo in archivos:
        with open(os.path.join(CARPETA_LIBROS, archivo), encoding="utf-8", errors="ignore") as f:
            filas.append((archivo[:-4], f.read()))
    N = len(filas)

    spark = iniciar_spark()
    try:
        libros = spark.createDataFrame(filas, "libro string, texto string")

        # ---------- 1. LIMPIEZA ----------
        # Patron con todos los signos de string.punctuation: [\!\"\#\$...]
        signos = "[" + "".join("\\" + c for c in string.punctuation) + "]"

        palabras = libros \
            .withColumn("texto", F.lower(F.col("texto"))) \
            .withColumn("texto", F.regexp_replace("texto", signos, "")) \
            .select("libro", F.explode(F.split("texto", "\\s+")).alias("palabra"))

        # Quitamos palabras vacias y stopwords (the, and, of, ...)
        palabras = palabras.filter(palabras.palabra != "") \
            .filter(~palabras.palabra.isin(obtener_stopwords()))

        # ---------- 2. VECTORES DE PESOS (TF-IDF) ----------
        # count = veces que sale cada palabra en cada libro
        conteos = palabras.groupBy("libro", "palabra").count()
        # total = cuantas palabras tiene cada libro
        totales = palabras.groupBy("libro").agg(F.count("*").alias("total"))
        # df = en cuantos libros aparece cada palabra
        df = conteos.groupBy("palabra").agg(F.count("*").alias("df"))

        pesos = conteos.join(totales, "libro").join(df, "palabra") \
            .withColumn("peso", (F.col("count") / F.col("total")) * F.log(N / F.col("df") + 1)) \
            .select("libro", "palabra", "peso") \
            .cache()

        # ---------- 3. MATRIZ DE SIMILITUDES (coseno) ----------
        # Norma de cada vector: raiz de la suma de los pesos al cuadrado
        normas = pesos.groupBy("libro") \
            .agg(F.sqrt(F.sum(F.col("peso") * F.col("peso"))).alias("norma"))

        # Unimos la tabla consigo misma por palabra para multiplicar los pesos
        # de dos libros distintos (libro_a < libro_b para no repetir parejas)
        a = pesos.select(F.col("libro").alias("libro_a"), "palabra", F.col("peso").alias("peso_a"))
        b = pesos.select(F.col("libro").alias("libro_b"), "palabra", F.col("peso").alias("peso_b"))
        productos = a.join(b, "palabra").filter(F.col("libro_a") < F.col("libro_b")) \
            .groupBy("libro_a", "libro_b") \
            .agg(F.sum(F.col("peso_a") * F.col("peso_b")).alias("punto"))

        na = normas.select(F.col("libro").alias("libro_a"), F.col("norma").alias("norma_a"))
        nb = normas.select(F.col("libro").alias("libro_b"), F.col("norma").alias("norma_b"))
        similitudes = productos.join(na, "libro_a").join(nb, "libro_b") \
            .withColumn("similitud", F.col("punto") / (F.col("norma_a") * F.col("norma_b")))

        # ---------- 4. GUARDAR EN DISCO ----------
        os.makedirs(CARPETA_PESOS, exist_ok=True)

        # 4a) Un archivo JSON por libro con su vector de pesos, de mayor a menor
        vectores = {}
        for fila in pesos.orderBy(F.col("peso").desc()).collect():
            vectores.setdefault(fila["libro"], []).append([fila["palabra"], round(fila["peso"], 8)])
        for libro, vector in vectores.items():
            with open(os.path.join(CARPETA_PESOS, libro + ".json"), "w", encoding="utf-8") as f:
                json.dump(vector, f, ensure_ascii=False)

        # 4b) La matriz completa N x N (diagonal = 1, es simetrica)
        nombres = [libro for libro, _ in filas]
        matriz = [[1.0 if i == j else 0.0 for j in range(N)] for i in range(N)]
        for fila in similitudes.collect():
            i = nombres.index(fila["libro_a"])
            j = nombres.index(fila["libro_b"])
            matriz[i][j] = matriz[j][i] = round(fila["similitud"], 6)

        with open(ARCHIVO_SIMILITUDES, "w", encoding="utf-8") as f:
            json.dump({"libros": nombres, "matriz": matriz}, f, ensure_ascii=False)

        return N
    finally:
        spark.stop()


# Prueba rapida:  python similitudes.py
if __name__ == "__main__":
    print("Libros procesados:", calcular_modelo())
