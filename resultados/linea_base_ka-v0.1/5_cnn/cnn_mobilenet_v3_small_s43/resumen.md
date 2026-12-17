**Línea base con KaraAgro ka-v0.1 (fotos tomadas a mano, no de dron); pesos ImageNet de timm leídos de archivo local**

# Resumen del entrenamiento CNN base (MobileNetV3-Small)

- Fecha: 2026-12-09T17:07:44; herramienta: entrenar_cnn_base.py, versión 0.1.0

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
| Modelo | MobileNetV3-Small (1 520 931 parámetros) |
| Pesos iniciales | ImageNet (timm, mobilenetv3_small_100_lamb-266a294c.pth) |
| Tamaño de entrada | 224×224 px |
| Dispositivo | cpu |
| Épocas (solicitadas / ejecutadas) | 15 / 9 |
| Mejor época (F1 macro de validación) | 4 (F1 macro val = 0.875) |
| Detención temprana | sí (paciencia 5) |
| Lote / tasa de aprendizaje / decaimiento de pesos | 32 / 0.001 / 0.01 |
| Optimizador y calendario | AdamW con calendario coseno |
| Pérdida | entropía cruzada ponderada por clase (w_c = N / (K·n_c)): sano=0.928, dano_cogollero=0.907, otro_dano=1.220 |
| Aumentos | volteo horizontal y vertical, rotación de 90°, variación leve de color |
| Semilla | 43 |
| Tiempo de entrenamiento | 223.4 s |

## Métricas de prueba (modelo de la mejor época)

- Exactitud: 0.858
- F1 macro: 0.845

| Clase | Precisión | Recall | F1 | Soporte |
|---|---|---|---|---|
| sano | 0.868 | 0.819 | 0.843 | 72 |
| dano_cogollero | 0.772 | 0.786 | 0.779 | 56 |
| otro_dano | 0.900 | 0.928 | 0.914 | 97 |

Matriz de confusión de prueba (filas: verdad; columnas: predicción):

| Verdad \ Predicción | sano | dano_cogollero | otro_dano |
|---|---|---|---|
| sano | 59 | 9 | 4 |
| dano_cogollero | 6 | 44 | 6 |
| otro_dano | 3 | 4 | 90 |

## Archivos

- `historial.csv` (pérdida, exactitud y F1 macro por época), `curvas.png`, `mejor_modelo.pt`, `metricas.json`, `matriz_confusion.png`.

## Advertencias y limitaciones

- Resultado de una sola corrida con una sola partición y una semilla; la variación entre semillas no está medida.
- La exactitud depende del balance de clases del conjunto de prueba; comparar modelos con el F1 macro.
