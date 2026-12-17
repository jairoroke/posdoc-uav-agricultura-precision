"""Pruebas de organizar_imagenes.py (A5) con imágenes sintéticas con EXIF y XMP falsos."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Dict, List

import pytest

import organizar_imagenes as oi
from plagas_uav import sintetico
from plagas_uav.hashes import sha256_archivo
from utilidades import fijar_mtime, guardar_jpg_exif, guardar_png

CARPETA_VUELO = Path("datos/crudos/2026/2026-11-21_P01_V01")


@pytest.fixture
def origen(tmp_path: Path) -> Path:
    """Tarjeta SD simulada: el orden por nombre NO coincide con el orden por hora de captura.

    - DJI_0001.JPG 10:15:05, DJI_0002.JPG 10:15:01 (+ DJI_0002.DNG), DJI_0003.JPG 10:15:03
    - extra/IMG_0100.png sin EXIF, fecha de modificación 10:20:00
    """
    sd = tmp_path / "SD"
    datos = [("DJI_0001.JPG", "10:15:05", 20.50, -99.26, 1), ("DJI_0002.JPG", "10:15:01", 20.51, -99.27, 2),
             ("DJI_0003.JPG", "10:15:03", 20.52, -99.25, 3)]
    for nombre, hora, lat, lon, semilla in datos:
        guardar_jpg_exif(
            sd / nombre, sintetico.textura_aleatoria(48, 64, semilla), fecha=f"2026:11:21 {hora}",
            lat=lat, lon=lon, alt=2050.5, xmp_alt_rel=30.2, xmp_gimbal=-90.0,
        )
    (sd / "DJI_0002.DNG").write_bytes(b"RAW simulado " * 100)
    fijar_mtime(sd / "DJI_0002.DNG", "2026-11-25T08:00:00")
    png = guardar_png(sd / "extra" / "IMG_0100.png", sintetico.textura_aleatoria(32, 32, 9))
    fijar_mtime(png, "2026-11-21T10:20:00")
    return sd


def _args(origen: Path, destino: Path, *extra: str) -> List[str]:
    return ["--origen", str(origen), "--destino", str(destino), "--parcela", "P01", "--vuelo", "V01",
            "--cultivo", "maiz", "--etapa", "V6", *extra]


def _manifiesto(carpeta: Path) -> List[Dict[str, str]]:
    with open(carpeta / "manifiesto.csv", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_organiza_renombra_y_ordena_por_hora(origen: Path, tmp_path: Path) -> None:
    raiz = tmp_path / "proyecto"
    assert oi.main(_args(origen, raiz)) == 0
    carpeta = raiz / CARPETA_VUELO
    nombres = sorted(p.name for p in carpeta.iterdir())
    assert nombres == [
        "P01_20261121_V01_0001.dng", "P01_20261121_V01_0001.jpg", "P01_20261121_V01_0002.jpg",
        "P01_20261121_V01_0003.jpg", "P01_20261121_V01_0004.png", "manifiesto.csv", "metadatos_vuelo.json",
    ]
    filas = {f["archivo_nuevo"]: f for f in _manifiesto(carpeta)}
    assert filas["P01_20261121_V01_0001.jpg"]["archivo_original"] == "DJI_0002.JPG"
    assert filas["P01_20261121_V01_0002.jpg"]["archivo_original"] == "DJI_0003.JPG"
    assert filas["P01_20261121_V01_0003.jpg"]["archivo_original"] == "DJI_0001.JPG"
    assert filas["P01_20261121_V01_0004.png"]["archivo_original"] == "extra/IMG_0100.png"
    assert filas["P01_20261121_V01_0001.dng"]["fuente_fecha"] == "exif_par"
    assert filas["P01_20261121_V01_0004.png"]["fuente_fecha"] == "mtime"
    assert filas["P01_20261121_V01_0001.jpg"]["fuente_fecha"] == "exif"
    assert filas["P01_20261121_V01_0001.dng"]["fecha_hora"] == "2026-11-21T10:15:01"


def test_manifiesto_columnas_hash_y_metadatos(origen: Path, tmp_path: Path) -> None:
    raiz = tmp_path / "proyecto"
    oi.main(_args(origen, raiz))
    carpeta = raiz / CARPETA_VUELO
    with open(carpeta / "manifiesto.csv", encoding="utf-8") as fh:
        encabezado = next(csv.reader(fh))
    assert encabezado == oi.CAMPOS_MANIFIESTO
    assert encabezado[:19] == [
        "archivo_nuevo", "archivo_original", "sha256", "fecha_hora", "fuente_fecha", "lat", "lon", "alt_gps_m",
        "alt_relativa_m", "camara", "focal_mm", "exposicion_s", "iso", "ancho_px", "alto_px", "parcela", "vuelo",
        "cultivo", "etapa",
    ]
    for f in _manifiesto(carpeta):
        assert f["sha256"] == sha256_archivo(carpeta / f["archivo_nuevo"])
        assert f["sha256"] == sha256_archivo(origen / f["archivo_original"])
        assert (f["parcela"], f["vuelo"], f["cultivo"], f["etapa"]) == ("P01", "V01", "maiz", "V6")
    f = {x["archivo_nuevo"]: x for x in _manifiesto(carpeta)}["P01_20261121_V01_0003.jpg"]
    assert float(f["lat"]) == pytest.approx(20.50, abs=1e-6)
    assert float(f["lon"]) == pytest.approx(-99.26, abs=1e-6)
    assert float(f["alt_gps_m"]) == pytest.approx(2050.5)
    assert float(f["alt_relativa_m"]) == pytest.approx(30.2)
    assert float(f["gimbal_pitch_deg"]) == pytest.approx(-90.0)
    assert f["camara"] == "DJI FC6310"
    assert float(f["focal_mm"]) == pytest.approx(8.8)
    assert float(f["exposicion_s"]) == pytest.approx(0.001)
    assert (f["iso"], f["ancho_px"], f["alto_px"]) == ("100", "64", "48")
    dng = {x["archivo_nuevo"]: x for x in _manifiesto(carpeta)}["P01_20261121_V01_0001.dng"]
    assert dng["lat"] == "" and dng["camara"] == ""


def test_metadatos_vuelo_json(origen: Path, tmp_path: Path) -> None:
    meta = tmp_path / "meta.json"
    meta.write_text(json.dumps({"clima": "despejado", "piloto": "prueba", "altura_agl_plan_m": None, "extra_x": 1}), encoding="utf-8")
    raiz = tmp_path / "proyecto"
    assert oi.main(_args(origen, raiz, "--meta", str(meta))) == 0
    d = json.loads((raiz / CARPETA_VUELO / "metadatos_vuelo.json").read_text(encoding="utf-8"))
    assert (d["parcela"], d["vuelo"], d["cultivo"], d["etapa"], d["fecha_vuelo"]) == ("P01", "V01", "maiz", "V6", "2026-11-21")
    assert d["clima"] == "despejado" and d["piloto"] == "prueba" and d["dron"] is None and d["otros"] == {"extra_x": 1}
    assert d["n_archivos"] == 5 and d["n_disparos"] == 4 and d["n_con_gps"] == 3
    assert d["rango_tiempo"]["inicio"] == "2026-11-21T10:15:01"
    assert d["rango_tiempo"]["fin"] == "2026-11-21T10:20:00"
    assert d["caja_gps"]["lat_min"] == pytest.approx(20.50, abs=1e-6)
    assert d["caja_gps"]["lon_max"] == pytest.approx(-99.25, abs=1e-6)
    assert d["version"] and d["herramienta"] == "organizar_imagenes.py"
    assert d["por_extension"] == {".jpg": 3, ".dng": 1, ".png": 1}


def test_idempotente(origen: Path, tmp_path: Path, capsys) -> None:
    raiz = tmp_path / "proyecto"
    assert oi.main(_args(origen, raiz)) == 0
    antes = (raiz / CARPETA_VUELO / "manifiesto.csv").read_text(encoding="utf-8")
    capsys.readouterr()
    assert oi.main(_args(origen, raiz)) == 0
    salida = capsys.readouterr().out
    assert "copiados: 0" in salida and "omitidos por ser idénticos: 5" in salida
    assert (raiz / CARPETA_VUELO / "manifiesto.csv").read_text(encoding="utf-8") == antes


def test_conflicto_requiere_forzar(origen: Path, tmp_path: Path) -> None:
    raiz = tmp_path / "proyecto"
    oi.main(_args(origen, raiz))
    alterado = raiz / CARPETA_VUELO / "P01_20261121_V01_0002.jpg"
    alterado.write_bytes(b"contenido distinto")
    assert oi.main(_args(origen, raiz)) == 2
    assert alterado.read_bytes() == b"contenido distinto"  # no se tocó nada
    assert oi.main(_args(origen, raiz, "--forzar")) == 0
    assert sha256_archivo(alterado) == sha256_archivo(origen / "DJI_0003.JPG")


def test_verificar_ok_modificado_faltante(origen: Path, tmp_path: Path) -> None:
    raiz = tmp_path / "proyecto"
    oi.main(_args(origen, raiz))
    carpeta = raiz / CARPETA_VUELO
    assert oi.main(["--verificar", str(carpeta)]) == 0
    (carpeta / "P01_20261121_V01_0001.jpg").write_bytes(b"alterado")
    (carpeta / "P01_20261121_V01_0004.png").unlink()
    (carpeta / "intruso.jpg").write_bytes(b"x")
    reporte = tmp_path / "verificacion.csv"
    assert oi.main(["--verificar", str(carpeta), "--reporte", str(reporte)]) == 1
    with open(reporte, encoding="utf-8") as fh:
        estados = {f["archivo"]: f["estado"] for f in csv.DictReader(fh)}
    assert estados["P01_20261121_V01_0001.jpg"] == "modificado"
    assert estados["P01_20261121_V01_0004.png"] == "faltante"
    assert estados["P01_20261121_V01_0002.jpg"] == "OK"
    assert estados["intruso.jpg"] == "no_registrado"


def test_mover_borra_originales_solo_al_final(origen: Path, tmp_path: Path) -> None:
    raiz = tmp_path / "proyecto"
    assert oi.main(_args(origen, raiz, "--mover")) == 0
    assert not any(p.is_file() for p in origen.rglob("*"))
    assert oi.main(["--verificar", str(raiz / CARPETA_VUELO)]) == 0


def test_destino_llamado_datos_y_fecha_forzada(origen: Path, tmp_path: Path) -> None:
    datos = tmp_path / "proyecto" / "datos"
    assert oi.main(_args(origen, datos, "--fecha", "2026-12-01")) == 0
    carpeta = datos / "crudos" / "2026" / "2026-12-01_P01_V01"
    assert (carpeta / "P01_20261201_V01_0001.jpg").exists()
    assert not (datos / "datos").exists()


def test_simular_no_copia(origen: Path, tmp_path: Path, capsys) -> None:
    raiz = tmp_path / "proyecto"
    assert oi.main(_args(origen, raiz, "--simular")) == 0
    assert "DJI_0002.JPG -> P01_20261121_V01_0001.jpg" in capsys.readouterr().out
    assert not (raiz / CARPETA_VUELO).exists()


def test_errores_de_argumentos(origen: Path, tmp_path: Path) -> None:
    vacio = tmp_path / "vacio"
    vacio.mkdir()
    assert oi.main(_args(vacio, tmp_path / "p")) == 2
    malos = _args(origen, tmp_path / "p")
    malos[malos.index("P01")] = "P_01"
    assert oi.main(malos) == 2
    assert oi.main(["--origen", str(origen)]) == 2
    assert oi.main(["--verificar", str(tmp_path / "no_existe")]) == 2
