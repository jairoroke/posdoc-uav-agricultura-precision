#!/usr/bin/env python3
"""Genera las figuras y el video de la carpeta medios/ a partir de los datos del repositorio.

Uso (desde la raíz del repositorio):
    python scripts/generar_medios.py
Requiere: matplotlib, numpy, imageio, imageio-ffmpeg.

Todo sale de archivos que ya están en el repositorio:
  - codigo/simulacion/resultados/<corrida>/trayectoria.csv y trayectoria_resumen.json
  - codigo/simulacion/mundos/obstaculos_parcela_maiz_mazorca.json
  - resultados/linea_base_ka-v0.1/5_cnn/*/metricas.json
  - resultados/linea_base_ka-v0.1/6_yolov8n/{entrenamiento/results.csv, eval_val/conf_*/metricas.json}
El video es una animación de la trayectoria registrada en la simulación (no es una
grabación de la ventana de Gazebo).
"""
import csv
import glob
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SIM = os.path.join(RAIZ, "codigo", "simulacion")
LB = os.path.join(RAIZ, "resultados", "linea_base_ka-v0.1")
OUT_SIM = os.path.join(RAIZ, "medios", "simulacion")
OUT_RES = os.path.join(RAIZ, "medios", "resultados")

# Formato de los documentos: Arial, texto gris oscuro, azul marino y azul.
MARINO = "#1F3864"
AZUL = "#2E75B6"
AZUL_CLARO = "#9DC3E6"
GRIS = "#595959"
GRIS_CLARO = "#BFBFBF"
NARANJA = "#C55A11"
VERDE_PARCELA = "#E2EFDA"
VERDE_SURCO = "#A9D08E"
ROJO = "#C00000"

plt.rcParams.update({
    "font.family": "Arial",
    "font.size": 9,
    "axes.titlesize": 9,
    "axes.labelsize": 9,
    "legend.fontsize": 8,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "text.color": GRIS,
    "axes.labelcolor": GRIS,
    "axes.edgecolor": GRIS,
    "xtick.color": GRIS,
    "ytick.color": GRIS,
    "axes.titlecolor": MARINO,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": "#E7E6E6",
    "grid.linewidth": 0.6,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "savefig.dpi": 200,
    "savefig.bbox": "tight",
})

CORRIDAS = [
    ("lev_pid", "Levantamiento a 10 m · PID"),
    ("lev_nftsmc", "Levantamiento a 10 m · NFTSMC"),
    ("cbf_pid", "Pasadas a 1 m con filtro CBF · PID"),
]
COLOR_CORRIDA = {"lev_pid": AZUL, "lev_nftsmc": MARINO, "cbf_pid": NARANJA}


def leer_corrida(nombre):
    carpeta = os.path.join(SIM, "resultados", nombre)
    filas = list(csv.DictReader(open(os.path.join(carpeta, "trayectoria.csv"), encoding="utf-8")))
    d = {k: np.array([float(r[k]) for r in filas]) for k in
         ("t", "x", "y", "z", "x_ref", "y_ref", "z_ref", "d_min")}
    d["cbf"] = np.array([int(r["cbf_activo"]) for r in filas])
    d["fase"] = [r["fase"] for r in filas]
    d["res"] = json.load(open(os.path.join(carpeta, "trayectoria_resumen.json"), encoding="utf-8"))
    d["e_xy"] = np.hypot(d["x_ref"] - d["x"], d["y_ref"] - d["y"])
    return d


PARCELA = json.load(open(os.path.join(SIM, "mundos", "obstaculos_parcela_maiz_mazorca.json"), encoding="utf-8"))


