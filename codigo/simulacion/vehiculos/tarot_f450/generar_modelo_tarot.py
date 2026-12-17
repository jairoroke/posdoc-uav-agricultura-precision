#!/usr/bin/env python3
"""Crea el modelo de Gazebo "tarot_f450" a partir del x500 que trae PX4.

Toma Tools/simulation/gz/models/x500_base/model.sdf y x500/model.sdf, y:
  * pone los rotores a 0.159 m por eje (marco Tarot F450, 450 mm entre ejes
    de motores opuestos) en lugar de 0.174 m del x500;
  * cambia la malla del cuerpo por piezas simples (placa central, 4 brazos,
    tren de aterrizaje y la cámara Survey3 con su soporte);
  * fija la masa en 1.60 kg (marco, Cube Orange, batería 4S y cámara) e
    inercia de una placa con esa masa;
  * conserva sensores (IMU, barómetro, NavSat) y los 4 plugins de motor.
Escribe <px4>/Tools/simulation/gz/models/tarot_f450/{model.sdf,model.config}.
"""
import argparse
import os
import re

BRAZO = 0.159          # m, posición x e y de cada rotor
MASA = 1.60            # kg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--px4", default=os.environ.get("PX4_DIR", os.path.expanduser("~/PX4-Autopilot")))
    a = ap.parse_args()
    mdir = os.path.join(a.px4, "Tools/simulation/gz/models")
    base = open(os.path.join(mdir, "x500_base/model.sdf")).read()
    top = open(os.path.join(mdir, "x500/model.sdf")).read()

    # cuerpo de base_link: quitar visuales y colisiones originales y poner piezas simples
    ini = base.index('<link name="base_link">')
    fin = base.index("</link>", ini)
    link = base[ini:fin]
    sensores = link[link.index("<sensor"):]
    ixx = MASA * (0.30 ** 2 + 0.08 ** 2) / 12
    izz = MASA * (0.30 ** 2 + 0.30 ** 2) / 12

    def vis(nombre, pose, geom, rgb):
        return (f'<visual name="{nombre}"><pose>{pose}</pose><geometry>{geom}</geometry>'
                f'<material><ambient>{rgb} 1</ambient><diffuse>{rgb} 1</diffuse></material></visual>')

    piezas = [vis("placa_central", "0 0 0.02 0 0 0", "<box><size>0.14 0.14 0.04</size></box>", "0.1 0.1 0.1"),
              vis("cube_orange", "0 0 0.055 0 0 0", "<box><size>0.094 0.044 0.03</size></box>", "0.9 0.45 0.1"),
              vis("bateria_4s", "0 0 -0.02 0 0 0", "<box><size>0.14 0.045 0.035</size></box>", "0.2 0.2 0.6"),
              vis("survey3", "0.03 0 -0.075 0 0 0", "<box><size>0.059 0.041 0.036</size></box>", "0.05 0.05 0.05"),
              vis("soporte_camara", "0.03 0 -0.045 0 0 0", "<box><size>0.08 0.06 0.01</size></box>", "0.6 0.6 0.6")]
    L = (2 * BRAZO ** 2) ** 0.5
    for i, yaw in enumerate([0.785398, 2.356194, -2.356194, -0.785398]):
        cx, cy = 0.5 * L * 0.5 ** 0.5 * (1 if i in (0, 3) else -1), 0.5 * L * 0.5 ** 0.5 * (1 if i in (0, 1) else -1)
        piezas.append(vis(f"brazo_{i}", f"{cx:.4f} {cy:.4f} 0.03 0 0 {yaw}",
                          f"<box><size>{L:.3f} 0.022 0.022</size></box>", "0.85 0.85 0.85"))
    for s in (1, -1):
        piezas.append(vis(f"patin_{'izq' if s > 0 else 'der'}", f"0 {0.09*s} -0.17 0 0 0",
                          "<box><size>0.22 0.012 0.012</size></box>", "0.1 0.1 0.1"))
        piezas.append(vis(f"pata_{'izq' if s > 0 else 'der'}", f"0 {0.07*s} -0.08 {0.25*s} 0 0",
                          "<box><size>0.012 0.012 0.18</size></box>", "0.1 0.1 0.1"))
    colision = ('<collision name="colision_cuerpo"><pose>0 0 -0.07 0 0 0</pose>'
                '<geometry><box><size>0.30 0.30 0.20</size></box></geometry></collision>')
    nuevo_link = ('<link name="base_link"><inertial><mass>%.2f</mass><inertia><ixx>%.5f</ixx><ixy>0</ixy>'
                  '<ixz>0</ixz><iyy>%.5f</iyy><iyz>0</iyz><izz>%.5f</izz></inertia></inertial>'
                  '<gravity>true</gravity><velocity_decay/>' % (MASA, ixx, ixx, izz)
                  + "".join(piezas) + colision + sensores)
    sdf = base[:ini] + nuevo_link + base[fin:]
    sdf = sdf.replace("<model name='x500_base'>", "<model name='tarot_f450'>")
    sdf = sdf.replace("<pose>0 0 .24 0 0 0</pose>", "<pose>0 0 .19 0 0 0</pose>", 1)
    # rotores: 0.174 -> 0.159 (poses de links y joints)
    sdf = re.sub(r"(-?)0\.174 (-?)0\.174", lambda m: f"{m.group(1)}{BRAZO} {m.group(2)}{BRAZO}", sdf)
    plugins = top[top.index("<plugin"):top.rindex("</model>")]
    sdf = sdf[:sdf.rindex("</model>")] + plugins + "</model>\n</sdf>\n"
    out = os.path.join(mdir, "tarot_f450")
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "model.sdf"), "w").write(sdf)
    open(os.path.join(out, "model.config"), "w").write(
        '<?xml version="1.0"?>\n<model><name>tarot_f450</name><version>1.0</version>'
        '<sdf version="1.9">model.sdf</sdf><description>Tarot F450 con Pixhawk Cube Orange y '
        'cámara MAPIR Survey3 (derivado del x500 de PX4, reconstrucción)</description></model>\n')
    print("modelo escrito en", out)


if __name__ == "__main__":
    main()
