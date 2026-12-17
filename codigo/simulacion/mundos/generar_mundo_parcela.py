#!/usr/bin/env python3
"""Genera el mundo de Gazebo (SDF) de una parcela de maíz para PX4 SITL.

La parcela tiene 50 surcos y 2293 plantas. En la etapa "mazorca" se agregan
2739 mazorcas (una por planta y una segunda en 446 plantas). En la etapa
"cogollo" las plantas son más bajas y no tienen mazorca. Hay 3 plantas altas
que sirven de obstáculo para el filtro CBF (1.20, 1.50 y 1.35 m). Solo esas 3
tienen colisión; el resto es visual para no cargar la física.

El mundo se arma a partir de Tools/simulation/gz/worlds/default.sdf de PX4
(trae los sistemas de física, IMU, barómetro, NavSat y sensores) y se le
cambia el nombre, el origen geográfico y se le agrega la parcela.

Uso:
  python3 generar_mundo_parcela.py --etapa mazorca --px4 ~/PX4-Autopilot
Escribe:
  <px4>/Tools/simulation/gz/worlds/parcela_maiz_<etapa>.sdf
  obstaculos_parcela_maiz_<etapa>.json   (junto a este script)
"""
import argparse
import json
import math
import os
import random
import re

N_SURCOS = 50
N_PLANTAS = 2293
N_MAZORCAS = 2739
SEP_SURCOS = 0.80      # m entre surcos (eje y)
SEP_PLANTAS = 0.50     # m entre plantas en el surco (eje x)
X0 = 3.0               # m: inicio de la parcela delante del punto de despegue
# Origen geográfico: San Antonio Sabanillas, Cardonal, Hgo. (centro del vuelo piloto)
LAT, LON, ELEV = 20.5877, -99.1249, 2050.0

ETAPAS = {
    # altura de planta (m), radio de tallo, ¿mazorcas?
    "cogollo": dict(altura=0.55, radio=0.012, mazorcas=False),
    "mazorca": dict(altura=1.00, radio=0.015, mazorcas=True),
}
# (surco, planta, altura m) de las 3 plantas altas usadas como obstáculos
PLANTAS_ALTAS = [(12, 10, 1.20), (25, 23, 1.50), (38, 35, 1.35)]


def plantas_por_surco():
    base, extra = divmod(N_PLANTAS, N_SURCOS)   # 45 y 43
    return [base + 1 if i < extra else base for i in range(N_SURCOS)]


def posiciones():
    pts = []
    y0 = -SEP_SURCOS * (N_SURCOS - 1) / 2.0
    for s, n in enumerate(plantas_por_surco()):
        for k in range(n):
            pts.append((s, k, X0 + k * SEP_PLANTAS, y0 + s * SEP_SURCOS))
    return pts


def visual(nombre, pose, geom, color):
    r, g, b = color
    return (f'<visual name="{nombre}"><pose>{pose}</pose><geometry>{geom}</geometry>'
            f'<material><ambient>{r} {g} {b} 1</ambient><diffuse>{r} {g} {b} 1</diffuse></material></visual>')


