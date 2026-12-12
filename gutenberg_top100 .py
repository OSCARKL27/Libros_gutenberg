#!/usr/bin/env python3

import argparse
import csv
import io
import logging
import re
import sys
import tarfile
import time
import zipfile
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE = "https://www.gutenberg.org"
TOP_URL = f"{BASE}/browse/scores/top"


USER_AGENT = (
    "ProyectoEscolar-Scraper/1.0 "
    "(estudiante UAS; contacto: windedwriter@gmail.com)"
)

PERIODOS = {
    "last1": "books-last1",    # ayer
    "last7": "books-last7",    # ultimos 7 dias
    "last30": "books-last30",  # ultimos 30 dias
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("gutenberg")



def obtener_top(sesion, periodo="last30", limite=100):
    """Devuelve una lista de dicts con los libros mas descargados."""
    log.info("Descargando la pagina Top 100 (%s)...", periodo)
    resp = sesion.get(TOP_URL, timeout=20)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")

    ancla = soup.find("h2", id=PERIODOS[periodo])
    if ancla is None:
        raise RuntimeError(
            f"No se encontro la seccion '{PERIODOS[periodo]}'. "
            "Puede que Gutenberg haya cambiado el HTML."
        )

    lista = ancla.find_next("ol")
    if lista is None:
        raise RuntimeError("No hay un <ol> despues del encabezado.")

    libros = []
    for pos, enlace in enumerate(lista.select("li > a[href]"), start=1):
        href = enlace["href"]

        m_id = re.search(r"/ebooks/(\d+)", href)
        if not m_id:
            continue

        texto = enlace.get_text(strip=True)
        titulo, autor, descargas = _partir_texto(texto)

        libros.append({
            "posicion": pos,
            "id": int(m_id.group(1)),
            "titulo": titulo,
            "autor": autor,
            "descargas": descargas,
            "url": urljoin(BASE, href),
        })

        if len(libros) >= limite:
            break

    log.info("Se extrajeron %d libros.", len(libros))
    return libros


def _partir_texto(texto):
    """
    'Moby Dick; Or, The Whale by Herman Melville (190821)'
        -> ('Moby Dick; Or, The Whale', 'Herman Melville', 190821)

    Algunas entradas no traen autor, por eso los valores por defecto.
    """
    descargas = None
    m = re.search(r"\((\d+)\)\s*$", texto)
    if m:
        descargas = int(m.group(1))
        texto = texto[:m.start()].strip()

    if " by " in texto:
        titulo, autor = texto.rsplit(" by ", 1)
    else:
        titulo, autor = texto, ""

    return titulo.strip(), autor.strip(), descargas



class Almacen:
    """Interfaz comun: existe(), guardar(), cerrar()."""

    def existe(self, nombre):
        return False

    def guardar(self, nombre, datos):
        raise NotImplementedError

    def cerrar(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.cerrar()


class AlmacenZip(Almacen):
    """
    Abre el ZIP en modo 'a' (append), asi que el script es reanudable:
    si lo cortas a la mitad y lo vuelves a correr, sigue donde iba.
    """

    def __init__(self, ruta):
        self.ruta = Path(ruta)
        ya_existe = self.ruta.exists()
        self.zf = zipfile.ZipFile(
            self.ruta, "a" if ya_existe else "w",
            compression=zipfile.ZIP_DEFLATED, compresslevel=9,
        )
        self._nombres = set(self.zf.namelist())
        if ya_existe:
            log.info("Continuando sobre %s (%d entradas previas)",
                     self.ruta.name, len(self._nombres))

    def existe(self, nombre):
        return nombre in self._nombres

    def guardar(self, nombre, datos):
        self.zf.writestr(nombre, datos)
        self._nombres.add(nombre)

    def cerrar(self):
        self.zf.close()


class AlmacenTarGz(Almacen):
    """
    tar.gz no permite agregar entradas a un archivo ya comprimido,
    asi que cada corrida lo genera desde cero. Comprime un poco mejor.
    """

    def __init__(self, ruta):
        self.ruta = Path(ruta)
        self.tf = tarfile.open(self.ruta, "w:gz", compresslevel=9)

    def guardar(self, nombre, datos):
        info = tarfile.TarInfo(name=nombre)
        info.size = len(datos)
        info.mtime = int(time.time())
        self.tf.addfile(info, io.BytesIO(datos))

    def cerrar(self):
        self.tf.close()


class AlmacenCarpeta(Almacen):
    """Sin comprimir, por si el profe quiere ver los archivos sueltos."""

    def __init__(self, ruta):
        self.ruta = Path(ruta)
        self.ruta.mkdir(parents=True, exist_ok=True)

    def existe(self, nombre):
        f = self.ruta / nombre
        return f.exists() and f.stat().st_size > 0

    def guardar(self, nombre, datos):
        destino = self.ruta / nombre
        destino.parent.mkdir(parents=True, exist_ok=True)
        parcial = destino.with_suffix(destino.suffix + ".part")
        parcial.write_bytes(datos)
        parcial.rename(destino)  # escritura atomica


def crear_almacen(modo, base):
    if modo == "zip":
        return AlmacenZip(f"{base}.zip")
    if modo == "targz":
        return AlmacenTarGz(f"{base}.tar.gz")
    return AlmacenCarpeta(base)



def urls_candidatas(book_id, formato):
    """Gutenberg sirve los archivos en rutas predecibles; probamos en orden."""
    if formato == "epub":
        return [
            f"{BASE}/cache/epub/{book_id}/pg{book_id}-images.epub",
            f"{BASE}/cache/epub/{book_id}/pg{book_id}.epub",
            f"{BASE}/ebooks/{book_id}.epub.images",
        ]
    return [
        f"{BASE}/cache/epub/{book_id}/pg{book_id}.txt",
        f"{BASE}/ebooks/{book_id}.txt.utf-8",
        f"{BASE}/files/{book_id}/{book_id}-0.txt",
    ]


def nombre_archivo(libro, formato):
    slug = re.sub(r"[^\w\s-]", "", libro["titulo"], flags=re.UNICODE)
    slug = re.sub(r"\s+", "_", slug).strip("_")[:60] or "sin_titulo"
    ext = "epub" if formato == "epub" else "txt"
    return f"libros/{libro['posicion']:03d}_{libro['id']}_{slug}.{ext}"


def descargar_bytes(sesion, book_id, formato):
    """Devuelve el contenido del libro en bytes, o None si fallan las URLs."""
    for url in urls_candidatas(book_id, formato):
        try:
            r = sesion.get(url, timeout=45)
            if r.status_code == 200 and r.content:
                return r.content
        except requests.RequestException as e:
            log.debug("Fallo %s: %s", url, e)
    return None


def csv_en_memoria(libros):
    """Genera el CSV como bytes para meterlo dentro del comprimido."""
    campos = ["posicion", "id", "titulo", "autor", "descargas", "url", "archivo"]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=campos, extrasaction="ignore")
    w.writeheader()
    w.writerows(libros)
    # BOM para que Excel abra bien los acentos.
    return buf.getvalue().encode("utf-8-sig")



def main():
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--periodo", choices=PERIODOS, default="last30",
                   help="ventana del ranking (default: last30)")
    p.add_argument("--limite", type=int, default=100,
                   help="cuantos libros descargar (default: 100)")
    p.add_argument("--formato", choices=["txt", "epub"], default="txt")
    p.add_argument("--comprimir", choices=["zip", "targz", "ninguno"],
                   default="zip", help="tipo de salida (default: zip)")
    p.add_argument("--salida", default=None,
                   help="nombre base sin extension "
                        "(default: gutenberg_top100_<periodo>)")
    p.add_argument("--delay", type=float, default=3.0,
                   help="segundos de espera entre descargas (default: 3)")
    args = p.parse_args()

    base = args.salida or f"gutenberg_top100_{args.periodo}"

    with requests.Session() as sesion:
        sesion.headers.update({"User-Agent": USER_AGENT})

        try:
            libros = obtener_top(sesion, args.periodo, args.limite)
        except (requests.RequestException, RuntimeError) as e:
            log.error("No se pudo obtener el ranking: %s", e)
            return 1

        crudo = 0
        with crear_almacen(args.comprimir, base) as almacen:
            for i, libro in enumerate(libros):
                nombre = nombre_archivo(libro, args.formato)
                libro["archivo"] = nombre

                if almacen.existe(nombre):
                    log.info("[%3d] ya esta, se omite: %s",
                             libro["posicion"], Path(nombre).name)
                    continue

                datos = descargar_bytes(sesion, libro["id"], args.formato)
                if datos is None:
                    log.warning("[%3d] NO se pudo descargar (id=%s)",
                                libro["posicion"], libro["id"])
                    libro["archivo"] = ""
                else:
                    almacen.guardar(nombre, datos)
                    crudo += len(datos)
                    log.info("[%3d] OK  %-45.45s %7.0f KB",
                             libro["posicion"], libro["titulo"],
                             len(datos) / 1024)

                if i < len(libros) - 1:
                    time.sleep(args.delay)


            almacen.guardar(f"top100_{args.periodo}.csv", csv_en_memoria(libros))

    exitos = sum(1 for l in libros if l.get("archivo"))

    if args.comprimir == "ninguno":
        log.info("Listo: %d/%d archivos en %s/", exitos, len(libros), base)
    else:
        salida = Path(f"{base}.zip" if args.comprimir == "zip"
                      else f"{base}.tar.gz")
        final = salida.stat().st_size
        ratio = (1 - final / crudo) * 100 if crudo else 0
        log.info("Listo: %d/%d libros en %s (%.1f MB, %.0f%% de ahorro)",
                 exitos, len(libros), salida.name, final / 1024 / 1024, ratio)

    return 0


if __name__ == "__main__":
    sys.exit(main())
