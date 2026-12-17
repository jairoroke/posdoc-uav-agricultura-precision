#!/usr/bin/env python3
"""Prepara la grabación: agrega cámaras al mundo y al modelo del dron.

* Mundo <mundo>_video.sdf: copia del mundo con cielo azul y una cámara fija
  que ve toda la parcela.
* Modelo tarot_f450: se le agrega (con respaldo model.sdf.orig) una cámara de
  persecución detrás y arriba del dron. --restaurar deja el modelo como estaba.
Las imágenes se guardan en <salida>/general y <salida>/persecucion.
"""
import argparse
import os
import re
import shutil

CAM = ('<sensor name="{n}" type="camera"><always_on>1</always_on><update_rate>{hz}</update_rate>'
       '<pose>{pose}</pose><camera><horizontal_fov>{fov}</horizontal_fov><image><width>960</width>'
       '<height>540</height></image><clip><near>0.1</near><far>400</far></clip>'
       '<save enabled="true"><path>{path}</path></save></camera></sensor>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--px4", default=os.environ.get("PX4_DIR", os.path.expanduser("~/PX4-Autopilot")))
    ap.add_argument("--mundo", default="parcela_maiz_mazorca")
    ap.add_argument("--salida", default="frames")
    ap.add_argument("--hz", type=float, default=5.0)
    ap.add_argument("--restaurar", action="store_true")
    a = ap.parse_args()
    gz = os.path.join(a.px4, "Tools/simulation/gz")
    modelo = os.path.join(gz, "models/tarot_f450/model.sdf")
    if a.restaurar:
        if os.path.exists(modelo + ".orig"):
            shutil.move(modelo + ".orig", modelo)
        return
    sal = os.path.abspath(a.salida)
    for d in ("general", "persecucion"):
        os.makedirs(os.path.join(sal, d), exist_ok=True)
    w = open(os.path.join(gz, "worlds", a.mundo + ".sdf")).read()
    nombre = a.mundo + "_video"
    w = w.replace(f'<world name="{a.mundo}">', f'<world name="{nombre}">')
    escena = '<scene><ambient>0.5 0.5 0.5 1</ambient><background>0.55 0.72 0.9 1</background><grid>false</grid></scene>'
    general = ('<model name="camara_general"><static>true</static><pose>-14 -30 18 0 0.45 0.95</pose>'
               '<link name="l">' + CAM.format(n="general", hz=a.hz, pose="0 0 0 0 0 0", fov=1.05,
                                              path=os.path.join(sal, "general")) + '</link></model>')
    if "<scene>" not in w:
        w = w.replace(f'<world name="{nombre}">', f'<world name="{nombre}">' + escena, 1)
    else:   # cielo azul en lugar del gris del mundo de PX4
        w = re.sub(r"(<scene>.*?)<background>[^<]*</background>", r"\1<background>0.55 0.72 0.9 1</background>",
                   w, count=1, flags=re.S)
    # suelo alrededor de la parcela en tono de pasto seco (solo para el video)
    i = w.find('<model name="ground_plane">')
    if i >= 0:
        j = w.find("</model>", i)
        g = w[i:j].replace("<size>100 100</size>", "<size>400 400</size>")
        g = re.sub(r"<ambient>[^<]*</ambient>", "<ambient>0.55 0.6 0.38 1</ambient>", g)
        g = re.sub(r"<diffuse>[^<]*</diffuse>", "<diffuse>0.55 0.6 0.38 1</diffuse>", g)
        g = re.sub(r"<specular>[^<]*</specular>", "<specular>0.1 0.1 0.1 1</specular>", g)
        w = w[:i] + g + w[j:]
    w = w.replace("</world>", general + "</world>")
    open(os.path.join(gz, "worlds", nombre + ".sdf"), "w").write(w)
    if not os.path.exists(modelo + ".orig"):
        shutil.copy(modelo, modelo + ".orig")
    m = open(modelo + ".orig").read()
    cam = CAM.format(n="persecucion", hz=a.hz, pose="-3.2 -2.2 1.8 0 0.42 0.6", fov=1.2,
                     path=os.path.join(sal, "persecucion"))
    i = m.index("</link>")          # primer link = base_link
    open(modelo, "w").write(m[:i] + cam + m[i:])
    print("mundo:", nombre)


if __name__ == "__main__":
    main()
