# Estancia posdoctoral SECIHTI · CDA-IPN

Detección de daño por gusano cogollero (*Spodoptera frugiperda*) en maíz con UAV y visión artificial. Caso piloto: Valle del Mezquital, Hidalgo.

Posdoctorante: Dr. Jairo Olguín Roque. Asesor: Dr. Carlos Couder Castañeda.

## Contenido

| Carpeta | Qué hay |
|---|---|
| `informe/` | Informe de Avance 2026 (plantilla de la convocatoria), en Word y PDF, 4 págs. |
| `evidencia/` | Evidencia completa del informe (A1, A2, A3, A5, A6, A8, A9 y A10), en Word y PDF, 48 págs. |
| `scripts/` | Scripts de Python que se usaron para dar formato a la evidencia: Arial 9, texto justificado, figuras, ecuaciones, diagramas y saltos de página |
| `docs/INSTALACION_Y_PROCESO.md` | Instalación del entorno y pasos para obtener cada resultado |
| `codigo/simulacion/` | Reconstrucción de la simulación de A1 (ROS 2 Jazzy + PX4 v1.15.4 + Gazebo + MAVROS): parcela de maíz, Tarot F450, misión en serpentín, PID/NFTSMC y filtro CBF, con 3 corridas de prueba |
| `codigo/plagas-uav-tools/` | Herramientas propias para organizar, revisar la calidad, curar, evaluar y entrenar (con sus pruebas) |
| `resultados/base_piloto_v0.1/` | Manifiestos, metadatos, calidad y curación del vuelo piloto |
| `resultados/linea_base_ka-v0.1/` | Registros, métricas y guiones de la línea base con KaraAgro |
| `capturas/` | Capturas de Gazebo (A1), figuras de las actividades y fotos del dron instrumentado |
| `medios/` | Figuras de resultados y simulación, y videos de la simulación (se generan con `scripts/generar_medios.py`) |

## Galería de resultados y simulación

### Video de la simulación

Misión con filtro CBF (pasadas a 1 m que cruzan las tres plantas altas, controlador PID). El dron rodea cada planta y mantiene el margen de seguridad.

![Animación de la simulación con filtro CBF](medios/simulacion/video_simulacion_cbf_pid.gif)

Videos en MP4 (24 s cada uno): [misión con filtro CBF](medios/simulacion/video_simulacion_cbf_pid.mp4) · [levantamiento en serpentín a 10 m](medios/simulacion/video_simulacion_lev_pid.mp4)

Los videos son animaciones de la trayectoria que registró la simulación ROS 2 + PX4 SITL + Gazebo (`codigo/simulacion/resultados/*/trayectoria.csv`), reproducida en tiempo acelerado; no son grabaciones de la ventana de Gazebo.

### Grabación en Gazebo

Simulación renderizada en Gazebo con el modelo del Tarot F450 armado en Fusion (Tarot_450_Green: brazos rojos y blancos, patas de 163 mm, caja de acrílico con la Jetson, Cube Orange, GPS Here3 y cámara Survey3). PX4 SITL lo controla y la misión llega por ROS 2 y MAVROS. A la izquierda se ve la cámara que sigue al dron y a la derecha la cámara general de la parcela, a 3 veces la velocidad real. Aquí se pasa junto a la primera planta alta con el filtro CBF.

![Gazebo: el dron rodea una planta alta con el filtro CBF](medios/simulacion/gazebo_cbf_pid.gif)

Videos en MP4: [filtro CBF a 1 m (53 s)](medios/simulacion/gazebo_cbf_pid.mp4) · [levantamiento en serpentín a 10 m (34 s)](medios/simulacion/gazebo_levantamiento_pid.mp4)

| Modelo del Tarot F450 en Gazebo | Rodeo de una planta alta (1 m) | Levantamiento a 10 m | Vista general de la parcela |
|---|---|---|---|
| ![Modelo del Tarot F450](medios/simulacion/gazebo_tarot_f450_modelo.png) | ![Rodeo de planta alta](medios/simulacion/gazebo_cbf_rodeo_planta_alta.png) | ![Levantamiento a 10 m](medios/simulacion/gazebo_levantamiento_10m.png) | ![Vista general](medios/simulacion/gazebo_parcela_vista_general.png) |

Estas grabaciones son de corridas nuevas con el mismo paquete. Con PID, el levantamiento tuvo un error xy RMS de 0.48 m y en la prueba de CBF la distancia mínima a una planta alta fue de 1.01 m (margen pedido 0.80 m). Se graban con `codigo/simulacion/video/grabar_video.sh`.

### Entorno de simulación en Gazebo (A1)

| Tarot F450 en Gazebo con autopiloto | Parcela de maíz con mazorcas |
|---|---|
| ![Tarot F450 en Gazebo](capturas/A1_simulacion_gazebo/fig02b_tarot_f450_gazebo_autopiloto.jpg) | ![Parcela de maíz](capturas/A1_simulacion_gazebo/fig03a_parcela_vista_general.jpg) |

### Corridas de la simulación

![Trayectorias de las tres corridas](medios/simulacion/trayectorias_tres_corridas.png)

![Altura y error de seguimiento](medios/simulacion/altura_y_error_tres_corridas.png)

![Indicadores por corrida](medios/simulacion/indicadores_corridas.png)

![Detalle del filtro CBF](medios/simulacion/filtro_cbf_detalle.png)

### Línea base de detección (A9 · A10)

![Comparación de modelos CNN](medios/resultados/cnn_comparacion_modelos.png)

![YOLOv8n: entrenamiento y umbral de confianza](medios/resultados/yolov8n_entrenamiento_y_umbral.png)

| Matriz de confusión (ResNet-18, prueba) | Curvas de entrenamiento (ResNet-18) |
|---|---|
| ![Matriz de confusión](resultados/linea_base_ka-v0.1/5_cnn/cnn_resnet18_s42/matriz_confusion.png) | ![Curvas](resultados/linea_base_ka-v0.1/5_cnn/cnn_resnet18_s42/curvas.png) |

### Vuelo piloto (A3 · A5 · A8)

| Nitidez de las fotos, vuelo V01 | Nitidez de las fotos, vuelo V02 |
|---|---|
| ![Histograma V01](resultados/base_piloto_v0.1/reportes/calidad_umbral400/V01/histograma_nitidez.png) | ![Histograma V02](resultados/base_piloto_v0.1/reportes/calidad_umbral400/V02/histograma_nitidez.png) |

Para regenerar las figuras y los videos:

```bash
pip install matplotlib numpy imageio imageio-ffmpeg
python scripts/generar_medios.py
```

## Índice de la evidencia

| Actividad | Documento | Págs. |
|---|---|---|
| A1 | Informe de instalación y pruebas iniciales (ROS 2, Gazebo, PX4, MAVROS) | 2–10 |
| Dron | Hoja de fotografías del Tarot F450 | 10 |
| A2 | Protocolo de vuelos y selección de parcelas v1.1, con las cámaras MAPIR | 11–20 |
| A3 · A5 · A8 | Vuelo piloto y base piloto v0.1 (San Antonio Sabanillas, Cardonal, Hgo.) | 21–23 |
| A3 | Fotografías del vuelo piloto | 24–25 |
| A5 · A8 | Organización, respaldo y trazabilidad de datos | 26–33 |
| A6 | Etiquetado de daño por gusano cogollero | 33–40 |
| A9 · A10 | Métricas base v1.0 y línea base con KaraAgro (CNN y YOLOv8n) | 41–48 |

Periodo del informe: 01/02/2026 al 31/12/2026.
