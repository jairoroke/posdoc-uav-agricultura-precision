# plagas-uav-tools

Herramientas de línea de comandos del proyecto SECIHTI **"Desarrollo de un sistema inteligente de detección de plagas mediante UAVs y visión artificial"** (Estancia Posdoctoral por México, CDA-IPN, 2026-2029). Caso piloto: maíz y gusano cogollero (*Spodoptera frugiperda*), Valle del Mezquital, Hidalgo.

El paquete cubre el flujo de datos del primer año: validar el entorno de cómputo, organizar y respaldar las imágenes de cada vuelo con trazabilidad, medir la calidad de captura, medir el acuerdo entre etiquetadores, curar y versionar el dataset sin fuga de información entre particiones, evaluar detectores con métricas comparables y entrenar una línea base CNN.

> **Estado.** Todas las herramientas se probaron con datos sintéticos generados por las propias pruebas. Ninguna cifra de este repositorio proviene de datos de campo. La primera línea base con datos públicos (KaraAgro, fotos tomadas a mano) se corrió el 09/12/2026; sus resultados están en el reporte A9, no aquí.

## Scripts y actividades

| Script | Qué hace | Actividad SECIHTI | Contrato CDA (anexo técnico) |
|---|---|---|---|
| `bench_entorno.py` | Inventario de hardware y software; rendimiento de CPU, GPU, inferencia CNN y disco | A1 | Act. 1: verifica ROS 2, Gazebo, MAVROS y PX4 en el equipo |
| `calidad_captura.py` | Nitidez, exposición y resolución por imagen; reporte de calidad | A3 | — |
| `organizar_imagenes.py` | Copia y renombra por parcela y vuelo, extrae EXIF, SHA-256, manifiesto y metadatos del vuelo | A5 | — |
| `consistencia_etiquetadores.py` | Acuerdo entre dos etiquetadores: emparejamiento por IoU, F1, IoU media, kappa | A7 | — |
| `curar_dataset.py` | Filtro de calidad, casi-duplicados, división por grupos, fusión de clases y dataset versionado | A8 | Act. 3: preparación de datasets para YOLOv8 |
| `evaluar_detector.py` | Precisión, recall, F1, AP@0.5, AP@[.5:.95] por clase y matriz de confusión | A9 | Act. 3: evaluación del detector YOLOv8 |
| `entrenar_cnn_base.py` | Línea base de clasificación de teselas con ResNet-18, MobileNetV3-Small o EfficientNet-B0 | A10 | — |

Funciones compartidas en `plagas_uav/` (lectura y escritura YOLO, IoU, hashes, EXIF, calidad, métricas, partición, gráficas).

## Instalación

```bash
cd plagas-uav-tools
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m pytest -q
```

- Probado con Python 3.11 en Ubuntu 24.04 (contenedor de desarrollo). El análisis estático con `vermin` indica compatibilidad con Python 3.8 o posterior; la sintaxis también se verificó con 3.10, 3.12 y 3.13.
- En la Jetson, instale PyTorch y torchvision con las ruedas de NVIDIA para su versión de JetPack (no las de PyPI).
- `bench_entorno.py` solo necesita la biblioteca estándar de Python: NumPy, PyTorch, OpenCV, onnxruntime y TensorRT se usan si están instalados. Se puede copiar solo a otro equipo.
- Los scripts se ejecutan desde esta carpeta (importan `plagas_uav/`, que está junto a ellos).

## Uso

Las rutas, fechas y nombres de los ejemplos son ilustrativos. Cada script tiene ayuda completa con `--help`.

**1. `bench_entorno.py` (A1).** Genera `reporte_entorno_<equipo>_<AAAAMMDD>.json` y `.md` con tablas, el párrafo "Resumen para el informe A1" (redactado solo con valores medidos) y la lista "Pendientes detectados".

```bash
python3 bench_entorno.py --equipo estacion-gpu-cda --salida reportes/entorno
python3 bench_entorno.py --equipo jetson-orin-nx --rapido --salida reportes/entorno
```

