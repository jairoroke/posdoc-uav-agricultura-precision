#!/usr/bin/env python3
"""Une las imágenes de las dos cámaras en un video MP4 con títulos.

Arriba: cámara que sigue al dron (izquierda) y cámara general (derecha).
Abajo: barra con el modo, el controlador y el tiempo de simulación.
Necesita Pillow y ffmpeg.
"""
import argparse
import glob
import os
import re
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont


def cuadros(carpeta):
    fs = glob.glob(os.path.join(carpeta, "*.png"))
    return sorted(fs, key=lambda f: int(re.findall(r"_(\d+)\.png$", f)[0]))


def fuente(t):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, t)
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("frames")
    ap.add_argument("salida")
    ap.add_argument("--titulo", default="Levantamiento en serpentín · PX4 SITL + Gazebo + ROS 2")
    ap.add_argument("--hz", type=float, default=5.0, help="cuadros por segundo de simulación")
    ap.add_argument("--fps", type=int, default=15, help="cuadros por segundo del video")
    ap.add_argument("--inicio", type=float, default=0.0, help="s de simulación a saltar al inicio")
    a = ap.parse_args()
    A, B = cuadros(os.path.join(a.frames, "persecucion")), cuadros(os.path.join(a.frames, "general"))
    n = min(len(A), len(B))
    k0 = int(a.inicio * a.hz)
    f1, f2 = fuente(26), fuente(20)
    with tempfile.TemporaryDirectory() as tmp:
        for j, k in enumerate(range(k0, n)):
            im = Image.new("RGB", (1280, 420), (18, 24, 38))
            im.paste(Image.open(A[k]).convert("RGB").resize((640, 360)), (0, 0))
            im.paste(Image.open(B[k]).convert("RGB").resize((640, 360)), (640, 0))
            d = ImageDraw.Draw(im)
            d.text((12, 8), "cámara de persecución", font=f2, fill=(255, 255, 255))
            d.text((652, 8), "vista general de la parcela", font=f2, fill=(255, 255, 255))
            d.text((14, 374), a.titulo, font=f1, fill=(230, 236, 245))
            t = f"t = {k / a.hz:5.1f} s  ·  x{a.fps / a.hz:.0f}"
            d.text((1270 - d.textlength(t, font=f2), 380), t, font=f2, fill=(160, 190, 255))
            im.save(os.path.join(tmp, f"c{j:05d}.png"))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(a.fps), "-i",
                        os.path.join(tmp, "c%05d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-crf", "30", "-preset", "slow", "-movflags", "+faststart", a.salida], check=True)
    print(a.salida, n - k0, "cuadros")


if __name__ == "__main__":
    main()
