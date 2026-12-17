# Criterios de curación del dataset piloto-rgn-v0.1

- Fecha de generación: 2026-12-09T04:22:11
- Herramienta: curar_dataset.py, versión 0.1.0 (paquete plagas-uav-tools)
- Versión del dataset: piloto-rgn-v0.1
- Semilla aleatoria: 42
- Comando: `curar_dataset.py --imagenes /home/usuario/trabajo/.cache/vp_org/datos/crudos/2026/2026-12-05_P01_V02 --calidad /home/usuario/trabajo/.cache/vp_calidad_u400/V02/calidad.csv --manifiesto /home/usuario/trabajo/.cache/vp_org/datos/crudos/2026/2026-12-05_P01_V02/manifiesto.csv --grupo-por vuelo --clases /home/usuario/codigo_puv/src/plagas-uav-tools/clases.txt --salida /home/usuario/trabajo/.cache/vp_curados --split 70 15 15 --semilla 42 --hamming 6 --umbral-nitidez 400 --version piloto-rgn-v0.1 --forzar`

Este documento es la documentación de criterios aplicados de la actividad A8 (limpieza y curación de datos). Todas las cifras se calcularon en esta ejecución.

## 1. Entradas

| Entrada | Valor |
|---|---|
| Imágenes | /home/usuario/trabajo/.cache/vp_org/datos/crudos/2026/2026-12-05_P01_V02 |
| Etiquetas YOLO | sin etiquetas (solo imágenes) |
| Métricas de calidad | /home/usuario/trabajo/.cache/vp_calidad_u400/V02/calidad.csv |
| Manifiestos | /home/usuario/trabajo/.cache/vp_org/datos/crudos/2026/2026-12-05_P01_V02/manifiesto.csv |
| Archivo de clases | /home/usuario/codigo_puv/src/plagas-uav-tools/clases.txt (0: dano_cogollero_leve, 1: dano_cogollero_moderado, 2: dano_cogollero_severo, 3: otro_dano) |
| Fusión de clases | sin fusión |

## 2. Criterios aplicados

| Criterio | Valor |
|---|---|
| Nitidez mínima (varianza del Laplaciano) | 400 (leída de calidad.csv (lado de análisis: 1024 px)) |
| Brillo medio permitido (0-255) | 50 a 205 |
| % máximo de píxeles oscuros (<= 5) | 20 % |
| % máximo de píxeles saturados (>= 250) | 20 % |
| Casi-duplicados | pHash de 64 bits (imagehash.phash), distancia de Hamming <= 6 |
| Regla de conservación | se conserva la imagen más nítida; agrupamiento voraz por nitidez descendente (sin encadenamiento) |
| Imágenes sin archivo de etiqueta | no aplica (sin etiquetas) |
| Etiquetas inválidas | se excluyen (formato, clase fuera de rango o caja fuera de la imagen) |
| Método de partición | por imagen (respaldo: menos de 3 grupos reconocibles) |
| Porcentajes objetivo train/val/test | 70 / 15 / 15 |

Nota: el valor de nitidez depende de la escala de análisis y de la cámara; el umbral debe calibrarse con calidad_captura.py.

## 3. Resultado del filtrado

| Motivo de exclusión | Código | Imágenes |
|---|---|---|
| No se pudo leer la imagen | ilegible | 0 |
| Nitidez menor al umbral | borrosa | 147 |
| Subexpuesta (brillo bajo o demasiados píxeles oscuros) | subexpuesta | 13 |
| Sobreexpuesta (brillo alto o demasiados píxeles saturados) | sobreexpuesta | 0 |
| Sin archivo de etiqueta | sin_etiqueta | 0 |
| Etiqueta inválida (formato, clase o coordenadas) | etiqueta_invalida | 0 |
| Casi-duplicado de una imagen más nítida | casi_duplicado | 14 |

Una imagen puede tener más de un motivo (p. ej. borrosa y subexpuesta); por eso la suma puede exceder el total de excluidas.

| Concepto | Imágenes |
|---|---|
| Encontradas | 254 |
| Excluidas | 161 |
| Incluidas en el dataset | 93 |

## 4. Partición

| Partición | Imágenes | % real | % objetivo | Grupos | Imágenes sin cajas | Cajas |
|---|---|---|---|---|---|---|
| train | 65 | 69.9 % | 70 % | 1 | n/d | n/d |
| val | 14 | 15.1 % | 15 % | 1 | n/d | n/d |
| test | 14 | 15.1 % | 15 % | 1 | n/d | n/d |

Origen de los grupos: manifiesto.csv: 254 imágenes.

- Grupos en train: P01_20261205_V02
- Grupos en val: P01_20261205_V02
- Grupos en test: P01_20261205_V02

Verificación de fuga entre particiones: 1 grupo(s) aparecen en más de una partición (división por imagen): P01_20261205_V02.

## 5. Cajas por clase y partición (después de la fusión)

Sin etiquetas: no hay cajas que contar.

## 6. Advertencias

- DIVISIÓN POR IMAGEN: solo hay 1 grupo(s) (vuelo/parcela) reconocibles entre las imágenes incluidas: se dividió POR IMAGEN. Imágenes del mismo vuelo pueden quedar en train y en test (fuga de información): las métricas de validación y prueba pueden ser optimistas.

## 7. Archivos generados

- `piloto-rgn-v0.1/images/{train,val,test}/` (copias de las imágenes incluidas)
- Sin carpeta labels/ (no se dieron etiquetas).
- `piloto-rgn-v0.1/data.yaml`, `piloto-rgn-v0.1/clases.txt` (nombres después de la fusión, para evaluar_detector.py), `piloto-rgn-v0.1/curacion.csv` (decisión y motivo por imagen) y este documento.
