# Instalación y proceso para obtener los resultados

Este documento reúne los pasos que seguí en cada actividad para llegar a los resultados de la evidencia. Los comandos salen de las bitácoras y de los registros de cada corrida, que están en `resultados/`.

## 1. Entorno de simulación del UAV (A1)

Instalé el entorno en un contenedor Linux con Ubuntu 24.04, sin GPU. Al inicio, la red de ese equipo no permitía los repositorios de paquetes de ROS ni de Gazebo, así que usé las variantes de instalación `instalacion/nube/`.

| Paso | Comando | Resultado |
|---|---|---|
| 0. Inventario del equipo | `bash instalacion/00_verificar_entorno.sh` | `resultados/entorno.json` |
| 1. ROS 2 Jazzy | `bash instalacion/nube/01n_instalar_ros2_jazzy_binario.sh` | archivo binario oficial y dependencias con rosdep |
| 2. Gazebo Harmonic 8.16.0 y puente ros_gz 1.0.25 | `bash instalacion/nube/02n_instalar_gazebo_harmonic.sh` y `bash instalacion/nube/02n_b_compilar_ros_gz.sh` | Gazebo y el puente con ROS 2 |
| 3. MAVROS 2.17.0 | `bash instalacion/nube/03n_compilar_mavros.sh` | MAVROS y los datasets de GeographicLib |
| 4. PX4-Autopilot v1.15.4 (SITL) | `bash instalacion/nube/04n_instalar_px4.sh` | clonado de v1.15.4 y `make px4_sitl` |
| 5. Espacio de trabajo | `bash instalacion/05_construir_ws.sh` | `colcon build` sin errores y 10 pruebas unitarias aprobadas con pytest |
| 6. Mundo de la parcela | `python3 mundos/generar_mundo_parcela.py --etapa mazorca` | 2293 plantas de maíz en 50 surcos, con 2739 mazorcas |
| 7. Dron Tarot F450 | `bash vehiculos/tarot_f450/instalar_tarot_px4.sh <paquete tarot_f450_gazebo>` | airframe propio `4450_gz_tarot_f450` con autopiloto Pixhawk Cube Orange |

**Pruebas de integración**
- MAVROS con PX4 SITL: `/mavros/state` con `connected = true` y la pose del dron publicada.
- Puente ros_gz: ROS 2 recibió el reloj simulado de Gazebo, y `ros2 topic hz` midió unos 250 Hz.

**Misión de levantamiento (corrida 7)**

```bash
MUNDO=parcela_maiz_mazorca VEHICULO=tarot_f450 bash ejecutar_simulacion_nube.sh
```

El nodo `mision_levantamiento` despega el Tarot F450, recorre el serpentín a 10 m con 60 % de traslape lateral, regresa y aterriza en modo OFFBOARD por MAVROS.

**Filtro de seguridad CBF:** repetí el paso junto a tres plantas altas, sin filtro y con filtro, con los controladores PID y NFTSMC.

Las capturas de Gazebo y las gráficas de estas corridas están en [`capturas/A1_simulacion_gazebo/`](../capturas/A1_simulacion_gazebo/).

> El paquete original de A1 (`sim_autonomia_actualizado.zip`) no está en este repositorio. En [`codigo/simulacion/`](../codigo/simulacion/) hay una **reconstrucción** probada (ROS 2 Jazzy, Gazebo Harmonic, PX4 v1.15.4 y MAVROS) con los mismos componentes: mundo de la parcela, Tarot F450, misión en serpentín, PID, NFTSMC y filtro CBF de dos capas. Su script es `ejecutar_simulacion.sh` (en lugar de `ejecutar_simulacion_nube.sh`) y sus resultados no son los de la corrida 7. Las instrucciones están en su [README](../codigo/simulacion/README.md).

## 2. Herramientas de datos: `plagas-uav-tools` (A1, A3, A5, A7, A8, A9 y A10)

```bash
cd codigo/plagas-uav-tools
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m pytest -q
```

El inventario y el banco de rendimiento del equipo se generan con `python3 bench_entorno.py --equipo <nombre> --salida reportes/entorno`. Hay un ejemplo en `ejemplos/bench_entorno_contenedor_nube/`.

