#!/usr/bin/env python3
"""YOLOv8n sobre ka-v0.1 (KaraAgro): entrenamiento en CPU y predicción con confianza baja.

  python3 yolo_ka.py entrenar --data data.yaml --pesos yolov8n.pt --proyecto DIR --nombre yolov8n_s42
        [--epocas 15] [--lote 16] [--imgsz 640] [--semilla 42] [--trabajadores 2]
  python3 yolo_ka.py predecir --modelo best.pt --imagenes DIR --proyecto DIR --nombre pred_test
        [--conf 0.001] [--imgsz 640]

La predicción escribe un .txt por imagen con detecciones (clase cx cy w h confianza),
que es el formato que lee evaluar_detector.py. La telemetría de Ultralytics se desactiva.
"""
import argparse
import json
import sys
import time

from ultralytics import YOLO, settings

settings.update({"sync": False})


def entrenar(a: argparse.Namespace) -> None:
    t0 = time.time()
    modelo = YOLO(a.pesos)
    modelo.train(
        data=a.data, epochs=a.epocas, batch=a.lote, imgsz=a.imgsz, seed=a.semilla, deterministic=True,
        device="cpu", workers=a.trabajadores, project=a.proyecto, name=a.nombre, exist_ok=True,
        cache="ram", plots=False, amp=False, verbose=True,
    )
    print(json.dumps({"segundos": round(time.time() - t0, 1)}))


def predecir(a: argparse.Namespace) -> None:
    t0 = time.time()
    modelo = YOLO(a.modelo)
    n = 0
    for _ in modelo.predict(
        source=a.imagenes, conf=a.conf, imgsz=a.imgsz, device="cpu", save=False, save_txt=True, save_conf=True,
        project=a.proyecto, name=a.nombre, exist_ok=True, max_det=300, verbose=False, stream=True,
    ):
        n += 1
    print(json.dumps({"imagenes": n, "segundos": round(time.time() - t0, 1)}))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    e = sub.add_parser("entrenar")
    e.add_argument("--data", required=True)
    e.add_argument("--pesos", required=True)
    e.add_argument("--proyecto", required=True)
    e.add_argument("--nombre", required=True)
    e.add_argument("--epocas", type=int, default=15)
    e.add_argument("--lote", type=int, default=16)
    e.add_argument("--imgsz", type=int, default=640)
    e.add_argument("--semilla", type=int, default=42)
    e.add_argument("--trabajadores", type=int, default=2)
    p = sub.add_parser("predecir")
    p.add_argument("--modelo", required=True)
    p.add_argument("--imagenes", required=True)
    p.add_argument("--proyecto", required=True)
    p.add_argument("--nombre", required=True)
    p.add_argument("--conf", type=float, default=0.001)
    p.add_argument("--imgsz", type=int, default=640)
    a = ap.parse_args()
    entrenar(a) if a.orden == "entrenar" else predecir(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
