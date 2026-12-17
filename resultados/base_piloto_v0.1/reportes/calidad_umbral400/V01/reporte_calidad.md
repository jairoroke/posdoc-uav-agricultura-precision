# Reporte de calidad de captura

- Carpeta analizada: `/home/usuario/trabajo/.cache/vp_org/datos/crudos/2026/2026-12-05_P01_V01`
- Fecha del análisis: 2026-12-09T04:20:44
- Herramienta: calidad_captura.py, versión 0.1.0
- Imágenes encontradas: 160 (analizadas: 160; con error de lectura: 0); archivos DNG u otros no analizables omitidos: 0

## 1. Parámetros

| Parámetro | Valor |
|---|---|
| Lado mayor para medir nitidez (--lado-max, px) | 1024 |
| Umbral de nitidez (varianza del Laplaciano) | 400.0 |
| Brillo medio mínimo / máximo (0-255) | 50 / 205 |
| % máximo de píxeles oscuros (<= 5) | 20.0 |
| % máximo de píxeles saturados (>= 250) | 20.0 |

## 2. Resultados

| Concepto | Imágenes | % de analizadas |
|---|---|---|
| Analizadas | 160 | 100.0 % |
| Borrosas | 33 | 20.6 % |
| Subexpuestas | 9 | 5.6 % |
| Sobreexpuestas | 0 | 0.0 % |
| Con al menos una bandera | 33 | 20.6 % |
| Sin banderas | 127 | 79.4 % |

## 3. Distribución de nitidez (varianza del Laplaciano)

| Grupo | n | mín | P5 | P10 | P25 | P50 | P75 | P90 | P95 | máx |
|---|---|---|---|---|---|---|---|---|---|---|
| Todas | 160 | 2.3 | 6.6 | 95.0 | 930.5 | 1670.7 | 2297.9 | 2743.0 | 3074.3 | 4932.5 |

Histograma: `histograma_nitidez.png` (la línea vertical marca el umbral).

## 4. Exposición

| Métrica | mín | P5 | P50 | P95 | máx |
|---|---|---|---|---|---|
| Brillo medio (0-255) | 26.80 | 45.78 | 120.79 | 182.42 | 201.72 |
| % píxeles oscuros | 0.00 | 0.00 | 0.00 | 0.01 | 0.04 |
| % píxeles saturados | 0.00 | 0.00 | 0.00 | 0.01 | 0.09 |

## 5. Imágenes con banderas

