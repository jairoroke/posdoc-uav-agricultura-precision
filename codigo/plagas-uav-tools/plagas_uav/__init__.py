"""Funciones compartidas del paquete ``plagas-uav-tools``.

Proyecto SECIHTI "Desarrollo de un sistema inteligente de detección de plagas
mediante UAVs y visión artificial" (CDA-IPN, 2026-2029). Caso piloto: maíz y
gusano cogollero (*Spodoptera frugiperda*).

Módulos:

- ``archivos``: listado de imágenes, lectura y escritura de CSV/JSON.
- ``hashes``: SHA-256 de archivos y hash perceptual (pHash) con distancia de Hamming.
- ``exif``: lectura de EXIF (fecha, cámara, GPS) y XMP de DJI.
- ``yolo``: lectura y escritura de etiquetas YOLO, archivo de clases, fusión de clases e IoU.
- ``calidad``: nitidez (varianza del Laplaciano) y exposición de una imagen.
- ``metricas``: kappa de Cohen (simple y ponderado), matriz de confusión, P/R/F1.
- ``reportes``: utilidades para escribir tablas Markdown.
- ``sintetico``: generadores de imágenes sintéticas (solo para pruebas y demostraciones).
"""

__version__ = "0.1.0"

#: Extensiones que se pueden decodificar y analizar como imagen.
EXTENSIONES_IMAGEN = (".jpg", ".jpeg", ".png", ".tif", ".tiff")

#: Extensiones aceptadas al organizar una captura (DNG solo se copia y se le calcula el hash).
EXTENSIONES_CAPTURA = EXTENSIONES_IMAGEN + (".dng",)
