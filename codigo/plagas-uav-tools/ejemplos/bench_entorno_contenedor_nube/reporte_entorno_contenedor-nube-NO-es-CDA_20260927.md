# Reporte de entorno de cómputo: contenedor-nube-NO-es-CDA

> **Nota:** EJEMPLO GENERADO EN UN CONTENEDOR DE NUBE (entorno de desarrollo de la herramienta, 27-sep-2026). NO corresponde a la estación de trabajo del CDA-IPN ni a la Jetson Orin NX: estas cifras no deben usarse en el informe A1; solo muestran el formato del reporte.

- Fecha y hora de la ejecución: 2026-09-27T14:31:10
- Herramienta: bench_entorno.py, versión 0.1.0 (paquete plagas-uav-tools)
- Modo de pruebas: rapido; omitidas: ninguna
- Proyecto SECIHTI, actividad A1: instalación de entorno de cómputo y pruebas iniciales de rendimiento.

## 1. Sistema

| Componente | Estado | Valor o detalle |
|---|---|---|
| Hostname | disponible | vm |
| Sistema operativo | disponible | sistema: Ubuntu 24.04.4 LTS; kernel: 6.18.44-fc-v37; arquitectura: x86_64 |
| CPU | disponible | modelo: Intel(R) Xeon(R) Processor @ 2.80GHz; nucleos_logicos: 2; nucleos_utilizables: 2; nucleos_fisicos: 2 |
| RAM (GiB) | disponible | total_gib: 7.84; disponible_gib: 7.18 |
| Disco de --salida (GiB) | disponible | ruta: /home/usuario/posdoc2026/codigo/plagas-uav-tools/ejemplos/bench_entorno_contenedor_nube; total_gib: 251.97; libre_gib: 21.13; sistema_archivos: ext4 |
| Python | disponible | version: 3.11.15; ejecutable: /usr/bin/python3 |

## 2. Bibliotecas de cómputo y GPU

| Componente | Estado | Valor o detalle |
|---|---|---|
| NumPy | disponible | version: 2.4.4; blas: scipy-openblas 0.3.31.188.0 |
| PyTorch | disponible | version: 2.14.0+cu130; cuda_compilado: 13.0; cudnn: 9.24.0 (92400); cuda_disponible: False; hilos_cpu: 2 |
| torchvision | disponible | version: 0.29.0+cu130 |
| GPU (nvidia-smi) | no disponible | 'nvidia-smi' no está en PATH |
| TensorRT | no disponible | ModuleNotFoundError: No module named 'tensorrt' |
| onnxruntime | disponible | version: 1.25.0; proveedores: AzureExecutionProvider, CPUExecutionProvider |
| OpenCV | disponible | version: 4.13.0; compilado_con_cuda: NO; dispositivos_cuda: 0; cuda_utilizable: False |

## 3. Jetson, robótica y sensores

| Componente | Estado | Valor o detalle |
|---|---|---|
| Jetson | no disponible | nv_tegra_release: no disponible; device_tree_model: no disponible; jetson_release: no disponible: 'jetson_release' no está en PATH; nvpmodel: no disponible: 'nvpmodel' no está en PATH (no se detectó Jetson) |
| ROS 2 | no disponible | ROS_DISTRO: no disponible; ros2_en_PATH: no disponible; distribuciones_en_opt_ros: no disponible (ROS_DISTRO vacío y ros2 no está en PATH) |
| Gazebo | no disponible | gz no respondió: 'gz' no está en PATH |
| MAVROS | no disponible | 'ros2' no está en PATH |
| PX4 | no disponible | variables_PX4: no disponible; px4_en_PATH: no disponible; rutas_encontradas: no disponible (sin variables PX4*, binario px4 ni carpeta ~/PX4-Autopilot) |
| ZED SDK | no disponible | /usr/local/zed no existe |

## 4. Pruebas de rendimiento

### 4.1 Multiplicación de matrices float32 (NumPy, CPU)

| n | Repeticiones | Mediana (s) | GFLOPS |
|---|---|---|---|
| 1024 | 3 | 0.0201 | 106.6 |
| 2048 | 3 | 0.1126 | 152.6 |

### 4.2 Multiplicación de matrices en GPU (PyTorch, CUDA)

No disponible: PyTorch sin CUDA

### 4.3 Latencia de inferencia de CNN

Modelos de torchvision construidos con `weights=None` (pesos aleatorios, sin descarga). La latencia no depende del valor de los pesos, solo de la arquitectura, del tamaño de entrada y del dispositivo. Se reporta la mediana de las corridas medidas después del calentamiento.

