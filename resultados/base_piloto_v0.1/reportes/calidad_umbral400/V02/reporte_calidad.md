# Reporte de calidad de captura

- Carpeta analizada: `/home/usuario/trabajo/.cache/vp_org/datos/crudos/2026/2026-12-05_P01_V02`
- Fecha del análisis: 2026-12-09T04:21:58
- Herramienta: calidad_captura.py, versión 0.1.0
- Imágenes encontradas: 254 (analizadas: 254; con error de lectura: 0); archivos DNG u otros no analizables omitidos: 0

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
| Analizadas | 254 | 100.0 % |
| Borrosas | 147 | 57.9 % |
| Subexpuestas | 13 | 5.1 % |
| Sobreexpuestas | 0 | 0.0 % |
| Con al menos una bandera | 147 | 57.9 % |
| Sin banderas | 107 | 42.1 % |

## 3. Distribución de nitidez (varianza del Laplaciano)

| Grupo | n | mín | P5 | P10 | P25 | P50 | P75 | P90 | P95 | máx |
|---|---|---|---|---|---|---|---|---|---|---|
| Todas | 254 | 89.0 | 124.7 | 133.9 | 159.7 | 204.6 | 842.6 | 976.8 | 1037.2 | 1900.5 |

Histograma: `histograma_nitidez.png` (la línea vertical marca el umbral).

## 4. Exposición

| Métrica | mín | P5 | P50 | P95 | máx |
|---|---|---|---|---|---|
| Brillo medio (0-255) | 17.61 | 53.99 | 71.38 | 98.24 | 148.24 |
| % píxeles oscuros | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| % píxeles saturados | 0.00 | 0.01 | 0.04 | 0.10 | 0.12 |

## 5. Imágenes con banderas

