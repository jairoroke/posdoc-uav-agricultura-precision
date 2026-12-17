"""Pruebas de bench_entorno.py (A1): sondas robustas, pruebas cortas y reportes."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

import bench_entorno as be


def test_comando_inexistente_no_falla() -> None:
    r = be.ejecutar_comando(["comando_que_no_existe_xyz", "--version"])
    assert r["ok"] is False and "no está en PATH" in r["motivo"]


def test_comando_con_tiempo_agotado() -> None:
    t0 = time.perf_counter()
    r = be.ejecutar_comando(["sleep", "5"], tiempo_limite=0.5)
    assert r["ok"] is False and "tiempo agotado" in r["motivo"]
    assert time.perf_counter() - t0 < 4


def test_sonda_con_excepcion_y_con_tiempo_agotado() -> None:
    r = be.sonda(lambda: 1 / 0)
    assert r["disponible"] is False and "ZeroDivisionError" in r["detalle"]
    r = be.sonda(lambda: time.sleep(3) or be.resultado(True, 1), segundos=0.2)
    assert r["disponible"] is False and "tiempo agotado" in r["detalle"]
    with pytest.raises(TimeoutError):
        be.con_tiempo_limite(lambda: time.sleep(2), 0.1)


def test_version_cudnn() -> None:
    assert be.version_cudnn(90100) == "9.1.0 (90100)"
    assert be.version_cudnn(8902) == "8.9.2 (8902)"
    assert be.version_cudnn(None) == be.NO_DISPONIBLE


def test_prueba_numpy_pequena() -> None:
    r = be.prueba_numpy([64, 128], repeticiones=2)
    assert [x["n"] for x in r] == [64, 128]
    assert all(x["gflops"] > 0 and x["repeticiones"] == 2 for x in r)


def test_prueba_disco_pequena_borra_temporal(tmp_path: Path) -> None:
    r = be.prueba_disco(str(tmp_path), mib=4, repeticiones=1)
    assert r["tam_mib"] == 4 and r["escritura_mib_s"] > 0 and r["lectura_mib_s"] > 0
    assert list(tmp_path.iterdir()) == []


def test_prueba_cnn_cpu_rapida() -> None:
    r = be.prueba_cnn("mobilenet_v3_small", "cpu", lote=1, resolucion=64, calentamiento=1, repeticiones=2, presupuesto_s=30)
    assert r["repeticiones"] == 2 and r["mediana_ms"] > 0 and r["img_s"] > 0
    assert r["pesos"].startswith("aleatorios")


def test_inventario_tolera_sondas_que_fallan(monkeypatch, tmp_path: Path) -> None:
    def falla() -> dict:
        raise RuntimeError("simulado")

    monkeypatch.setattr(be, "sonda_torch", falla)
    monkeypatch.setattr(be, "sonda_nvidia_smi", falla)
    inv = be.inventario(str(tmp_path))
    assert inv["torch"]["disponible"] is False and "simulado" in inv["torch"]["detalle"]
    assert inv["python"]["disponible"] is True


def test_main_genera_json_y_md(tmp_path: Path) -> None:
    codigo = be.main(
        ["--salida", str(tmp_path), "--rapido", "--omitir", "cnn", "--mb-disco", "4", "--equipo", "equipo prueba", "--nota", "nota de prueba"]
    )
    assert codigo == 0
    jsons = list(tmp_path.glob("reporte_entorno_equipo-prueba_*.json"))
    mds = list(tmp_path.glob("reporte_entorno_equipo-prueba_*.md"))
    assert len(jsons) == 1 and len(mds) == 1
    datos = json.loads(jsons[0].read_text(encoding="utf-8"))
    assert datos["benchmarks"]["numpy_matmul"]["ok"] is True
    assert "cnn" not in datos["benchmarks"]
    md = mds[0].read_text(encoding="utf-8")
    for texto in ("## 5. Resumen para el informe A1", "## 6. Pendientes detectados", "nota de prueba", "weights=None"):
        assert texto in md
    gflops = datos["benchmarks"]["numpy_matmul"]["resultados"][0]["gflops"]
    assert f"{gflops:.1f} GFLOPS" in datos["resumen"]


def test_resumen_y_pendientes_solo_con_valores_medidos() -> None:
    no = be.resultado(False, None, "falta")
    inv = {k: no for k in ("hostname", "gpu_nvidia_smi", "torch", "torchvision", "tensorrt", "onnxruntime", "opencv",
                           "jetson", "ros2", "gazebo", "mavros", "px4", "zed_sdk", "numpy", "ram", "disco", "python")}
    inv["sistema_operativo"] = be.resultado(True, {"sistema": "SO X", "kernel": "k1", "arquitectura": "arm"})
    inv["cpu"] = be.resultado(True, {"modelo": "CPU Y", "nucleos_logicos": 4, "nucleos_utilizables": 4, "nucleos_fisicos": 4})
    datos = {
        "fecha_hora": "2026-01-01T00:00:00", "version": "0.1.0", "equipo": "e", "argumentos": {"omitir": []},
        "inventario": inv,
        "benchmarks": {"modo": "rapido", "numpy_matmul": {"ok": True, "resultados": [
            {"n": 1024, "repeticiones": 3, "mediana_s": 0.01, "gflops": 123.4}]}},
    }
    pendientes = be.detectar_pendientes(datos)
    texto = " ".join(pendientes)
    for nombre in ("TensorRT", "ROS 2", "Gazebo", "MAVROS", "PX4", "ZED SDK", "Jetson", "PyTorch"):
        assert nombre in texto
    resumen = be.redactar_resumen(datos)
    assert "123.4 GFLOPS con n=1024" in resumen
    assert "No se detectó GPU" in resumen and "no es una Jetson" in resumen
    datos["pendientes"], datos["resumen"] = pendientes, resumen
    md = be.a_markdown(datos)
    assert "Prueba omitida." in md


def test_sin_pytorch_las_pruebas_cnn_se_omiten_con_un_motivo(tmp_path: Path) -> None:
    args = be.construir_parser().parse_args(["--salida", str(tmp_path), "--omitir", "numpy", "disco", "torch_gpu"])
    b = be.pruebas(args, cuda=False, hay_torch=False)
    assert b["cnn"] == {"ok": False, "motivo": "PyTorch o torchvision no disponible", "resultados": []}
