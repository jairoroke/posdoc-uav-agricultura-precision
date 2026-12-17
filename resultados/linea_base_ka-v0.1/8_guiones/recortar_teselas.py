#!/usr/bin/env python3
"""Recorta teselas de las cajas anotadas de las imágenes incluidas en ka-v0.1 (KaraAgro).

Cada caja se amplía 10 % por lado (margen), se toma un cuadrado centrado de lado igual al
mayor de los dos lados ampliados (desplazado para quedar dentro de la imagen y, si no cabe,
del tamaño del lado menor de la imagen) y se reduce a 224×224 px.
Mapeo (tabla 2 del reporte A9): healthy-maize → sano; fall-armyworm-larval-damage y
fall-armyworm-frass → dano_cogollero; maize-streak-disease → otro_dano; huevo y larva se
excluyen. Máximo N teselas por clase (sorteo con semilla fija entre todas las cajas de la clase).
Nombre de cada tesela: <imagen>_b<k>.jpg (k = número de caja en su imagen), para que
entrenar_cnn_base.py agrupe por imagen de origen con --grupo-regex '^(.+)_b\\d+$'.

Uso: python3 recortar_teselas.py --anotaciones anotaciones.json --imagenes CARPETA
        --curacion curacion.csv --salida CARPETA [--max-por-clase 500] [--semilla 42]
        [--margen 0.10] [--tam 224]
"""
import argparse
import csv
import json
import random
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

MAPEO = {
    "healthy-maize": "sano",
    "fall-armyworm-larval-damage": "dano_cogollero",
    "fall-armyworm-frass": "dano_cogollero",
    "maize-streak-disease": "otro_dano",
}
CLASES = ["sano", "dano_cogollero", "otro_dano"]


def recuadro(c, W, H, margen):
    w, h = c["x1"] - c["x0"], c["y1"] - c["y0"]
    lado = min(max(w, h) * (1 + 2 * margen), W, H)
    cx, cy = (c["x0"] + c["x1"]) / 2, (c["y0"] + c["y1"]) / 2
    x0 = min(max(cx - lado / 2, 0.0), W - lado)
    y0 = min(max(cy - lado / 2, 0.0), H - lado)
    return x0, y0, x0 + lado, y0 + lado


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--anotaciones", required=True)
    ap.add_argument("--imagenes", required=True)
    ap.add_argument("--curacion", required=True, help="curacion.csv de curar_dataset.py: solo se usan las imágenes incluidas")
    ap.add_argument("--salida", required=True)
    ap.add_argument("--max-por-clase", type=int, default=500)
    ap.add_argument("--semilla", type=int, default=42)
    ap.add_argument("--margen", type=float, default=0.10)
    ap.add_argument("--tam", type=int, default=224)
    a = ap.parse_args()

    with open(a.curacion, newline="", encoding="utf-8") as f:
        curacion = {r["archivo"]: r for r in csv.DictReader(f)}
    anotaciones = json.loads(Path(a.anotaciones).read_text(encoding="utf-8"))
    candidatas = defaultdict(list)
    excluidas = Counter()
    for img in anotaciones:
        r = curacion.get(img["nombre"])
        if r is None or r["decision"] != "incluida":
            continue
        stem = Path(img["nombre"]).stem
        for k, c in enumerate(img["cajas"], start=1):
            clase = MAPEO.get(c["clase_ka"])
            if clase is None:
                excluidas[c["clase_ka"]] += 1
                continue
            candidatas[clase].append((img["nombre"], stem, k, c, img["ancho"], img["alto"], r["particion"]))

    rng = random.Random(a.semilla)
    elegidas = {}
    for clase in CLASES:
        lista = sorted(candidatas[clase], key=lambda t: (t[0], t[2]))
        if len(lista) > a.max_por_clase:
            lista = sorted(rng.sample(lista, a.max_por_clase), key=lambda t: (t[0], t[2]))
        elegidas[clase] = lista

    salida = Path(a.salida)
    if salida.exists():
        shutil.rmtree(salida)
    for clase in CLASES:
        (salida / clase).mkdir(parents=True)
    filas = []
    por_imagen = defaultdict(list)
    for clase, lista in elegidas.items():
        for t in lista:
            por_imagen[t[0]].append((clase, t))
    for nombre in sorted(por_imagen):
        with Image.open(Path(a.imagenes) / nombre) as im:
            im = im.convert("RGB")
            for clase, (_, stem, k, c, W, H, particion) in por_imagen[nombre]:
                x0, y0, x1, y1 = recuadro(c, W, H, a.margen)
                tes = im.crop((round(x0), round(y0), round(x1), round(y1))).resize((a.tam, a.tam), Image.LANCZOS)
                destino = salida / clase / f"{stem}_b{k}.jpg"
                tes.save(destino, "JPEG", quality=95)
                filas.append({
                    "tesela": f"{clase}/{destino.name}", "clase": clase, "clase_ka": c["clase_ka"], "imagen": nombre,
                    "particion_ka_v0_1": particion, "caja_x0": c["x0"], "caja_y0": c["y0"], "caja_x1": c["x1"], "caja_y1": c["y1"],
                    "lado_caja_max_px": round(max(c["x1"] - c["x0"], c["y1"] - c["y0"]), 1),
                    "recorte_x0": round(x0), "recorte_y0": round(y0), "recorte_lado_px": round(x1 - x0),
                })
    with open(salida.parent / f"teselas_{salida.name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(sorted(filas, key=lambda r: r["tesela"]))
    resumen = {
        "candidatas_por_clase": {c: len(candidatas[c]) for c in CLASES},
        "teselas_por_clase": {c: len(elegidas[c]) for c in CLASES},
        "imagenes_de_origen_por_clase": {c: len({t[0] for t in elegidas[c]}) for c in CLASES},
        "cajas_excluidas_por_categoria": dict(excluidas),
        "margen": a.margen, "tam": a.tam, "max_por_clase": a.max_por_clase, "semilla": a.semilla,
    }
    (salida.parent / f"resumen_teselas_{salida.name}.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(resumen, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