def dibujar_parcela(ax, surcos=True):
    L = PARCELA["limites"]
    ax.add_patch(plt.Rectangle((L["xmin"], L["ymin"]), L["xmax"] - L["xmin"], L["ymax"] - L["ymin"],
                               facecolor=VERDE_PARCELA, edgecolor=VERDE_SURCO, lw=0.8, zorder=0))
    if surcos:
        x = L["xmin"]
        while x <= L["xmax"] + 1e-6:
            ax.plot([x, x], [L["ymin"], L["ymax"]], color=VERDE_SURCO, lw=0.35, zorder=0.5)
            x += PARCELA["sep_surcos"]
    for i, o in enumerate(PARCELA["obstaculos"]):
        ax.add_patch(plt.Circle((o["x"], o["y"]), o["radio"], color=ROJO, zorder=5))
        ax.add_patch(plt.Circle((o["x"], o["y"]), o["radio"] + 0.8, fill=False, ls="--", lw=0.8,
                                color=ROJO, zorder=5, label="margen de seguridad (0.8 m)" if i == 0 else None))


def fig_comparacion(corridas):
    fig, axs = plt.subplots(1, 3, figsize=(9.5, 4.6), sharey=True)
    for ax, (nombre, titulo) in zip(axs, CORRIDAS):
        d = corridas[nombre]
        dibujar_parcela(ax)
        ok = ~np.isnan(d["x_ref"])
        ax.plot(d["x_ref"][ok], d["y_ref"][ok], "--", color=GRIS, lw=0.8, label="referencia")
        ax.plot(d["x"], d["y"], color=COLOR_CORRIDA[nombre], lw=1.3, label="dron")
        ia = d["cbf"] == 1
        if ia.any():
            ax.plot(d["x"][ia], d["y"][ia], ".", color="#FFC000", ms=2.5, label="CBF activa")
        ax.plot(d["x"][0], d["y"][0], "^", color=MARINO, ms=6, label="despegue")
        r = d["res"]
        ax.set_title(f"{titulo}\nRMS xy {r['error_xy_rms_m']:.2f} m · {r['duracion_s']:.0f} s")
        ax.set_aspect("equal")
        ax.set_xlabel("x (m)")
    axs[0].set_ylabel("y (m)")
    h, l = axs[2].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=5, frameon=False, bbox_to_anchor=(0.5, -0.04))
    fig.suptitle("Trayectorias de las tres corridas sobre la parcela con mazorcas (Tarot F450, PX4 SITL)",
                 color=MARINO, fontsize=9, fontweight="bold")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(os.path.join(OUT_SIM, "trayectorias_tres_corridas.png"))
    plt.close(fig)


def fig_altura_error(corridas):
    fig, axs = plt.subplots(2, 1, figsize=(8, 5), sharex=True)
    for nombre, titulo in CORRIDAS:
        d = corridas[nombre]
        c = COLOR_CORRIDA[nombre]
        axs[0].plot(d["t"], d["z"], color=c, lw=1.1, label=titulo)
        ok = ~np.isnan(d["z_ref"])
        axs[0].plot(d["t"][ok], d["z_ref"][ok], "--", color=c, lw=0.6, alpha=0.7)
        axs[1].plot(d["t"], d["e_xy"], color=c, lw=0.9)
    axs[0].set_ylabel("altura z (m)")
    axs[0].set_title("Altura del dron (línea continua) y referencia (discontinua)")
    axs[0].legend(loc="upper right", frameon=False)
    axs[1].set_ylabel("error xy (m)")
    axs[1].set_xlabel("tiempo de simulación (s)")
    axs[1].set_title("Distancia horizontal entre el dron y la referencia")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_SIM, "altura_y_error_tres_corridas.png"))
    plt.close(fig)


def fig_indicadores(corridas):
    nombres = [n for n, _ in CORRIDAS]
    etiquetas = ["lev_pid\n(10 m)", "lev_nftsmc\n(10 m)", "cbf_pid\n(1 m)"]
    claves = [("error_xy_rms_m", "error xy RMS", AZUL), ("error_xy_max_m", "error xy máximo", MARINO),
              ("error_z_rms_m", "error z RMS", AZUL_CLARO)]
    x = np.arange(len(nombres))
    w = 0.26
    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    for k, (clave, lab, c) in enumerate(claves):
        v = [corridas[n]["res"][clave] for n in nombres]
        b = ax.bar(x + (k - 1) * w, v, w, color=c, label=lab)
        ax.bar_label(b, fmt="%.2f", fontsize=7, color=GRIS, padding=1)
    ax.set_xticks(x, etiquetas)
    ax.set_ylabel("metros")
    ax.set_title("Indicadores de seguimiento por corrida")
    ax.legend(frameon=False, loc="upper left")
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_SIM, "indicadores_corridas.png"))
    plt.close(fig)


