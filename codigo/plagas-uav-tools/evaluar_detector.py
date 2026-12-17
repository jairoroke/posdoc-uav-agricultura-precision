#!/usr/bin/env python3
"""Métricas base de un detector de objetos en formato YOLO (actividad A9).

Entradas: carpeta de verdad de terreno (5 columnas: ``clase cx cy w h``) y carpeta de
predicciones (6 columnas: ``clase cx cy w h confianza``), con un archivo por imagen.

Por clase:

- AP@0.5 y AP@[0.5:0.95] (umbrales de IoU 0.50, 0.55, ..., 0.95) con interpolación de
  101 puntos al estilo COCO. Emparejamiento voraz por confianza descendente: cada
  predicción toma la caja verdadera libre de la MISMA clase con mayor IoU >= umbral; cada
  caja verdadera se usa a lo más una vez. Se usan todas las predicciones (sin umbral de
  confianza), por eso conviene guardar predicciones con confianza baja (p. ej. 0.001).
- Precisión, exhaustividad (recall) y F1 con IoU 0.5 y confianza >= ``--conf``.
- mAP = promedio sobre las clases con al menos una caja verdadera.

Matriz de confusión (confianza >= ``--conf``, IoU >= 0.5) con fila y columna "fondo".

Implementación propia (sin pycocotools); las cifras pueden diferir ligeramente de las
de ``yolo val`` de Ultralytics, que usa otro emparejamiento e interpolación.

Ejemplo:
    python3 evaluar_detector.py --gt datos/curados/v1.0/labels/test --pred runs/predict/labels \\
        --clases clases.txt --conf 0.25 --fusionar "0,1,2:0 3:1" --salida reportes/metricas_yolov8n
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from plagas_uav import __version__
from plagas_uav.cli import activar_espanol
from plagas_uav.archivos import aviso, escribir_json
from plagas_uav.reportes import ahora_iso, fmt, tabla_markdown
from plagas_uav.yolo import Caja, ErrorFormatoYOLO, leer_clases, leer_directorio_yolo, matriz_iou, parsear_fusion

UMBRALES_IOU = np.round(np.linspace(0.5, 0.95, 10), 2)
PUNTOS_RECALL = np.linspace(0.0, 1.0, 101)
EPS_IOU = 1e-9


def emparejar_voraz(iou: np.ndarray, umbral: float) -> np.ndarray:
    """Emparejamiento voraz estilo COCO.

    Cada predicción, en orden, toma la caja verdadera libre con mayor IoU si esa IoU es
    >= ``umbral``; cada caja verdadera se usa a lo más una vez.

    Args:
        iou: matriz (predicciones x verdaderas) con las predicciones YA ordenadas por
            confianza descendente.
        umbral: IoU mínima.

    Returns:
        Arreglo de enteros con el índice de la caja verdadera asignada a cada predicción,
        o -1 si la predicción es un falso positivo.
    """
    n_pred, n_gt = iou.shape
    asignada = np.full(n_pred, -1, dtype=np.int64)
    if n_gt == 0:
        return asignada
    usadas = np.zeros(n_gt, dtype=bool)
    for i in range(n_pred):
        candidatas = np.where(usadas, -1.0, iou[i])
        j = int(np.argmax(candidatas))
        if candidatas[j] >= umbral - EPS_IOU:
            usadas[j] = True
            asignada[i] = j
    return asignada


def ap_101(tp: Sequence[bool], confianzas: Sequence[float], n_gt: int) -> Optional[float]:
    """Precisión promedio con interpolación de 101 puntos (como COCO).

    Returns:
        AP en [0, 1]; ``None`` si la clase no tiene cajas verdaderas.
    """
    if n_gt == 0:
        return None
    if len(tp) == 0:
        return 0.0
    orden = np.argsort(-np.asarray(confianzas, dtype=np.float64), kind="mergesort")
    tp_ord = np.asarray(tp, dtype=np.float64)[orden]
    tp_acum = np.cumsum(tp_ord)
    fp_acum = np.cumsum(1.0 - tp_ord)
    recall = tp_acum / n_gt
    precision = tp_acum / np.maximum(tp_acum + fp_acum, np.spacing(1))
    for i in range(len(precision) - 1, 0, -1):  # envolvente monótona decreciente
        if precision[i] > precision[i - 1]:
            precision[i - 1] = precision[i]
    indices = np.searchsorted(recall, PUNTOS_RECALL, side="left")
    q = np.array([precision[k] if k < len(precision) else 0.0 for k in indices])
    return float(q.mean())


def _ordenar_por_confianza(cajas: Sequence[Caja]) -> List[Caja]:
    return sorted(cajas, key=lambda c: -(c.conf or 0.0))  # sorted es estable


def evaluar_clase(
    gt: Dict[str, List[Caja]], pred: Dict[str, List[Caja]], imagenes: Sequence[str], clase: int, conf: float
) -> Dict[str, Any]:
    """AP en todos los umbrales de IoU y P/R/F1 con IoU 0.5 y confianza >= ``conf`` para una clase."""
    n_gt = 0
    tps: Dict[float, List[bool]] = {float(t): [] for t in UMBRALES_IOU}
    confs: List[float] = []
    for img in imagenes:
        g = [c for c in gt.get(img, []) if c.clase == clase]
        p = _ordenar_por_confianza([c for c in pred.get(img, []) if c.clase == clase])
        n_gt += len(g)
        confs.extend(c.conf or 0.0 for c in p)
        m = matriz_iou(p, g)
        for t in UMBRALES_IOU:
            tps[float(t)].extend((emparejar_voraz(m, float(t)) >= 0).tolist())
    aps = {t: ap_101(v, confs, n_gt) for t, v in tps.items()}
    arr_conf = np.asarray(confs, dtype=np.float64)
    tp50 = np.asarray(tps[0.5], dtype=bool)
    sel = arr_conf >= conf
    tp = int(tp50[sel].sum()) if len(tp50) else 0
    fp = int(sel.sum()) - tp
    fn = n_gt - tp
    precision = tp / (tp + fp) if tp + fp > 0 else (0.0 if n_gt > 0 else None)
    recall = tp / n_gt if n_gt > 0 else None
    f1 = 2.0 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) > 0 else None
    return {
        "n_gt": n_gt,
        "n_pred": len(confs),
        "n_pred_conf": int(sel.sum()),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "ap50": aps[0.5],
        "ap50_95": None if aps[0.5] is None else float(np.mean([aps[float(t)] for t in UMBRALES_IOU])),
        "ap_por_umbral": {f"{t:.2f}": aps[float(t)] for t in UMBRALES_IOU},
    }


def matriz_confusion(
    gt: Dict[str, List[Caja]], pred: Dict[str, List[Caja]], imagenes: Sequence[str], n_clases: int, conf: float
) -> np.ndarray:
    """Matriz (n+1)x(n+1): filas = clase verdadera, columnas = clase predicha; índice n = fondo.

    Paso 1: emparejamiento voraz por confianza dentro de la misma clase (IoU >= 0.5), idéntico
    al usado para P/R/F1, así la diagonal es igual a los TP de cada clase. Paso 2: las
    predicciones y cajas verdaderas que quedaron libres se emparejan sin mirar la clase
    (confusiones de clase). Lo que queda libre va a la fila o columna "fondo".
    """
    fondo = n_clases
    m = np.zeros((n_clases + 1, n_clases + 1), dtype=np.int64)
    for img in imagenes:
        g = list(gt.get(img, []))
        p = _ordenar_por_confianza([c for c in pred.get(img, []) if (c.conf or 0.0) >= conf])
        gt_libre = np.ones(len(g), dtype=bool)
        pred_libre = np.ones(len(p), dtype=bool)
        iou = matriz_iou(p, g)
        for clase in range(n_clases):
            ip = [i for i, c in enumerate(p) if c.clase == clase]
            ig = [j for j, c in enumerate(g) if c.clase == clase]
            if not ip or not ig:
                continue
            asignada = emparejar_voraz(iou[np.ix_(ip, ig)], 0.5)
            for k, i in enumerate(ip):
                if asignada[k] >= 0:
                    pred_libre[i] = False
                    gt_libre[ig[asignada[k]]] = False
                    m[clase, clase] += 1
        for i in range(len(p)):
            if not pred_libre[i] or not gt_libre.any():
                continue
            cand = np.where(gt_libre, iou[i], -1.0)
            j = int(np.argmax(cand))
            if cand[j] >= 0.5 - EPS_IOU:
                gt_libre[j] = False
                pred_libre[i] = False
                m[g[j].clase, p[i].clase] += 1
        for j in np.where(gt_libre)[0]:
            m[g[j].clase, fondo] += 1
        for i in np.where(pred_libre)[0]:
            m[fondo, p[i].clase] += 1
    return m


def _media(valores: Sequence[Optional[float]]) -> Optional[float]:
    v = [x for x in valores if x is not None]
    return float(np.mean(v)) if v else None


def evaluar(
    gt: Dict[str, List[Caja]], pred: Dict[str, List[Caja]], nombres: Sequence[str], conf: float
) -> Dict[str, Any]:
    """Evalúa todas las clases; devuelve métricas por clase, resumen y matriz de confusión."""
    imagenes = sorted(set(gt) | set(pred))
    por_clase = []
    for c, nombre in enumerate(nombres):
        fila = evaluar_clase(gt, pred, imagenes, c, conf)
        fila.update({"clase": c, "nombre": nombre})
        por_clase.append(fila)
    evaluadas = [f for f in por_clase if f["n_gt"] > 0]
    tp = sum(f["tp"] for f in por_clase)
    fp = sum(f["fp"] for f in por_clase)
    fn = sum(f["fn"] for f in por_clase)
    resumen = {
        "clases_con_gt": len(evaluadas),
        "map50": _media([f["ap50"] for f in evaluadas]),
        "map50_95": _media([f["ap50_95"] for f in evaluadas]),
        "precision_macro": _media([f["precision"] for f in evaluadas]),
        "recall_macro": _media([f["recall"] for f in evaluadas]),
        "f1_macro": _media([f["f1"] for f in evaluadas]),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision_micro": tp / (tp + fp) if tp + fp else None,
        "recall_micro": tp / (tp + fn) if tp + fn else None,
        "f1_micro": 2.0 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None,
    }
    m = matriz_confusion(gt, pred, imagenes, len(nombres), conf)
    return {
        "por_clase": por_clase,
        "resumen": resumen,
        "matriz_confusion": {"etiquetas": list(nombres) + ["fondo"], "filas": "verdad", "columnas": "prediccion", "valores": m.tolist()},
    }


def reporte_markdown(datos: Dict[str, Any]) -> str:
    """Contenido de ``metricas.md``."""
    ent, r, img = datos["entradas"], datos["resultados"]["resumen"], datos["imagenes"]
    L: List[str] = [
        "# Métricas del detector",
        "",
        f"- Fecha: {datos['fecha']}",
        f"- Herramienta: evaluar_detector.py, versión {__version__} (implementación propia estilo COCO, sin pycocotools)",
        f"- Verdad de terreno: `{ent['gt']}`",
        f"- Predicciones: `{ent['pred']}`",
        f"- Clases evaluadas: {', '.join(f'{i}: {n}' for i, n in enumerate(ent['clases']))}",
        f"- Fusión de clases: {ent['fusion'] or 'sin fusión'}",
        f"- Umbral de confianza para P, R, F1 y matriz de confusión: {ent['conf']}",
        f"- Imágenes evaluadas: {img['total']} (con archivo de verdad: {img['con_gt']}; solo con predicciones, "
        f"tratadas como imágenes sin objetos: {img['solo_pred']})",
        "",
        "## 1. Resumen",
        "",
        tabla_markdown(
            ["Métrica", "Valor"],
            [
                ["mAP@0.5", r["map50"]],
                ["mAP@[0.5:0.95]", r["map50_95"]],
                [f"Precisión macro (IoU 0.5, conf >= {ent['conf']})", r["precision_macro"]],
                [f"Recall macro (IoU 0.5, conf >= {ent['conf']})", r["recall_macro"]],
                [f"F1 macro (IoU 0.5, conf >= {ent['conf']})", r["f1_macro"]],
                ["Precisión micro (todas las clases juntas)", r["precision_micro"]],
                ["Recall micro", r["recall_micro"]],
                ["F1 micro", r["f1_micro"]],
                ["Clases con cajas verdaderas (entran a los promedios)", r["clases_con_gt"]],
            ],
            4,
        ),
        "",
        "## 2. Por clase",
        "",
    ]
    filas = [
        [f"{f['clase']}: {f['nombre']}", f["n_gt"], f["n_pred"], f["n_pred_conf"], f["tp"], f["fp"], f["fn"],
         f["precision"], f["recall"], f["f1"], f["ap50"], f["ap50_95"]]
        for f in datos["resultados"]["por_clase"]
    ]
    L += [
        tabla_markdown(
            ["Clase", "Cajas verdaderas", "Predicciones", f"Pred. conf >= {ent['conf']}", "TP", "FP", "FN",
             "Precisión", "Recall", "F1", "AP@0.5", "AP@[0.5:0.95]"],
            filas,
            4,
        ),
        "",
        "n/d: métrica no definida (p. ej. AP y recall de una clase sin cajas verdaderas; esa clase no entra a los promedios).",
        "",
        "## 3. Matriz de confusión (IoU >= 0.5, confianza >= umbral)",
        "",
    ]
    mc = datos["resultados"]["matriz_confusion"]
    et = mc["etiquetas"]
    L += [
        tabla_markdown(["Verdad \\ Predicción"] + et, [[et[i]] + fila for i, fila in enumerate(mc["valores"])]),
        "",
        "Filas: clase verdadera; columnas: clase predicha. Fila 'fondo' = predicciones sin caja verdadera (falsos positivos); "
        "columna 'fondo' = cajas verdaderas no detectadas (falsos negativos). La diagonal coincide con los TP de la tabla 2.",
        "",
        "## 4. Método",
        "",
        "- Emparejamiento voraz por confianza descendente dentro de cada imagen y clase: cada predicción toma la caja "
        "verdadera libre de la misma clase con mayor IoU, si esa IoU es >= umbral; cada caja verdadera se usa una vez.",
        "- AP: curva precisión-recall con todas las predicciones, envolvente monótona y promedio de la precisión en 101 "
        "niveles de recall (0, 0.01, ..., 1). AP@[0.5:0.95] promedia los 10 umbrales de IoU 0.50, 0.55, ..., 0.95.",
        "- Precisión = TP/(TP+FP), recall = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN) con IoU 0.5 y confianza >= umbral.",
        "- Matriz de confusión: primero pares de la misma clase (igual que para TP), luego pares de clase distinta "
        "con IoU >= 0.5 entre lo que quedó libre.",
        "- No se limita el número de detecciones por imagen y no se usan rangos de área.",
        "",
    ]
    return "\n".join(L)


def construir_parser() -> argparse.ArgumentParser:
    """Argumentos de línea de comandos."""
    activar_espanol()
    p = argparse.ArgumentParser(
        description="Precisión, recall, F1, AP@0.5, AP@[.5:.95] por clase y matriz de confusión de un detector YOLO (actividad A9).",
        epilog="Ejemplo: python3 evaluar_detector.py --gt labels/test --pred predicciones/labels --clases clases.txt --salida metricas",
    )
    p.add_argument("--gt", required=True, help="carpeta de verdad de terreno YOLO (5 columnas)")
    p.add_argument("--pred", required=True, help="carpeta de predicciones YOLO (6 columnas: clase cx cy w h confianza)")
    p.add_argument("--clases", required=True, help="archivo de clases (un nombre por renglón)")
    p.add_argument("--conf", type=float, default=0.25, help="umbral de confianza para P, R, F1 y matriz de confusión (0.25)")
    p.add_argument("--fusionar", help='fusión de clases aplicada a verdad y predicciones, p. ej. "0,1,2:0 3:1"')
    p.add_argument("--salida", required=True, help="carpeta donde se escriben metricas.json y metricas.md")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Punto de entrada."""
    args = construir_parser().parse_args(argv)
    try:
        nombres_orig = leer_clases(args.clases)
        gt = leer_directorio_yolo(args.gt, con_confianza=False)
        pred = leer_directorio_yolo(args.pred, con_confianza=True)
        fusion = parsear_fusion(args.fusionar, nombres_orig) if args.fusionar else None
    except (OSError, ValueError, ErrorFormatoYOLO) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    n = len(nombres_orig)
    fuera = sorted({c.clase for d in (gt, pred) for cajas in d.values() for c in cajas if not 0 <= c.clase < n})
    if fuera:
        print(f"ERROR: hay ids de clase fuera de clases.txt: {fuera}", file=sys.stderr)
        return 2
    if fusion:
        gt = {k: fusion.aplicar(v) for k, v in gt.items()}
        pred = {k: fusion.aplicar(v) for k, v in pred.items()}
    nombres = list(fusion.nombres) if fusion else nombres_orig
    solo_pred = sorted(set(pred) - set(gt))
    if solo_pred:
        aviso(f"{len(solo_pred)} imagen(es) tienen predicciones pero no archivo de verdad: se tratan como imágenes sin objetos")
    if not gt:
        print("ERROR: la carpeta de verdad de terreno no tiene archivos .txt", file=sys.stderr)
        return 2
    resultados = evaluar(gt, pred, nombres, args.conf)
    datos: Dict[str, Any] = {
        "herramienta": "evaluar_detector.py",
        "version": __version__,
        "fecha": ahora_iso(),
        "entradas": {
            "gt": str(Path(args.gt).resolve()),
            "pred": str(Path(args.pred).resolve()),
            "clases_originales": nombres_orig,
            "clases": nombres,
            "fusion": "; ".join(fusion.describir(nombres_orig)) if fusion else None,
            "conf": args.conf,
            "umbrales_iou": [float(t) for t in UMBRALES_IOU],
        },
        "imagenes": {"total": len(set(gt) | set(pred)), "con_gt": len(gt), "solo_pred": len(solo_pred)},
        "resultados": resultados,
    }
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    escribir_json(salida / "metricas.json", datos)
    (salida / "metricas.md").write_text(reporte_markdown(datos), encoding="utf-8")
    r = resultados["resumen"]
    print(f"mAP@0.5 = {fmt(r['map50'], 4)}; mAP@[.5:.95] = {fmt(r['map50_95'], 4)}; F1 macro = {fmt(r['f1_macro'], 4)}. Salida: {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
