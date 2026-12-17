"""Pruebas de consistencia_etiquetadores.py (A7) con casos calculables a mano."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

import pytest
from sklearn.metrics import cohen_kappa_score

import consistencia_etiquetadores as ce
from plagas_uav.yolo import Caja
from utilidades import escribir_yolo

Cajas = Dict[str, List[Tuple[float, ...]]]


def _escribir(dir_: Path, etiquetas: Cajas) -> Path:
    for nombre, cajas in etiquetas.items():
        escribir_yolo(dir_ / f"{nombre}.txt", cajas)
    return dir_


def _correr(tmp_path: Path, a: Cajas, b: Cajas, clases: Path, *extra: str):
    da, db = _escribir(tmp_path / "A", a), _escribir(tmp_path / "B", b)
    md, js = tmp_path / "reporte.md", tmp_path / "reporte.json"
    codigo = ce.main(["--a", str(da), "--b", str(db), "--clases", str(clases), "--salida", str(md), "--json", str(js), *extra])
    return codigo, md, js


CASO_A: Cajas = {
    "img1": [(0, 0.25, 0.25, 0.2, 0.2)],
    "img2": [(1, 0.5, 0.5, 0.2, 0.2), (3, 0.8, 0.2, 0.1, 0.1)],
    "img3": [],
    "img4": [(0, 0.5, 0.5, 0.4, 0.4)],
}
CASO_B: Cajas = {
    "img1": [(0, 0.25, 0.25, 0.2, 0.2)],
    "img2": [(2, 0.5, 0.5, 0.2, 0.2), (3, 0.2, 0.8, 0.1, 0.1)],
    "img3": [],
    "img4": [],
}


def test_caso_conocido(tmp_path: Path, clases_proyecto: Path) -> None:
    codigo, md, js = _correr(tmp_path, CASO_A, CASO_B, clases_proyecto)
    assert codigo == 0
    d = json.loads(js.read_text(encoding="utf-8"))
    g = d["metricas"]["globales"]
    assert (g["cajas_a"], g["cajas_b"], g["pares"], g["sin_par_a"], g["sin_par_b"]) == (4, 3, 2, 2, 1)
    assert g["f1_localizacion"] == pytest.approx(4 / 7)
    assert g["iou_medio_pares"] == pytest.approx(1.0)
    assert g["acuerdo_clase_pares"] == pytest.approx(0.5)
    # pares (A, B) = (0, 0) y (1, 2): po = 1/2, pe = 1/4 -> kappa = 1/3
    assert g["kappa_clase_pares"] == pytest.approx(1 / 3)
    # severidad (escala 0 < 1 < 2): lineal = 1 - 0.25/0.5 = 0.5; cuadrático = 1 - 0.125/0.375 = 2/3
    assert g["kappa_severidad_lineal"] == pytest.approx(0.5)
    assert g["kappa_severidad_cuadratico"] == pytest.approx(2 / 3)
    assert g["kappa_severidad_lineal"] == pytest.approx(cohen_kappa_score([0, 1], [0, 2], labels=[0, 1, 2], weights="linear"))
    # nivel imagen: A = [1, 1, 0, 1], B = [1, 1, 0, 0] -> po = 3/4, pe = 1/2 -> kappa = 1/2
    assert g["kappa_imagen_algun_dano"] == pytest.approx(0.5)
    assert g["kappa_imagen_dano_cogollero"] == pytest.approx(0.5)
    assert d["criterio"]["estado"] == "NO CUMPLE"
    por_clase = {p["clase"]: p for p in d["metricas"]["por_clase"]}
    assert por_clase[0]["f1_clase"] == pytest.approx(2 / 3) and por_clase[0]["sin_par_a"] == 1
    assert por_clase[1]["pares_a_c_b_otra"] == 1 and por_clase[2]["pares_b_c_a_otra"] == 1
    assert (por_clase[3]["sin_par_a"], por_clase[3]["sin_par_b"]) == (1, 1)
    m = d["metricas"]["matriz_pares"]
    assert m[0][0] == 1 and m[1][2] == 1 and m[0][4] == 1 and m[3][4] == 1 and m[4][3] == 1
    assert [p["imagen"] for p in d["peores_imagenes"]][:2] == ["img4", "img2"]
    texto = md.read_text(encoding="utf-8")
    for fragmento in ("Landis y Koch", "DEFINIDO POR EL PROYECTO", "F1 de localización >= 0.80", "kappa >= 0.61",
                      "**NO CUMPLE**", "Biometrics, 33(1), 159-174", "## 5. Imágenes con mayor desacuerdo"):
        assert fragmento in texto


def test_acuerdo_perfecto(tmp_path: Path, clases_proyecto: Path) -> None:
    etiquetas: Cajas = {
        "a": [(0, 0.2, 0.2, 0.1, 0.1), (1, 0.6, 0.6, 0.2, 0.2)],
        "b": [(2, 0.5, 0.5, 0.3, 0.3), (3, 0.1, 0.9, 0.1, 0.1)],
        "c": [],
        "d": [(0, 0.4, 0.4, 0.2, 0.2)],
    }
    codigo, _, js = _correr(tmp_path, etiquetas, etiquetas, clases_proyecto)
    assert codigo == 0
    d = json.loads(js.read_text(encoding="utf-8"))
    g = d["metricas"]["globales"]
    assert g["f1_localizacion"] == pytest.approx(1.0) and g["iou_medio_pares"] == pytest.approx(1.0)
    for clave in ("kappa_clase_pares", "kappa_severidad_lineal", "kappa_severidad_cuadratico", "kappa_imagen_algun_dano"):
        assert g[clave] == pytest.approx(1.0), clave
    assert d["criterio"]["estado"] == "CUMPLE"
    assert d["peores_imagenes"] == []


def _caja_1d(x1: float, x2: float, clase: int = 0) -> Caja:
    return Caja(clase, (x1 + x2) / 2, 0.5, x2 - x1, 0.5)


def test_emparejamiento_maximiza_numero_de_pares() -> None:
    # IoU: a1-b1 = 0.818, a2-b1 = 0.429, a1-b2 = 0.333, a2-b2 = 0.
    # Maximizar solo la IoU total elegiría a1-b1 (1 par válido con umbral 0.3); el húngaro con
    # prioridad al número de pares encuentra a1-b2 y a2-b1 (2 pares).
    esc = lambda x: 0.3 + x / 50  # noqa: E731
    a = [_caja_1d(esc(0), esc(10)), _caja_1d(esc(5), esc(15))]
    b = [_caja_1d(esc(1), esc(11)), _caja_1d(esc(-5), esc(5))]
    pares = ce.emparejar(a, b, umbral=0.3)
    assert sorted((i, j) for i, j, _ in pares) == [(0, 1), (1, 0)]
    assert len(ce.emparejar(a, b, umbral=0.5)) == 1
    assert ce.emparejar([], b, 0.5) == [] and ce.emparejar(a, [], 0.5) == []


def test_umbral_de_iou(tmp_path: Path, clases_proyecto: Path) -> None:
    a = {"x": [(0, 0.5, 0.5, 0.2, 0.2)]}
    b = {"x": [(0, 0.555, 0.5, 0.2, 0.2)]}  # IoU = 0.145 / 0.255 ~ 0.569
    _, _, js = _correr(tmp_path / "t1", a, b, clases_proyecto, "--iou", "0.5")
    assert json.loads(js.read_text())["metricas"]["globales"]["pares"] == 1
    _, _, js = _correr(tmp_path / "t2", a, b, clases_proyecto, "--iou", "0.6")
    assert json.loads(js.read_text())["metricas"]["globales"]["pares"] == 0


def test_imagenes_en_una_sola_carpeta_y_errores(tmp_path: Path, clases_proyecto: Path, capsys) -> None:
    a = dict(CASO_A, solo_a=[(0, 0.5, 0.5, 0.1, 0.1)])
    codigo, _, js = _correr(tmp_path / "t1", a, CASO_B, clases_proyecto)
    assert codigo == 0 and "solo en A" in capsys.readouterr().err
    d = json.loads(js.read_text())
    assert d["entradas"]["solo_en_a"] == ["solo_a"] and d["metricas"]["globales"]["imagenes_comparadas"] == 4
    malo = {"img1": [(9, 0.5, 0.5, 0.1, 0.1)]}
    assert _correr(tmp_path / "t2", malo, malo, clases_proyecto)[0] == 2
    assert _correr(tmp_path / "t3", CASO_A, CASO_B, clases_proyecto, "--clases-severidad", "0", "5")[0] == 2
    assert _correr(tmp_path / "t4", {"p": []}, {"q": []}, clases_proyecto)[0] == 2  # sin imágenes comunes
