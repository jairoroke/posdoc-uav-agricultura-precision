#!/usr/bin/env python3
"""Prepara la muestra KaraAgro (ka-v0.1) para curar_dataset.py y para el recorte de teselas.

1. Lee cada par directamente de los .zip de la muestra (sin extraerlos a disco) y verifica
   el SHA-256 de cada archivo contra muestra_<etiqueta>.csv.
2. Lee cada .xml (Pascal VOC), comprueba que su tamaño coincida con el de la imagen y deja
   la imagen en <salida>/imagenes/<etiqueta>_<nombre>.jpg sin rotación EXIF pendiente
   (copia exacta cuando no hace falta tocarla). En KaraAgro las cajas siguen la orientación
   de pantalla (EXIF aplicado): con EXIF 5-8 lo prueban las dimensiones del xml y con EXIF 3
   lo confirmó una revisión visual de 4 imágenes; por eso, por omisión, EXIF 2-4 se rota igual.
3. Escribe <salida>/anotaciones.json (todas las cajas con su categoría original),
   <salida>/imagenes.csv (una fila por imagen) y las etiquetas YOLO del detector en
   <salida>/etiquetas_ka/ con los ids de clases_ka.txt. Huevo, larva y maíz sano no son
   cajas del detector (tabla 2 del reporte A9); una imagen sin cajas del detector queda
   con archivo vacío, es decir, como fondo.

Uso: python3 preparar_ka.py --muestra CARPETA_ZIPS_Y_CSV --salida CARPETA
"""
import argparse
import csv
import hashlib
import io
import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps

CLASES_DETECTOR = ["fall-armyworm-larval-damage", "fall-armyworm-frass", "maize-streak-disease"]
EXCLUIDAS_DETECTOR = {"fall-armyworm-egg", "fall-armyworm-larva", "healthy-maize"}
ROTAN_EJES = {5, 6, 7, 8}  # orientaciones EXIF que intercambian ancho y alto


def sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def indexar(zips):
    """Nombre interno -> (ZipFile abierto, ZipInfo) de todos los .zip de la muestra."""
    indice, abiertos = {}, []
    for z in zips:
        zf = zipfile.ZipFile(z)
        abiertos.append(zf)
        for info in zf.infolist():
            indice[info.filename] = (zf, info)
    return indice, abiertos


def leer_voc(datos: bytes):
    raiz = ET.fromstring(datos)
    ancho = int(float(raiz.findtext("size/width") or 0))
    alto = int(float(raiz.findtext("size/height") or 0))
    cajas = []
    for o in raiz.iter("object"):
        bb = o.find("bndbox")
        if bb is None:
            continue
        v = [float(bb.findtext(k) or "nan") for k in ("xmin", "ymin", "xmax", "ymax")]
        cajas.append({"clase_ka": (o.findtext("name") or "").strip(), "xmin": v[0], "ymin": v[1], "xmax": v[2], "ymax": v[3]})
    return ancho, alto, cajas