| Archivo | Nitidez | Brillo medio | % oscuros | % saturados | Banderas |
|---|---|---|---|---|---|
| P01_20261205_V02_0191.jpg | 89.01 | 76.69 | 0.00 | 0.07 | borrosa |
| P01_20261205_V02_0247.jpg | 90.39 | 148.24 | 0.00 | 0.00 | borrosa |
| P01_20261205_V02_0250.jpg | 94.45 | 61.03 | 0.00 | 0.04 | borrosa |
| P01_20261205_V02_0235.jpg | 95.68 | 112.81 | 0.00 | 0.05 | borrosa |
| P01_20261205_V02_0234.jpg | 103.97 | 105.80 | 0.00 | 0.03 | borrosa |
| P01_20261205_V02_0246.jpg | 112.29 | 74.98 | 0.00 | 0.07 | borrosa |
| P01_20261205_V02_0194.jpg | 112.30 | 68.26 | 0.00 | 0.07 | borrosa |
| P01_20261205_V02_0183.jpg | 112.78 | 78.79 | 0.00 | 0.04 | borrosa |
| P01_20261205_V02_0182.jpg | 113.71 | 79.12 | 0.00 | 0.04 | borrosa |
| P01_20261205_V02_0181.jpg | 117.63 | 71.29 | 0.00 | 0.07 | borrosa |
| P01_20261205_V02_0122.jpg | 118.32 | 74.71 | 0.00 | 0.05 | borrosa |
| P01_20261205_V02_0227.jpg | 121.93 | 92.88 | 0.00 | 0.01 | borrosa |
| P01_20261205_V02_0254.jpg | 122.53 | 103.03 | 0.00 | 0.05 | borrosa |
| P01_20261205_V02_0187.jpg | 125.83 | 75.21 | 0.00 | 0.05 | borrosa |
| P01_20261205_V02_0251.jpg | 126.10 | 83.36 | 0.00 | 0.03 | borrosa |
| P01_20261205_V02_0180.jpg | 126.21 | 66.44 | 0.00 | 0.03 | borrosa |
| P01_20261205_V02_0125.jpg | 126.35 | 74.47 | 0.00 | 0.03 | borrosa |
| P01_20261205_V02_0124.jpg | 127.42 | 74.67 | 0.00 | 0.03 | borrosa |
| P01_20261205_V02_0193.jpg | 127.70 | 69.63 | 0.00 | 0.06 | borrosa |
| P01_20261205_V02_0171.jpg | 129.15 | 57.65 | 0.00 | 0.04 | borrosa |
| P01_20261205_V02_0123.jpg | 130.80 | 75.62 | 0.00 | 0.05 | borrosa |
| P01_20261205_V02_0126.jpg | 130.83 | 76.43 | 0.00 | 0.05 | borrosa |
| P01_20261205_V02_0222.jpg | 131.41 | 101.55 | 0.00 | 0.02 | borrosa |
| P01_20261205_V02_0121.jpg | 131.63 | 74.02 | 0.00 | 0.03 | borrosa |
| P01_20261205_V02_0195.jpg | 132.71 | 68.09 | 0.00 | 0.04 | borrosa |
| P01_20261205_V02_0220.jpg | 132.95 | 86.43 | 0.00 | 0.02 | borrosa |
| P01_20261205_V02_0179.jpg | 136.28 | 62.72 | 0.00 | 0.02 | borrosa |
| P01_20261205_V02_0176.jpg | 136.76 | 62.18 | 0.00 | 0.00 | borrosa |
| P01_20261205_V02_0252.jpg | 137.49 | 78.17 | 0.00 | 0.01 | borrosa |
| P01_20261205_V02_0174.jpg | 138.41 | 62.13 | 0.00 | 0.01 | borrosa |
| P01_20261205_V02_0184.jpg | 138.82 | 78.08 | 0.00 | 0.04 | borrosa |
| P01_20261205_V02_0173.jpg | 138.85 | 60.59 | 0.00 | 0.02 | borrosa |
| P01_20261205_V02_0192.jpg | 138.97 | 71.25 | 0.00 | 0.06 | borrosa |
| P01_20261205_V02_0217.jpg | 139.59 | 82.22 | 0.00 | 0.04 | borrosa |
| P01_20261205_V02_0233.jpg | 139.91 | 104.33 | 0.00 | 0.03 | borrosa |
| P01_20261205_V02_0175.jpg | 140.10 | 62.31 | 0.00 | 0.01 | borrosa |
| P01_20261205_V02_0186.jpg | 140.65 | 78.98 | 0.00 | 0.02 | borrosa |
| P01_20261205_V02_0185.jpg | 140.66 | 78.54 | 0.00 | 0.03 | borrosa |
| P01_20261205_V02_0228.jpg | 140.73 | 94.82 | 0.00 | 0.02 | borrosa |
| P01_20261205_V02_0120.jpg | 141.17 | 73.98 | 0.00 | 0.03 | borrosa |
| P01_20261205_V02_0253.jpg | 141.40 | 85.01 | 0.00 | 0.00 | borrosa |
| P01_20261205_V02_0189.jpg | 142.92 | 81.31 | 0.00 | 0.05 | borrosa |
| P01_20261205_V02_0178.jpg | 142.98 | 61.67 | 0.00 | 0.01 | borrosa |
| P01_20261205_V02_0177.jpg | 142.99 | 61.62 | 0.00 | 0.00 | borrosa |
| P01_20261205_V02_0215.jpg | 145.71 | 79.95 | 0.00 | 0.03 | borrosa |
| P01_20261205_V02_0232.jpg | 148.03 | 96.26 | 0.00 | 0.03 | borrosa |
| P01_20261205_V02_0225.jpg | 148.48 | 98.98 | 0.00 | 0.02 | borrosa |
| P01_20261205_V02_0244.jpg | 149.53 | 17.61 | 0.00 | 0.00 | borrosa;subexpuesta |
| P01_20261205_V02_0224.jpg | 150.08 | 98.21 | 0.00 | 0.02 | borrosa |
| P01_20261205_V02_0132.jpg | 150.51 | 73.99 | 0.00 | 0.01 | borrosa |

... y 97 más (lista completa en `calidad.csv`).

## 6. Recomendación: calibrar el umbral de nitidez por cámara

En este conjunto la mediana de nitidez es 204.6 y el percentil 10 es 133.9; con el umbral actual (400) se marcaron 147 de 254 imágenes como borrosas.

El umbral por omisión (100) es solo un punto de partida y NO está calibrado para este proyecto. Procedimiento sugerido:

1. Separar las imágenes por cámara y altura de vuelo (la varianza del Laplaciano cambia con el GSD, el contenido de la escena y la compresión).
2. Revisar visualmente unas 20 imágenes alrededor de los percentiles 5 a 25 de la tabla de la sección 3.
3. Elegir como umbral el valor por debajo del cual las imágenes ya no permiten reconocer los síntomas que se van a etiquetar.
4. Volver a correr este script con `--umbral-nitidez <valor>` y registrar el valor elegido en el protocolo de captura.

## 7. Notas

- La nitidez se calcula con la imagen en gris redimensionada a 1024 px en su lado mayor (INTER_AREA al reducir, INTER_LINEAR al ampliar; 0 = sin redimensionar), con `cv2.Laplacian` (núcleo 3x3).
- La exposición se mide sobre la imagen en gris a resolución completa (8 bits; las de 16 bits se dividen entre 257).
- En `calidad.csv` las banderas valen 1 (activa) o 0.