**2. `organizar_imagenes.py` (A5).** Copia (o mueve con `--mover`) las imágenes de un vuelo a `datos/crudos/<AAAA>/<AAAA-MM-DD>_<PARCELA>_<VUELO>/`, las renombra por hora de captura, verifica SHA-256 y escribe `manifiesto.csv` y `metadatos_vuelo.json`. Es idempotente. `--verificar` recalcula los hashes de una carpeta de vuelo (o de su respaldo).

```bash
python3 organizar_imagenes.py --origen /media/$USER/SD/DCIM/100MEDIA --destino ~/posdoc \
    --parcela P01 --vuelo V01 --cultivo maiz --etapa V6 --meta ejemplos/meta_vuelo_plantilla.json
python3 organizar_imagenes.py --verificar ~/posdoc/datos/crudos/2026/2026-11-21_P01_V01
```

**3. `calidad_captura.py` (A3).** Escribe `calidad.csv`, `reporte_calidad.md` e `histograma_nitidez.png`.

```bash
python3 calidad_captura.py --imagenes ~/posdoc/datos/crudos/2026/2026-11-21_P01_V01 \
    --salida ~/posdoc/docs/calidad_P01_V01 --umbral-nitidez 100 --lado-max 1024
```

**4. `consistencia_etiquetadores.py` (A7).** Compara dos carpetas de etiquetas YOLO de las mismas imágenes.

```bash
python3 consistencia_etiquetadores.py --a ~/posdoc/datos/etiquetas/etiquetador_a \
    --b ~/posdoc/datos/etiquetas/etiquetador_b --clases clases.txt --iou 0.5 \
    --salida ~/posdoc/docs/consistencia.md --json ~/posdoc/docs/consistencia.json
```

**5. `curar_dataset.py` (A8).** Genera `<salida>/<version>/` con `images/`, `labels/`, `data.yaml`, `clases.txt` (nombres después de la fusión), `curacion.csv` y `criterios_curacion.md` (documentación de criterios aplicados).

```bash
python3 curar_dataset.py --imagenes ~/posdoc/datos/crudos/2026 --etiquetas ~/posdoc/datos/etiquetas/yolo \
    --calidad ~/posdoc/docs/calidad_P01_V01/calidad.csv --clases clases.txt --salida ~/posdoc/datos/curados \
    --split 70 15 15 --semilla 42 --hamming 6 --fusionar "0,1,2:0 3:1" --version v1.0
```

**6. `evaluar_detector.py` (A9).** Las predicciones deben tener 6 columnas (`clase cx cy w h confianza`); con Ultralytics se obtienen con `save_txt=True save_conf=True` y conviene usar una confianza baja (p. ej. `conf=0.001`) para que el AP use toda la curva.

```bash
yolo predict model=best.pt source=~/posdoc/datos/curados/v1.0/images/test save_txt=True save_conf=True conf=0.001
python3 evaluar_detector.py --gt ~/posdoc/datos/curados/v1.0/labels/test --pred runs/detect/predict/labels \
    --clases ~/posdoc/datos/curados/v1.0/clases.txt --conf 0.25 --salida ~/posdoc/docs/metricas_yolov8n
```

`--fusionar` se aplica por igual a la verdad y a las predicciones, así que ambas deben usar los mismos ids:

- Etiquetas de una versión curada con `--fusionar` y detector de 2 clases: use el `clases.txt` que `curar_dataset.py` escribe en la carpeta de la versión y no use `--fusionar`.
- Etiquetas originales de 4 clases y detector de 4 clases: use el `clases.txt` de este repositorio; con `--fusionar "0,1,2:0 3:1"` las métricas se calculan a nivel de 2 clases en lugar de 4.
- No mezcle etiquetas de 4 clases con predicciones de un detector de 2 clases.

**7. `entrenar_cnn_base.py` (A10).** Clasificación de teselas ya recortadas (`sano`, `dano_cogollero`, `otro_dano`). Acepta `train/ val/ test/` con carpetas por clase, o una sola carpeta con carpetas por clase más `--split` (y `--grupo-regex` para dividir sin fuga).