def fig_cbf(d):
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.8), gridspec_kw=dict(width_ratios=[1, 1.4]))
    o = PARCELA["obstaculos"][1]
    ax = axs[0]
    dibujar_parcela(ax)
    ok = ~np.isnan(d["x_ref"])
    ax.plot(d["x_ref"][ok], d["y_ref"][ok], "--", color=GRIS, lw=0.9, label="referencia (cruza la planta)")
    ax.plot(d["x"], d["y"], color=NARANJA, lw=1.4, label="dron")
    ia = d["cbf"] == 1
    ax.plot(d["x"][ia], d["y"][ia], ".", color="#FFC000", ms=3, label="CBF activa")
    ax.set_xlim(o["x"] - 3, o["x"] + 3)
    ax.set_ylim(o["y"] - 3, o["y"] + 3)
    ax.set_aspect("equal")
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    ax.set_title(f"Rodeo de la planta alta de {o['altura']:.2f} m")
    ax.legend(loc="lower left", frameon=True, framealpha=0.9, fontsize=7)
    ax = axs[1]
    ax.plot(d["t"], d["d_min"], color=MARINO, lw=1, label="distancia a la planta alta más cercana")
    ax.axhline(0.8, color=ROJO, ls="--", lw=0.9, label="margen pedido (0.8 m)")
    ax.fill_between(d["t"], 0, d["d_min"].max(), where=ia, color="#FFC000", alpha=0.25, lw=0,
                    label="CBF activa")
    ax.set_ylim(0, 8)
    ax.set_xlabel("tiempo de simulación (s)")
    ax.set_ylabel("distancia (m)")
    ax.set_title(f"Distancia mínima registrada: {d['res']['distancia_min_obstaculo_m']:.2f} m")
    ax.legend(frameon=True, framealpha=0.95, edgecolor="white", loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_SIM, "filtro_cbf_detalle.png"))
    plt.close(fig)


