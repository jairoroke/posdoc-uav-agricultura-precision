"""Pruebas de curar_dataset.py (A8): calidad, casi-duplicados, división por grupos y fusión de clases."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, List

import numpy as np
import pytest
import yaml

import calidad_captura as cc
import curar_dataset as cd
from plagas_uav import sintetico
from plagas_uav.yolo import leer_archivo_yolo
from utilidades import escribir_yolo, guardar_png

VUELOS = [("P01", "20261121", "V01"), ("P01", "20261121", "V02"), ("P02", "20261122", "V01"),
          ("P03", "20261123", "V01"), ("P04", "20261124", "V01")]
PATRONES_CAJAS = [
    [(0, 0.3, 0.3, 0.2, 0.2), (3, 0.7, 0.7, 0.2, 0.2)],
    [(1, 0.5, 0.5, 0.3, 0.3)],
    [(2, 0.2, 0.2, 0.1, 0.1), (2, 0.8, 0.8, 0.1, 0.1)],
    [],
]


@pytest.fixture
def dataset(tmp_path: Path) -> Dict[str, Path]:
    """5 vuelos x 5 imágenes distintas + 1 borrosa + 1 duplicado exacto + 1 casi-duplicado; etiquetas YOLO."""
    img = tmp_path / "imagenes"
    etq = tmp_path / "etiquetas"
    semilla = 0
    texturas: Dict[str, np.ndarray] = {}
    for parcela, fecha, vuelo in VUELOS:
        for n in range(1, 6):
            nombre = f"{parcela}_{fecha}_{vuelo}_{n:04d}"
            texturas[nombre] = sintetico.textura_aleatoria(128, 128, semilla)
            guardar_png(img / f"{parcela}_{fecha}" / f"{nombre}.png", texturas[nombre])
            escribir_yolo(etq / f"{nombre}.txt", PATRONES_CAJAS[semilla % 4])
            semilla += 1
    especiales = {
        "P01_20261121_V01_0006": sintetico.desenfocar(sintetico.textura_aleatoria(128, 128, 999), sigma=6),
        "P02_20261122_V01_0006": texturas["P01_20261121_V01_0001"].copy(),
        "P03_20261123_V01_0006": sintetico.desenfocar(sintetico.ajustar_brillo(texturas["P03_20261123_V01_0001"], 4), 0.6),
    }
    for nombre, arr in especiales.items():
        guardar_png(img / "especiales" / f"{nombre}.png", arr)
        escribir_yolo(etq / f"{nombre}.txt", [(0, 0.5, 0.5, 0.2, 0.2)])
    (etq / "P04_20261124_V01_0005.txt").unlink()  # sin etiqueta
    escribir_yolo(etq / "P04_20261124_V01_0004.txt", [(7, 0.5, 0.5, 0.2, 0.2)])  # clase inválida
    return {"imagenes": img, "etiquetas": etq, "raiz": tmp_path}


def _correr(dataset: Dict[str, Path], clases: Path, *extra: str) -> int:
    return cd.main(
        ["--imagenes", str(dataset["imagenes"]), "--etiquetas", str(dataset["etiquetas"]), "--clases", str(clases),
         "--salida", str(dataset["raiz"] / "curados"), "--lado-max", "0", "--fusionar", "0,1,2:0 3:1", *extra]
    )


def _curacion(ruta: Path) -> Dict[str, Dict[str, str]]:
    with open(ruta, encoding="utf-8") as fh:
        return {f["archivo"]: f for f in csv.DictReader(fh)}


def test_curacion_completa(dataset: Dict[str, Path], clases_proyecto: Path) -> None:
    assert _correr(dataset, clases_proyecto) == 0
    version = dataset["raiz"] / "curados" / "v1.0"
    filas = _curacion(version / "curacion.csv")
    assert len(filas) == 28
    motivo = {k: v["motivo"] for k, v in filas.items()}
    assert motivo["P01_20261121_V01_0006.png"] == "borrosa"
    assert motivo["P02_20261122_V01_0006.png"] == "casi_duplicado"
    assert filas["P02_20261122_V01_0006.png"]["duplicado_de"] == "P01_20261121_V01_0001.png"
    assert filas["P02_20261122_V01_0006.png"]["distancia_hamming"] == "0"
    assert motivo["P03_20261123_V01_0006.png"] == "casi_duplicado"
    assert filas["P03_20261123_V01_0006.png"]["duplicado_de"] == "P03_20261123_V01_0001.png"  # se conserva la más nítida
    assert motivo["P04_20261124_V01_0005.png"] == "sin_etiqueta"
    assert motivo["P04_20261124_V01_0004.png"] == "etiqueta_invalida"
    incluidas = {k: v for k, v in filas.items() if v["decision"] == "incluida"}
    assert len(incluidas) == 23
    # Sin fuga: cada grupo (vuelo) en una sola partición
    por_grupo: Dict[str, set] = {}
    for f in incluidas.values():
        por_grupo.setdefault(f["grupo"], set()).add(f["particion"])
    assert len(por_grupo) == 5 and all(len(p) == 1 for p in por_grupo.values())
    assert {p for ps in por_grupo.values() for p in ps} == {"train", "val", "test"}
    # Imágenes y etiquetas fusionadas en su partición
    for nombre, f in incluidas.items():
        assert (version / "images" / f["particion"] / nombre).exists()
        cajas = leer_archivo_yolo(version / "labels" / f["particion"] / f"{Path(nombre).stem}.txt")
        assert all(c.clase in (0, 1) for c in cajas) and len(cajas) == int(f["n_cajas"])
    etq = leer_archivo_yolo(version / "labels" / incluidas["P01_20261121_V01_0001.png"]["particion"] / "P01_20261121_V01_0001.txt")
    assert [c.clase for c in etq] == [0, 1]  # clases originales 0 y 3
    total_imagenes = sum(len(list((version / "images" / p).iterdir())) for p in ("train", "val", "test"))
    assert total_imagenes == 23


def test_data_yaml_y_criterios(dataset: Dict[str, Path], clases_proyecto: Path) -> None:
    _correr(dataset, clases_proyecto)
    version = dataset["raiz"] / "curados" / "v1.0"
    cfg = yaml.safe_load((version / "data.yaml").read_text(encoding="utf-8"))
    assert cfg["nc"] == 2 and cfg["names"] == {0: "dano_cogollero", 1: "otro_dano"}
    assert Path(cfg["path"]).is_absolute() and Path(cfg["path"]) == version.resolve()
    assert (cfg["train"], cfg["val"], cfg["test"]) == ("images/train", "images/val", "images/test")
    assert (version / "clases.txt").read_text(encoding="utf-8").split() == ["dano_cogollero", "otro_dano"]
    doc = (version / "criterios_curacion.md").read_text(encoding="utf-8")
    for texto in ("# Criterios de curación del dataset v1.0", "Semilla aleatoria: 42", "distancia de Hamming <= 6",
                  "| Nitidez menor al umbral | borrosa | 1 |", "| Casi-duplicado de una imagen más nítida | casi_duplicado | 2 |",
                  "| Sin archivo de etiqueta | sin_etiqueta | 1 |", "| Incluidas en el dataset | 23 |",
                  "ningún grupo aparece en más de una partición", "0: dano_cogollero", "1: otro_dano",
                  "dano_cogollero_leve, dano_cogollero_moderado, dano_cogollero_severo -> 0: dano_cogollero"):
        assert texto in doc, texto


def test_menos_de_tres_grupos_divide_por_imagen(tmp_path: Path, clases_proyecto: Path, capsys) -> None:
    img = tmp_path / "img"
    for i in range(10):
        vuelo = "V01" if i < 5 else "V02"
        guardar_png(img / f"P01_20261121_{vuelo}_{i:04d}.png", sintetico.textura_aleatoria(96, 96, 100 + i))
    salida = tmp_path / "cur"
    assert cd.main(["--imagenes", str(img), "--clases", str(clases_proyecto), "--salida", str(salida), "--lado-max", "0"]) == 0
    assert "ADVERTENCIA IMPORTANTE" in capsys.readouterr().err
    doc = (salida / "v1.0" / "criterios_curacion.md").read_text(encoding="utf-8")
    assert "DIVISIÓN POR IMAGEN" in doc and "por imagen (respaldo" in doc
    filas = _curacion(salida / "v1.0" / "curacion.csv")
    assert sorted({f["particion"] for f in filas.values()}) == ["test", "train", "val"]
    assert not (salida / "v1.0" / "labels").exists()  # sin --etiquetas no se crea labels/


def test_enlaces_forzar_y_calidad_csv(dataset: Dict[str, Path], clases_proyecto: Path) -> None:
    rep = dataset["raiz"] / "calidad"
    assert cc.main(["--imagenes", str(dataset["imagenes"]), "--salida", str(rep), "--lado-max", "0"]) == 0
    assert _correr(dataset, clases_proyecto, "--enlaces", "--calidad", str(rep / "calidad.csv")) == 0
    version = dataset["raiz"] / "curados" / "v1.0"
    imagenes = [p for parte in ("train", "val", "test") for p in (version / "images" / parte).iterdir()]
    assert imagenes and all(p.is_symlink() for p in imagenes)
    filas = _curacion(version / "curacion.csv")
    assert {f["fuente_calidad"] for f in filas.values()} == {"calidad.csv"}
    assert _correr(dataset, clases_proyecto) == 2  # la versión ya existe
    assert _correr(dataset, clases_proyecto, "--forzar") == 0
    assert not any(p.is_symlink() for parte in ("train", "val", "test") for p in (version / "images" / parte).iterdir())


def test_grupo_regex(tmp_path: Path, clases_proyecto: Path, capsys) -> None:
    img = tmp_path / "img"
    semilla = 200
    for campo in "ABCD":
        for i in range(4):
            guardar_png(img / f"campo{campo}_{i:03d}.png", sintetico.textura_aleatoria(96, 96, semilla))
            semilla += 1
    salida = tmp_path / "cur"
    assert cd.main(["--imagenes", str(img), "--clases", str(clases_proyecto), "--salida", str(salida), "--lado-max", "0",
                    "--grupo-regex", r"^(campo[A-Z])_"]) == 0
    assert "ADVERTENCIA IMPORTANTE" not in capsys.readouterr().err
    filas = _curacion(salida / "v1.0" / "curacion.csv")
    por_grupo: Dict[str, set] = {}
    for f in filas.values():
        por_grupo.setdefault(f["grupo"], set()).add(f["particion"])
    assert set(por_grupo) == {"campoA", "campoB", "campoC", "campoD"}
    assert all(len(p) == 1 for p in por_grupo.values())


def test_manifiesto_agrupa_por_parcela(dataset: Dict[str, Path], clases_proyecto: Path) -> None:
    manifiesto = dataset["raiz"] / "manifiesto.csv"
    filas: List[Dict[str, str]] = []
    for p in sorted(dataset["imagenes"].rglob("*.png")):
        parcela, _, vuelo, _ = p.stem.split("_")
        filas.append({"archivo_nuevo": p.name, "parcela": parcela, "vuelo": vuelo, "fecha_hora": ""})
    with open(manifiesto, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["archivo_nuevo", "parcela", "vuelo", "fecha_hora"])
        w.writeheader()
        w.writerows(filas)
    assert _correr(dataset, clases_proyecto, "--manifiesto", str(manifiesto), "--grupo-por", "parcela") == 0
    cur = _curacion(dataset["raiz"] / "curados" / "v1.0" / "curacion.csv")
    incluidas = [f for f in cur.values() if f["decision"] == "incluida"]
    assert {f["fuente_grupo"] for f in incluidas} == {"manifiesto"}
    por_parcela: Dict[str, set] = {}
    for f in incluidas:
        por_parcela.setdefault(f["grupo"], set()).add(f["particion"])
    assert set(por_parcela) == {"P01", "P02", "P03", "P04"} and all(len(p) == 1 for p in por_parcela.values())


def test_sin_etiqueta_es_fondo(dataset: Dict[str, Path], clases_proyecto: Path) -> None:
    assert _correr(dataset, clases_proyecto, "--sin-etiqueta-es-fondo") == 0
    version = dataset["raiz"] / "curados" / "v1.0"
    fila = _curacion(version / "curacion.csv")["P04_20261124_V01_0005.png"]
    assert fila["decision"] == "incluida" and fila["n_cajas"] == "0"
    assert (version / "labels" / fila["particion"] / "P04_20261124_V01_0005.txt").read_text() == ""
    assert "se incluyeron como fondo" in (version / "criterios_curacion.md").read_text(encoding="utf-8")


def test_errores(dataset: Dict[str, Path], clases_proyecto: Path, tmp_path: Path) -> None:
    assert _correr(dataset, clases_proyecto, "--umbral-nitidez", "1e15") == 2
    assert (dataset["raiz"] / "curados" / "v1.0" / "curacion.csv").exists()  # queda el diagnóstico
    assert _correr(dataset, clases_proyecto, "--split", "50", "40", "20", "--version", "v9") == 2
    assert _correr(dataset, clases_proyecto, "--fusionar", "0,1:0 3:1", "--version", "v8") == 2
    assert _correr(dataset, clases_proyecto, "--version", "..", "--forzar") == 2  # nombre de versión inseguro
    assert cd.main(["--imagenes", str(dataset["imagenes"]), "--clases", str(clases_proyecto), "--salida", str(dataset["raiz"]),
                    "--version", "imagenes", "--forzar"]) == 2  # la salida contiene la entrada: no se borra nada
    assert dataset["imagenes"].is_dir() and any(dataset["imagenes"].rglob("*.png"))
    guardar_png(dataset["imagenes"] / "otra" / "P01_20261121_V01_0001.png", sintetico.textura_aleatoria(64, 64, 5))
    assert _correr(dataset, clases_proyecto, "--version", "v7") == 2  # nombre repetido en subcarpetas
