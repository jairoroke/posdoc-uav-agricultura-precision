"""Pruebas de las funciones compartidas del paquete plagas_uav."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
from sklearn.metrics import cohen_kappa_score, f1_score, precision_recall_fscore_support

from plagas_uav import sintetico
from plagas_uav.archivos import listar_imagenes
from plagas_uav.exif import convertir_dms, convertir_fecha_exif, leer_metadatos
from plagas_uav.hashes import contar_bits_tabla, distancia_hamming, distancias_hamming, phash_entero, sha256_archivo
from plagas_uav.metricas import (
    exactitud,
    f1_macro,
    interpretar_kappa,
    kappa_cohen,
    matriz_confusion,
    prf_desde_matriz,
)
from plagas_uav.particion import dividir_estratificado, dividir_por_grupos, dividir_por_imagen
from plagas_uav.yolo import (
    Caja,
    ErrorFormatoYOLO,
    escribir_archivo_yolo,
    iou,
    leer_archivo_yolo,
    leer_clases,
    matriz_iou,
    parsear_fusion,
    problemas_caja,
)
from utilidades import guardar_jpg_exif, guardar_png

CLASES = ["dano_cogollero_leve", "dano_cogollero_moderado", "dano_cogollero_severo", "otro_dano"]


# --------------------------------------------------------------------------- hashes


def test_sha256_valor_conocido(tmp_path: Path) -> None:
    ruta = tmp_path / "abc.txt"
    ruta.write_bytes(b"abc")
    assert sha256_archivo(ruta) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_distancias_hamming_y_respaldo_sin_bitwise_count() -> None:
    otros = [0, 0b1011, (1 << 64) - 1, 1 << 63]
    esperadas = [0, 3, 64, 1]
    assert distancias_hamming(0, otros).tolist() == esperadas
    assert [distancia_hamming(0, o) for o in otros] == esperadas
    arr = np.array(otros, dtype=np.uint64)
    assert contar_bits_tabla(arr).tolist() == esperadas
    assert distancias_hamming(5, []).size == 0


def test_phash_casi_duplicado_cerca_y_distinta_lejos() -> None:
    from PIL import Image

    base = sintetico.textura_aleatoria(128, 128, semilla=1)
    parecida = sintetico.ajustar_brillo(base, 4)
    distinta = sintetico.textura_aleatoria(128, 128, semilla=2)
    h = phash_entero(Image.fromarray(base))
    assert distancia_hamming(h, phash_entero(Image.fromarray(base))) == 0
    assert distancia_hamming(h, phash_entero(Image.fromarray(parecida))) <= 6
    assert distancia_hamming(h, phash_entero(Image.fromarray(distinta))) > 12


# --------------------------------------------------------------------------- YOLO e IoU


def test_iou_valores_conocidos() -> None:
    a = Caja(0, 0.25, 0.5, 0.5, 1.0)  # x en [0, 0.5]
    b = Caja(0, 0.50, 0.5, 0.5, 1.0)  # x en [0.25, 0.75]
    assert iou(a, a) == pytest.approx(1.0)
    assert iou(a, b) == pytest.approx(1 / 3)
    assert iou(a, Caja(0, 0.9, 0.5, 0.1, 0.1)) == 0.0
    m = matriz_iou([a, b], [b, a, Caja(1, 0.9, 0.9, 0.1, 0.1)])
    assert m.shape == (2, 3)
    assert m[0, 0] == pytest.approx(1 / 3) and m[0, 1] == pytest.approx(1.0) and m[1, 2] == 0.0
    assert matriz_iou([], [a]).shape == (0, 1)


def test_yolo_ida_y_vuelta(tmp_path: Path) -> None:
    cajas = [Caja(0, 0.5, 0.5, 0.2, 0.3), Caja(3, 0.1, 0.9, 0.05, 0.05)]
    escribir_archivo_yolo(tmp_path / "a.txt", cajas)
    leidas = leer_archivo_yolo(tmp_path / "a.txt")
    assert [(c.clase, round(c.cx, 6), round(c.h, 6)) for c in leidas] == [(0, 0.5, 0.3), (3, 0.1, 0.05)]
    pred = [Caja(1, 0.5, 0.5, 0.2, 0.2, 0.87)]
    escribir_archivo_yolo(tmp_path / "p.txt", pred, con_confianza=True)
    assert leer_archivo_yolo(tmp_path / "p.txt", con_confianza=True)[0].conf == pytest.approx(0.87)
    assert leer_archivo_yolo(tmp_path / "no_existe.txt") == []


def test_yolo_errores_de_formato(tmp_path: Path) -> None:
    (tmp_path / "seis.txt").write_text("0 0.5 0.5 0.2 0.2 0.9\n")
    with pytest.raises(ErrorFormatoYOLO, match=r"seis.txt:1"):
        leer_archivo_yolo(tmp_path / "seis.txt")
    (tmp_path / "cinco.txt").write_text("\n0 0.5 0.5 0.2 0.2\n")
    with pytest.raises(ErrorFormatoYOLO, match=r"cinco.txt:2: se esperaban 6"):
        leer_archivo_yolo(tmp_path / "cinco.txt", con_confianza=True)
    (tmp_path / "neg.txt").write_text("0 0.5 0.5 -0.2 0.2\n")
    with pytest.raises(ErrorFormatoYOLO, match="positivos"):
        leer_archivo_yolo(tmp_path / "neg.txt")
    (tmp_path / "texto.txt").write_text("a 0.5 0.5 0.2 0.2\n")
    with pytest.raises(ErrorFormatoYOLO, match="no numérico"):
        leer_archivo_yolo(tmp_path / "texto.txt")


def test_problemas_caja() -> None:
    assert problemas_caja(Caja(0, 0.5, 0.5, 0.2, 0.2), 4) == []
    assert "fuera de rango" in problemas_caja(Caja(7, 0.5, 0.5, 0.2, 0.2), 4)[0]
    assert "fuera de la imagen" in problemas_caja(Caja(0, 0.95, 0.5, 0.2, 0.2), 4)[0]


def test_leer_clases(tmp_path: Path) -> None:
    (tmp_path / "c.txt").write_text("a\n\nb\n# comentario\nc\n", encoding="utf-8")
    assert leer_clases(tmp_path / "c.txt") == ["a", "b", "c"]
    (tmp_path / "d.txt").write_text("a\na\n", encoding="utf-8")
    with pytest.raises(ValueError, match="repetidos"):
        leer_clases(tmp_path / "d.txt")


def test_fusion_del_proyecto() -> None:
    f = parsear_fusion("0,1,2:0 3:1", CLASES)
    assert dict(f.mapa) == {0: 0, 1: 0, 2: 0, 3: 1}
    assert f.nombres == ("dano_cogollero", "otro_dano")
    fusionadas = f.aplicar([Caja(2, 0.5, 0.5, 0.1, 0.1), Caja(3, 0.5, 0.5, 0.1, 0.1)])
    assert [c.clase for c in fusionadas] == [0, 1]
    assert f.describir(CLASES)[0].startswith("dano_cogollero_leve, dano_cogollero_moderado, dano_cogollero_severo -> 0")


def test_fusion_nombre_explicito_y_errores() -> None:
    f = parsear_fusion("0,1,2:0=cogollero 3:1=otro", CLASES)
    assert f.nombres == ("cogollero", "otro")
    with pytest.raises(ValueError, match="Faltan clases"):
        parsear_fusion("0,1,2:0", CLASES)
    with pytest.raises(ValueError, match="más de una vez"):
        parsear_fusion("0,1:0 1,2,3:1", CLASES)
    with pytest.raises(ValueError, match="consecutivos"):
        parsear_fusion("0,1,2:0 3:2", CLASES)
    with pytest.raises(ValueError, match="no existe"):
        parsear_fusion("0,1,2,3:0 4:1", CLASES)
    with pytest.raises(ValueError, match="inválido"):
        parsear_fusion("0,1,2-0", CLASES)


# --------------------------------------------------------------------------- métricas


def test_kappa_caso_a_mano() -> None:
    # po = 3/4; pe = 0.5*0.25 + 0.5*0.75 = 0.5; kappa = (0.75-0.5)/(1-0.5) = 0.5
    assert kappa_cohen([0, 0, 1, 1], [0, 1, 1, 1]) == pytest.approx(0.5)
    assert kappa_cohen([0, 1, 2, 0], [0, 1, 2, 0]) == pytest.approx(1.0)
    assert kappa_cohen([1, 1, 1], [1, 1, 1]) is None  # sin variabilidad: no definido
    assert kappa_cohen([], []) is None


@pytest.mark.parametrize("pesos, sk", [(None, None), ("lineal", "linear"), ("cuadratico", "quadratic")])
def test_kappa_contra_scikit_learn(pesos, sk) -> None:
    rng = np.random.default_rng(7)
    a = rng.integers(0, 3, 200).tolist()
    b = [x if rng.random() < 0.6 else int(rng.integers(0, 3)) for x in a]
    esperado = cohen_kappa_score(a, b, labels=[0, 1, 2], weights=sk)
    assert kappa_cohen(a, b, [0, 1, 2], pesos) == pytest.approx(esperado, abs=1e-12)


def test_interpretacion_landis_koch() -> None:
    assert interpretar_kappa(-0.1).startswith("pobre")
    assert interpretar_kappa(0.0).startswith("leve")
    assert interpretar_kappa(0.35).startswith("aceptable")
    assert interpretar_kappa(0.60).startswith("moderado")
    assert interpretar_kappa(0.61).startswith("sustancial")
    assert interpretar_kappa(0.81).startswith("casi perfecto")
    assert interpretar_kappa(1.0).startswith("casi perfecto")
    assert interpretar_kappa(None) == "no definido"


def test_prf_y_f1_macro_contra_scikit_learn() -> None:
    rng = np.random.default_rng(3)
    y = rng.integers(0, 3, 150)
    p = np.where(rng.random(150) < 0.7, y, rng.integers(0, 3, 150))
    m = matriz_confusion(y, p, 3)
    precision, recall, f1, soporte = precision_recall_fscore_support(y, p, labels=[0, 1, 2], zero_division=0)
    filas = prf_desde_matriz(m)
    assert [f["precision"] for f in filas] == pytest.approx(precision.tolist())
    assert [f["recall"] for f in filas] == pytest.approx(recall.tolist())
    assert [f["f1"] for f in filas] == pytest.approx(f1.tolist())
    assert [f["soporte"] for f in filas] == soporte.tolist()
    assert f1_macro(m) == pytest.approx(f1_score(y, p, average="macro"))
    assert exactitud(m) == pytest.approx(float(np.mean(y == p)))
    # clase ausente en verdad y en predicción: no entra al promedio (igual que scikit-learn sin labels)
    m4 = matriz_confusion([0, 1, 1], [0, 1, 0], 4)
    assert f1_macro(m4) == pytest.approx(f1_score([0, 1, 1], [0, 1, 0], average="macro"))


# --------------------------------------------------------------------------- EXIF


def test_conversion_dms_y_fecha() -> None:
    assert convertir_dms((20, 30, 0), "N") == pytest.approx(20.5)
    assert convertir_dms((99, 15, 36), "W") == pytest.approx(-(99 + 15 / 60 + 36 / 3600))
    assert convertir_dms((1, 2), "N") is None
    assert convertir_fecha_exif("2026:11:21 10:15:03").isoformat() == "2026-11-21T10:15:03"
    assert convertir_fecha_exif("0000:00:00 00:00:00") is None
    assert convertir_fecha_exif(None) is None


def test_leer_metadatos_jpg_con_exif_y_xmp(tmp_path: Path) -> None:
    rgb = sintetico.textura_aleatoria(48, 64, semilla=3)
    ruta = guardar_jpg_exif(
        tmp_path / "DJI_0001.JPG", rgb, fecha="2026:11:21 10:15:03", lat=20.5, lon=-99.26, alt=2050.5,
        xmp_alt_rel=30.2, xmp_gimbal=-90.0,
    )
    m = leer_metadatos(ruta)
    assert m.error is None
    assert m.fecha_hora.isoformat() == "2026-11-21T10:15:03"
    assert m.camara == "DJI FC6310"
    assert (m.ancho_px, m.alto_px) == (64, 48)
    assert m.lat == pytest.approx(20.5, abs=1e-6)
    assert m.lon == pytest.approx(-99.26, abs=1e-6)
    assert m.alt_gps_m == pytest.approx(2050.5)
    assert m.alt_relativa_m == pytest.approx(30.2)
    assert m.gimbal_pitch_deg == pytest.approx(-90.0)
    assert m.exposicion_s == pytest.approx(0.001)
    assert m.focal_mm == pytest.approx(8.8)
    assert m.iso == 100


def test_leer_metadatos_sin_exif_y_archivo_danado(tmp_path: Path) -> None:
    ruta = guardar_png(tmp_path / "a.png", sintetico.textura_aleatoria(10, 10, 0))
    m = leer_metadatos(ruta)
    assert m.fecha_hora is None and m.lat is None and m.camara is None and m.ancho_px == 10
    danado = tmp_path / "b.jpg"
    danado.write_bytes(b"no es imagen")
    assert leer_metadatos(danado).error is not None


def test_listar_imagenes_ignora_ocultos(tmp_path: Path) -> None:
    for nombre in ("a.JPG", "._a.JPG", "b.png", "c.txt", "sub/d.tif", ".oculta/e.jpg"):
        (tmp_path / nombre).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / nombre).write_bytes(b"x")
    assert [p.relative_to(tmp_path).as_posix() for p in listar_imagenes(tmp_path)] == ["a.JPG", "b.png", "sub/d.tif"]
    assert [p.name for p in listar_imagenes(tmp_path, recursivo=False)] == ["a.JPG", "b.png"]


# --------------------------------------------------------------------------- partición


def test_division_por_grupos_sin_particion_vacia_y_determinista() -> None:
    tamanos = {"g1": 10, "g2": 10, "g3": 10}
    asig = dividir_por_grupos(tamanos, [70, 15, 15], semilla=1)
    assert sorted(asig.values()) == ["test", "train", "val"]
    grandes = {f"v{i:02d}": 5 + (i % 7) for i in range(40)}
    a1 = dividir_por_grupos(grandes, [70, 15, 15], semilla=42)
    a2 = dividir_por_grupos(grandes, [70, 15, 15], semilla=42)
    assert a1 == a2
    total = sum(grandes.values())
    fraccion = {p: sum(n for g, n in grandes.items() if a1[g] == p) / total for p in ("train", "val", "test")}
    assert abs(fraccion["train"] - 0.70) < 0.03 and abs(fraccion["val"] - 0.15) < 0.03


def test_division_por_imagen_nunca_deja_train_vacio() -> None:
    asig = dividir_por_imagen(["a", "b"], [10, 45, 45], semilla=0)
    assert "train" in asig.values()
    asig3 = dividir_por_imagen(["a", "b", "c"], [70, 15, 15], semilla=0)
    assert sorted(asig3.values()) == ["test", "train", "val"]


def test_division_estratificada_por_clase() -> None:
    etiquetas = {f"{c}_{i}": c for c in range(3) for i in range(10)}
    asig = dividir_estratificado(etiquetas, [70, 15, 15], semilla=0)
    for c in range(3):
        partes = [asig[k] for k, v in etiquetas.items() if v == c]
        assert partes.count("val") >= 1 and partes.count("test") >= 1 and partes.count("train") >= 6


def test_generador_sintetico(tmp_path: Path) -> None:
    rutas = sintetico.generar_teselas_sinteticas(tmp_path, n_por_clase=3, tam=32, semilla=0)
    assert set(rutas) == {"sano", "dano_cogollero", "otro_dano"}
    assert all(len(v) == 3 and all(p.exists() for p in v) for v in rutas.values())
    with pytest.raises(ValueError):
        sintetico.tesela_sintetica("plaga_inventada", 16, np.random.default_rng(0))
    assert not math.isnan(float(sintetico.desenfocar(sintetico.textura_aleatoria(16, 16, 0)).mean()))


def test_mensajes_de_argparse_en_espanol(capsys) -> None:
    import evaluar_detector

    parser = evaluar_detector.construir_parser()
    assert "muestra esta ayuda y termina" in parser.format_help()
    assert parser.format_help().startswith("uso: ")
    with pytest.raises(SystemExit):
        parser.parse_args([])
    assert "faltan argumentos obligatorios" in capsys.readouterr().err