```bash
python3 entrenar_cnn_base.py --datos ~/posdoc/datos/procesados/teselas_v1.0 --modelo resnet18 --epocas 30 \
    --lote 32 --tam 224 --lr 0.001 --preentrenado --dispositivo auto --paciencia 10 --semilla 42 \
    --clases clases_teselas.txt --salida ~/posdoc/docs/cnn_resnet18
```

Salidas: `historial.csv`, `curvas.png`, `mejor_modelo.pt`, `metricas.json`, `matriz_confusion.png` y `resumen.md`.

Sin acceso al servidor de pesos de torchvision, `--pesos-locales ARCHIVO.pth` usa el modelo equivalente de la biblioteca timm (`resnet18`, `mobilenetv3_small_100` o `efficientnet_b0`) con pesos de ImageNet leídos de ese archivo. Para repetir el entrenamiento con otras semillas sobre la misma partición, fije `--semilla-particion` (por omisión es la de `--semilla`).

## Convención de carpetas de datos

```text
<raíz del proyecto>/
├── datos/
│   ├── crudos/<AAAA>/<AAAA-MM-DD>_<PARCELA>_<VUELO>/   originales renombrados + manifiesto.csv + metadatos_vuelo.json
│   ├── procesados/                                    ortomosaicos, teselas, índices
│   ├── etiquetas/                                     exportaciones de Label Studio o CVAT en formato YOLO
│   └── curados/v1.0/                                  salida de curar_dataset.py
├── docs/                                              reportes (entorno, calidad, consistencia, criterios, métricas)
└── respaldos/                                         copias verificables con organizar_imagenes.py --verificar
```

Nombre de archivo de cada imagen: `<PARCELA>_<AAAAMMDD>_<VUELO>_<nnnn><ext>`, por ejemplo `P01_20261121_V01_0001.jpg`. `curar_dataset.py` reconoce esta convención para agrupar por vuelo (o por parcela con `--grupo-por parcela`).

## Clases y convención de etiquetas

`clases.txt` (detección, formato YOLO de 5 columnas, en este orden):

| id | Clase | Descripción |
|---|---|---|
| 0 | `dano_cogollero_leve` | Daño de gusano cogollero leve (≈ Davis 1-3) |
| 1 | `dano_cogollero_moderado` | Daño moderado (≈ Davis 4-6) |
| 2 | `dano_cogollero_severo` | Daño severo (≈ Davis 7-9) |
| 3 | `otro_dano` | Granizo, otras plagas, enfermedad o daño mecánico |

- La severidad va codificada en la clase: así funciona con Label Studio, CVAT y YOLO sin columnas adicionales. "Sin daño" no es una clase: es la ausencia de cajas.
- Los niveles son una adaptación del proyecto a cuatro niveles de la escala visual 0-9 de Davis, Ng y Williams (1992, Mississippi Agricultural and Forestry Experiment Station, Technical Bulletin 186); la adaptación debe validarla un agrónomo.
- Detector de 2 clases: `--fusionar "0,1,2:0 3:1"` produce `dano_cogollero` (0) y `otro_dano` (1). También se admite dar el nombre: `"0,1,2:0=dano_cogollero 3:1=otro_dano"`.
- Etiquetas: `clase cx cy w h` normalizadas a [0, 1]; predicciones: `clase cx cy w h confianza`. Un archivo vacío significa imagen sin objetos; un archivo faltante significa imagen sin etiquetar (`curar_dataset.py` la excluye salvo `--sin-etiqueta-es-fondo`).
- `consistencia_etiquetadores.py` trata 0 < 1 < 2 como escala ordinal para el kappa ponderado (`--clases-severidad`).

`clases_teselas.txt` (clasificación de teselas, A10): `sano`, `dano_cogollero`, `otro_dano`.

## Ejemplos incluidos

