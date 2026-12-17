# Métricas del detector

- Fecha: 2026-12-09T17:03:55
- Herramienta: evaluar_detector.py, versión 0.1.0 (implementación propia estilo COCO, sin pycocotools)
- Verdad de terreno: `/home/usuario/trabajo/.cache/karaagro/curados/ka-v0.1/labels/test`
- Predicciones: `/home/usuario/trabajo/.cache/karaagro/corridas/yolo/pred_test/labels`
- Clases evaluadas: 0: dano_cogollero, 1: otro_dano
- Fusión de clases: sin fusión
- Umbral de confianza para P, R, F1 y matriz de confusión: 0.05
- Imágenes evaluadas: 135 (con archivo de verdad: 135; solo con predicciones, tratadas como imágenes sin objetos: 0)

## 1. Resumen

| Métrica | Valor |
|---|---|
| mAP@0.5 | 0.3275 |
| mAP@[0.5:0.95] | 0.1623 |
| Precisión macro (IoU 0.5, conf >= 0.05) | 0.2473 |
| Recall macro (IoU 0.5, conf >= 0.05) | 0.4335 |
| F1 macro (IoU 0.5, conf >= 0.05) | 0.3136 |
| Precisión micro (todas las clases juntas) | 0.2174 |
| Recall micro | 0.3378 |
| F1 micro | 0.2646 |
| Clases con cajas verdaderas (entran a los promedios) | 2 |

## 2. Por clase

| Clase | Cajas verdaderas | Predicciones | Pred. conf >= 0.05 | TP | FP | FN | Precisión | Recall | F1 | AP@0.5 | AP@[0.5:0.95] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0: dano_cogollero | 418 | 11211 | 609 | 114 | 495 | 304 | 0.1872 | 0.2727 | 0.2220 | 0.1428 | 0.0436 |
| 1: otro_dano | 106 | 4072 | 205 | 63 | 142 | 43 | 0.3073 | 0.5943 | 0.4051 | 0.5123 | 0.2810 |

n/d: métrica no definida (p. ej. AP y recall de una clase sin cajas verdaderas; esa clase no entra a los promedios).

## 3. Matriz de confusión (IoU >= 0.5, confianza >= umbral)

| Verdad \ Predicción | dano_cogollero | otro_dano | fondo |
|---|---|---|---|
| dano_cogollero | 114 | 0 | 304 |
| otro_dano | 0 | 63 | 43 |
| fondo | 495 | 142 | 0 |

Filas: clase verdadera; columnas: clase predicha. Fila 'fondo' = predicciones sin caja verdadera (falsos positivos); columna 'fondo' = cajas verdaderas no detectadas (falsos negativos). La diagonal coincide con los TP de la tabla 2.

## 4. Método

- Emparejamiento voraz por confianza descendente dentro de cada imagen y clase: cada predicción toma la caja verdadera libre de la misma clase con mayor IoU, si esa IoU es >= umbral; cada caja verdadera se usa una vez.
- AP: curva precisión-recall con todas las predicciones, envolvente monótona y promedio de la precisión en 101 niveles de recall (0, 0.01, ..., 1). AP@[0.5:0.95] promedia los 10 umbrales de IoU 0.50, 0.55, ..., 0.95.
- Precisión = TP/(TP+FP), recall = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN) con IoU 0.5 y confianza >= umbral.
- Matriz de confusión: primero pares de la misma clase (igual que para TP), luego pares de clase distinta con IoU >= 0.5 entre lo que quedó libre.
- No se limita el número de detecciones por imagen y no se usan rangos de área.
