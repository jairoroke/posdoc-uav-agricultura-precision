"""Funciones auxiliares de las pruebas: escritura de imágenes (con EXIF/XMP falsos) y etiquetas YOLO."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional, Sequence, Tuple

import numpy as np
from PIL import Image
from PIL.TiffImagePlugin import IFDRational

RAIZ_REPO = Path(__file__).resolve().parents[1]


def guardar_png(ruta: Path, rgb: np.ndarray) -> Path:
    """Guarda un arreglo RGB ``uint8`` como PNG."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb).save(ruta, format="PNG")
    return ruta


def _racional(x: float, den: int = 10000) -> IFDRational:
    return IFDRational(int(round(x * den)), den)


def _dms(valor: float) -> Tuple[IFDRational, IFDRational, IFDRational]:
    valor = abs(valor)
    grados = int(valor)
    minutos_f = (valor - grados) * 60
    minutos = int(minutos_f)
    segundos = (minutos_f - minutos) * 60
    return (IFDRational(grados, 1), IFDRational(minutos, 1), _racional(segundos, 100))


def guardar_jpg_exif(
    ruta: Path,
    rgb: np.ndarray,
    fecha: Optional[str] = None,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    alt: Optional[float] = None,
    marca: str = "DJI",
    modelo: str = "FC6310",
    focal_mm: float = 8.8,
    exposicion: Tuple[int, int] = (1, 1000),
    iso: int = 100,
    xmp_alt_rel: Optional[float] = None,
    xmp_gimbal: Optional[float] = None,
) -> Path:
    """Escribe un JPEG con EXIF falso (fecha, cámara, GPS) y, opcionalmente, XMP de DJI."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    exif = Image.Exif()
    exif[0x010F] = marca
    exif[0x0110] = modelo
    sub = exif.get_ifd(0x8769)
    if fecha:
        sub[0x9003] = fecha
    sub[0x829A] = IFDRational(*exposicion)
    sub[0x920A] = _racional(focal_mm, 100)
    sub[0x8827] = iso
    if lat is not None and lon is not None:
        gps = exif.get_ifd(0x8825)
        gps[1] = "N" if lat >= 0 else "S"
        gps[2] = _dms(lat)
        gps[3] = "E" if lon >= 0 else "W"
        gps[4] = _dms(lon)
        if alt is not None:
            gps[5] = 0 if alt >= 0 else 1
            gps[6] = _racional(abs(alt), 100)
    kwargs = {"exif": exif.tobytes(), "quality": 95}
    if xmp_alt_rel is not None or xmp_gimbal is not None:
        atributos = ""
        if xmp_alt_rel is not None:
            atributos += f' drone-dji:RelativeAltitude="{xmp_alt_rel:+.2f}"'
        if xmp_gimbal is not None:
            atributos += f' drone-dji:GimbalPitchDegree="{xmp_gimbal:+.2f}"'
        xmp = (
            '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            f'<rdf:Description xmlns:drone-dji="http://www.dji.com/drone-dji/1.0/"{atributos}/>'
            "</rdf:RDF></x:xmpmeta>"
        ).encode()
        kwargs["xmp"] = xmp
    Image.fromarray(rgb).save(ruta, format="JPEG", **kwargs)
    return ruta


def fijar_mtime(ruta: Path, fecha_iso: str) -> None:
    """Fija la fecha de modificación de un archivo (hora local)."""
    ts = datetime.fromisoformat(fecha_iso).timestamp()
    os.utime(ruta, (ts, ts))


def escribir_yolo(ruta: Path, cajas: Iterable[Sequence[float]]) -> Path:
    """Escribe un archivo YOLO; cada caja es (clase, cx, cy, w, h[, conf])."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    lineas = []
    for c in cajas:
        clase, resto = int(c[0]), c[1:]
        lineas.append(" ".join([str(clase)] + [f"{v:.6f}" for v in resto]))
    ruta.write_text("\n".join(lineas) + ("\n" if lineas else ""), encoding="utf-8")
    return ruta
