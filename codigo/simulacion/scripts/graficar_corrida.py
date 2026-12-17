#!/usr/bin/env python3
"""Grafica una corrida: vista en planta con la parcela y los obstáculos, altura y error."""
import argparse
import csv
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("carpeta")
    ap.add_argument("--parcela", required=True)
    a = ap.parse_args()
    filas = list(csv.DictReader(open(os.path.join(a.carpeta, "trayectoria.csv"))))
    par = json.load(open(a.parcela))
    res = json.load(open(os.path.join(a.carpeta, "trayectoria_resumen.json")))
    f = lambda k: [float(r[k]) for r in filas]
    t, x, y, z = f("t"), f("x"), f("y"), f("z")
    xr, yr, zr = f("x_ref"), f("y_ref"), f("z_ref")
    act = [int(r["cbf_activo"]) for r in filas]

    fig, ax = plt.subplots(1, 2, figsize=(12, 5.2), gridspec_kw=dict(width_ratios=[1.3, 1]))
    L = par["limites"]
    ax[0].add_patch(plt.Rectangle((L["xmin"], L["ymin"]), L["xmax"] - L["xmin"], L["ymax"] - L["ymin"],
                                  color="#7fbf6a", alpha=0.25, label=f"parcela ({par['plantas']} plantas)"))
    for o in par["obstaculos"]:
        ax[0].add_patch(plt.Circle((o["x"], o["y"]), o["radio"], color="#b22", zorder=5))
        ax[0].add_patch(plt.Circle((o["x"], o["y"]), o["radio"] + 0.8, fill=False, ls="--", color="#b22", zorder=5))
    ok = [i for i, r in enumerate(filas) if not math.isnan(xr[i])]
    ax[0].plot([xr[i] for i in ok], [yr[i] for i in ok], "--", color="#44546A", lw=1, label="referencia")
    ax[0].plot(x, y, color="#3366FF", lw=1.6, label="dron")
    ia = [i for i in range(len(act)) if act[i]]
    if ia:
        ax[0].plot([x[i] for i in ia], [y[i] for i in ia], ".", color="#f39c12", ms=3, label="CBF activa")
    ax[0].set_aspect("equal"); ax[0].set_xlabel("x (m)"); ax[0].set_ylabel("y (m)")
    ax[0].legend(loc="upper right", fontsize=8); ax[0].set_title(f"{res['modo']} · {res['controlador']} · {par['mundo']}")
    ax[1].plot(t, z, color="#3366FF", label="z dron")
    ax[1].plot([t[i] for i in ok], [zr[i] for i in ok], "--", color="#44546A", label="z ref")
    ax[1].set_xlabel("t (s)"); ax[1].set_ylabel("altura (m)")
    ax2 = ax[1].twinx()
    e = [math.hypot(xr[i] - x[i], yr[i] - y[i]) if i in set(ok) else float("nan") for i in range(len(t))]
    ax2.plot(t, e, color="#f39c12", lw=0.8, label="error xy"); ax2.set_ylabel("error xy (m)")
    ax[1].legend(loc="upper left", fontsize=8); ax2.legend(loc="upper right", fontsize=8)
    txt = (f"error xy RMS {res['error_xy_rms_m']} m · máx {res['error_xy_max_m']} m\n"
           f"duración {res['duracion_s']} s · ruta {res['longitud_ruta_m']} m")
    if res.get("distancia_min_obstaculo_m") is not None:
        txt += f"\ndistancia mínima a obstáculo {res['distancia_min_obstaculo_m']} m"
    ax[1].set_title(txt, fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(a.carpeta, "trayectoria.png"), dpi=130)
    print("figura:", os.path.join(a.carpeta, "trayectoria.png"))


if __name__ == "__main__":
    main()
