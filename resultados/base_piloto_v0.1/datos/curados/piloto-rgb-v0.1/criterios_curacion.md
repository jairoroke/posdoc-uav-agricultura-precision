# Criterios de curación del dataset piloto-rgb-v0.1

- Fecha de generación: 2026-12-09T04:20:59
- Herramienta: curar_dataset.py, versión 0.1.0 (paquete plagas-uav-tools)
- Versión del dataset: piloto-rgb-v0.1
- Semilla aleatoria: 42
- Comando: `curar_dataset.py --imagenes /home/usuario/trabajo/.cache/vp_org/datos/crudos/2026/2026-12-05_P01_V01 --calidad /home/usuario/trabajo/.cache/vp_calidad_u400/V01/calidad.csv --manifiesto /home/usuario/trabajo/.cache/vp_org/datos/crudos/2026/2026-12-05_P01_V01/manifiesto.csv --grupo-por vuelo --clases /home/usuario/codigo_puv/src/plagas-uav-tools/clases.txt --salida /home/usuario/trabajo/.cache/vp_curados --split 70 15 15 --semilla 42 --hamming 6 --umbral-nitidez 400 --version piloto-rgb-v0.1 --forzar`

Este documento es la documentación de criterios aplicados de la actividad A8 (limpieza y curación de datos). Todas las cifras se calcularon en esta ejecución.

## 1. Entradas

| Entrada | Valor |
|---|---|
| Imágenes | /home/usuario/trabajo/.cache/vp_org/datos/crudos/2026/2026-12-05_P01_V01 |
| Etiquetas YOLO | sin etiquetas (solo imágenes) |
| Métricas de calidad | /home/usuario/trabajo/.cache/vp_calidad_u400/V01/calidad.csv |
| Manifiestos | /home/usuario/trabajo/.cache/vp_org/datos/crudos/2026/2026-12-05_P01_V01/manifiesto.csv |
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
| Nitidez menor al umbral | borrosa | 33 |
| Subexpuesta (brillo bajo o demasiados píxeles oscuros) | subexpuesta | 9 |
| Sobreexpuesta (brillo alto o demasiados píxeles saturados) | sobreexpuesta | 0 |
| Sin archivo de etiqueta | sin_etiqueta | 0 |
| Etiqueta inválida (formato, clase o coordenadas) | etiqueta_invalida | 0 |
| Casi-duplicado de una imagen más nítida | casi_duplicado | 2 |

Una imagen puede tener más de un motivo (p. ej. borrosa y subexpuesta); por eso la suma puede exceder el total de excluidas.

| Concepto | Imágenes |
|---|---|
| Encontradas | 160 |
| Excluidas | 35 |
| Incluidas en el dataset | 125 |

## 4. Partición

| Partición | Imágenes | % real | % objetivo | Grupos | Imágenes sin cajas | Cajas |
|---|---|---|---|---|---|---|
| train | 87 | 69.6 % | 70 % | 1 | n/d | n/d |
| val | 19 | 15.2 % | 15 % | 1 | n/d | n/d |
| test | 19 | 15.2 % | 15 % | 1 | n/d | n/d |

Origen de los grupos: manifiesto.csv: 160 imágenes.

- Grupos en train: P01_20261205_V01
- Grupos en val: P01_20261205_V01
- Grupos en test: P01_20261205_V01

Verificación de fuga entre particiones: 1 grupo(s) aparecen en más de una partición (división por imagen): P01_20261205_V01.

## 5. Cajas por clase y partición (después de la fusión)

Sin etiquetas: no hay cajas que contar.

## 6. Advertencias

- DIVISIÓN POR IMAGEN: solo hay 1 grupo(s) (vuelo/parcela) reconocibles entre las imágenes incluidas: se dividió POR IMAGEN. Imágenes del mismo vuelo pueden quedar en train y en test (fuga de información): las métricas de validación y prueba pueden ser optimistas.

## 7. Archivos generados

- `piloto-rgb-v0.1/images/{train,val,test}/` (copias de las imágenes incluidas)
- Sin carpeta labels/ (no se dieron etiquetas).
- `piloto-rgb-v0.1/data.yaml`, `piloto-rgb-v0.1/clases.txt` (nombres después de la fusión, para evaluar_detector.py), `piloto-rgb-v0.1/curacion.csv` (decisión y motivo por imagen) y este documento.
