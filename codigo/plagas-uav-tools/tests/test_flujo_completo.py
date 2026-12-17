"""Prueba de integración: el flujo del README encadenado de punta a punta con datos sintéticos.

organizar_imagenes -> calidad_captura -> curar_dataset (con manifiestos y calidad.csv)
-> consistencia_etiquetadores -> evaluar_detector (con el clases.txt fusionado de la versión).
"""

from __future__ import annotations

import json
from pathlib import Path

import calidad_captura as cc
import consistencia_etiquetadores as ce
import curar_dataset as cd
import evaluar_detector as ed
import organizar_imagenes as oi
from plagas_uav import sintetico
from plagas_uav.yolo import leer_directorio_yolo
from utilidades import escribir_yolo, guardar_jpg_exif


def test_flujo_completo(tmp_path: Path, clases_proyecto: Path) -> None:
    raiz = tmp_path / "posdoc"
    semilla = 0
    manifiestos = []
    # 1) Tres vuelos (tarjetas SD simuladas) organizados en datos/crudos/
    for parcela, dia in (("P01", 21), ("P02", 22), ("P03", 23)):
        sd = tmp_path / f"SD_{parcela}"
        for i in range(6):
            guardar_jpg_exif(sd / f"DJI_{i:04d}.JPG", sintetico.textura_aleatoria(96, 128, semilla),
                             fecha=f"2026:11:{dia} 10:{i:02d}:00", lat=20.5, lon=-99.2, alt=2000.0)
            semilla += 1
        assert oi.main(["--origen", str(sd), "--destino", str(raiz), "--parcela", parcela, "--vuelo", "V01",
                        "--cultivo", "maiz", "--etapa", "V6"]) == 0
        carpeta = raiz / "datos" / "crudos" / "2026" / f"2026-11-{dia}_{parcela}_V01"
        assert oi.main(["--verificar", str(carpeta)]) == 0
        manifiestos.append(str(carpeta / "manifiesto.csv"))
    crudos = raiz / "datos" / "crudos"
    imagenes = sorted(crudos.rglob("*.jpg"))
    assert len(imagenes) == 18
    # 2) Etiquetas de dos etiquetadores (B difiere en la clase de una caja)
    etq_a, etq_b = raiz / "datos" / "etiquetas" / "a", raiz / "datos" / "etiquetas" / "b"
    for k, img in enumerate(imagenes):
        cajas = [(k % 4, 0.5, 0.5, 0.3, 0.3)]
        escribir_yolo(etq_a / f"{img.stem}.txt", cajas)
        escribir_yolo(etq_b / f"{img.stem}.txt", [(1, 0.5, 0.5, 0.3, 0.3)] if k == 0 else cajas)
    # 3) Calidad (sin redimensionar: imágenes sintéticas pequeñas)
    docs = raiz / "docs"
    assert cc.main(["--imagenes", str(crudos), "--salida", str(docs / "calidad"), "--lado-max", "0"]) == 0
    # 4) Consistencia entre etiquetadores
    assert ce.main(["--a", str(etq_a), "--b", str(etq_b), "--clases", str(clases_proyecto),
                    "--salida", str(docs / "consistencia.md"), "--json", str(docs / "consistencia.json")]) == 0
    g = json.loads((docs / "consistencia.json").read_text(encoding="utf-8"))["metricas"]["globales"]
    assert g["f1_localizacion"] == 1.0 and g["acuerdo_clase_pares"] == 17 / 18
    # 5) Curación con manifiestos, calidad.csv y fusión a 2 clases
    assert cd.main(["--imagenes", str(crudos), "--etiquetas", str(etq_a), "--calidad", str(docs / "calidad" / "calidad.csv"),
                    "--manifiesto", *manifiestos, "--clases", str(clases_proyecto), "--salida", str(raiz / "datos" / "curados"),
                    "--lado-max", "0", "--fusionar", "0,1,2:0 3:1", "--version", "v1.0"]) == 0
    version = raiz / "datos" / "curados" / "v1.0"
    assert (version / "clases.txt").read_text(encoding="utf-8").split() == ["dano_cogollero", "otro_dano"]
    # 6) Evaluación: predicciones perfectas sobre la partición de prueba con el clases.txt de la versión
    gt = leer_directorio_yolo(version / "labels" / "test")
    assert gt
    pred_dir = tmp_path / "predicciones"
    for nombre, cajas in gt.items():
        escribir_yolo(pred_dir / f"{nombre}.txt", [(c.clase, c.cx, c.cy, c.w, c.h, 0.9) for c in cajas])
    assert ed.main(["--gt", str(version / "labels" / "test"), "--pred", str(pred_dir), "--clases", str(version / "clases.txt"),
                    "--salida", str(docs / "metricas")]) == 0
    r = json.loads((docs / "metricas" / "metricas.json").read_text(encoding="utf-8"))["resultados"]["resumen"]
    assert r["map50"] == 1.0 and r["f1_macro"] == 1.0
