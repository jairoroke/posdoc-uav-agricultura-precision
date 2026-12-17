# Criterios de curación del dataset ka-v0.1

- Fecha de generación: 2026-12-09T14:41:15
- Herramienta: curar_dataset.py, versión 0.1.0 (paquete plagas-uav-tools)
- Versión del dataset: ka-v0.1
- Semilla aleatoria: 42
- Comando: `curar_dataset.py --imagenes /home/usuario/trabajo/.cache/karaagro/prep/imagenes --etiquetas /home/usuario/trabajo/.cache/karaagro/prep/etiquetas_ka --clases /home/usuario/trabajo/.cache/karaagro/prep/clases_ka.txt --salida /home/usuario/trabajo/.cache/karaagro/curados --version ka-v0.1 --split 70 15 15 --semilla 42 --hamming 6 --umbral-nitidez 0 --fusionar '0,1:0=dano_cogollero 2:1=otro_dano' --enlaces --forzar`

Este documento es la documentación de criterios aplicados de la actividad A8 (limpieza y curación de datos). Todas las cifras se calcularon en esta ejecución.

## 1. Entradas

| Entrada | Valor |
|---|---|
| Imágenes | /home/usuario/trabajo/.cache/karaagro/prep/imagenes |
| Etiquetas YOLO | /home/usuario/trabajo/.cache/karaagro/prep/etiquetas_ka |
| Métricas de calidad | calculadas en esta ejecución |
| Manifiestos | ninguno |
| Archivo de clases | /home/usuario/trabajo/.cache/karaagro/prep/clases_ka.txt (0: fall-armyworm-larval-damage, 1: fall-armyworm-frass, 2: maize-streak-disease) |
| Fusión de clases | fall-armyworm-larval-damage, fall-armyworm-frass -> 0: dano_cogollero; maize-streak-disease -> 1: otro_dano |

## 2. Criterios aplicados

| Criterio | Valor |
|---|---|
| Nitidez mínima (varianza del Laplaciano) | 0 (calculada aquí con lado mayor de 1024 px) |
| Brillo medio permitido (0-255) | 50 a 205 |
| % máximo de píxeles oscuros (<= 5) | 20 % |
| % máximo de píxeles saturados (>= 250) | 20 % |
| Casi-duplicados | pHash de 64 bits (imagehash.phash), distancia de Hamming <= 6 |
| Regla de conservación | se conserva la imagen más nítida; agrupamiento voraz por nitidez descendente (sin encadenamiento) |
| Imágenes sin archivo de etiqueta | se excluyen |
| Etiquetas inválidas | se excluyen (formato, clase fuera de rango o caja fuera de la imagen) |
| Método de partición | por imagen (respaldo: menos de 3 grupos reconocibles) |
| Porcentajes objetivo train/val/test | 70 / 15 / 15 |

Nota: el valor de nitidez depende de la escala de análisis y de la cámara; el umbral debe calibrarse con calidad_captura.py.

## 3. Resultado del filtrado

| Motivo de exclusión | Código | Imágenes |
|---|---|---|
| No se pudo leer la imagen | ilegible | 0 |
| Nitidez menor al umbral | borrosa | 0 |
| Subexpuesta (brillo bajo o demasiados píxeles oscuros) | subexpuesta | 0 |
| Sobreexpuesta (brillo alto o demasiados píxeles saturados) | sobreexpuesta | 1 |
| Sin archivo de etiqueta | sin_etiqueta | 0 |
| Etiqueta inválida (formato, clase o coordenadas) | etiqueta_invalida | 0 |
| Casi-duplicado de una imagen más nítida | casi_duplicado | 2 |

Una imagen puede tener más de un motivo (p. ej. borrosa y subexpuesta); por eso la suma puede exceder el total de excluidas.

| Concepto | Imágenes |
|---|---|
| Encontradas | 900 |
| Excluidas | 3 |
| Incluidas en el dataset | 897 |

## 4. Partición

| Partición | Imágenes | % real | % objetivo | Grupos | Imágenes sin cajas | Cajas |
|---|---|---|---|---|---|---|
| train | 627 | 69.9 % | 70 % | 627 | 182 | 2405 |
| val | 135 | 15.1 % | 15 % | 135 | 51 | 443 |
| test | 135 | 15.1 % | 15 % | 135 | 39 | 524 |

Origen de los grupos: sin grupo reconocible (cada imagen es su propio grupo): 900 imágenes.