def modelo_parcela(etapa, rng):
    cfg = ETAPAS[etapa]
    pts = posiciones()
    altas = {(s, k): h for s, k, h in PLANTAS_ALTAS}
    # plantas con segunda mazorca (determinista)
    dobles = set(rng.sample(range(len(pts)), N_MAZORCAS - N_PLANTAS)) if cfg["mazorcas"] else set()
    vis, n_maz = [], 0
    for i, (s, k, x, y) in enumerate(pts):
        if (s, k) in altas:
            continue
        h = cfg["altura"] * rng.uniform(0.9, 1.1)
        vis.append(visual(f"p{i}", f"{x:.3f} {y:.3f} {h/2:.3f} 0 0 0",
                          f"<cylinder><radius>{cfg['radio']}</radius><length>{h:.3f}</length></cylinder>",
                          (0.20, 0.55, 0.15)))
        vis.append(visual(f"h{i}", f"{x:.3f} {y:.3f} {h*0.85:.3f} 0 0 {rng.uniform(0, 3.14):.2f}",
                          f"<box><size>{0.35*h:.3f} {0.06:.3f} 0.005</size></box>", (0.25, 0.62, 0.18)))
        if cfg["mazorcas"]:
            for j in range(2 if i in dobles else 1):
                z = h * (0.55 + 0.12 * j)
                vis.append(visual(f"m{i}_{j}", f"{x+0.03:.3f} {y:.3f} {z:.3f} 0 0.35 0",
                                  "<cylinder><radius>0.025</radius><length>0.16</length></cylinder>",
                                  (0.85, 0.75, 0.35)))
                n_maz += 1
    obst, cols = [], []
    for s, k, h in PLANTAS_ALTAS:
        x, y = next((x, y) for ss, kk, x, y in pts if ss == s and kk == k)
        obst.append(dict(x=round(x, 3), y=round(y, 3), radio=0.15, altura=h))
        geom = f"<cylinder><radius>0.15</radius><length>{h}</length></cylinder>"
        cols.append(f'<collision name="alta_{s}_{k}"><pose>{x:.3f} {y:.3f} {h/2:.3f} 0 0 0</pose>'
                    f'<geometry>{geom}</geometry></collision>')
        vis.append(visual(f"alta_{s}_{k}", f"{x:.3f} {y:.3f} {h/2:.3f} 0 0 0", geom, (0.75, 0.15, 0.10)))
        if cfg["mazorcas"]:
            n_maz += 1  # las plantas altas conservan su mazorca en el conteo
            vis.append(visual(f"m_alta_{s}_{k}", f"{x+0.16:.3f} {y:.3f} {h*0.6:.3f} 0 0.35 0",
                              "<cylinder><radius>0.025</radius><length>0.16</length></cylinder>",
                              (0.85, 0.75, 0.35)))
    if cfg["mazorcas"]:
        # las plantas altas que cayeron en "dobles" también llevan segunda mazorca
        n_maz += sum(1 for i, (s, k, _, _) in enumerate(pts) if (s, k) in altas and i in dobles)
    suelo = visual("suelo", f"{X0 + 11:.2f} 0 0.001 0 0 0",
                   f"<box><size>{24} {SEP_SURCOS*N_SURCOS+2:.1f} 0.002</size></box>", (0.45, 0.33, 0.22))
    sdf = (f'<model name="parcela_maiz_{etapa}"><static>true</static><link name="plantas">'
           + suelo + "".join(vis) + "".join(cols) + "</link></model>")
    return sdf, obst, n_maz, len(pts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--etapa", choices=ETAPAS, default="mazorca")
    ap.add_argument("--px4", default=os.environ.get("PX4_DIR", os.path.expanduser("~/PX4-Autopilot")))
    ap.add_argument("--semilla", type=int, default=7)
    a = ap.parse_args()
    rng = random.Random(a.semilla)
    nombre = f"parcela_maiz_{a.etapa}"
    plantilla = os.path.join(a.px4, "Tools/simulation/gz/worlds/default.sdf")
    with open(plantilla) as f:
        w = f.read()
    w = w.replace('<world name="default">', f'<world name="{nombre}">')
    w = re.sub(r"<latitude_deg>[^<]*</latitude_deg>", f"<latitude_deg>{LAT}</latitude_deg>", w)
    w = re.sub(r"<longitude_deg>[^<]*</longitude_deg>", f"<longitude_deg>{LON}</longitude_deg>", w)
    w = re.sub(r"<elevation>[^<]*</elevation>", f"<elevation>{ELEV}</elevation>", w)
    modelo, obst, n_maz, n_pl = modelo_parcela(a.etapa, rng)
    w = w.replace("</world>", modelo + "\n  </world>")
    destino = os.path.join(a.px4, "Tools/simulation/gz/worlds", nombre + ".sdf")
    with open(destino, "w") as f:
        f.write(w)
    aqui = os.path.dirname(os.path.abspath(__file__))
    info = dict(mundo=nombre, surcos=N_SURCOS, plantas=n_pl, mazorcas=n_maz,
                sep_surcos=SEP_SURCOS, sep_plantas=SEP_PLANTAS,
                limites=dict(xmin=X0, xmax=X0 + (max(plantas_por_surco()) - 1) * SEP_PLANTAS,
                             ymin=-SEP_SURCOS * (N_SURCOS - 1) / 2, ymax=SEP_SURCOS * (N_SURCOS - 1) / 2),
                obstaculos=obst)
    with open(os.path.join(aqui, f"obstaculos_{nombre}.json"), "w") as f:
        json.dump(info, f, indent=2)
    print(f"{destino}: {n_pl} plantas en {N_SURCOS} surcos, {n_maz} mazorcas, 3 plantas altas")


if __name__ == "__main__":
    main()