| Dispositivo | Modelo | Lote | Resolución | Calentamiento | Corridas | Mediana (ms/lote) | img/s |
|---|---|---|---|---|---|---|---|
| cpu | ResNet-18 | 1 | 224×224 | 2 | 10 | 71.5 | 14.0 |
| cpu | ResNet-18 | 8 | 224×224 | 2 | 10 | 248.5 | 32.2 |
| cpu | ResNet-18 | 1 | 640×640 | 2 | 10 | 263.4 | 3.8 |
| cpu | MobileNetV3-Small | 1 | 224×224 | 2 | 10 | 16.3 | 61.4 |
| cpu | MobileNetV3-Small | 8 | 224×224 | 2 | 10 | 45.3 | 176.6 |
| cpu | MobileNetV3-Small | 1 | 640×640 | 2 | 10 | 52.5 | 19.1 |

Hilos de PyTorch en CPU: 2.

### 4.4 Disco (lectura y escritura secuencial)

| Directorio | Sistema de archivos | Tamaño (MiB) | Repeticiones | Escritura (MiB/s) | Lectura (MiB/s) | Caché descartada |
|---|---|---|---|---|---|---|
| /home/usuario/posdoc2026/codigo/plagas-uav-tools/ejemplos/bench_entorno_contenedor_nube | ext4 | 64 | 1 | 699.0 | 2018.8 | sí |

## 5. Resumen para el informe A1

El 2026-09-27 se ejecutó bench_entorno.py (versión 0.1.0) en el equipo «contenedor-nube-NO-es-CDA» (hostname vm; Ubuntu 24.04.4 LTS; kernel 6.18.44-fc-v37; arquitectura x86_64). CPU: Intel(R) Xeon(R) Processor @ 2.80GHz, 2 núcleos lógicos (2 utilizables por el proceso); RAM total 7.8 GiB; espacio libre en disco 21.1 GiB. No se detectó GPU con nvidia-smi. Software: Python 3.11.15, NumPy 2.4.4, PyTorch 2.14.0+cu130 (CUDA de compilación: 13.0; cuDNN: 9.24.0 (92400); CUDA disponible: no), torchvision 0.29.0+cu130, OpenCV 4.13.0. Multiplicación de matrices float32 con NumPy: 106.6 GFLOPS con n=1024 y 152.6 GFLOPS con n=2048 (medianas de 3 repeticiones). Inferencia en CPU con pesos aleatorios (la latencia no depende del valor de los pesos), medianas: ResNet-18: 71.5 ms por lote (14.0 img/s) con lote 1 a 224×224, 248.5 ms por lote (32.2 img/s) con lote 8 a 224×224, 263.4 ms por lote (3.8 img/s) con lote 1 a 640×640; MobileNetV3-Small: 16.3 ms por lote (61.4 img/s) con lote 1 a 224×224, 45.3 ms por lote (176.6 img/s) con lote 8 a 224×224, 52.5 ms por lote (19.1 img/s) con lote 1 a 640×640. Disco (64 MiB en /home/usuario/posdoc2026/codigo/plagas-uav-tools/ejemplos/bench_entorno_contenedor_nube, sistema de archivos ext4): escritura secuencial 699.0 MiB/s y lectura 2018.8 MiB/s. No se detectaron en este equipo: TensorRT, ROS 2, Gazebo, MAVROS, PX4, ZED SDK. El equipo no es una Jetson. (Nota del reporte: EJEMPLO GENERADO EN UN CONTENEDOR DE NUBE (entorno de desarrollo de la herramienta, 27-sep-2026). NO corresponde a la estación de trabajo del CDA-IPN ni a la Jetson Orin NX: estas cifras no deben usarse en el informe A1; solo muestran el formato del reporte.)

## 6. Pendientes detectados

- No se detectó GPU NVIDIA (nvidia-smi no disponible y PyTorch sin CUDA).
- PyTorch instalado sin acceso a CUDA (torch.cuda.is_available() = False).
- TensorRT no encontrado (falló import tensorrt).
- onnxruntime sin proveedor CUDA ni TensorRT (proveedores: AzureExecutionProvider, CPUExecutionProvider).
- OpenCV sin CUDA utilizable (compilado sin CUDA o sin dispositivos).
- No se detectó Jetson: si este equipo no es la Jetson Orin NX, ejecutar también ahí para completar A1.
- ROS 2 no encontrado (ROS_DISTRO vacío y ros2 no está en PATH).
- Gazebo no encontrado (gz no respondió: 'gz' no está en PATH).
- MAVROS no encontrado ('ros2' no está en PATH).
- PX4 no encontrado (sin variables PX4*, binario px4 ni carpeta ~/PX4-Autopilot).
- ZED SDK no encontrado (/usr/local/zed no existe).

## 7. Notas metodológicas

- GFLOPS = 2·n³ / t / 10⁹ con t = mediana del tiempo de una multiplicación n×n.
- En GPU se sincroniza CUDA después de cada corrida; en fp32 el uso de TF32 se reporta porque cambia el resultado.
- MiB = 2²⁰ bytes; GiB = 2³⁰ bytes.
- La prueba de disco escribe con fsync y pide descartar la caché antes de leer (posix_fadvise); en tmpfs u overlay la lectura puede venir de memoria.
- Las cifras son de esta ejecución en este equipo; repetir la prueba con el equipo sin otras cargas para el informe.