- Grupos en train: imagen:faw05_E0613F02-1418-4694-B408-929559DE5113-19_51_17, imagen:faw05_E22647BC-6515-4C94-91EF-4B3293AD7F73-13_0_48, imagen:faw05_E539A034-31F2-4668-8C27-8DAF12C6336C-19_54_49, imagen:faw05_EA91DEDF-2A09-4562-8B91-89B9E581880B-12_54_30, imagen:faw05_EAD19014-6D39-4140-8875-6031D3D48140-19_58_42, imagen:faw05_ECB4487F-8757-432A-A190-7EAA9A502AD9-5_31_3_jpeg.rf.b8c603380c106f182fb3d68089084ce4, imagen:faw05_ED3F3824-48ED-435E-B601-C6DF21D72D5D-5_5_21_jpeg.rf.acc7492b1fb4a48671cb0f24fbc7caab, imagen:faw05_EF2715A9-BCA4-4FAF-8D95-ADD460A53C41-19_43_34, imagen:faw05_EF507379-98FD-43D0-B8D1-2A66545A0EF3-15_49_56, imagen:faw05_F0370FE4-C40F-4C84-BD37-07E2E0B6ED93-5_23_51, imagen:faw05_F0C61F97-65B8-401B-B566-4DDF66A4ACED-5_25_53, imagen:faw05_F0F900EA-589B-4E48-A640-EF0D4D8A0471-19_54_15, imagen:faw05_F117A6EB-4110-4BE2-A8A9-0902668E3411-8_37_13, imagen:faw05_F15216D9-362C-4442-9B57-73445B80CCBE-13_8_24, imagen:faw05_F19BEB9A-334C-4C4E-A956-3E6F5C75E515-19_55_38, imagen:faw05_F2155D13-6D63-4131-B3DE-AA01E3F64668-12_10_0, imagen:faw05_F4844102-9591-40E2-9D5E-6F9D8C0C1487-10_19_58, imagen:faw05_F4CF8244-5082-40B9-BB14-A03D70343EA5-20_10_53, imagen:faw05_F5ADE00D-D506-42EB-80AA-07EC89064F47-13_34_56, imagen:faw05_F69DB1A3-767A-4D8D-A8AA-105F63E42B32-15_46_29, imagen:faw05_F77339F4-B7BC-4F0C-B2D3-5BA23A927157-13_54_27, imagen:faw05_F81FF12E-4D2D-4A0E-A15F-64860E897B6D-22_40_41, imagen:faw05_F9D17728-61BA-4414-9C6C-7FB0BBC60D62-13_7_55, imagen:faw05_FA113297-CBE7-41DF-B71E-1FCF6436E04B-13_35_36, imagen:faw05_FA196865-0BCD-4D8B-9D73-368850E82153-12_8_56, imagen:faw05_FCB24755-EA82-49A9-80B3-0FB02C6812EC-21_35_51_jpeg.rf.d9f26ad1504b28577fdf061afb2373d2, imagen:faw05_FD768632-0AB2-42EE-A880-10E50C0C3A24-10_1_39, imagen:faw05_FDB1DC15-E782-458D-8CA7-A8F02FDB93AB-12_14_42, imagen:faw05_FE5EFEE0-BB02-4AD1-8DB6-3DF1C64FBCB9-21_34_36, imagen:faw05_IMG_20210523_170718-10_14_18 ... (+597)
- Grupos en val: imagen:faw05_EA4F7083-407D-4517-B933-A5A246A1952A-20_15_52, imagen:faw05_F00ECB15-39FF-408D-8D49-309A5A67354B-7_0_20, imagen:faw05_F1174875-BCB2-4DE2-8F6C-965C34F973E0-20_9_31, imagen:faw05_FC96D669-DAD2-438E-978C-60C5391F09D6-12_58_15, imagen:faw05_FE5BE348-7BF6-4309-B97D-713F12616CEB-12_59_19, imagen:faw05_IMG_20210523_152007-10_9_41, imagen:faw05_IMG_20210523_171519-10_25_55, imagen:faw05_IMG_20210529_074020-11_20_41, imagen:faw05_IMG_20210529_080929-11_17_18, imagen:faw05_IMG_20210610_171356-19_22_10, imagen:faw05_IMG_20210610_172315-21_2_1, imagen:faw05_IMG_20210610_172324-21_7_21, imagen:faw05_IMG_20210610_172328-21_6_39, imagen:faw05_IMG_20210610_173133-21_37_30, imagen:faw05_IMG_20210610_173237-21_40_32, imagen:faw05_IMG_20210610_173339-21_44_15, imagen:faw05_IMG_20210610_173644-21_50_53, imagen:faw05_IMG_20210618_092116-22_7_28, imagen:faw05_IMG_20210618_093627-22_53_49, imagen:faw05_IMG_20210618_093935-23_2_58, imagen:faw05_IMG_20210618_094036-23_5_58, imagen:faw05_IMG_20210618_094420-23_8_21, imagen:faw05_IMG_20210618_094553-23_15_51, imagen:faw05_IMG_20210618_095552-23_28_15, imagen:faw05_IMG_20210621_112810-21_32_23, imagen:faw05_IMG_20210621_150821-21_36_28, imagen:faw05_IMG_20210621_150909-21_45_40, imagen:faw05_IMG_20210621_151436-21_47_13, imagen:faw05_IMG_20210621_153357-22_0_48, imagen:faw05_IMG_20210624_105507-13_24_10 ... (+105)
- Grupos en test: imagen:faw05_E0703A8D-D829-4556-B73C-C221B5141DD5-7_0_40, imagen:faw05_EA6E9EE3-CC18-4DBD-9C93-8C964D4BDCF0-13_33_52, imagen:faw05_EECEC306-4B68-4126-A24C-BCA6233397BE-5_30_17_jpeg.rf.a76dc6e3d1b2dddc5f6bc44506a05ee4, imagen:faw05_F09C10C4-3105-42D8-8C15-FBB26790DA67-10_39_38, imagen:faw05_FD26F7BD-34B7-4120-B944-AFAF1C8E5E66-22_59_5, imagen:faw05_IMG_20210523_170729-10_14_46, imagen:faw05_IMG_20210523_170821-10_15_52, imagen:faw05_IMG_20210523_171408-10_22_4, imagen:faw05_IMG_20210523_171834-10_34_44, imagen:faw05_IMG_20210523_172228-10_43_49, imagen:faw05_IMG_20210529_065252-10_44_53, imagen:faw05_IMG_20210529_065620-10_50_31, imagen:faw05_IMG_20210529_080845-11_16_3, imagen:faw05_IMG_20210610_171852-19_56_59, imagen:faw05_IMG_20210610_172715-21_31_57, imagen:faw05_IMG_20210610_173521-21_49_37, imagen:faw05_IMG_20210610_173646-21_51_29, imagen:faw05_IMG_20210610_173721-21_52_15, imagen:faw05_IMG_20210618_092020-22_1_29, imagen:faw05_IMG_20210618_092119-22_7_59, imagen:faw05_IMG_20210618_092843-22_32_5, imagen:faw05_IMG_20210618_093056-22_37_24, imagen:faw05_IMG_20210618_094740-23_17_49, imagen:faw05_IMG_20210618_094920-23_23_42, imagen:faw05_IMG_20210618_095739-23_31_5, imagen:faw05_IMG_20210621_112954-21_32_40, imagen:faw05_IMG_20210621_150902-21_36_46, imagen:faw05_IMG_20210621_150911-21_46_7, imagen:faw05_IMG_20210621_151958-21_53_22, imagen:faw05_image-6_15_57_jpg.rf.57c3e24a9134bb7f2b95447b9f379fd6 ... (+105)

Verificación de fuga entre particiones: ningún grupo aparece en más de una partición.

## 5. Cajas por clase y partición (después de la fusión)

| Clase | train | val | test | Total |
|---|---|---|---|---|
| 0: dano_cogollero | 1956 | 375 | 418 | 2749 |
| 1: otro_dano | 449 | 68 | 106 | 623 |

## 6. Advertencias

- 897 imagen(es) sin grupo reconocible: cada una se trató como su propio grupo.
- DIVISIÓN POR IMAGEN: solo hay 0 grupo(s) (vuelo/parcela) reconocibles entre las imágenes incluidas: se dividió POR IMAGEN. Imágenes del mismo vuelo pueden quedar en train y en test (fuga de información): las métricas de validación y prueba pueden ser optimistas.

## 7. Archivos generados

- `ka-v0.1/images/{train,val,test}/` (enlaces simbólicos de las imágenes incluidas)
- `ka-v0.1/labels/{train,val,test}/` (etiquetas YOLO de 5 columnas; archivo vacío = imagen sin objetos)
- `ka-v0.1/data.yaml`, `ka-v0.1/clases.txt` (nombres después de la fusión, para evaluar_detector.py), `ka-v0.1/curacion.csv` (decisión y motivo por imagen) y este documento.