def video(d, nombre, fps=20, dur=24, gif=True):
    """Animación de la corrida: vista en planta y altura, en tiempo de simulación acelerado."""
    import imageio.v2 as imageio
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    t = d["t"]
    n_frames = fps * dur
    tq = np.linspace(t[0], t[-1], n_frames)
    idx = np.searchsorted(t, tq).clip(0, len(t) - 1)
    vel = (t[-1] - t[0]) / dur

    fig = plt.figure(figsize=(9.6, 5.44), dpi=100)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.15, 1], height_ratios=[1, 1])
    ax = fig.add_subplot(gs[:, 0])
    az = fig.add_subplot(gs[0, 1])
    ad = fig.add_subplot(gs[1, 1])
    dibujar_parcela(ax)
    ok = ~np.isnan(d["x_ref"])
    ax.plot(d["x_ref"][ok], d["y_ref"][ok], "--", color=GRIS_CLARO, lw=0.8)
    estela, = ax.plot([], [], color=NARANJA if nombre == "cbf_pid" else AZUL, lw=1.4)
    act, = ax.plot([], [], ".", color="#FFC000", ms=3)
    dron, = ax.plot([], [], "o", color=MARINO, ms=8, mec="white", mew=1.2, zorder=10)
    pad = 2
    ax.set_xlim(min(d["x"].min(), PARCELA["limites"]["xmin"]) - pad, max(d["x"].max(), PARCELA["limites"]["xmax"]) + pad)
    ax.set_ylim(min(d["y"].min(), PARCELA["limites"]["ymin"]) - pad, max(d["y"].max(), PARCELA["limites"]["ymax"]) + pad)
    ax.set_aspect("equal")
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    txt = ax.text(0.02, 0.98, "", transform=ax.transAxes, va="top", fontsize=8, color=MARINO,
                  bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=GRIS_CLARO))
    az.plot(t, d["z"], color=GRIS_CLARO, lw=0.8)
    lz, = az.plot([], [], color=AZUL, lw=1.2)
    pz, = az.plot([], [], "o", color=MARINO, ms=4)
    az.set_ylabel("altura z (m)")
    az.set_title("Altura")
    ad.plot(t, d["e_xy"], color=GRIS_CLARO, lw=0.8)
    le, = ad.plot([], [], color=NARANJA, lw=1)
    ad.set_ylabel("error xy (m)")
    ad.set_xlabel("tiempo de simulación (s)")
    ad.set_title("Error de seguimiento horizontal")
    r = d["res"]
    fig.suptitle(f"Simulación ROS 2 + PX4 SITL + Gazebo · Tarot F450 · {r['modo']} · {r['controlador'].upper()}"
                 f" · {r['altura_m']:.0f} m", color=MARINO, fontsize=10, fontweight="bold")
    fig.text(0.5, 0.005, "Animación generada con la trayectoria registrada en la simulación "
             f"(trayectoria.csv), reproducida a {vel:.1f}x", ha="center", fontsize=7, color=GRIS)
    fig.tight_layout(rect=(0, 0.02, 1, 0.96))
    canvas = FigureCanvasAgg(fig)

    ruta_mp4 = os.path.join(OUT_SIM, f"video_simulacion_{nombre}.mp4")
    w = imageio.get_writer(ruta_mp4, fps=fps, codec="libx264", quality=8, pixelformat="yuv420p",
                           macro_block_size=8)
    cuadros_gif = []
    for k, i in enumerate(idx):
        estela.set_data(d["x"][:i + 1], d["y"][:i + 1])
        m = d["cbf"][:i + 1] == 1
        act.set_data(d["x"][:i + 1][m], d["y"][:i + 1][m])
        dron.set_data([d["x"][i]], [d["y"][i]])
        lz.set_data(t[:i + 1], d["z"][:i + 1])
        pz.set_data([t[i]], [d["z"][i]])
        le.set_data(t[:i + 1], d["e_xy"][:i + 1])
        cbf = "activa" if d["cbf"][i] else "inactiva"
        txt.set_text(f"t = {t[i]:6.1f} s   fase: {d['fase'][i]}\n"
                     f"z = {d['z'][i]:5.2f} m   CBF {cbf}")
        canvas.draw()
        img = np.asarray(canvas.buffer_rgba())[:, :, :3].copy()
        w.append_data(img)
        if gif and k % 2 == 0:
            cuadros_gif.append(img[::2, ::2])
    w.close()
    plt.close(fig)
    if gif:
        imageio.mimsave(os.path.join(OUT_SIM, f"video_simulacion_{nombre}.gif"), cuadros_gif,
                        duration=2 / fps, loop=0)
    print("video:", ruta_mp4)


