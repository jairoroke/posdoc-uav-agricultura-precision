"""Pruebas de entrenar_cnn_base.py (A10) con teselas sintéticas diminutas en CPU."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import pytest
import torch

import entrenar_cnn_base as ec
from plagas_uav import sintetico


def _args(**kw) -> argparse.Namespace:
    base = ec.construir_parser().parse_args(["--datos", "x", "--salida", "y"])
    for k, v in kw.items():
        setattr(base, k, v)
    return base


@pytest.mark.parametrize("nombre", ec.MODELOS)
def test_modelos_con_pesos_aleatorios(nombre: str) -> None:
    modelo = ec.construir_modelo(nombre, 3, preentrenado=False).eval()
    with torch.no_grad():
        salida = modelo(torch.randn(2, 3, 64, 64))
    assert tuple(salida.shape) == (2, 3)


def test_preentrenado_sin_red_da_error_claro(monkeypatch) -> None:
    import torchvision

    def sin_red(*_a, **_k):
        raise RuntimeError("sin conexión (simulado)")

    monkeypatch.setattr(torchvision.models._api.WeightsEnum, "get_state_dict", sin_red)
    with pytest.raises(ec.ErrorEntrenamiento, match="pesos de ImageNet"):
        ec.construir_modelo("resnet18", 3, preentrenado=True)


def test_pesos_por_clase_y_rotacion() -> None:
    assert ec.pesos_por_clase([10, 20, 70]) == pytest.approx([100 / 30, 100 / 60, 100 / 210])
    x = torch.arange(2 * 4 * 4, dtype=torch.float32).reshape(2, 4, 4)
    for _ in range(8):
        y = ec.Rotacion90()(x)
        assert y.shape == x.shape and torch.equal(torch.sort(y.flatten()).values, torch.sort(x.flatten()).values)


def test_datos_carpeta_unica_estratificada(tmp_path: Path) -> None:
    sintetico.generar_teselas_sinteticas(tmp_path / "t", n_por_clase=10, tam=16, semilla=0)
    datos = ec.preparar_datos(_args(datos=str(tmp_path / "t")))
    assert datos.clases == ["dano_cogollero", "otro_dano", "sano"]  # orden alfabético por omisión
    conteos = datos.conteos()
    assert all(conteos[p][c] >= 1 for p in ("train", "val", "test") for c in datos.clases)
    todos = [m[0] for p in ("train", "val", "test") for m in datos.particiones[p]]
    assert len(todos) == 30 and len(set(todos)) == 30
    assert any("fuga" in a for a in datos.advertencias)


def test_datos_orden_de_clases_y_limite(tmp_path: Path) -> None:
    sintetico.generar_teselas_sinteticas(tmp_path / "t", n_por_clase=10, tam=16, semilla=0)
    clases = tmp_path / "clases_teselas.txt"
    clases.write_text("sano\ndano_cogollero\notro_dano\n", encoding="utf-8")
    datos = ec.preparar_datos(_args(datos=str(tmp_path / "t"), clases=str(clases), limite_por_clase=2))
    assert datos.clases == ["sano", "dano_cogollero", "otro_dano"]
    assert all(n <= 2 for c in datos.conteos().values() for n in c.values())


def test_datos_por_grupos_sin_fuga(tmp_path: Path) -> None:
    raiz = tmp_path / "t"
    rutas = sintetico.generar_teselas_sinteticas(raiz, n_por_clase=12, tam=16, semilla=1)
    for clase, lista in rutas.items():  # 4 imágenes de origen x 3 teselas por clase
        for i, ruta in enumerate(lista):
            ruta.rename(ruta.with_name(f"img{i // 3:02d}_{clase}_t{i % 3}.png"))
    datos = ec.preparar_datos(_args(datos=str(raiz), grupo_regex=r"^(img\d+)_"))
    grupos = {p: {m[0].name.split("_")[0] for m in datos.particiones[p]} for p in ("train", "val", "test")}
    assert not (grupos["train"] & grupos["val"]) and not (grupos["train"] & grupos["test"]) and not (grupos["val"] & grupos["test"])
    assert datos.modo.startswith("división por grupos")


def test_datos_con_subcarpetas_y_errores(tmp_path: Path) -> None:
    for p, n in (("train", 3), ("val", 1), ("test", 1)):
        sintetico.generar_teselas_sinteticas(tmp_path / "d" / p, n_por_clase=n, tam=16, semilla=2)
    datos = ec.preparar_datos(_args(datos=str(tmp_path / "d")))
    assert datos.modo.startswith("subcarpetas") and len(datos.particiones["train"]) == 9
    (tmp_path / "e" / "train" / "sano").mkdir(parents=True)
    with pytest.raises(ec.ErrorEntrenamiento, match="falta"):
        ec.preparar_datos(_args(datos=str(tmp_path / "e")))
    with pytest.raises(ec.ErrorEntrenamiento):
        ec.preparar_datos(_args(datos=str(tmp_path / "no_existe")))


def test_entrenamiento_minimo_de_punta_a_punta(tmp_path: Path) -> None:
    sintetico.generar_teselas_sinteticas(tmp_path / "t", n_por_clase=8, tam=32, semilla=3)
    salida = tmp_path / "res"
    codigo = ec.main(["--datos", str(tmp_path / "t"), "--salida", str(salida), "--modelo", "mobilenet_v3_small",
                      "--epocas", "2", "--lote", "4", "--tam", "32", "--dispositivo", "cpu", "--paciencia", "1",
                      "--nota", "PRUEBA AUTOMÁTICA CON DATOS SINTÉTICOS"])
    assert codigo == 0
    for archivo in ("historial.csv", "curvas.png", "mejor_modelo.pt", "metricas.json", "matriz_confusion.png", "resumen.md"):
        assert (salida / archivo).stat().st_size > 0, archivo
    with open(salida / "historial.csv", encoding="utf-8") as fh:
        filas = list(csv.DictReader(fh))
    assert 1 <= len(filas) <= 2 and "f1_macro_validacion" in filas[0]
    m = json.loads((salida / "metricas.json").read_text(encoding="utf-8"))
    assert m["modelo"]["preentrenado"] is False and m["entrenamiento"]["dispositivo"] == "cpu"
    assert 0.0 <= m["prueba"]["f1_macro"] <= 1.0 and len(m["prueba"]["por_clase"]) == 3
    assert sum(map(sum, m["prueba"]["matriz_confusion"])) == sum(m["datos"]["conteos"]["test"].values())
    resumen = (salida / "resumen.md").read_text(encoding="utf-8")
    assert resumen.splitlines()[0] == "**PRUEBA AUTOMÁTICA CON DATOS SINTÉTICOS**"
    assert "aleatorios (sin preentrenar)" in resumen and "MobileNetV3-Small" in resumen
    punto = torch.load(salida / "mejor_modelo.pt", map_location="cpu")
    assert punto["clases"] == ["dano_cogollero", "otro_dano", "sano"] and punto["tam"] == 32


def test_argumentos_invalidos(tmp_path: Path) -> None:
    assert ec.main(["--datos", str(tmp_path), "--salida", str(tmp_path / "s"), "--split", "50", "50", "0"]) == 2
    assert ec.main(["--datos", str(tmp_path / "no"), "--salida", str(tmp_path / "s")]) == 2
    if not torch.cuda.is_available():
        with pytest.raises(ec.ErrorEntrenamiento, match="cuda"):
            ec.elegir_dispositivo("cuda")
    assert ec.elegir_dispositivo("cpu") == "cpu"


def test_pesos_locales_inexistentes_dan_error_claro(tmp_path: Path) -> None:
    pytest.importorskip("timm")
    with pytest.raises(ec.ErrorEntrenamiento, match="No existe el archivo de pesos"):
        ec.construir_modelo("resnet18", 3, preentrenado=False, pesos_locales=str(tmp_path / "no_existe.pth"))


@pytest.mark.parametrize("nombre", ec.MODELOS)
def test_pesos_locales_de_timm_se_cargan(nombre: str, tmp_path: Path) -> None:
    timm = pytest.importorskip("timm")
    # Pesos guardados de un modelo timm de 1000 clases: la carga debe reiniciar el clasificador a 3 salidas.
    origen = timm.create_model(ec.NOMBRES_TIMM[nombre], pretrained=False)
    archivo = tmp_path / "pesos.pth"
    torch.save(origen.state_dict(), archivo)
    modelo = ec.construir_modelo(nombre, 3, preentrenado=False, pesos_locales=str(archivo)).eval()
    with torch.no_grad():
        assert tuple(modelo(torch.randn(2, 3, 64, 64)).shape) == (2, 3)
    # una capa convolucional copiada tal cual del archivo
    clave = next(k for k, v in origen.state_dict().items() if v.ndim == 4)
    assert torch.equal(modelo.state_dict()[clave], origen.state_dict()[clave])


def test_preentrenado_y_pesos_locales_juntos_se_rechazan(tmp_path: Path) -> None:
    codigo = ec.main(["--datos", str(tmp_path), "--salida", str(tmp_path / "s"), "--preentrenado", "--pesos-locales", "x.pth"])
    assert codigo == 2


def test_semilla_particion_fija_la_division(tmp_path: Path) -> None:
    raiz = tmp_path / "t"
    rutas = sintetico.generar_teselas_sinteticas(raiz, n_por_clase=24, tam=16, semilla=1)
    for clase, lista in rutas.items():  # 8 imágenes de origen x 3 teselas por clase
        for i, ruta in enumerate(lista):
            ruta.rename(ruta.with_name(f"img{i // 3:02d}_{clase}_t{i % 3}.png"))

    def division(**kw):
        d = ec.preparar_datos(_args(datos=str(raiz), grupo_regex=r"^(img\d+)_", **kw))
        return {p: sorted(m[0].name for m in d.particiones[p]) for p in ("train", "val", "test")}

    base = division(semilla=42)
    assert division(semilla=43, semilla_particion=42) == base
    assert division(semilla=7, semilla_particion=42) == base
