"""Pruebas de calidad_captura.py (A3): nítida frente a borrosa, sub y sobreexposición, escala."""

from __future__ import annotations

import csv
from pathlib import Path

import cv2
import numpy as np
import pytest

import calidad_captura as cc
from plagas_uav import sintetico
from plagas_uav.calidad import UmbralesCalidad, banderas_calidad, medir_calidad, percentiles
from utilidades import guardar_png


@pytest.fixture
def carpeta(tmp_path: Path) -> Path:
    d = tmp_path / "vuelo"
    nitida = sintetico.textura_aleatoria(256, 320, semilla=1)
    guardar_png(d / "nitida.png", nitida)
    guardar_png(d / "borrosa.png", sintetico.desenfocar(nitida, sigma=6))
    guardar_png(d / "oscura.png", sintetico.uniforme(256, 320, 10))
    guardar_png(d / "saturada.png", sintetico.uniforme(256, 320, 253, ruido=1.0))
    gris16 = (sintetico.textura_aleatoria(64, 64, 5)[:, :, 0].astype(np.uint16) * 257)
    cv2.imwrite(str(d / "gris16.tif"), gris16)
    (d / "danada.jpg").write_bytes(b"esto no es un jpeg")
    (d / "crudo.dng").write_bytes(b"raw")
    return d


def _leer(csv_path: Path):
    with open(csv_path, encoding="utf-8") as fh:
        return {f["archivo"]: f for f in csv.DictReader(fh)}


def test_banderas_por_imagen(carpeta: Path, tmp_path: Path) -> None:
    salida = tmp_path / "reporte"
    assert cc.main(["--imagenes", str(carpeta), "--salida", str(salida), "--lado-max", "0"]) == 0
    filas = _leer(salida / "calidad.csv")
    assert float(filas["nitida.png"]["nitidez_lapvar"]) > 100 > float(filas["borrosa.png"]["nitidez_lapvar"])
    assert filas["nitida.png"]["banderas"] == ""
    assert filas["borrosa.png"]["borrosa"] == "1"
    assert filas["oscura.png"]["subexpuesta"] == "1" and filas["oscura.png"]["sobreexpuesta"] == "0"
    assert filas["saturada.png"]["sobreexpuesta"] == "1" and float(filas["saturada.png"]["pct_saturado"]) > 20
    assert filas["danada.jpg"]["error"] != ""
    assert filas["gris16.tif"]["error"] == "" and filas["gris16.tif"]["ancho_px"] == "64"
    assert "crudo.dng" not in filas
    assert (filas["nitida.png"]["ancho_px"], filas["nitida.png"]["alto_px"]) == ("320", "256")
    assert list(next(iter(filas.values())).keys()) == cc.CAMPOS_CSV


def test_reporte_markdown_e_histograma(carpeta: Path, tmp_path: Path) -> None:
    salida = tmp_path / "reporte"
    cc.main(["--imagenes", str(carpeta), "--salida", str(salida), "--lado-max", "0"])
    md = (salida / "reporte_calidad.md").read_text(encoding="utf-8")
    for texto in ("## 2. Resultados", "## 3. Distribución de nitidez", "P10", "## 5. Imágenes con banderas",
                  "calibrar el umbral de nitidez por cámara", "borrosa.png", "NO está calibrado"):
        assert texto in md
    assert "archivos DNG u otros no analizables omitidos: 1" in md
    assert (salida / "histograma_nitidez.png").stat().st_size > 0


def test_umbral_configurable(carpeta: Path, tmp_path: Path) -> None:
    salida = tmp_path / "r2"
    cc.main(["--imagenes", str(carpeta), "--salida", str(salida), "--umbral-nitidez", "1e12", "--brillo-min", "0",
             "--pct-oscuro-max", "100"])
    filas = _leer(salida / "calidad.csv")
    assert filas["nitida.png"]["borrosa"] == "1"
    assert filas["oscura.png"]["subexpuesta"] == "0"


def test_nitidez_depende_de_la_escala(tmp_path: Path) -> None:
    ruta = guardar_png(tmp_path / "t.png", sintetico.textura_aleatoria(512, 512, 3))
    m0 = medir_calidad(ruta, lado_max=0)
    m256 = medir_calidad(ruta, lado_max=256)
    m1024 = medir_calidad(ruta, lado_max=1024)
    assert (m0["lado_analisis_px"], m256["lado_analisis_px"], m1024["lado_analisis_px"]) == (512, 256, 1024)
    assert len({round(m0["nitidez_lapvar"]), round(m256["nitidez_lapvar"]), round(m1024["nitidez_lapvar"])}) == 3
    assert m0["brillo_medio"] == pytest.approx(m1024["brillo_medio"])  # la exposición se mide a resolución completa


def test_banderas_y_percentiles_directos() -> None:
    u = UmbralesCalidad()
    assert banderas_calidad({"nitidez_lapvar": 50, "brillo_medio": 128, "pct_oscuro": 0, "pct_saturado": 0}, u)["borrosa"]
    assert banderas_calidad({"nitidez_lapvar": 500, "brillo_medio": 128, "pct_oscuro": 25, "pct_saturado": 0}, u)["subexpuesta"]
    assert banderas_calidad({"nitidez_lapvar": 500, "brillo_medio": 210, "pct_oscuro": 0, "pct_saturado": 0}, u)["sobreexpuesta"]
    p = percentiles([1.0, 2.0, 3.0, 4.0, 5.0])
    assert p["min"] == 1.0 and p["p50"] == 3.0 and p["max"] == 5.0


def test_carpeta_inexistente_o_vacia(tmp_path: Path) -> None:
    assert cc.main(["--imagenes", str(tmp_path / "no"), "--salida", str(tmp_path / "s")]) == 2
    (tmp_path / "vacia").mkdir()
    assert cc.main(["--imagenes", str(tmp_path / "vacia"), "--salida", str(tmp_path / "s")]) == 2