def fig_cnn():
    modelos = {}
    for f in sorted(glob.glob(os.path.join(LB, "5_cnn", "*", "metricas.json"))):
        m = json.load(open(f, encoding="utf-8"))
        nombre = m["modelo"]["nombre"]
        modelos.setdefault(nombre, []).append((m["prueba"]["exactitud"], m["prueba"]["f1_macro"],
                                               m["entrenamiento"]["segundos"]))
    nombres = list(modelos)
    exa = [np.mean([v[0] for v in modelos[n]]) for n in nombres]
    f1 = [np.mean([v[1] for v in modelos[n]]) for n in nombres]
    seg = [np.mean([v[2] for v in modelos[n]]) / 60 for n in nombres]
    etq = [f"{n}\n(promedio de {len(modelos[n])} semillas)" if len(modelos[n]) > 1 else f"{n}\n(1 semilla)"
           for n in nombres]
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.4), gridspec_kw=dict(width_ratios=[1.4, 1]))
    x = np.arange(len(nombres))
    b1 = axs[0].bar(x - 0.18, exa, 0.36, color=AZUL, label="exactitud")
    b2 = axs[0].bar(x + 0.18, f1, 0.36, color=MARINO, label="F1 macro")
    axs[0].bar_label(b1, fmt="%.3f", fontsize=7, color=GRIS, padding=1)
    axs[0].bar_label(b2, fmt="%.3f", fontsize=7, color=GRIS, padding=1)
    axs[0].set_xticks(x, etq)
    axs[0].set_ylim(0.8, 1.01)
    axs[0].set_title("Clasificación de teselas en el conjunto de prueba (KaraAgro ka-v0.1)")
    axs[0].legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
    axs[0].grid(axis="x", visible=False)
    b3 = axs[1].bar(x, seg, 0.5, color=AZUL_CLARO)
    axs[1].bar_label(b3, fmt="%.1f", fontsize=7, color=GRIS, padding=1)
    axs[1].set_xticks(x, [n for n in nombres])
    axs[1].set_ylabel("minutos (CPU)")
    axs[1].set_title("Tiempo de entrenamiento por corrida")
    axs[1].grid(axis="x", visible=False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_RES, "cnn_comparacion_modelos.png"))
    plt.close(fig)


def fig_yolo():
    filas = list(csv.DictReader(open(os.path.join(LB, "6_yolov8n", "entrenamiento", "results.csv"), encoding="utf-8")))
    ep = [int(r["epoch"]) for r in filas]
    g = lambda k: [float(r[k]) for r in filas]
    conf, P, R, F = [], [], [], []
    for f in sorted(glob.glob(os.path.join(LB, "6_yolov8n", "eval_val", "conf_*", "metricas.json"))):
        m = json.load(open(f, encoding="utf-8"))
        s = m["resultados"]["resumen"]
        conf.append(m["entradas"]["conf"])
        P.append(s["precision_macro"]); R.append(s["recall_macro"]); F.append(s["f1_macro"])
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.4))
    axs[0].plot(ep, g("metrics/mAP50(B)"), color=AZUL, marker="o", ms=3, label="mAP@0.5")
    axs[0].plot(ep, g("metrics/mAP50-95(B)"), color=MARINO, marker="s", ms=3, label="mAP@[0.5:0.95]")
    axs[0].set_xlabel("época")
    axs[0].set_ylabel("validación")
    axs[0].set_title("YOLOv8n: evolución durante el entrenamiento")
    axs[0].legend(frameon=False)
    axs[1].plot(conf, P, color=AZUL, marker="o", ms=3, label="precisión macro")
    axs[1].plot(conf, R, color=MARINO, marker="s", ms=3, label="exhaustividad macro")
    axs[1].plot(conf, F, color=NARANJA, marker="^", ms=3, label="F1 macro")
    kb = int(np.argmax(F))
    axs[1].axvline(conf[kb], color=GRIS_CLARO, ls="--", lw=0.8)
    axs[1].annotate(f"mejor F1 = {F[kb]:.3f}\nconf = {conf[kb]:.2f}", (conf[kb], F[kb]),
                    xytext=(14, -30), textcoords="offset points", fontsize=7, color=GRIS)
    axs[1].set_xlabel("umbral de confianza")
    axs[1].set_title("YOLOv8n: barrido del umbral de confianza (validación)")
    axs[1].legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3)
    axs[0].legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_RES, "yolov8n_entrenamiento_y_umbral.png"))
    plt.close(fig)


def main():
    os.makedirs(OUT_SIM, exist_ok=True)
    os.makedirs(OUT_RES, exist_ok=True)
    corridas = {n: leer_corrida(n) for n, _ in CORRIDAS}
    fig_comparacion(corridas)
    fig_altura_error(corridas)
    fig_indicadores(corridas)
    fig_cbf(corridas["cbf_pid"])
    fig_cnn()
    fig_yolo()
    video(corridas["cbf_pid"], "cbf_pid", gif=True)
    video(corridas["lev_pid"], "lev_pid", gif=False)
    print("listo:", os.path.join(RAIZ, "medios"))


if __name__ == "__main__":
    main()