| Archivo | Nitidez | Brillo medio | % oscuros | % saturados | Banderas |
|---|---|---|---|---|---|
| P01_20261205_V01_0006.jpg | 2.30 | 153.71 | 0.00 | 0.00 | borrosa |
| P01_20261205_V01_0158.jpg | 3.47 | 155.44 | 0.00 | 0.00 | borrosa |
| P01_20261205_V01_0152.jpg | 3.90 | 26.80 | 0.00 | 0.00 | borrosa;subexpuesta |
| P01_20261205_V01_0151.jpg | 4.15 | 28.64 | 0.00 | 0.00 | borrosa;subexpuesta |
| P01_20261205_V01_0149.jpg | 4.16 | 28.78 | 0.00 | 0.00 | borrosa;subexpuesta |
| P01_20261205_V01_0148.jpg | 4.18 | 28.79 | 0.00 | 0.00 | borrosa;subexpuesta |
| P01_20261205_V01_0150.jpg | 4.18 | 28.72 | 0.00 | 0.00 | borrosa;subexpuesta |
| P01_20261205_V01_0147.jpg | 4.31 | 29.76 | 0.00 | 0.00 | borrosa;subexpuesta |
| P01_20261205_V01_0157.jpg | 6.75 | 201.72 | 0.00 | 0.00 | borrosa |
| P01_20261205_V01_0160.jpg | 6.98 | 172.50 | 0.00 | 0.01 | borrosa |
| P01_20261205_V01_0159.jpg | 7.43 | 164.74 | 0.00 | 0.00 | borrosa |
| P01_20261205_V01_0003.jpg | 8.60 | 45.41 | 0.00 | 0.00 | borrosa;subexpuesta |
| P01_20261205_V01_0004.jpg | 8.61 | 45.48 | 0.00 | 0.00 | borrosa;subexpuesta |
| P01_20261205_V01_0005.jpg | 8.73 | 45.80 | 0.00 | 0.00 | borrosa;subexpuesta |
| P01_20261205_V01_0002.jpg | 29.01 | 184.63 | 0.00 | 0.00 | borrosa |
| P01_20261205_V01_0146.jpg | 58.89 | 156.71 | 0.00 | 0.00 | borrosa |
| P01_20261205_V01_0020.jpg | 99.04 | 165.83 | 0.00 | 0.01 | borrosa |
| P01_20261205_V01_0018.jpg | 129.79 | 146.22 | 0.00 | 0.00 | borrosa |
| P01_20261205_V01_0007.jpg | 133.83 | 179.46 | 0.00 | 0.00 | borrosa |
| P01_20261205_V01_0015.jpg | 140.94 | 182.57 | 0.00 | 0.01 | borrosa |
| P01_20261205_V01_0019.jpg | 154.79 | 168.00 | 0.00 | 0.00 | borrosa |
| P01_20261205_V01_0013.jpg | 161.33 | 182.68 | 0.00 | 0.01 | borrosa |
| P01_20261205_V01_0016.jpg | 170.90 | 179.03 | 0.00 | 0.00 | borrosa |
| P01_20261205_V01_0012.jpg | 175.81 | 186.71 | 0.00 | 0.01 | borrosa |
| P01_20261205_V01_0009.jpg | 176.87 | 182.41 | 0.00 | 0.00 | borrosa |
| P01_20261205_V01_0010.jpg | 182.33 | 183.80 | 0.00 | 0.01 | borrosa |
| P01_20261205_V01_0011.jpg | 205.85 | 183.45 | 0.00 | 0.01 | borrosa |
| P01_20261205_V01_0017.jpg | 227.10 | 171.01 | 0.00 | 0.01 | borrosa |
| P01_20261205_V01_0154.jpg | 229.07 | 137.15 | 0.00 | 0.01 | borrosa |
| P01_20261205_V01_0014.jpg | 246.04 | 183.10 | 0.00 | 0.01 | borrosa |
| P01_20261205_V01_0001.jpg | 247.39 | 165.42 | 0.00 | 0.01 | borrosa |
| P01_20261205_V01_0145.jpg | 248.77 | 160.77 | 0.00 | 0.01 | borrosa |
| P01_20261205_V01_0008.jpg | 271.27 | 176.90 | 0.00 | 0.01 | borrosa |

## 6. Recomendación: calibrar el umbral de nitidez por cámara

En este conjunto la mediana de nitidez es 1670.7 y el percentil 10 es 95.0; con el umbral actual (400) se marcaron 33 de 160 imágenes como borrosas.

El umbral por omisión (100) es solo un punto de partida y NO está calibrado para este proyecto. Procedimiento sugerido:

1. Separar las imágenes por cámara y altura de vuelo (la varianza del Laplaciano cambia con el GSD, el contenido de la escena y la compresión).
2. Revisar visualmente unas 20 imágenes alrededor de los percentiles 5 a 25 de la tabla de la sección 3.
3. Elegir como umbral el valor por debajo del cual las imágenes ya no permiten reconocer los síntomas que se van a etiquetar.
4. Volver a correr este script con `--umbral-nitidez <valor>` y registrar el valor elegido en el protocolo de captura.

## 7. Notas

- La nitidez se calcula con la imagen en gris redimensionada a 1024 px en su lado mayor (INTER_AREA al reducir, INTER_LINEAR al ampliar; 0 = sin redimensionar), con `cv2.Laplacian` (núcleo 3x3).
- La exposición se mide sobre la imagen en gris a resolución completa (8 bits; las de 16 bits se dividen entre 257).
- En `calidad.csv` las banderas valen 1 (activa) o 0.
