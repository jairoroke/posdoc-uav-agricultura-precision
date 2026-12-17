# Reporte de calidad de captura

- Carpeta analizada: `/home/usuario/trabajo/.cache/vp_org/datos/crudos/2026/2026-12-05_P01_V02`
- Fecha del análisis: 2026-12-09T04:14:45
- Herramienta: calidad_captura.py, versión 0.1.0
- Imágenes encontradas: 254 (analizadas: 254; con error de lectura: 0); archivos DNG u otros no analizables omitidos: 0

## 1. Parámetros

| Parámetro | Valor |
|---|---|
| Lado mayor para medir nitidez (--lado-max, px) | 1024 |
| Umbral de nitidez (varianza del Laplaciano) | 100.0 |
| Brillo medio mínimo / máximo (0-255) | 50 / 205 |
| % máximo de píxeles oscuros (<= 5) | 20.0 |
| % máximo de píxeles saturados (>= 250) | 20.0 |

## 2. Resultados

| Concepto | Imágenes | % de analizadas |
|---|---|---|
| Analizadas | 254 | 100.0 % |
| Borrosas | 4 | 1.6 % |
| Subexpuestas | 13 | 5.1 % |
| Sobreexpuestas | 0 | 0.0 % |
| Con al menos una bandera | 17 | 6.7 % |
| Sin banderas | 237 | 93.3 % |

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
| P01_20261205_V02_0244.jpg | 149.53 | 17.61 | 0.00 | 0.00 | subexpuesta |
| P01_20261205_V02_0019.jpg | 151.17 | 32.18 | 0.00 | 0.05 | subexpuesta |
| P01_20261205_V02_0248.jpg | 176.11 | 49.02 | 0.00 | 0.00 | subexpuesta |
| P01_20261205_V02_0013.jpg | 209.66 | 23.22 | 0.00 | 0.11 | subexpuesta |
| P01_20261205_V02_0018.jpg | 211.11 | 23.43 | 0.00 | 0.11 | subexpuesta |
| P01_20261205_V02_0017.jpg | 212.68 | 23.37 | 0.00 | 0.11 | subexpuesta |
| P01_20261205_V02_0011.jpg | 213.41 | 23.10 | 0.00 | 0.11 | subexpuesta |
| P01_20261205_V02_0010.jpg | 214.43 | 22.86 | 0.00 | 0.12 | subexpuesta |
| P01_20261205_V02_0015.jpg | 215.52 | 23.16 | 0.00 | 0.11 | subexpuesta |
| P01_20261205_V02_0016.jpg | 215.97 | 23.30 | 0.00 | 0.11 | subexpuesta |
| P01_20261205_V02_0012.jpg | 221.77 | 23.14 | 0.00 | 0.11 | subexpuesta |
| P01_20261205_V02_0014.jpg | 224.35 | 23.39 | 0.00 | 0.11 | subexpuesta |
| P01_20261205_V02_0243.jpg | 245.96 | 46.79 | 0.00 | 0.12 | subexpuesta |

## 6. Recomendación: calibrar el umbral de nitidez por cámara

En este conjunto la mediana de nitidez es 204.6 y el percentil 10 es 133.9; con el umbral actual (100) se marcaron 4 de 254 imágenes como borrosas.

El umbral por omisión (100) es solo un punto de partida y NO está calibrado para este proyecto. Procedimiento sugerido:

1. Separar las imágenes por cámara y altura de vuelo (la varianza del Laplaciano cambia con el GSD, el contenido de la escena y la compresión).
2. Revisar visualmente unas 20 imágenes alrededor de los percentiles 5 a 25 de la tabla de la sección 3.
3. Elegir como umbral el valor por debajo del cual las imágenes ya no permiten reconocer los síntomas que se van a etiquetar.
4. Volver a correr este script con `--umbral-nitidez <valor>` y registrar el valor elegido en el protocolo de captura.

## 7. Notas

- La nitidez se calcula con la imagen en gris redimensionada a 1024 px en su lado mayor (INTER_AREA al reducir, INTER_LINEAR al ampliar; 0 = sin redimensionar), con `cv2.Laplacian` (núcleo 3x3).
- La exposición se mide sobre la imagen en gris a resolución completa (8 bits; las de 16 bits se dividen entre 257).
- En `calidad.csv` las banderas valen 1 (activa) o 0.
