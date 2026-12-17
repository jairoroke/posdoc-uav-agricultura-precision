#!/usr/bin/env python3
"""Muestra aleatoria reproducible de pares imagen + .xml (Pascal VOC) de un .rar de KaraAgro.

Paso 1: inventario de todas las entradas (las .xml se leen para contar sus cajas).
Paso 2: se sortean N pares con al menos una caja (semilla fija) y se copian, sin
recomprimir, a archivos .zip de tamaño acotado, con el SHA-256 de cada archivo.

Uso:
  python3 extraer_muestra.py ARCHIVO.rar CARPETA_SALIDA --etiqueta faw05 [--n 300]
      [--semilla 42] [--max-mb 380]
Salidas en CARPETA_SALIDA:
  inventario_<etiqueta>.csv  todos los pares del archivo con sus etiquetas
  muestra_<etiqueta>.csv     pares sorteados, SHA-256 y .zip donde quedaron
  muestra_<etiqueta>_<k>.zip pares sorteados (ruta interna: <etiqueta>/<ruta en el .rar>)
  resumen_<etiqueta>.json    conteos y tiempos
"""
import argparse
import csv
import hashlib
import io
import json
import os
import random
import time
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter

import libarchive

EXT_IMAGEN = {".jpg", ".jpeg", ".png"}


def leer(entrada) -> bytes:
    buf = io.BytesIO()
    for bloque in entrada.get_blocks():
        buf.write(bloque)
    return buf.getvalue()


def cajas_voc(datos: bytes):
    raiz = ET.fromstring(datos)
    nombres = [(o.findtext("name") or "").strip() for o in raiz.iter("object")]
    return nombres, (raiz.findtext("size/width") or ""), (raiz.findtext("size/height") or "")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("archivo")
    ap.add_argument("salida")
    ap.add_argument("--etiqueta", required=True)
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--semilla", type=int, default=42)
    ap.add_argument("--max-mb", type=float, default=380.0)
    a = ap.parse_args()
    os.makedirs(a.salida, exist_ok=True)
    t0 = time.time()

    # ---- paso 1: inventario
    imagenes, xmls, repetidas = {}, {}, []
    with libarchive.file_reader(a.archivo) as arc:
        for e in arc:
            if not e.isfile:
                continue
            ruta = e.pathname
            base, ext = os.path.splitext(ruta)
            ext = ext.lower()
            if ext in EXT_IMAGEN:
                if base in imagenes:
                    repetidas.append(ruta)
                imagenes[base] = (ruta, e.size)
            elif ext == ".xml":
                datos = leer(e)
                try:
                    nombres, ancho, alto = cajas_voc(datos)
                    error = ""
                except ET.ParseError as ex:
                    nombres, ancho, alto, error = [], "", "", str(ex)
                xmls[base] = (ruta, e.size, nombres, ancho, alto, error)
    t1 = time.time()

    bases = sorted(set(imagenes) | set(xmls))
    with open(os.path.join(a.salida, f"inventario_{a.etiqueta}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["base", "imagen", "bytes_imagen", "xml", "n_cajas", "etiquetas", "ancho_xml", "alto_xml", "error_xml"])
        for b in bases:
            im = imagenes.get(b, ("", ""))
            x = xmls.get(b)
            if x:
                cont = Counter(x[2])
                w.writerow([b, im[0], im[1], x[0], len(x[2]), ";".join(f"{k}:{v}" for k, v in sorted(cont.items())), x[3], x[4], x[5]])
            else:
                w.writerow([b, im[0], im[1], "", "", "", "", "", ""])

    elegibles = sorted(b for b in bases if b in imagenes and b in xmls and xmls[b][2] and not xmls[b][5])
    rng = random.Random(a.semilla)
    sorteo = sorted(rng.sample(elegibles, min(a.n, len(elegibles))))
    elegidos = set(sorteo)

    # ---- paso 2: copia de los pares sorteados a .zip acotados
    limite = int(a.max_mb * 1024 * 1024)
    k, tam_zip, zf = 0, 0, None
    filas = {b: {"base": b} for b in sorteo}

    def abrir_zip():
        nonlocal k, tam_zip, zf
        if zf is not None:
            zf.close()
        k += 1
        tam_zip = 0
        zf = zipfile.ZipFile(os.path.join(a.salida, f"muestra_{a.etiqueta}_{k}.zip"), "w", compression=zipfile.ZIP_STORED)

    abrir_zip()
    with libarchive.file_reader(a.archivo) as arc:
        for e in arc:
            if not e.isfile:
                continue
            ruta = e.pathname
            base, ext = os.path.splitext(ruta)
            if base not in elegidos:
                continue
            ext = ext.lower()
            if ext in EXT_IMAGEN and imagenes[base][0] != ruta:
                continue  # copia repetida con otra extensión: solo la registrada en el inventario
            datos = leer(e)
            if tam_zip and tam_zip + len(datos) > limite:
                abrir_zip()
            zf.writestr(f"{a.etiqueta}/{ruta}", datos)
            tam_zip += len(datos)
            tipo = "xml" if ext == ".xml" else "imagen"
            filas[base][tipo] = ruta
            filas[base][f"bytes_{tipo}"] = len(datos)
            filas[base][f"sha256_{tipo}"] = hashlib.sha256(datos).hexdigest()
            filas[base][f"zip_{tipo}"] = os.path.basename(zf.filename)
    zf.close()
    t2 = time.time()

    campos = ["base", "imagen", "bytes_imagen", "sha256_imagen", "zip_imagen", "xml", "bytes_xml", "sha256_xml", "zip_xml"]
    with open(os.path.join(a.salida, f"muestra_{a.etiqueta}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        for b in sorteo:
            w.writerow({c: filas[b].get(c, "") for c in campos})

    todas = Counter(n for b in bases if b in xmls for n in xmls[b][2])
    en_muestra = Counter(n for b in sorteo for n in xmls[b][2])
    incompletos = [b for b in sorteo if "imagen" not in filas[b] or "xml" not in filas[b]]
    resumen = {
        "archivo": os.path.basename(a.archivo), "etiqueta": a.etiqueta, "semilla": a.semilla, "n_pedido": a.n,
        "imagenes": len(imagenes), "xml": len(xmls), "pares": sum(1 for b in bases if b in imagenes and b in xmls),
        "pares_con_cajas": len(elegibles), "xml_sin_cajas": sum(1 for b in xmls if not xmls[b][2] and not xmls[b][5]),
        "xml_con_error": sum(1 for b in xmls if xmls[b][5]), "imagenes_sin_xml": sum(1 for b in imagenes if b not in xmls),
        "xml_sin_imagen": sum(1 for b in xmls if b not in imagenes), "extension_repetida": repetidas,
        "en_muestra": len(sorteo), "pares_incompletos_en_muestra": incompletos,
        "cajas_por_etiqueta_archivo": dict(sorted(todas.items())), "cajas_por_etiqueta_muestra": dict(sorted(en_muestra.items())),
        "zips": k, "segundos_inventario": round(t1 - t0, 1), "segundos_copia": round(t2 - t1, 1),
    }
    with open(os.path.join(a.salida, f"resumen_{a.etiqueta}.json"), "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=1)
    print(json.dumps({k2: v for k2, v in resumen.items() if k2 not in ("extension_repetida",)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
