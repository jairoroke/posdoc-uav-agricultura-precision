"""Pruebas de evaluar_detector.py (A9) con conjuntos de cajas cuyo AP, P, R y F1 se conocen exactamente."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pytest

import evaluar_detector as ed
from plagas_uav.yolo import Caja, iou
from utilidades import escribir_yolo

Cajas = Dict[str, List[Tuple[float, ...]]]


def _escribir(dir_: Path, etiquetas: Cajas) -> Path:
    for nombre, cajas in etiquetas.items():
        escribir_yolo(dir_ / f"{nombre}.txt", cajas)
    dir_.mkdir(parents=True, exist_ok=True)
    return dir_


def _evaluar(tmp_path: Path, gt: Cajas, pred: Cajas, clases: Path, *extra: str) -> Tuple[int, dict]:
    salida = tmp_path / "metricas"
    codigo = ed.main(["--gt", str(_escribir(tmp_path / "gt", gt)), "--pred", str(_escribir(tmp_path / "pred", pred)),
                      "--clases", str(clases), "--salida", str(salida), *extra])
    datos = json.loads((salida / "metricas.json").read_text(encoding="utf-8")) if codigo == 0 else {}
    return codigo, datos


def _clase(datos: dict, c: int) -> dict:
    return datos["resultados"]["por_clase"][c]


# --------------------------------------------------------------------------- funciones


def test_ap_101_casos_exactos() -> None:
    assert ed.ap_101([1, 1, 1], [0.9, 0.8, 0.7], 3) == pytest.approx(1.0)
    assert ed.ap_101([0, 1], [0.9, 0.8], 1) == pytest.approx(0.5)  # FP con la mayor confianza
    assert ed.ap_101([1, 0], [0.9, 0.8], 1) == pytest.approx(1.0)  # FP con la menor confianza no afecta
    assert ed.ap_101([1], [0.9], 2) == pytest.approx(51 / 101)  # recall máximo 0.5: 51 de 101 puntos
    # TP, FP, TP, FP, TP con 3 verdaderas: envolvente 1 (r<=1/3), 2/3 (r<=2/3), 0.6 (r<=1)
    assert ed.ap_101([1, 0, 1, 0, 1], [0.9, 0.8, 0.7, 0.6, 0.5], 3) == pytest.approx((34 + 33 * 2 / 3 + 34 * 0.6) / 101)
    assert ed.ap_101([], [], 3) == 0.0
    assert ed.ap_101([0], [0.5], 0) is None


def test_emparejamiento_voraz() -> None:
    m = np.array([[0.9, 0.6], [0.8, 0.1]])
    assert ed.emparejar_voraz(m, 0.5).tolist() == [0, -1]
    assert ed.emparejar_voraz(np.array([[0.6, 0.9]]), 0.5).tolist() == [1]
    assert ed.emparejar_voraz(np.zeros((2, 0)), 0.5).tolist() == [-1, -1]


# --------------------------------------------------------------------------- casos completos

GT_BASE: Cajas = {
    "img1": [(0, 0.3, 0.3, 0.2, 0.2), (1, 0.7, 0.7, 0.2, 0.2)],
    "img2": [(2, 0.5, 0.5, 0.3, 0.3)],
    "img3": [(3, 0.2, 0.8, 0.1, 0.1)],
    "img4": [],
}


def test_predicciones_perfectas(tmp_path: Path, clases_proyecto: Path) -> None:
    pred = {k: [c + (0.9,) for c in v] for k, v in GT_BASE.items()}
    codigo, d = _evaluar(tmp_path, GT_BASE, pred, clases_proyecto)
    assert codigo == 0
    r = d["resultados"]["resumen"]
    assert r["map50"] == pytest.approx(1.0) and r["map50_95"] == pytest.approx(1.0)
    assert r["f1_macro"] == pytest.approx(1.0) and r["precision_micro"] == pytest.approx(1.0)
    for c in range(4):
        f = _clase(d, c)
        assert (f["precision"], f["recall"], f["f1"], f["tp"], f["fp"], f["fn"]) == (1.0, 1.0, 1.0, 1, 0, 0)
    m = np.array(d["resultados"]["matriz_confusion"]["valores"])
    assert np.array_equal(m, np.diag([1, 1, 1, 1, 0]))


def test_un_falso_positivo_con_mayor_confianza(tmp_path: Path, clases_proyecto: Path) -> None:
    gt = {"img1": [(0, 0.3, 0.3, 0.2, 0.2)]}
    pred = {"img1": [(0, 0.3, 0.3, 0.2, 0.2, 0.8), (0, 0.8, 0.8, 0.1, 0.1, 0.9)]}
    _, d = _evaluar(tmp_path, gt, pred, clases_proyecto)
    f = _clase(d, 0)
    assert f["ap50"] == pytest.approx(0.5) and f["ap50_95"] == pytest.approx(0.5)
    assert (f["precision"], f["recall"]) == (pytest.approx(0.5), pytest.approx(1.0))
    assert f["f1"] == pytest.approx(2 / 3)
    m = d["resultados"]["matriz_confusion"]["valores"]
    assert m[0][0] == 1 and m[4][0] == 1  # fila "fondo": falso positivo de la clase 0
    assert d["resultados"]["resumen"]["clases_con_gt"] == 1
    assert _clase(d, 1)["ap50"] is None  # clase sin cajas verdaderas: fuera de los promedios


def test_iou_072_da_ap50_95_igual_a_medio(tmp_path: Path, clases_proyecto: Path) -> None:
    g = Caja(0, 0.5, 0.5, 0.4, 0.4)
    dx = 0.4 - (0.72 * 0.32 / 1.72) / 0.4  # desplazamiento que da IoU = 0.72
    p = Caja(0, 0.5 + dx, 0.5, 0.4, 0.4)
    assert iou(g, p) == pytest.approx(0.72, abs=1e-9)
    _, d = _evaluar(tmp_path, {"i": [(0, 0.5, 0.5, 0.4, 0.4)]}, {"i": [(0, 0.5 + dx, 0.5, 0.4, 0.4, 0.9)]}, clases_proyecto)
    f = _clase(d, 0)
    assert f["ap50"] == pytest.approx(1.0)
    assert f["ap50_95"] == pytest.approx(0.5)  # acierta en 0.50, 0.55, 0.60, 0.65 y 0.70 (5 de 10)
    assert f["ap_por_umbral"]["0.70"] == pytest.approx(1.0) and f["ap_por_umbral"]["0.75"] == 0.0


def test_umbral_de_confianza_no_afecta_ap(tmp_path: Path, clases_proyecto: Path) -> None:
    gt = {"i": [(0, 0.5, 0.5, 0.2, 0.2)]}
    pred = {"i": [(0, 0.5, 0.5, 0.2, 0.2, 0.1)]}
    _, d = _evaluar(tmp_path, gt, pred, clases_proyecto, "--conf", "0.25")
    f = _clase(d, 0)
    assert f["ap50"] == pytest.approx(1.0)
    assert (f["tp"], f["fp"], f["fn"], f["precision"], f["recall"], f["f1"]) == (0, 0, 1, 0.0, 0.0, 0.0)
    assert d["resultados"]["matriz_confusion"]["valores"][0][4] == 1  # no detectada (columna fondo)


def test_confusion_de_clase_y_fusion(tmp_path: Path, clases_proyecto: Path) -> None:
    gt = {"i": [(0, 0.5, 0.5, 0.2, 0.2)]}
    pred = {"i": [(2, 0.5, 0.5, 0.2, 0.2, 0.9)]}
    _, d = _evaluar(tmp_path / "sin", gt, pred, clases_proyecto)
    assert d["resultados"]["matriz_confusion"]["valores"][0][2] == 1
    assert _clase(d, 0)["ap50"] == 0.0 and _clase(d, 0)["fn"] == 1 and _clase(d, 2)["fp"] == 1
    _, d = _evaluar(tmp_path / "con", gt, pred, clases_proyecto, "--fusionar", "0,1,2:0 3:1")
    assert d["entradas"]["clases"] == ["dano_cogollero", "otro_dano"]
    assert _clase(d, 0)["ap50"] == pytest.approx(1.0)
    assert d["resultados"]["matriz_confusion"]["valores"] == [[1, 0, 0], [0, 0, 0], [0, 0, 0]]


def test_deteccion_duplicada_e_imagen_solo_con_prediccion(tmp_path: Path, clases_proyecto: Path, capsys) -> None:
    gt = {"i": [(0, 0.5, 0.5, 0.2, 0.2)]}
    pred = {"i": [(0, 0.5, 0.5, 0.2, 0.2, 0.9), (0, 0.51, 0.5, 0.2, 0.2, 0.8)], "solo_pred": [(0, 0.5, 0.5, 0.2, 0.2, 0.7)]}
    _, d = _evaluar(tmp_path, gt, pred, clases_proyecto)
    f = _clase(d, 0)
    assert (f["tp"], f["fp"]) == (1, 2) and f["ap50"] == pytest.approx(1.0)
    assert f["precision"] == pytest.approx(1 / 3)
    assert d["imagenes"] == {"total": 2, "con_gt": 1, "solo_pred": 1}
    assert "sin objetos" in capsys.readouterr().err


def test_reporte_markdown(tmp_path: Path, clases_proyecto: Path) -> None:
    pred = {k: [c + (0.9,) for c in v] for k, v in GT_BASE.items()}
    _evaluar(tmp_path, GT_BASE, pred, clases_proyecto)
    md = (tmp_path / "metricas" / "metricas.md").read_text(encoding="utf-8")
    for texto in ("# Métricas del detector", "mAP@0.5", "mAP@[0.5:0.95]", "## 3. Matriz de confusión", "fondo",
                  "101", "sin pycocotools", "La diagonal coincide con los TP"):
        assert texto in md


def test_errores_de_formato(tmp_path: Path, clases_proyecto: Path) -> None:
    gt = {"i": [(0, 0.5, 0.5, 0.2, 0.2)]}
    assert _evaluar(tmp_path / "a", gt, {"i": [(0, 0.5, 0.5, 0.2, 0.2)]}, clases_proyecto)[0] == 2  # sin confianza
    assert _evaluar(tmp_path / "b", {"i": [(8, 0.5, 0.5, 0.2, 0.2)]}, {}, clases_proyecto)[0] == 2  # clase fuera de rango
    assert _evaluar(tmp_path / "c", gt, {}, clases_proyecto, "--fusionar", "0:0")[0] == 2


def test_consistencia_matriz_y_tabla_con_datos_aleatorios() -> None:
    rng = np.random.default_rng(11)
    gt: Dict[str, List[Caja]] = {}
    pred: Dict[str, List[Caja]] = {}
    for k in range(40):
        g = [Caja(int(rng.integers(0, 3)), *rng.uniform(0.2, 0.8, 2), *rng.uniform(0.05, 0.3, 2)) for _ in range(rng.integers(0, 5))]
        p = []
        for c in g:
            if rng.random() < 0.8:
                clase = c.clase if rng.random() < 0.8 else int(rng.integers(0, 3))
                p.append(Caja(clase, c.cx + rng.normal(0, 0.02), c.cy + rng.normal(0, 0.02), c.w, c.h, float(rng.random())))
        p += [Caja(int(rng.integers(0, 3)), *rng.uniform(0.2, 0.8, 2), 0.1, 0.1, float(rng.random())) for _ in range(rng.integers(0, 3))]
        gt[f"i{k}"], pred[f"i{k}"] = g, p
    r = ed.evaluar(gt, pred, ["a", "b", "c"], conf=0.3)
    m = np.array(r["matriz_confusion"]["valores"])
    for f in r["por_clase"]:
        c = f["clase"]
        assert m[c, c] == f["tp"]
        assert m[c, :].sum() == f["n_gt"]
        assert m[:, c].sum() == f["n_pred_conf"]
        assert f["ap50"] is None or 0.0 <= f["ap50"] <= 1.0
        assert f["ap50_95"] is None or f["ap50_95"] <= f["ap50"] + 1e-12


def test_coincide_con_pycocotools_si_esta_instalado() -> None:
    """Verificación independiente (opcional): AP por clase igual al de pycocotools (área 'all', sin límite práctico)."""
    pytest.importorskip("pycocotools")
    import contextlib
    import io

    from pycocotools.coco import COCO
    from pycocotools.cocoeval import COCOeval

    ancho, alto, n_cls = 640, 480, 3
    rng = np.random.default_rng(5)
    gt: Dict[str, List[Caja]] = {}
    pred: Dict[str, List[Caja]] = {}
    imagenes, anotaciones, detecciones = [], [], []
    for k in range(50):
        g = [Caja(int(rng.integers(0, n_cls)), *rng.uniform(0.15, 0.85, 2), *rng.uniform(0.03, 0.25, 2)) for _ in range(rng.integers(0, 6))]
        p = []
        for c in g:
            for _ in range(rng.integers(0, 3)):
                clase = c.clase if rng.random() < 0.85 else int(rng.integers(0, n_cls))
                p.append(Caja(clase, c.cx + rng.normal(0, 0.015), c.cy + rng.normal(0, 0.015), c.w * rng.uniform(0.8, 1.2),
                              c.h * rng.uniform(0.8, 1.2), float(np.round(rng.random(), 6))))
        gt[f"i{k}"], pred[f"i{k}"] = g, p
        imagenes.append({"id": k, "width": ancho, "height": alto})
        for c in g:
            x1, y1, _, _ = c.xyxy()
            anotaciones.append({"id": len(anotaciones) + 1, "image_id": k, "category_id": c.clase, "iscrowd": 0,
                                "bbox": [x1 * ancho, y1 * alto, c.w * ancho, c.h * alto], "area": c.w * ancho * c.h * alto})
        for c in p:
            x1, y1, _, _ = c.xyxy()
            detecciones.append({"image_id": k, "category_id": c.clase, "score": c.conf,
                                "bbox": [x1 * ancho, y1 * alto, c.w * ancho, c.h * alto]})
    coco = COCO()
    coco.dataset = {"images": imagenes, "annotations": anotaciones, "categories": [{"id": i} for i in range(n_cls)]}
    with contextlib.redirect_stdout(io.StringIO()):
        coco.createIndex()
        evaluacion = COCOeval(coco, coco.loadRes(detecciones), "bbox")
        evaluacion.params.maxDets = [1, 10, 1000]
        evaluacion.evaluate()
        evaluacion.accumulate()
    precision = evaluacion.eval["precision"]
    nuestro = ed.evaluar(gt, pred, ["a", "b", "c"], conf=0.25)["por_clase"]
    for k in range(n_cls):
        p = precision[:, :, k, 0, 2]
        assert nuestro[k]["ap50"] == pytest.approx(float(np.mean(p[0])), abs=1e-12)
        assert nuestro[k]["ap50_95"] == pytest.approx(float(np.mean(p)), abs=1e-12)
