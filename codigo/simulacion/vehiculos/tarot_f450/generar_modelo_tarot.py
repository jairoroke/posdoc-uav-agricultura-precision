#!/usr/bin/env python3
"""Instala en PX4 el modelo de Gazebo "tarot_f450" con las mallas del ensamble de Fusion de Jairo.

Fuente: modelo_jairo/models/tarot_f450 (model.sdf y meshes/*.stl exportados del diseño
Tarot_450_Green: brazos rojos y blancos, patas de 163 mm, caja de acrílico con la Jetson,
Cube Orange, GPS Here3 en mástil, antenas y cámara Survey3 en su base).

PX4 v1.15 espera los nombres de sensores y plugins del x500, así que el script:
  * toma x500_base/model.sdf y x500/model.sdf de PX4 como plantilla (sensores y plugins
    con los nombres que lee gz_bridge);
  * cambia el inercial, las visuales y las colisiones de base_link por las del modelo de Jairo;
  * pone los rotores en las posiciones del modelo de Jairo (0.159 m, 0.081 m de altura)
    con sus hélices;
  * usa la constante de motor del modelo de Jairo (T-Motor 2216 KV920 + hélice 1045).
Escribe <px4>/Tools/simulation/gz/models/tarot_f450/{model.sdf,model.config,meshes/}.
"""
import argparse
import os
import re
import shutil

AQUI = os.path.dirname(os.path.abspath(__file__))
FUENTE = os.path.join(AQUI, "modelo_jairo", "models", "tarot_f450")


def bloque(sdf, etiqueta, nombre):
    i = sdf.index(f'<{etiqueta} name="{nombre}">')
    j = sdf.index(f"</{etiqueta}>", i) + len(f"</{etiqueta}>")
    return sdf[i:j]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--px4", default=os.environ.get("PX4_DIR", os.path.expanduser("~/PX4-Autopilot")))
    a = ap.parse_args()
    mdir = os.path.join(a.px4, "Tools/simulation/gz/models")
    base = open(os.path.join(mdir, "x500_base/model.sdf")).read()
    top = open(os.path.join(mdir, "x500/model.sdf")).read()
    jairo = open(os.path.join(FUENTE, "model.sdf")).read()

    # base_link del modelo de Jairo: inercial, visuales y colisiones (sin sus sensores)
    jl = bloque(jairo, "link", "base_link")
    inercial = re.search(r"<inertial>.*?</inertial>", jl, re.S).group(0)
    piezas = "".join(re.findall(r"<visual name=.*?</visual>|<collision name=.*?</collision>", jl, re.S))

    ini = base.index('<link name="base_link">')
    fin = base.index("</link>", ini)
    link = base[ini:fin]
    sensores = link[link.index("<sensor"):]
    nuevo = ('<link name="base_link">' + inercial + "<gravity>true</gravity><velocity_decay/>"
             + piezas + sensores)
    sdf = base[:ini] + nuevo + base[fin:]
    sdf = sdf.replace("<model name='x500_base'>", "<model name='tarot_f450'>")
    sdf = sdf.replace("<pose>0 0 .24 0 0 0</pose>", "<pose>0 0 .135 0 0 0</pose>", 1)

    # rotores: pose, inercial y hélice del modelo de Jairo
    for i in range(4):
        jr = bloque(jairo, "link", f"rotor_{i}")
        pose = re.search(r"<pose>(.*?)</pose>", jr).group(1)
        ri = re.search(r"<inertial>.*?</inertial>", jr, re.S).group(0)
        ini = sdf.index(f'<link name="rotor_{i}">')
        fin = sdf.index("</link>", ini)
        viejo = sdf[ini:fin]
        nuevo = re.sub(r"<pose>.*?</pose>", f"<pose>{pose}</pose>", viejo, count=1)
        nuevo = re.sub(r"<inertial>.*?</inertial>", ri, nuevo, count=1, flags=re.S)
        nuevo = re.sub(r"<visual name=.*?</visual>", "", nuevo, flags=re.S)   # hélice y campana del x500
        nuevo += (f'<visual name="rotor_{i}_visual"><geometry><mesh><uri>model://tarot_f450/meshes/rotor_{i}.stl'
                  '</uri></mesh></geometry><material><ambient>0.03 0.03 0.03 1</ambient>'
                  '<diffuse>0.05 0.05 0.05 1</diffuse><specular>0.2 0.2 0.2 1</specular></material></visual>')
        nuevo = re.sub(r"<collision name=.*?</collision>", "", nuevo, flags=re.S)
        sdf = sdf.replace(viejo, nuevo)

    plugins = top[top.index("<plugin"):top.rindex("</model>")]
    plugins = re.sub(r"<motorConstant>[^<]*</motorConstant>", "<motorConstant>1.1605e-05</motorConstant>", plugins)
    sdf = sdf[:sdf.rindex("</model>")] + plugins + "</model>\n</sdf>\n"

    out = os.path.join(mdir, "tarot_f450")
    if os.path.isdir(out):
        shutil.rmtree(out)
    shutil.copytree(os.path.join(FUENTE, "meshes"), os.path.join(out, "meshes"))
    open(os.path.join(out, "model.sdf"), "w").write(sdf)
    open(os.path.join(out, "model.config"), "w").write(
        '<?xml version="1.0"?>\n<model><name>tarot_f450</name><version>1.0</version>'
        '<sdf version="1.9">model.sdf</sdf><description>Tarot F450 de Jairo (mallas del ensamble de Fusion '
        'Tarot_450_Green) con sensores y motores en el formato de PX4</description></model>\n')
    print("modelo escrito en", out)


if __name__ == "__main__":
    main()
