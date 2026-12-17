#!/usr/bin/env python3
"""Inventario de hardware y software, y pruebas iniciales de rendimiento (actividad A1).

Genera en ``--salida``:

- ``reporte_entorno_<equipo>_<AAAAMMDD>.json``: datos crudos (evidencia).
- ``reporte_entorno_<equipo>_<AAAAMMDD>.md``: tablas en español, el párrafo
  "Resumen para el informe A1" (redactado solo con valores medidos) y la lista
  "Pendientes detectados".

Cada sonda y cada prueba corre protegida con try/except y tiempo límite: si algo falta
o falla se reporta como "no disponible" y el script continúa. No descarga nada: las
redes neuronales se construyen con pesos aleatorios (``weights=None``), lo cual no
cambia la latencia porque esta depende de la arquitectura, del tamaño de la entrada y
del dispositivo, no del valor de los pesos.

Este archivo es autocontenido (solo biblioteca estándar; NumPy, PyTorch, torchvision,
OpenCV, onnxruntime y TensorRT se usan si están instalados), así que se puede copiar
solo a la Jetson.

Ejemplos:
    python3 bench_entorno.py --equipo estacion-gpu-cda --salida reportes_entorno
    python3 bench_entorno.py --equipo jetson-orin-nx --rapido --salida reportes_entorno
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import re
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

try:  # versión del paquete si el script está junto a plagas_uav/
    from plagas_uav import __version__ as VERSION
except Exception:  # noqa: BLE001 - el script debe funcionar solo
    VERSION = "0.1.0"


def _argparse_en_espanol() -> None:
    """Textos de argparse en español (usa plagas_uav.cli si existe; si no, una tabla mínima)."""
    try:
        from plagas_uav.cli import activar_espanol

        activar_espanol()
        return
    except Exception:  # noqa: BLE001 - copia autónoma del script
        pass
    tabla = {
        "usage: ": "uso: ",
        "options": "opciones",
        "optional arguments": "opciones",
        "show this help message and exit": "muestra esta ayuda y termina",
        "the following arguments are required: %s": "faltan argumentos obligatorios: %s",
        "unrecognized arguments: %s": "argumentos no reconocidos: %s",
        "argument %(argument_name)s: %(message)s": "argumento %(argument_name)s: %(message)s",
        "invalid choice: %(value)r (choose from %(choices)s)": "opción inválida: %(value)r (elija entre %(choices)s)",
        "invalid %(type)s value: %(value)r": "valor inválido para %(type)s: %(value)r",
        "expected one argument": "se esperaba un valor",
    }
    argparse._ = lambda texto: tabla.get(texto, texto)  # type: ignore[attr-defined]

NO_DISPONIBLE = "no disponible"
PRUEBAS = ("numpy", "torch_gpu", "cnn", "disco")
MODELOS_CNN = ("resnet18", "mobilenet_v3_small")
NOMBRES_MODELO = {"resnet18": "ResNet-18", "mobilenet_v3_small": "MobileNetV3-Small"}
MIB = 1 << 20


# --------------------------------------------------------------------------- utilidades


def _limpiar(texto: Optional[str]) -> str:
    """Quita códigos de color ANSI y espacios sobrantes."""
    if not texto:
        return ""
    return re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", texto).strip()


def resultado(disponible: bool, valor: Any = None, detalle: str = "") -> Dict[str, Any]:
    """Estructura común de una sonda del inventario."""
    return {"disponible": bool(disponible), "valor": valor, "detalle": detalle}


def ejecutar_comando(cmd: Sequence[str], tiempo_limite: float = 15.0) -> Dict[str, Any]:
    """Ejecuta un comando externo (sin shell) con tiempo límite. Nunca lanza excepción.

    Returns:
        ``{"ok": bool, "salida": str, "motivo": str}``.
    """
    if shutil.which(cmd[0]) is None:
        return {"ok": False, "salida": "", "motivo": f"'{cmd[0]}' no está en PATH"}
    try:
        r = subprocess.run(
            list(cmd), capture_output=True, text=True, errors="replace", timeout=tiempo_limite
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "salida": "", "motivo": f"tiempo agotado ({tiempo_limite:.0f} s)"}
    except (OSError, ValueError) as e:
        return {"ok": False, "salida": "", "motivo": f"{type(e).__name__}: {e}"}
    salida = _limpiar(r.stdout) or _limpiar(r.stderr)
    if r.returncode != 0:
        return {"ok": False, "salida": salida, "motivo": f"código de salida {r.returncode}"}
    return {"ok": True, "salida": salida, "motivo": ""}


def con_tiempo_limite(fn: Callable[[], Any], segundos: float) -> Any:
    """Ejecuta ``fn`` en un hilo y espera como máximo ``segundos``.

    Raises:
        TimeoutError: si no terminó a tiempo (el hilo sigue en segundo plano como daemon).
        Exception: la excepción que haya lanzado ``fn``.
    """
    caja: Dict[str, Any] = {}

    def objetivo() -> None:
        try:
            caja["valor"] = fn()
        except BaseException as e:  # noqa: BLE001 - se re-lanza en el hilo principal
            caja["error"] = e

    hilo = threading.Thread(target=objetivo, daemon=True)
    hilo.start()
    hilo.join(segundos)
    if hilo.is_alive():
        raise TimeoutError(f"tiempo agotado ({segundos:.0f} s)")
    if "error" in caja:
        error = caja["error"]
        if isinstance(error, Exception):
            raise error
        raise RuntimeError(f"{type(error).__name__}: {error}")
    return caja.get("valor")


def sonda(fn: Callable[[], Dict[str, Any]], segundos: float = 30.0) -> Dict[str, Any]:
    """Corre una sonda con tiempo límite; cualquier error se reporta como no disponible."""
    try:
        r = con_tiempo_limite(fn, segundos)
        if not isinstance(r, dict) or "disponible" not in r:
            return resultado(True, r)
        return r
    except Exception as e:  # noqa: BLE001 - el inventario nunca debe detenerse
        return resultado(False, None, f"{type(e).__name__}: {e}")


def _importar(nombre: str) -> Any:
    import importlib

    return importlib.import_module(nombre)


def _leer_texto(ruta: str, max_bytes: int = 4096) -> Optional[str]:
    try:
        with open(ruta, "rb") as fh:
            return fh.read(max_bytes).decode("utf-8", errors="replace").replace("\x00", "").strip()
    except OSError:
        return None


# --------------------------------------------------------------------------- inventario


def sonda_so() -> Dict[str, Any]:
    """Sistema operativo, kernel y arquitectura."""
    nombre = None
    texto = _leer_texto("/etc/os-release")
    if texto:
        m = re.search(r'^PRETTY_NAME="?([^"\n]+)"?', texto, re.M)
        nombre = m.group(1) if m else None
    return resultado(
        True,
        {
            "sistema": nombre or platform.platform(),
            "kernel": platform.release(),
            "arquitectura": platform.machine(),
        },
    )


def _lscpu() -> Dict[str, str]:
    r = ejecutar_comando(["lscpu"], 10)
    datos: Dict[str, str] = {}
    if r["ok"]:
        for linea in r["salida"].splitlines():
            if ":" in linea:
                k, v = linea.split(":", 1)
                datos[k.strip()] = v.strip()
    return datos


def sonda_cpu() -> Dict[str, Any]:
    """Modelo de CPU y número de núcleos."""
    info = _lscpu()
    modelo = info.get("Model name")
    if not modelo:
        texto = _leer_texto("/proc/cpuinfo", 65536) or ""
        m = re.search(r"^model name\s*:\s*(.+)$", texto, re.M)
        modelo = m.group(1).strip() if m else (platform.processor() or None)
    fisicos = None
    try:
        por_socket = int(info.get("Core(s) per socket", info.get("Core(s) per cluster", "")))
        sockets = int(info.get("Socket(s)", info.get("Cluster(s)", "1")) or 1)
        fisicos = por_socket * sockets
    except ValueError:
        pass
    try:
        utilizables: Optional[int] = len(os.sched_getaffinity(0))  # type: ignore[attr-defined]
    except (AttributeError, OSError):
        utilizables = None
    return resultado(
        bool(modelo),
        {
            "modelo": modelo or NO_DISPONIBLE,
            "nucleos_logicos": os.cpu_count(),
            "nucleos_utilizables": utilizables,
            "nucleos_fisicos": fisicos,
        },
    )


def sonda_ram() -> Dict[str, Any]:
    """Memoria RAM total y disponible (GiB) según /proc/meminfo."""
    texto = _leer_texto("/proc/meminfo", 8192)
    if not texto:
        return resultado(False, None, "/proc/meminfo no legible")
    valores = {}
    for clave in ("MemTotal", "MemAvailable"):
        m = re.search(rf"^{clave}:\s+(\d+)\s+kB", texto, re.M)
        if m:
            valores[clave] = int(m.group(1)) * 1024 / (1 << 30)
    return resultado(
        "MemTotal" in valores,
        {"total_gib": valores.get("MemTotal"), "disponible_gib": valores.get("MemAvailable")},
    )


def sonda_disco(ruta: str) -> Dict[str, Any]:
    """Espacio libre en el disco que contiene ``ruta``."""
    uso = shutil.disk_usage(ruta)
    return resultado(
        True,
        {
            "ruta": str(Path(ruta).resolve()),
            "total_gib": uso.total / (1 << 30),
            "libre_gib": uso.free / (1 << 30),
            "sistema_archivos": tipo_sistema_archivos(ruta),
        },
    )


def tipo_sistema_archivos(ruta: str) -> Optional[str]:
    """Tipo de sistema de archivos (ext4, overlay, tmpfs, ...) según /proc/mounts."""
    texto = _leer_texto("/proc/mounts", 1 << 20)
    if not texto:
        return None
    destino = str(Path(ruta).resolve())
    mejor, tipo = "", None
    for linea in texto.splitlines():
        partes = linea.split()
        if len(partes) >= 3:
            punto = partes[1].replace("\\040", " ")
            if (destino == punto or destino.startswith(punto.rstrip("/") + "/")) and len(punto) >= len(mejor):
                mejor, tipo = punto, partes[2]
    return tipo


def sonda_python() -> Dict[str, Any]:
    """Versión e intérprete de Python."""
    return resultado(True, {"version": platform.python_version(), "ejecutable": sys.executable})


def sonda_numpy() -> Dict[str, Any]:
    """Versión de NumPy y biblioteca BLAS con la que se compiló (si se puede consultar)."""
    np = _importar("numpy")
    blas = None
    try:
        config = np.show_config(mode="dicts")
        blas_info = config.get("Build Dependencies", {}).get("blas", {})
        blas = " ".join(str(blas_info.get(k, "")) for k in ("name", "version")).strip() or None
    except Exception:  # noqa: BLE001 - NumPy antiguo no tiene mode="dicts"
        pass
    return resultado(True, {"version": np.__version__, "blas": blas or NO_DISPONIBLE})


def version_cudnn(v: Optional[int]) -> str:
    """Convierte el entero de ``torch.backends.cudnn.version()`` a texto (p. ej. 90100 -> "9.1.0 (90100)").

    cuDNN 9 codifica mayor*10000 + menor*100 + parche; cuDNN 8 y anteriores, mayor*1000 + menor*100 + parche.
    """
    if not v:
        return NO_DISPONIBLE
    if v >= 10000:
        texto = f"{v // 10000}.{(v % 10000) // 100}.{v % 100}"
    else:
        texto = f"{v // 1000}.{(v % 1000) // 100}.{v % 100}"
    return f"{texto} ({v})"


def sonda_torch() -> Dict[str, Any]:
    """PyTorch: versión, CUDA con la que se compiló, cuDNN y GPUs visibles."""
    torch = _importar("torch")
    cuda_ok = bool(torch.cuda.is_available())
    try:
        cudnn = torch.backends.cudnn.version()
    except Exception:  # noqa: BLE001
        cudnn = None
    valor: Dict[str, Any] = {
        "version": torch.__version__,
        "cuda_compilado": torch.version.cuda or NO_DISPONIBLE,
        "cudnn": version_cudnn(cudnn),
        "cuda_disponible": cuda_ok,
        "hilos_cpu": torch.get_num_threads(),
    }
    if cuda_ok:
        gpus = []
        for i in range(torch.cuda.device_count()):
            p = torch.cuda.get_device_properties(i)
            gpus.append(
                {
                    "nombre": p.name,
                    "memoria_gib": p.total_memory / (1 << 30),
                    "capacidad": f"{p.major}.{p.minor}",
                }
            )
        valor["gpus"] = gpus
    return resultado(True, valor)


def sonda_torchvision() -> Dict[str, Any]:
    """Versión de torchvision."""
    tv = _importar("torchvision")
    return resultado(True, {"version": tv.__version__})


def sonda_nvidia_smi() -> Dict[str, Any]:
    """GPU según ``nvidia-smi --query-gpu=name,memory.total,driver_version``."""
    r = ejecutar_comando(
        ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"], 20
    )
    if not r["ok"]:
        return resultado(False, None, r["motivo"])
    gpus = []
    for linea in r["salida"].splitlines():
        partes = [p.strip() for p in linea.split(",")]
        if len(partes) >= 3:
            gpus.append({"nombre": partes[0], "memoria_total": partes[1], "controlador": partes[2]})
    return resultado(bool(gpus), gpus or r["salida"])


def sonda_tensorrt() -> Dict[str, Any]:
    """TensorRT (``import tensorrt``)."""
    trt = _importar("tensorrt")
    return resultado(True, {"version": getattr(trt, "__version__", "instalado")})


def sonda_onnxruntime() -> Dict[str, Any]:
    """onnxruntime y proveedores de ejecución disponibles."""
    ort = _importar("onnxruntime")
    return resultado(
        True, {"version": ort.__version__, "proveedores": list(ort.get_available_providers())}
    )


def sonda_opencv() -> Dict[str, Any]:
    """Versión de OpenCV y si se compiló con CUDA."""
    cv2 = _importar("cv2")
    compilado_cuda = None
    try:
        m = re.search(r"NVIDIA CUDA:\s*(\S+)", cv2.getBuildInformation())
        compilado_cuda = m.group(1) if m else "NO"
    except Exception:  # noqa: BLE001
        pass
    dispositivos = None
    try:
        dispositivos = int(cv2.cuda.getCudaEnabledDeviceCount())
    except Exception:  # noqa: BLE001
        dispositivos = 0
    con_cuda = (compilado_cuda or "").upper().startswith("YES") and bool(dispositivos)
    return resultado(
        True,
        {
            "version": cv2.__version__,
            "compilado_con_cuda": compilado_cuda or NO_DISPONIBLE,
            "dispositivos_cuda": dispositivos,
            "cuda_utilizable": con_cuda,
        },
    )


def sonda_jetson() -> Dict[str, Any]:
    """Detección de Jetson: /etc/nv_tegra_release, /proc/device-tree/model, jetson_release, nvpmodel."""
    tegra = _leer_texto("/etc/nv_tegra_release")
    modelo = _leer_texto("/proc/device-tree/model")
    valor: Dict[str, Any] = {
        "nv_tegra_release": tegra.splitlines()[0] if tegra else NO_DISPONIBLE,
        "device_tree_model": modelo or NO_DISPONIBLE,
    }
    jr = ejecutar_comando(["jetson_release"], 20)
    valor["jetson_release"] = "\n".join(jr["salida"].splitlines()[:15]) if jr["ok"] else f"{NO_DISPONIBLE}: {jr['motivo']}"
    nv = ejecutar_comando(["nvpmodel", "-q"], 10)
    valor["nvpmodel"] = " ".join(nv["salida"].split()) if nv["ok"] else f"{NO_DISPONIBLE}: {nv['motivo']}"
    es_jetson = bool(tegra) or ("jetson" in (modelo or "").lower()) or ("nvidia" in (modelo or "").lower())
    return resultado(es_jetson, valor, "" if es_jetson else "no se detectó Jetson")


def sonda_ros2() -> Dict[str, Any]:
    """ROS 2: variable ROS_DISTRO, ``ros2`` en PATH y distribuciones en /opt/ros."""
    distro = os.environ.get("ROS_DISTRO")
    ruta_ros2 = shutil.which("ros2")
    instaladas = sorted(p.name for p in Path("/opt/ros").glob("*") if p.is_dir()) if Path("/opt/ros").is_dir() else []
    valor = {
        "ROS_DISTRO": distro or NO_DISPONIBLE,
        "ros2_en_PATH": ruta_ros2 or NO_DISPONIBLE,
        "distribuciones_en_opt_ros": instaladas or NO_DISPONIBLE,
    }
    disponible = bool(distro or ruta_ros2)
    detalle = ""
    if not disponible and instaladas:
        detalle = "instalado en /opt/ros pero el entorno no está cargado (source /opt/ros/<distro>/setup.bash)"
    elif not disponible:
        detalle = "ROS_DISTRO vacío y ros2 no está en PATH"
    return resultado(disponible, valor, detalle)


def sonda_gazebo() -> Dict[str, Any]:
    """Gazebo (gz sim --versions o gz --versions)."""
    for cmd in (["gz", "sim", "--versions"], ["gz", "--versions"]):
        r = ejecutar_comando(cmd, 20)
        if r["ok"] and r["salida"]:
            return resultado(True, {"comando": " ".join(cmd), "versiones": " ".join(r["salida"].split())})
    return resultado(False, None, f"gz no respondió: {r['motivo']}")


def sonda_mavros() -> Dict[str, Any]:
    """MAVROS (``ros2 pkg prefix mavros``; si ROS no está cargado, se busca en /opt/ros)."""
    r = ejecutar_comando(["ros2", "pkg", "prefix", "mavros"], 30)
    if r["ok"] and r["salida"]:
        return resultado(True, {"prefijo": r["salida"].splitlines()[-1]})
    encontrados = [str(p) for p in Path("/opt/ros").glob("*/share/mavros")] if Path("/opt/ros").is_dir() else []
    if encontrados:
        return resultado(True, {"ruta": encontrados}, "encontrado en /opt/ros (sin cargar el entorno de ROS)")
    return resultado(False, None, r["motivo"] or "paquete no encontrado")


def sonda_px4() -> Dict[str, Any]:
    """PX4: variables de entorno PX4*, binario ``px4`` en PATH o carpeta ~/PX4-Autopilot."""
    variables = sorted(k for k in os.environ if k.upper().startswith("PX4"))
    binario = shutil.which("px4")
    casa = Path.home()
    candidatos = [casa / "PX4-Autopilot", casa / "PX4-Autopilot" / "build" / "px4_sitl_default" / "bin" / "px4"]
    existentes = [str(p) for p in candidatos if p.exists()]
    valor = {
        "variables_PX4": variables or NO_DISPONIBLE,
        "px4_en_PATH": binario or NO_DISPONIBLE,
        "rutas_encontradas": existentes or NO_DISPONIBLE,
    }
    disponible = bool(variables or binario or existentes)
    return resultado(disponible, valor, "" if disponible else "sin variables PX4*, binario px4 ni carpeta ~/PX4-Autopilot")


def sonda_zed() -> Dict[str, Any]:
    """ZED SDK en /usr/local/zed (versión leída de include/sl/Camera.hpp si existe)."""
    raiz = Path("/usr/local/zed")
    if not raiz.is_dir():
        return resultado(False, None, "/usr/local/zed no existe")
    version = None
    cabecera = _leer_texto(str(raiz / "include" / "sl" / "Camera.hpp"), 1 << 20)
    if cabecera:
        partes = [re.search(rf"#define\s+ZED_SDK_{p}_VERSION\s+(\d+)", cabecera) for p in ("MAJOR", "MINOR", "PATCH")]
        if all(partes):
            version = ".".join(m.group(1) for m in partes)  # type: ignore[union-attr]
    return resultado(True, {"ruta": str(raiz), "version": version or "no determinada"})


def inventario(dir_salida: str) -> Dict[str, Dict[str, Any]]:
    """Ejecuta todas las sondas del inventario."""
    sondas: Dict[str, Callable[[], Dict[str, Any]]] = {
        "hostname": lambda: resultado(True, socket.gethostname()),
        "sistema_operativo": sonda_so,
        "cpu": sonda_cpu,
        "ram": sonda_ram,
        "disco": lambda: sonda_disco(dir_salida),
        "python": sonda_python,
        "numpy": sonda_numpy,
        "torch": sonda_torch,
        "torchvision": sonda_torchvision,
        "gpu_nvidia_smi": sonda_nvidia_smi,
        "tensorrt": sonda_tensorrt,
        "onnxruntime": sonda_onnxruntime,
        "opencv": sonda_opencv,
        "jetson": sonda_jetson,
        "ros2": sonda_ros2,
        "gazebo": sonda_gazebo,
        "mavros": sonda_mavros,
        "px4": sonda_px4,
        "zed_sdk": sonda_zed,
    }
    tiempos = {"torch": 120.0, "tensorrt": 60.0, "mavros": 45.0, "jetson": 45.0}
    return {nombre: sonda(fn, tiempos.get(nombre, 30.0)) for nombre, fn in sondas.items()}


# --------------------------------------------------------------------------- pruebas


def prueba_numpy(tamanos: Sequence[int], repeticiones: int, calentamiento: int = 1) -> List[Dict[str, Any]]:
    """GFLOPS de ``a @ b`` en float32 con NumPy (mediana de ``repeticiones``). GFLOPS = 2 n^3 / t / 1e9."""
    np = _importar("numpy")
    rng = np.random.default_rng(0)
    salida = []
    for n in tamanos:
        a = rng.standard_normal((n, n), dtype=np.float32)
        b = rng.standard_normal((n, n), dtype=np.float32)
        for _ in range(calentamiento):
            a @ b
        tiempos = []
        for _ in range(repeticiones):
            t0 = time.perf_counter()
            a @ b
            tiempos.append(time.perf_counter() - t0)
        mediana = statistics.median(tiempos)
        salida.append(
            {"n": n, "repeticiones": repeticiones, "mediana_s": mediana, "gflops": 2 * n**3 / mediana / 1e9}
        )
    return salida


def prueba_torch_gpu(tamanos: Sequence[int], repeticiones: int, calentamiento: int = 3) -> List[Dict[str, Any]]:
    """GFLOPS de multiplicación de matrices en GPU (fp32 y fp16) con PyTorch y CUDA."""
    torch = _importar("torch")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA no disponible en PyTorch")
    tf32 = bool(torch.backends.cuda.matmul.allow_tf32)
    salida = []
    for n in tamanos:
        for nombre, dtype in (("fp32", torch.float32), ("fp16", torch.float16)):
            a = torch.randn(n, n, device="cuda", dtype=dtype)
            b = torch.randn(n, n, device="cuda", dtype=dtype)
            for _ in range(calentamiento):
                a @ b
            torch.cuda.synchronize()
            tiempos = []
            for _ in range(repeticiones):
                t0 = time.perf_counter()
                a @ b
                torch.cuda.synchronize()
                tiempos.append(time.perf_counter() - t0)
            mediana = statistics.median(tiempos)
            salida.append(
                {
                    "n": n,
                    "tipo": nombre,
                    "repeticiones": repeticiones,
                    "mediana_s": mediana,
                    "gflops": 2 * n**3 / mediana / 1e9,
                    "tf32_permitido": tf32 if nombre == "fp32" else None,
                }
            )
            del a, b
    torch.cuda.empty_cache()
    return salida


def construir_cnn(nombre: str) -> Any:
    """Construye ResNet-18 o MobileNetV3-Small con pesos aleatorios (sin descargar nada)."""
    tv = _importar("torchvision")
    fn = getattr(tv.models, nombre)
    try:
        return fn(weights=None)
    except TypeError:  # torchvision < 0.13
        return fn(pretrained=False)


def prueba_cnn(
    nombre: str,
    dispositivo: str,
    lote: int,
    resolucion: int,
    calentamiento: int,
    repeticiones: int,
    presupuesto_s: float,
) -> Dict[str, Any]:
    """Latencia de inferencia (mediana, ms) y rendimiento (img/s) de una CNN con pesos aleatorios.

    Se detiene antes de ``repeticiones`` si se agota ``presupuesto_s`` (mínimo 3 corridas medidas).
    """
    torch = _importar("torch")
    modelo = construir_cnn(nombre).eval().to(dispositivo)
    x = torch.randn(lote, 3, resolucion, resolucion, device=dispositivo)

    def sincronizar() -> None:
        if dispositivo == "cuda":
            torch.cuda.synchronize()

    contexto = torch.inference_mode if hasattr(torch, "inference_mode") else torch.no_grad
    tiempos: List[float] = []
    with contexto():
        for _ in range(calentamiento):
            modelo(x)
        sincronizar()
        inicio = time.perf_counter()
        while len(tiempos) < repeticiones:
            t0 = time.perf_counter()
            modelo(x)
            sincronizar()
            tiempos.append(time.perf_counter() - t0)
            if time.perf_counter() - inicio > presupuesto_s and len(tiempos) >= 3:
                break
    mediana = statistics.median(tiempos)
    return {
        "modelo": nombre,
        "dispositivo": dispositivo,
        "lote": lote,
        "resolucion": resolucion,
        "calentamiento": calentamiento,
        "repeticiones": len(tiempos),
        "mediana_ms": mediana * 1000.0,
        "img_s": lote / mediana,
        "hilos_cpu": torch.get_num_threads() if dispositivo == "cpu" else None,
        "pesos": "aleatorios (weights=None)",
    }


def _descartar_cache(ruta: str) -> bool:
    """Pide al kernel descartar de la caché las páginas del archivo (Linux, posix_fadvise)."""
    if not hasattr(os, "posix_fadvise"):
        return False
    try:
        fd = os.open(ruta, os.O_RDONLY)
        try:
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)  # type: ignore[attr-defined]
        finally:
            os.close(fd)
        return True
    except OSError:
        return False


def prueba_disco(directorio: str, mib: int, repeticiones: int) -> Dict[str, Any]:
    """Escritura y lectura secuencial con un archivo temporal de ``mib`` MiB (bloques de 4 MiB).

    La escritura incluye ``fsync``. Antes de leer se intenta descartar la caché del archivo;
    en algunos sistemas de archivos (p. ej. tmpfs u overlay) la lectura puede venir de memoria.
    """
    tam_bloque = 4 * MIB
    bloque = os.urandom(tam_bloque)
    n_bloques = max(1, (mib * MIB) // tam_bloque)
    total_mib = n_bloques * tam_bloque / MIB
    fd_tmp, ruta = tempfile.mkstemp(prefix="bench_disco_", suffix=".tmp", dir=directorio)
    os.close(fd_tmp)
    escrituras, lecturas, caches = [], [], []
    try:
        for _ in range(repeticiones):
            fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
            try:
                t0 = time.perf_counter()
                for _ in range(n_bloques):
                    vista = memoryview(bloque)
                    while vista:
                        escritos = os.write(fd, vista)
                        vista = vista[escritos:]
                os.fsync(fd)
                escrituras.append(total_mib / (time.perf_counter() - t0))
            finally:
                os.close(fd)
            caches.append(_descartar_cache(ruta))
            fd = os.open(ruta, os.O_RDONLY)
            try:
                t0 = time.perf_counter()
                while os.read(fd, tam_bloque):
                    pass
                lecturas.append(total_mib / (time.perf_counter() - t0))
            finally:
                os.close(fd)
    finally:
        try:
            os.remove(ruta)
        except OSError:
            pass
    return {
        "directorio": str(Path(directorio).resolve()),
        "sistema_archivos": tipo_sistema_archivos(directorio),
        "tam_mib": total_mib,
        "repeticiones": repeticiones,
        "escritura_mib_s": statistics.median(escrituras),
        "lectura_mib_s": statistics.median(lecturas),
        "cache_descartada": all(caches),
    }


def _protegida(fn: Callable[[], Any], segundos: float) -> Dict[str, Any]:
    """Corre una prueba con tiempo límite y captura errores."""
    t0 = time.perf_counter()
    try:
        return {"ok": True, "resultados": con_tiempo_limite(fn, segundos), "segundos": time.perf_counter() - t0}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "motivo": f"{type(e).__name__}: {e}", "segundos": time.perf_counter() - t0}


def pruebas(args: argparse.Namespace, cuda: bool, hay_torch: bool = True) -> Dict[str, Any]:
    """Ejecuta las pruebas de rendimiento según ``--rapido`` y ``--omitir``.

    Si PyTorch o torchvision no están disponibles, las pruebas de CNN se registran como no
    disponibles con un solo motivo (sin intentar cada configuración).
    """
    rapido = args.rapido
    omitir = set(args.omitir or [])
    b: Dict[str, Any] = {"modo": "rapido" if rapido else "completo"}

    if "numpy" not in omitir:
        print("  NumPy matmul...", file=sys.stderr)
        b["numpy_matmul"] = _protegida(lambda: prueba_numpy((1024, 2048), 3 if rapido else 10), 600)
    if "torch_gpu" not in omitir:
        if cuda:
            print("  PyTorch GPU matmul...", file=sys.stderr)
            b["torch_gpu_matmul"] = _protegida(
                lambda: prueba_torch_gpu((2048,) if rapido else (4096,), 5 if rapido else 20), 600
            )
        else:
            b["torch_gpu_matmul"] = {"ok": False, "motivo": "PyTorch sin CUDA"}
    if "cnn" not in omitir and not hay_torch:
        b["cnn"] = {"ok": False, "motivo": "PyTorch o torchvision no disponible", "resultados": []}
    elif "cnn" not in omitir:
        dispositivos = ["cpu"] + (["cuda"] if cuda else [])
        configuraciones = [(1, 224), (8, 224), (1, 640)]
        calentamiento = 2 if rapido else 5
        repeticiones = 10 if rapido else 30
        presupuesto = 20.0 if rapido else 60.0
        filas: List[Dict[str, Any]] = []
        for disp in dispositivos:
            for modelo in MODELOS_CNN:
                for lote, res in configuraciones:
                    print(f"  CNN {modelo} {disp} lote {lote} {res}x{res}...", file=sys.stderr)
                    r = _protegida(
                        lambda m=modelo, d=disp, l=lote, s=res: prueba_cnn(
                            m, d, l, s, calentamiento, repeticiones, presupuesto
                        ),
                        presupuesto * 10 + 120,
                    )
                    if r["ok"]:
                        filas.append(r["resultados"])
                    else:
                        filas.append(
                            {"modelo": modelo, "dispositivo": disp, "lote": lote, "resolucion": res, "error": r["motivo"]}
                        )
        b["cnn"] = {"ok": any("error" not in f for f in filas), "resultados": filas}
    if "disco" not in omitir:
        mib = args.mb_disco if args.mb_disco else (64 if rapido else 256)
        directorio = args.dir_disco or args.salida
        print(f"  Disco ({mib} MiB en {directorio})...", file=sys.stderr)
        b["disco"] = _protegida(lambda: prueba_disco(directorio, mib, 1 if rapido else 3), 900)
    return b


# --------------------------------------------------------------------------- reporte


def _v(inv: Dict[str, Any], clave: str, sub: Optional[str] = None) -> Any:
    """Valor de una sonda (o de un subcampo) si está disponible; ``None`` si no."""
    s = inv.get(clave) or {}
    valor = s.get("valor")
    if sub is None:
        return valor if s.get("disponible") else None
    if isinstance(valor, dict):
        return valor.get(sub)
    return None


def _num(x: Any, dec: int = 1) -> str:
    return f"{x:.{dec}f}" if isinstance(x, (int, float)) else str(x)


def _fmt_valor(valor: Any) -> str:
    if valor is None:
        return ""
    if isinstance(valor, float):
        return _num(valor, 2)
    if isinstance(valor, dict):
        return "; ".join(f"{k}: {_fmt_valor(v)}" for k, v in valor.items())
    if isinstance(valor, list):
        return ", ".join(_fmt_valor(v) for v in valor)
    return str(valor).replace("\n", " / ")


def _celda(texto: Any) -> str:
    return str(texto).replace("|", "\\|").replace("\n", " ")


def detectar_pendientes(d: Dict[str, Any]) -> List[str]:
    """Lista de elementos faltantes o fallidos, derivada solo de los resultados."""
    inv, b = d["inventario"], d["benchmarks"]
    p: List[str] = []
    torch_ok = inv["torch"]["disponible"]
    if not inv["gpu_nvidia_smi"]["disponible"] and not _v(inv, "torch", "cuda_disponible"):
        p.append("No se detectó GPU NVIDIA (nvidia-smi no disponible y PyTorch sin CUDA).")
    elif not inv["gpu_nvidia_smi"]["disponible"]:
        p.append("nvidia-smi no disponible (PyTorch sí ve CUDA; normal en algunas Jetson).")
    if not torch_ok:
        p.append("PyTorch no está instalado o no se pudo importar.")
    elif not _v(inv, "torch", "cuda_disponible"):
        p.append("PyTorch instalado sin acceso a CUDA (torch.cuda.is_available() = False).")
    if not inv["torchvision"]["disponible"]:
        p.append("torchvision no está instalado o no se pudo importar.")
    if not inv["numpy"]["disponible"]:
        p.append("NumPy no está instalado o no se pudo importar.")
    if not inv["tensorrt"]["disponible"]:
        p.append("TensorRT no encontrado (falló import tensorrt).")
    if not inv["onnxruntime"]["disponible"]:
        p.append("onnxruntime no está instalado.")
    else:
        prov = _v(inv, "onnxruntime", "proveedores") or []
        if not any(x in prov for x in ("CUDAExecutionProvider", "TensorrtExecutionProvider")):
            p.append(f"onnxruntime sin proveedor CUDA ni TensorRT (proveedores: {', '.join(prov)}).")
    if inv["opencv"]["disponible"] and not _v(inv, "opencv", "cuda_utilizable"):
        p.append("OpenCV sin CUDA utilizable (compilado sin CUDA o sin dispositivos).")
    elif not inv["opencv"]["disponible"]:
        p.append("OpenCV (cv2) no está instalado.")
    if not inv["jetson"]["disponible"]:
        p.append("No se detectó Jetson: si este equipo no es la Jetson Orin NX, ejecutar también ahí para completar A1.")
    etiquetas = {"ros2": "ROS 2", "gazebo": "Gazebo", "mavros": "MAVROS", "px4": "PX4", "zed_sdk": "ZED SDK"}
    for clave, nombre in etiquetas.items():
        if not inv[clave]["disponible"]:
            detalle = inv[clave].get("detalle") or NO_DISPONIBLE
            p.append(f"{nombre} no encontrado ({detalle}).")
    for clave, nombre in (("numpy_matmul", "NumPy matmul"), ("torch_gpu_matmul", "matmul en GPU"), ("disco", "disco")):
        if clave in b and not b[clave].get("ok") and not (clave == "torch_gpu_matmul" and not _v(inv, "torch", "cuda_disponible")):
            p.append(f"Prueba de {nombre} no completada: {b[clave].get('motivo')}.")
    if "cnn" in b and b["cnn"].get("motivo"):
        p.append(f"Pruebas de CNN no realizadas: {b['cnn']['motivo']}.")
    if "cnn" in b:
        for f in b["cnn"]["resultados"]:
            if "error" in f:
                p.append(
                    f"Prueba CNN {f['modelo']} en {f['dispositivo']} (lote {f['lote']}, {f['resolucion']} px) no completada: {f['error']}."
                )
    return p


def redactar_resumen(d: Dict[str, Any]) -> str:
    """Párrafo para el informe A1 construido SOLO con valores medidos en esta ejecución."""
    inv, b = d["inventario"], d["benchmarks"]
    frases: List[str] = []
    so = _v(inv, "sistema_operativo") or {}
    frases.append(
        f"El {d['fecha_hora'][:10]} se ejecutó bench_entorno.py (versión {d['version']}) en el equipo "
        f"«{d['equipo']}» (hostname {_v(inv, 'hostname') or NO_DISPONIBLE}; {so.get('sistema', NO_DISPONIBLE)}; "
        f"kernel {so.get('kernel', NO_DISPONIBLE)}; arquitectura {so.get('arquitectura', NO_DISPONIBLE)})."
    )
    cpu = (inv["cpu"].get("valor") or {})
    ram = _v(inv, "ram", "total_gib")
    disco = _v(inv, "disco", "libre_gib")
    frases.append(
        f"CPU: {cpu.get('modelo', NO_DISPONIBLE)}, {cpu.get('nucleos_logicos', NO_DISPONIBLE)} núcleos lógicos"
        + (f" ({cpu['nucleos_utilizables']} utilizables por el proceso)" if cpu.get("nucleos_utilizables") else "")
        + (f"; RAM total {_num(ram)} GiB" if ram is not None else "; RAM no determinada")
        + (f"; espacio libre en disco {_num(disco)} GiB." if disco is not None else ".")
    )
    gpus = _v(inv, "gpu_nvidia_smi")
    if gpus:
        frases.append("GPU según nvidia-smi: " + "; ".join(_fmt_valor(g) for g in gpus) + ".")
    else:
        frases.append("No se detectó GPU con nvidia-smi.")
    software = [f"Python {_v(inv, 'python', 'version') or NO_DISPONIBLE}", f"NumPy {_v(inv, 'numpy', 'version') or NO_DISPONIBLE}"]
    if inv["torch"]["disponible"]:
        t = inv["torch"]["valor"]
        software.append(
            f"PyTorch {t['version']} (CUDA de compilación: {t['cuda_compilado']}; cuDNN: {t['cudnn']}; "
            f"CUDA disponible: {'sí' if t['cuda_disponible'] else 'no'})"
        )
    else:
        software.append(f"PyTorch {NO_DISPONIBLE}")
    software.append(f"torchvision {_v(inv, 'torchvision', 'version') or NO_DISPONIBLE}")
    software.append(f"OpenCV {_v(inv, 'opencv', 'version') or NO_DISPONIBLE}")
    frases.append("Software: " + ", ".join(software) + ".")
    nm = b.get("numpy_matmul", {})
    if nm.get("ok"):
        partes = [f"{_num(r['gflops'])} GFLOPS con n={r['n']}" for r in nm["resultados"]]
        frases.append(
            "Multiplicación de matrices float32 con NumPy: " + " y ".join(partes)
            + f" (medianas de {nm['resultados'][0]['repeticiones']} repeticiones)."
        )
    tg = b.get("torch_gpu_matmul", {})
    if tg.get("ok"):
        partes = [f"{_num(r['gflops'])} GFLOPS en {r['tipo']} (n={r['n']})" for r in tg["resultados"]]
        frases.append("Multiplicación de matrices en GPU con PyTorch: " + "; ".join(partes) + ".")
    cnn = b.get("cnn", {})
    if cnn.get("ok"):
        for disp in ("cpu", "cuda"):
            filas = [f for f in cnn["resultados"] if f.get("dispositivo") == disp and "error" not in f]
            if not filas:
                continue
            textos = []
            for modelo in MODELOS_CNN:
                sub = [f for f in filas if f["modelo"] == modelo]
                if sub:
                    textos.append(
                        NOMBRES_MODELO[modelo] + ": "
                        + ", ".join(
                            f"{_num(f['mediana_ms'])} ms por lote ({_num(f['img_s'])} img/s) con lote {f['lote']} a {f['resolucion']}×{f['resolucion']}"
                            for f in sub
                        )
                    )
            frases.append(
                f"Inferencia en {'GPU (CUDA)' if disp == 'cuda' else 'CPU'} con pesos aleatorios "
                "(la latencia no depende del valor de los pesos), medianas: " + "; ".join(textos) + "."
            )
    di = b.get("disco", {})
    if di.get("ok"):
        r = di["resultados"]
        frases.append(
            f"Disco ({_num(r['tam_mib'], 0)} MiB en {r['directorio']}, sistema de archivos {r['sistema_archivos'] or NO_DISPONIBLE}): "
            f"escritura secuencial {_num(r['escritura_mib_s'])} MiB/s y lectura {_num(r['lectura_mib_s'])} MiB/s"
            + ("" if r["cache_descartada"] else " (no se pudo descartar la caché: la lectura puede venir de memoria)")
            + "."
        )
    faltan = [
        nombre
        for clave, nombre in (
            ("tensorrt", "TensorRT"),
            ("ros2", "ROS 2"),
            ("gazebo", "Gazebo"),
            ("mavros", "MAVROS"),
            ("px4", "PX4"),
            ("zed_sdk", "ZED SDK"),
        )
        if not inv[clave]["disponible"]
    ]
    if faltan:
        frases.append("No se detectaron en este equipo: " + ", ".join(faltan) + ".")
    frases.append("El equipo es una Jetson." if inv["jetson"]["disponible"] else "El equipo no es una Jetson.")
    if d.get("nota"):
        frases.append(f"(Nota del reporte: {d['nota']})")
    return " ".join(frases)


def _tabla_sondas(inv: Dict[str, Any], claves: Sequence[str], nombres: Dict[str, str]) -> List[str]:
    lineas = ["| Componente | Estado | Valor o detalle |", "|---|---|---|"]
    for clave in claves:
        s = inv[clave]
        estado = "disponible" if s["disponible"] else NO_DISPONIBLE
        texto = _fmt_valor(s.get("valor"))
        if s.get("detalle"):
            texto = f"{texto} ({s['detalle']})" if texto else s["detalle"]
        lineas.append(f"| {nombres.get(clave, clave)} | {estado} | {_celda(texto)} |")
    return lineas


def a_markdown(d: Dict[str, Any]) -> str:
    """Reporte en Markdown (español)."""
    inv, b = d["inventario"], d["benchmarks"]
    L: List[str] = [f"# Reporte de entorno de cómputo: {d['equipo']}", ""]
    if d.get("nota"):
        L += [f"> **Nota:** {d['nota']}", ""]
    L += [
        f"- Fecha y hora de la ejecución: {d['fecha_hora']}",
        f"- Herramienta: bench_entorno.py, versión {d['version']} (paquete plagas-uav-tools)",
        f"- Modo de pruebas: {b.get('modo')}; omitidas: {', '.join(d['argumentos'].get('omitir') or []) or 'ninguna'}",
        "- Proyecto SECIHTI, actividad A1: instalación de entorno de cómputo y pruebas iniciales de rendimiento.",
        "",
        "## 1. Sistema",
        "",
    ]
    L += _tabla_sondas(
        inv,
        ["hostname", "sistema_operativo", "cpu", "ram", "disco", "python"],
        {"hostname": "Hostname", "sistema_operativo": "Sistema operativo", "cpu": "CPU", "ram": "RAM (GiB)",
         "disco": "Disco de --salida (GiB)", "python": "Python"},
    )
    L += ["", "## 2. Bibliotecas de cómputo y GPU", ""]
    L += _tabla_sondas(
        inv,
        ["numpy", "torch", "torchvision", "gpu_nvidia_smi", "tensorrt", "onnxruntime", "opencv"],
        {"numpy": "NumPy", "torch": "PyTorch", "torchvision": "torchvision", "gpu_nvidia_smi": "GPU (nvidia-smi)",
         "tensorrt": "TensorRT", "onnxruntime": "onnxruntime", "opencv": "OpenCV"},
    )
    L += ["", "## 3. Jetson, robótica y sensores", ""]
    L += _tabla_sondas(
        inv,
        ["jetson", "ros2", "gazebo", "mavros", "px4", "zed_sdk"],
        {"jetson": "Jetson", "ros2": "ROS 2", "gazebo": "Gazebo", "mavros": "MAVROS", "px4": "PX4", "zed_sdk": "ZED SDK"},
    )
    L += ["", "## 4. Pruebas de rendimiento", "", "### 4.1 Multiplicación de matrices float32 (NumPy, CPU)", ""]
    nm = b.get("numpy_matmul")
    if nm is None:
        L.append("Prueba omitida.")
    elif nm.get("ok"):
        L += ["| n | Repeticiones | Mediana (s) | GFLOPS |", "|---|---|---|---|"]
        L += [f"| {r['n']} | {r['repeticiones']} | {r['mediana_s']:.4f} | {r['gflops']:.1f} |" for r in nm["resultados"]]
    else:
        L.append(f"No disponible: {nm.get('motivo')}")
    L += ["", "### 4.2 Multiplicación de matrices en GPU (PyTorch, CUDA)", ""]
    tg = b.get("torch_gpu_matmul")
    if tg is None:
        L.append("Prueba omitida.")
    elif tg.get("ok"):
        L += ["| n | Tipo | Repeticiones | Mediana (s) | GFLOPS | TF32 permitido |", "|---|---|---|---|---|---|"]
        L += [
            f"| {r['n']} | {r['tipo']} | {r['repeticiones']} | {r['mediana_s']:.5f} | {r['gflops']:.1f} | "
            f"{'' if r['tf32_permitido'] is None else ('sí' if r['tf32_permitido'] else 'no')} |"
            for r in tg["resultados"]
        ]
    else:
        L.append(f"No disponible: {tg.get('motivo')}")
    L += [
        "",
        "### 4.3 Latencia de inferencia de CNN",
        "",
        "Modelos de torchvision construidos con `weights=None` (pesos aleatorios, sin descarga). "
        "La latencia no depende del valor de los pesos, solo de la arquitectura, del tamaño de entrada y del dispositivo. "
        "Se reporta la mediana de las corridas medidas después del calentamiento.",
        "",
    ]
    cnn = b.get("cnn")
    if cnn is None:
        L.append("Prueba omitida.")
    elif cnn.get("motivo"):
        L.append(f"No disponible: {cnn['motivo']}")
    else:
        L += [
            "| Dispositivo | Modelo | Lote | Resolución | Calentamiento | Corridas | Mediana (ms/lote) | img/s |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for f in cnn["resultados"]:
            nombre = NOMBRES_MODELO.get(f["modelo"], f["modelo"])
            if "error" in f:
                L.append(f"| {f['dispositivo']} | {nombre} | {f['lote']} | {f['resolucion']}×{f['resolucion']} | | | {_celda(f['error'])} | |")
            else:
                L.append(
                    f"| {f['dispositivo']} | {nombre} | {f['lote']} | {f['resolucion']}×{f['resolucion']} | "
                    f"{f['calentamiento']} | {f['repeticiones']} | {f['mediana_ms']:.1f} | {f['img_s']:.1f} |"
                )
        hilos = [f.get("hilos_cpu") for f in cnn["resultados"] if f.get("hilos_cpu")]
        if hilos:
            L += ["", f"Hilos de PyTorch en CPU: {hilos[0]}."]
    L += ["", "### 4.4 Disco (lectura y escritura secuencial)", ""]
    di = b.get("disco")
    if di is None:
        L.append("Prueba omitida.")
    elif di.get("ok"):
        r = di["resultados"]
        L += [
            "| Directorio | Sistema de archivos | Tamaño (MiB) | Repeticiones | Escritura (MiB/s) | Lectura (MiB/s) | Caché descartada |",
            "|---|---|---|---|---|---|---|",
            f"| {_celda(r['directorio'])} | {r['sistema_archivos'] or NO_DISPONIBLE} | {r['tam_mib']:.0f} | {r['repeticiones']} | "
            f"{r['escritura_mib_s']:.1f} | {r['lectura_mib_s']:.1f} | {'sí' if r['cache_descartada'] else 'no'} |",
        ]
    else:
        L.append(f"No disponible: {di.get('motivo')}")
    L += ["", "## 5. Resumen para el informe A1", "", d["resumen"], "", "## 6. Pendientes detectados", ""]
    L += [f"- {p}" for p in d["pendientes"]] or ["- Ninguno."]
    L += [
        "",
        "## 7. Notas metodológicas",
        "",
        "- GFLOPS = 2·n³ / t / 10⁹ con t = mediana del tiempo de una multiplicación n×n.",
        "- En GPU se sincroniza CUDA después de cada corrida; en fp32 el uso de TF32 se reporta porque cambia el resultado.",
        "- MiB = 2²⁰ bytes; GiB = 2³⁰ bytes.",
        "- La prueba de disco escribe con fsync y pide descartar la caché antes de leer (posix_fadvise); "
        "en tmpfs u overlay la lectura puede venir de memoria.",
        "- Las cifras son de esta ejecución en este equipo; repetir la prueba con el equipo sin otras cargas para el informe.",
        "",
    ]
    return "\n".join(L)


# --------------------------------------------------------------------------- principal


def _nombre_archivo(texto: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", texto).strip("-") or "equipo"


def construir_parser() -> argparse.ArgumentParser:
    """Argumentos de línea de comandos."""
    _argparse_en_espanol()
    p = argparse.ArgumentParser(
        description="Inventario de hardware/software y pruebas iniciales de rendimiento (actividad A1).",
        epilog="Ejemplo: python3 bench_entorno.py --equipo estacion-gpu-cda --salida reportes_entorno",
    )
    p.add_argument("--salida", default=".", help="carpeta de salida para el .json y el .md (por omisión: la actual)")
    p.add_argument("--equipo", default=None, help="nombre del equipo para el reporte y el nombre de archivo (por omisión: hostname)")
    p.add_argument("--rapido", action="store_true", help="pruebas cortas: menos repeticiones y 64 MiB de disco")
    p.add_argument("--omitir", nargs="*", choices=PRUEBAS, default=[], help="pruebas a omitir")
    p.add_argument("--mb-disco", type=int, default=None, help="tamaño del archivo temporal de disco en MiB (256; 64 con --rapido)")
    p.add_argument("--dir-disco", default=None, help="carpeta donde se escribe el archivo temporal (por omisión: --salida)")
    p.add_argument("--nota", default=None, help="nota que se agrega al encabezado del reporte (p. ej. dónde se ejecutó)")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Punto de entrada."""
    args = construir_parser().parse_args(argv)
    Path(args.salida).mkdir(parents=True, exist_ok=True)
    if args.dir_disco:
        Path(args.dir_disco).mkdir(parents=True, exist_ok=True)
    ahora = dt.datetime.now()
    equipo = args.equipo or socket.gethostname()
    print("Inventario...", file=sys.stderr)
    inv = inventario(args.salida)
    cuda = bool(_v(inv, "torch", "cuda_disponible"))
    hay_torch = bool(inv["torch"]["disponible"] and inv["torchvision"]["disponible"])
    print("Pruebas de rendimiento...", file=sys.stderr)
    bench = pruebas(args, cuda, hay_torch)
    datos: Dict[str, Any] = {
        "herramienta": "bench_entorno.py",
        "version": VERSION,
        "fecha_hora": ahora.isoformat(timespec="seconds"),
        "equipo": equipo,
        "nota": args.nota,
        "argumentos": {k: v for k, v in vars(args).items()},
        "inventario": inv,
        "benchmarks": bench,
    }
    datos["pendientes"] = detectar_pendientes(datos)
    datos["resumen"] = redactar_resumen(datos)
    base = f"reporte_entorno_{_nombre_archivo(equipo)}_{ahora.strftime('%Y%m%d')}"
    ruta_json = Path(args.salida) / f"{base}.json"
    ruta_md = Path(args.salida) / f"{base}.md"
    with open(ruta_json, "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, indent=2, default=str)
        fh.write("\n")
    with open(ruta_md, "w", encoding="utf-8") as fh:
        fh.write(a_markdown(datos))
    print(f"Reporte escrito: {ruta_json} y {ruta_md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