def nombre_seguro(texto: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", texto).strip("_")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--muestra", required=True, help="carpeta con muestra_<etiqueta>_<k>.zip y muestra_<etiqueta>.csv")
    ap.add_argument("--salida", required=True)
    ap.add_argument("--orientacion-ambigua", choices=("pantalla", "excluir"), default="pantalla",
                    help="EXIF 2-4 (no cambia ancho y alto): suponer que el xml está en la orientación de pantalla "
                         "(como en las orientaciones 5-8, donde las dimensiones lo prueban) o excluir la imagen")
    a = ap.parse_args()
    muestra, salida = Path(a.muestra), Path(a.salida)
    dir_img, dir_lab = salida / "imagenes", salida / "etiquetas_ka"
    for d in (dir_img, dir_lab):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)

    zips = sorted(muestra.glob("muestra_*_*.zip"))
    indice, abiertos = indexar(zips)
    n_ext = len(indice)

    filas, anotaciones, problemas = [], [], Counter()
    nombres_usados = set()
    cajas_det, cajas_todas, recortadas, degeneradas = Counter(), Counter(), 0, 0
    for csv_muestra in sorted(muestra.glob("muestra_*.csv")):
        etiqueta = csv_muestra.stem[len("muestra_"):]
        with open(csv_muestra, newline="", encoding="utf-8") as f:
            pares = list(csv.DictReader(f))
        for p in pares:
            clave_img, clave_xml = f"{etiqueta}/{p['imagen']}", f"{etiqueta}/{p['xml']}"
            fila = {"etiqueta": etiqueta, "origen": p["imagen"], "sha256": p["sha256_imagen"]}
            if clave_img not in indice or clave_xml not in indice:
                fila.update(accion="excluida", motivo="falta la imagen o el xml en los .zip")
                problemas[fila["motivo"]] += 1
                filas.append(fila)
                continue
            datos_img = indice[clave_img][0].read(indice[clave_img][1])
            datos_xml = indice[clave_xml][0].read(indice[clave_xml][1])
            if sha256(datos_img) != p["sha256_imagen"] or sha256(datos_xml) != p["sha256_xml"]:
                fila.update(accion="excluida", motivo="SHA-256 distinto al del manifiesto")
                problemas[fila["motivo"]] += 1
                filas.append(fila)
                continue
            ancho_xml, alto_xml, cajas = leer_voc(datos_xml)
            with Image.open(io.BytesIO(datos_img)) as im:
                w, h = im.size
                formato = im.format
                orient = im.getexif().get(0x0112) or 1
                if (ancho_xml, alto_xml) == (w, h) and orient == 1:
                    accion = "copia exacta"
                elif orient in ROTAN_EJES and (ancho_xml, alto_xml) == (h, w):
                    accion = "rotada según EXIF (el xml está en la orientación de pantalla)"
                elif orient != 1 and orient not in ROTAN_EJES and (ancho_xml, alto_xml) == (w, h):
                    if a.orientacion_ambigua == "excluir":
                        accion = None
                        motivo = f"orientación EXIF {orient} ambigua (no cambia las dimensiones)"
                    else:
                        accion = "rotada según EXIF (orientación que no cambia dimensiones; se supone pantalla)"
                elif orient in ROTAN_EJES and (ancho_xml, alto_xml) == (w, h):
                    accion = "EXIF quitado (el xml está en la orientación almacenada)"
                else:
                    accion = None
                    motivo = f"tamaño del xml {ancho_xml}x{alto_xml} distinto de la imagen {w}x{h} (EXIF {orient})"
                if accion is None:
                    fila.update(accion="excluida", motivo=motivo, ancho=w, alto=h, orientacion_exif=orient)
                    problemas[motivo.split(" (")[0] if "ambigua" in motivo else "tamaño del xml distinto"] += 1
                    filas.append(fila)
                    continue
                base = nombre_seguro(f"{etiqueta}_{Path(p['imagen']).stem}")
                nombre, i = base, 1
                while nombre in nombres_usados:
                    i += 1
                    nombre = f"{base}_{i}"
                nombres_usados.add(nombre)
                ext = ".png" if formato == "PNG" else ".jpg"
                destino = dir_img / f"{nombre}{ext}"
                if accion == "copia exacta":
                    destino.write_bytes(datos_img)
                else:
                    if accion.startswith("rotada"):
                        im2 = ImageOps.exif_transpose(im)
                    else:
                        im2 = im.copy()
                    im2 = im2.convert("RGB")
                    im2.save(destino, "JPEG", quality=95)
                    ext = ".jpg"
            W, H = ancho_xml, alto_xml
            lista, lineas = [], []
            for c in cajas:
                cajas_todas[c["clase_ka"]] += 1
                x0, y0, x1, y1 = c["xmin"] - 1.0, c["ymin"] - 1.0, c["xmax"], c["ymax"]  # VOC: píxeles 1-based inclusivos
                cx0, cy0, cx1, cy1 = max(0.0, x0), max(0.0, y0), min(float(W), x1), min(float(H), y1)
                if (cx0, cy0, cx1, cy1) != (x0, y0, x1, y1):
                    recortadas += 1
                if cx1 - cx0 < 2 or cy1 - cy0 < 2:
                    degeneradas += 1
                    continue
                lista.append({"clase_ka": c["clase_ka"], "x0": round(cx0, 2), "y0": round(cy0, 2), "x1": round(cx1, 2), "y1": round(cy1, 2)})
                if c["clase_ka"] in CLASES_DETECTOR:
                    k = CLASES_DETECTOR.index(c["clase_ka"])
                    cajas_det[c["clase_ka"]] += 1
                    lineas.append(f"{k} {(cx0 + cx1) / 2 / W:.6f} {(cy0 + cy1) / 2 / H:.6f} {(cx1 - cx0) / W:.6f} {(cy1 - cy0) / H:.6f}")
                elif c["clase_ka"] not in EXCLUIDAS_DETECTOR:
                    problemas[f"categoría desconocida: {c['clase_ka']}"] += 1
            (dir_lab / f"{nombre}.txt").write_text("\n".join(lineas) + ("\n" if lineas else ""), encoding="utf-8")
            conteo = Counter(c["clase_ka"] for c in lista)
            fila.update(nombre=f"{nombre}{ext}", accion=accion, motivo="", ancho=W, alto=H, orientacion_exif=orient,
                        cajas=len(lista), cajas_detector=len(lineas), categorias=";".join(f"{k}:{v}" for k, v in sorted(conteo.items())))
            filas.append(fila)
            anotaciones.append({"nombre": f"{nombre}{ext}", "etiqueta": etiqueta, "origen": p["imagen"], "ancho": W, "alto": H, "cajas": lista})

    (salida / "clases_ka.txt").write_text("\n".join(CLASES_DETECTOR) + "\n", encoding="utf-8")
    with open(salida / "anotaciones.json", "w", encoding="utf-8") as f:
        json.dump(anotaciones, f, ensure_ascii=False)
    campos = ["nombre", "etiqueta", "origen", "sha256", "ancho", "alto", "orientacion_exif", "accion", "motivo", "cajas", "cajas_detector", "categorias"]
    with open(salida / "imagenes.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        for fila in filas:
            w.writerow({c: fila.get(c, "") for c in campos})
    resumen = {
        "zips": [z.name for z in zips], "archivos_en_zips": n_ext, "pares_en_manifiestos": len(filas),
        "imagenes_preparadas": len(anotaciones), "acciones": dict(Counter(f["accion"] for f in filas)),
        "excluidas_por_motivo": dict(problemas), "cajas_por_categoria": dict(sorted(cajas_todas.items())),
        "cajas_detector_por_categoria": dict(sorted(cajas_det.items())), "cajas_recortadas_al_borde": recortadas,
        "cajas_degeneradas_descartadas": degeneradas,
        "imagenes_sin_cajas_detector": sum(1 for f in filas if f.get("accion") != "excluida" and not f.get("cajas_detector")),
        "por_archivo": {e: sum(1 for f in filas if f["etiqueta"] == e and f.get("accion") != "excluida") for e in sorted({f["etiqueta"] for f in filas})},
    }
    for zf in abiertos:
        zf.close()
    with open(salida / "resumen_preparacion.json", "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=1)
    print(json.dumps(resumen, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