Cada script tiene su ayuda con `--help`. El README de la carpeta explica cada uno.

## 3. Vuelo piloto y base piloto v0.1 (A3, A5 y A8)

Hice dos vuelos sobre la parcela P01, en San Antonio Sabanillas, Cardonal, Hgo.:
- **V01**, con la cámara MAPIR Survey3N (RGB): 160 disparos.
- **V02**, con la cámara Survey3W (RGN): 254 disparos.

El reloj de las cámaras está en UTC; la hora local es UTC − 6.

```bash
# Organizar y verificar las fotos de cada vuelo
python3 organizar_imagenes.py --origen <carpeta de la cámara> --destino <proyecto> \
    --parcela P01 --vuelo V01 --cultivo maiz --etapa cogollo
python3 organizar_imagenes.py --verificar <proyecto>/datos/crudos/2026/2026-12-05_P01_V01

# Calidad de captura, con el umbral de nitidez calibrado en 400
python3 calidad_captura.py --imagenes <carpeta del vuelo> --salida reportes/calidad_umbral400/V01 \
    --umbral-nitidez 400 --lado-max 1024

# Curación de la base piloto
python3 curar_dataset.py --imagenes <carpeta del vuelo> --calidad reportes/calidad_umbral400/V01/calidad.csv \
    --salida datos/curados --version piloto-rgb-v0.1
```

En `resultados/base_piloto_v0.1/` están los manifiestos SHA-256, los metadatos de cada vuelo, los reportes de calidad, la verificación y la curación. Las fotos originales no están en el repositorio por su tamaño. Las coordenadas de los manifiestos están redondeadas a 4 decimales.

## 4. Línea base con KaraAgro (A9 y A10)

Usé el KaraAgro AI Maize Dataset (Harvard Dataverse, doi:10.7910/DVN/CXUMDS, CC0 1.0), con los archivos faw_05, healthy_06 y maize_streak_03. Son fotos tomadas a mano, no desde UAV: con ellas validé el flujo de trabajo, y las cifras no estiman el desempeño con imágenes de dron.

| Paso | Guion | Registro |
|---|---|---|
| 1. Muestra sorteada (semilla 42) | `8_guiones/extraer_muestra.py ARCHIVO.rar SALIDA --etiqueta faw05 --n 300` | `1_muestra/` |
| 2. Preparación (orientación EXIF, anotaciones VOC) | `8_guiones/preparar_ka.py --muestra CARPETA --salida CARPETA` | `7_registros/preparar.log` |
| 3. Curación ka-v0.1 (70/15/15) | `curar_dataset.py` | `7_registros/curar.log` |
| 4. Teselas de 224 px | `8_guiones/recortar_teselas.py` | `7_registros/teselas.log` |
| 5. CNN: ResNet-18, MobileNetV3-Small (3 semillas) y EfficientNet-B0 | `entrenar_cnn_base.py` | `7_registros/cnn_*.log` y `5_cnn/` |
| 6. YOLOv8n | `8_guiones/yolo_ka.py entrenar` y `predecir` | `7_registros/yolo_*.log` y `6_yolov8n/` |
| 7. Evaluación y barrido de umbral | `evaluar_detector.py --conf 0.05 … 0.95` | `7_registros/eval_*.log` |

La primera línea de cada archivo `.log` es el comando exacto que se ejecutó. Las cifras del reporte A9 están en `resultados_ka_v0.1.json`. Las versiones de las bibliotecas están en `requirements_corrida.txt`.

## 5. Figuras de las actividades

En [`capturas/figuras_actividades/`](../capturas/figuras_actividades/) están las figuras de los documentos:
- **A2:** la ruta en serpentín y el muestreo en W.
- **A5:** el ciclo de vida de los datos.
- **A6:** los niveles de daño y las cajas.
- **A9:** las métricas IoU, PR, AP, mAP, kappa e incidencia.

En [`capturas/instrumentacion_dron/`](../capturas/instrumentacion_dron/) están las fotos del armado del dron con la Jetson, la cámara y el GPS.
