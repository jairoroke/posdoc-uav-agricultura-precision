#!/usr/bin/env python3
"""Empaqueta los registros de la línea base KaraAgro ka-v0.1 (sin imágenes ni pesos).

Uso: python3 empaquetar_registros.py SALIDA.zip
"""
import sys
import zipfile
from pathlib import Path

W = Path("/home/usuario/trabajo")
KA = W / ".cache" / "karaagro"
MUESTRA = Path("/mnt/user-data/uploads/Downloads/KaraAgro_muestra_ka-v0.1")
SCRIPTS = Path("/home/usuario/karaagro/scripts")
RES = W / "results" / "ka_v0.1"

entradas = []
for p in sorted(MUESTRA.glob("*")):
    if p.suffix in (".csv", ".json", ".txt"):
        entradas.append((p, f"1_muestra/{p.name}"))
for n in ("imagenes.csv", "resumen_preparacion.json", "clases_ka.txt", "anotaciones.json"):
    entradas.append((KA / "prep" / n, f"2_preparacion/{n}"))
D = KA / "curados" / "ka-v0.1"
for n in ("curacion.csv", "criterios_curacion.md", "data.yaml", "clases.txt"):
    entradas.append((D / n, f"3_curacion_ka-v0.1/{n}"))
for p in sorted((D / "labels").rglob("*.txt")):
    entradas.append((p, f"3_curacion_ka-v0.1/labels/{p.relative_to(D / 'labels')}"))
T = KA / "teselas"
for n in ("teselas_ka-v0.1.csv", "resumen_teselas_ka-v0.1.json"):
    entradas.append((T / n, f"4_teselas/{n}"))
C = KA / "corridas"
for d in sorted(C.glob("cnn_*")):
    for n in ("metricas.json", "resumen.md", "historial.csv", "curvas.png", "matriz_confusion.png"):
        if (d / n).exists():
            entradas.append((d / n, f"5_cnn/{d.name}/{n}"))
entradas.append((C / "decision_semillas.json", "5_cnn/decision_semillas.json"))
Y = C / "yolo"
for n in ("results.csv", "args.yaml"):
    entradas.append((Y / "yolov8n_s42" / n, f"6_yolov8n/entrenamiento/{n}"))
for n in ("umbral_validacion.csv", "umbral_operacion.json"):
    entradas.append((Y / n, f"6_yolov8n/{n}"))
for n in ("metricas.json", "metricas.md"):
    entradas.append((Y / "eval_test" / n, f"6_yolov8n/eval_test/{n}"))
for p in sorted((Y / "eval_val").rglob("metricas.json")):
    entradas.append((p, f"6_yolov8n/eval_val/{p.parent.name}/metricas.json"))
for sp in ("val", "test"):
    for p in sorted((Y / f"pred_{sp}" / "labels").glob("*.txt")):
        entradas.append((p, f"6_yolov8n/pred_{sp}/{p.name}"))
for p in sorted((KA / "registros").glob("*.log")):
    entradas.append((p, f"7_registros/{p.name}"))
for p in sorted(SCRIPTS.glob("*.py")):
    entradas.append((p, f"8_guiones/{p.name}"))
for n in ("resultados_ka_v0.1.json", "requirements_corrida.txt"):
    entradas.append((RES / n, n))
LEEME = """Línea base KaraAgro ka-v0.1 (A9 y A10, Estancia Posdoctoral SECIHTI, CDA-IPN)

Registros de la primera línea base con datos públicos: KaraAgro AI Maize Dataset (Harvard Dataverse,
doi:10.7910/DVN/CXUMDS, CC0 1.0), archivos faw_05, healthy_06 y maize_streak_03. Son fotos tomadas a
mano, no desde UAV: las cifras validan el flujo de trabajo y no estiman el desempeño con imágenes de dron.
No incluye imágenes ni pesos de los modelos (por tamaño); las imágenes se obtienen de Dataverse con las
listas de 1_muestra (rutas internas y SHA-256).

1_muestra       inventario y muestra sorteada de cada archivo (semilla 42), MD5 verificado
2_preparacion   una fila por imagen (orientación EXIF y acción), anotaciones VOC leídas
3_curacion      curacion.csv, criterios y etiquetas YOLO de ka-v0.1 (partición por imagen 70/15/15)
4_teselas       lista de teselas de 224 px con su caja y recorte
5_cnn           metricas.json, historial, curvas y matriz de cada corrida de CNN
6_yolov8n       entrenamiento, predicciones (confianza 0.001), barrido de umbral en validación y prueba
7_registros     salida de consola de cada paso
8_guiones       guiones propios usados (además de plagas-uav-tools)
resultados_ka_v0.1.json   cifras usadas en el reporte A9 v1.0 y en el informe v1.6

Trabajo realizado con el apoyo de la SECIHTI: Estancia Posdoctoral para Personas Indígenas en el CDA-IPN
(solicitud 13678512), proyecto «Desarrollo de un sistema inteligente de detección de plagas mediante UAVs y
visión artificial».
"""
salida = Path(sys.argv[1])
salida.parent.mkdir(parents=True, exist_ok=True)
faltan = [str(p) for p, _ in entradas if not p.exists()]
assert not faltan, faltan
with zipfile.ZipFile(salida, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    z.writestr("LEEME.txt", LEEME)
    for p, a in entradas:
        z.write(p, f"linea_base_ka-v0.1/{a}")
print(salida, len(entradas) + 1, "archivos,", round(salida.stat().st_size / 1024), "KB")