- `ejemplos/bench_entorno_contenedor_nube/`: reporte de `bench_entorno.py --rapido` generado en un **contenedor de nube** (entorno de desarrollo), **no** en la estación del CDA-IPN ni en la Jetson. Sirve solo para ver el formato; sus cifras no deben usarse en el informe A1.
- `ejemplos/prueba_humo_cnn/`: prueba de humo de `entrenar_cnn_base.py` con 40 teselas **sintéticas** de 64x64 px por clase, 2 épocas en CPU (`ejecutar_prueba_humo.py` la reproduce). Sus métricas no dicen nada sobre plagas. El archivo de pesos `mejor_modelo.pt` no se incluye en el .zip por su tamaño.
- `ejemplos/meta_vuelo_plantilla.json`: plantilla para `organizar_imagenes.py --meta` (campos por completar).

## Pruebas

```bash
python3 -m pytest -q
```

Las pruebas generan sus propios datos sintéticos: imágenes nítidas y desenfocadas, duplicados exactos y casi-duplicados, JPEG con EXIF y XMP de DJI falsos, y conjuntos de cajas cuyo AP, F1 y kappa se conocen de antemano. Si `pycocotools` está instalado, una prueba adicional compara el AP de `evaluar_detector.py` con el de `pycocotools`; si no, esa prueba se omite.

## Limitaciones

- **Datos sintéticos.** Nada se ha probado con imágenes reales de maíz. Los umbrales por omisión (nitidez 100, brillo 50 a 205, 20 % de píxeles oscuros o saturados, Hamming 6) son puntos de partida sin calibrar.
- **Nitidez.** La varianza del Laplaciano depende de la escala de análisis (`--lado-max`), de la cámara, del GSD, del contenido de la escena y de la compresión: el umbral se debe calibrar por cámara y altura con la distribución que reporta `calidad_captura.py`.
- **Metadatos.** La hora EXIF no trae zona horaria. De los DNG solo se copian y se les calcula el hash (sin leer metadatos). Del XMP solo se leen `drone-dji:RelativeAltitude` y `drone-dji:GimbalPitchDegree`; otras marcas usan otras etiquetas. La posición es la del GPS de la cámara (sin RTK ni PPK).
- **Organización.** Se espera un vuelo por ejecución. Si cambia el conjunto de archivos de origen, la numeración cambia; `--forzar` sobrescribe, pero no borra archivos sobrantes de una corrida anterior.
- **Casi-duplicados.** El pHash detecta tomas casi idénticas (disparos repetidos, copias); no detecta fotos traslapadas de un vuelo de mapeo, que no son duplicados.
- **Partición.** Se asignan grupos completos, así que los porcentajes reales se desvían de los objetivo cuando hay pocos grupos o grupos de tamaños muy distintos (el documento de criterios reporta ambos). Con menos de 3 grupos se divide por imagen, con fuga posible y advertencia visible.
- **Acuerdo entre etiquetadores.** El emparejamiento no considera la clase; solo se comparan imágenes presentes en ambas carpetas. Kappa no está definido si ambos etiquetadores usan una sola categoría. El criterio "F1 de localización >= 0.80 y kappa >= 0.61" es una decisión del proyecto, no un estándar externo.
- **Evaluación de detectores.** Implementación propia al estilo COCO sin rangos de área, sin límite de detecciones por imagen y sin regiones "crowd"; las cifras pueden diferir ligeramente de las de `yolo val` de Ultralytics, que usa otro emparejamiento e interpolación.
- **CNN base.** Cada corrida usa una partición y una semilla (la variación entre semillas se obtiene repitiendo con `--semilla-particion` fija; no hay validación cruzada); el recorte de teselas desde imágenes u ortomosaicos no está incluido; `--preentrenado` requiere internet la primera vez (o use `--pesos-locales`); no incluye precisión mixta ni exportación a ONNX o TensorRT.
- **Rendimiento.** Las cifras de `bench_entorno.py` dependen de la carga del equipo, del modo de energía de la Jetson (`nvpmodel`, que se reporta) y de la caché de disco. Un tiempo límite agotado se reporta, pero el cálculo interrumpido puede seguir en segundo plano hasta que termine el proceso.
- **Plataforma.** Probado en Linux. Windows y macOS no se han probado (los enlaces simbólicos de `curar_dataset.py --enlaces` pueden requerir permisos en Windows; si fallan, se copian las imágenes).

## Licencia

MIT. Copyright (c) 2026 Jairo Olguín Roque. Ver `LICENSE`.
