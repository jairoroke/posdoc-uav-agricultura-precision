**Línea base con KaraAgro ka-v0.1 (fotos tomadas a mano, no de dron); pesos ImageNet de timm leídos de archivo local**

# Resumen del entrenamiento CNN base (ResNet-18)

- Fecha: 2026-12-09T15:18:13; herramienta: entrenar_cnn_base.py, versión 0.1.0

## Datos

- Carpeta: `/home/usuario/trabajo/.cache/karaagro/teselas/ka-v0.1`
- División: división por grupos (721 grupos, --grupo-regex) con semilla 42
- Clases (id: nombre): 0: sano, 1: dano_cogollero, 2: otro_dano

| Partición | sano | dano_cogollero | otro_dano | Total |
|---|---|---|---|---|
| train | 377 | 386 | 287 | 1050 |
| val | 51 | 58 | 116 | 225 |
| test | 72 | 56 | 97 | 225 |

## Modelo y entrenamiento

| Concepto | Valor |
|---|---|
| Modelo | ResNet-18 (11 178 051 parámetros) |
| Pesos iniciales | ImageNet (timm, resnet18_a1_0-d63eafa0.pth) |
| Tamaño de entrada | 224×224 px |
| Dispositivo | cpu |
| Épocas (solicitadas / ejecutadas) | 15 / 15 |
| Mejor época (F1 macro de validación) | 14 (F1 macro val = 0.976) |
| Detención temprana | no (paciencia 5) |
| Lote / tasa de aprendizaje / decaimiento de pesos | 32 / 0.001 / 0.01 |
| Optimizador y calendario | AdamW con calendario coseno |
| Pérdida | entropía cruzada ponderada por clase (w_c = N / (K·n_c)): sano=0.928, dano_cogollero=0.907, otro_dano=1.220 |
| Aumentos | volteo horizontal y vertical, rotación de 90°, variación leve de color |
| Semilla | 42 |
| Tiempo de entrenamiento | 1547.2 s |

## Métricas de prueba (modelo de la mejor época)

- Exactitud: 0.973
- F1 macro: 0.976

| Clase | Precisión | Recall | F1 | Soporte |
|---|---|---|---|---|
| sano | 0.958 | 0.958 | 0.958 | 72 |
| dano_cogollero | 1.000 | 1.000 | 1.000 | 56 |
| otro_dano | 0.969 | 0.969 | 0.969 | 97 |

Matriz de confusión de prueba (filas: verdad; columnas: predicción):

| Verdad \ Predicción | sano | dano_cogollero | otro_dano |
|---|---|---|---|
| sano | 69 | 0 | 3 |
| dano_cogollero | 0 | 56 | 0 |
| otro_dano | 3 | 0 | 94 |

## Archivos

- `historial.csv` (pérdida, exactitud y F1 macro por época), `curvas.png`, `mejor_modelo.pt`, `metricas.json`, `matriz_confusion.png`.

## Advertencias y limitaciones

- Resultado de una sola corrida con una sola partición y una semilla; la variación entre semillas no está medida.
- La exactitud depende del balance de clases del conjunto de prueba; comparar modelos con el F1 macro.
