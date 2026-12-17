"""Lectura de metadatos de captura: EXIF (con Pillow) y XMP de DJI (en los bytes crudos).

Campos que se extraen:

- ``DateTimeOriginal`` (y ``SubSecTimeOriginal`` para desempatar el orden).
- ``Make`` y ``Model`` (cámara), ``FocalLength``, ``ExposureTime``, ``ISOSpeedRatings``.
- GPS: latitud y longitud en grados decimales (negativas al sur y al oeste) y altitud GPS en m.
- XMP de DJI, si existe: ``drone-dji:RelativeAltitude`` (altura relativa al punto de despegue, m)
  y ``drone-dji:GimbalPitchDegree`` (inclinación del gimbal; -90 = nadir).

La hora EXIF no trae zona horaria: se conserva tal como la registró la cámara.
"""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Dict, Optional

from .archivos import RutaLike

# Etiquetas EXIF (números según el estándar EXIF 2.3)
_TAG_MAKE = 0x010F
_TAG_MODEL = 0x0110
_IFD_EXIF = 0x8769
_IFD_GPS = 0x8825
_TAG_DATETIME_ORIGINAL = 0x9003
_TAG_SUBSEC_ORIGINAL = 0x9291
_TAG_EXPOSURE_TIME = 0x829A
_TAG_ISO = 0x8827
_TAG_FOCAL_LENGTH = 0x920A

#: Bytes iniciales del archivo en los que se busca el paquete XMP de DJI.
BYTES_BUSQUEDA_XMP = 1 << 20

_PATRONES_XMP = {
    "alt_relativa_m": (
        re.compile(rb'drone-dji:RelativeAltitude\s*=\s*"([+-]?\d+(?:\.\d+)?)"'),
        re.compile(rb"<drone-dji:RelativeAltitude>\s*([+-]?\d+(?:\.\d+)?)\s*</drone-dji:RelativeAltitude>"),
    ),
    "gimbal_pitch_deg": (
        re.compile(rb'drone-dji:GimbalPitchDegree\s*=\s*"([+-]?\d+(?:\.\d+)?)"'),
        re.compile(rb"<drone-dji:GimbalPitchDegree>\s*([+-]?\d+(?:\.\d+)?)\s*</drone-dji:GimbalPitchDegree>"),
    ),
}


@dataclass
class MetadatosCaptura:
    """Metadatos de una imagen. Los campos ausentes quedan en ``None``."""

    fecha_hora: Optional[datetime] = None
    subsegundos: Optional[str] = None
    marca: Optional[str] = None
    modelo: Optional[str] = None
    focal_mm: Optional[float] = None
    exposicion_s: Optional[float] = None
    iso: Optional[int] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    alt_gps_m: Optional[float] = None
    alt_relativa_m: Optional[float] = None
    gimbal_pitch_deg: Optional[float] = None
    ancho_px: Optional[int] = None
    alto_px: Optional[int] = None
    error: Optional[str] = None

    @property
    def camara(self) -> Optional[str]:
        """Cadena "Marca Modelo" sin repetir la marca si el modelo ya la incluye."""
        marca = (self.marca or "").strip()
        modelo = (self.modelo or "").strip()
        if not marca and not modelo:
            return None
        if marca and modelo.lower().startswith(marca.lower()):
            return modelo
        return f"{marca} {modelo}".strip()

    def como_dict(self) -> Dict[str, Any]:
        """Diccionario con todos los campos (la fecha en formato ISO 8601)."""
        d = asdict(self)
        d["fecha_hora"] = self.fecha_hora.isoformat() if self.fecha_hora else None
        d["camara"] = self.camara
        return d


def _texto(valor: Any) -> Optional[str]:
    if valor is None:
        return None
    if isinstance(valor, bytes):
        valor = valor.decode("utf-8", errors="ignore")
    texto = str(valor).replace("\x00", "").strip()
    return texto or None


def _flotante(valor: Any) -> Optional[float]:
    """Convierte racionales EXIF (``IFDRational`` o tuplas numerador/denominador) a ``float``."""
    if valor is None:
        return None
    try:
        if isinstance(valor, tuple) and len(valor) == 2 and all(isinstance(x, int) for x in valor):
            f = valor[0] / valor[1] if valor[1] else float("nan")
        else:
            f = float(valor)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def _entero(valor: Any) -> Optional[int]:
    if isinstance(valor, (tuple, list)):
        valor = valor[0] if valor else None
    f = _flotante(valor)
    return None if f is None else int(round(f))


def convertir_dms(valor: Any, referencia: Any) -> Optional[float]:
    """Convierte grados, minutos y segundos EXIF a grados decimales.

    Args:
        valor: tupla de tres racionales (grados, minutos, segundos).
        referencia: ``N``/``S`` para latitud o ``E``/``W`` para longitud.

    Returns:
        Grados decimales, negativos al sur o al oeste; ``None`` si el valor es inválido.
    """
    if valor is None:
        return None
    try:
        partes = [_flotante(x) for x in valor]
    except TypeError:
        return None
    if len(partes) != 3 or any(p is None for p in partes):
        return None
    grados = partes[0] + partes[1] / 60.0 + partes[2] / 3600.0  # type: ignore[operator]
    ref = (_texto(referencia) or "").upper()
    if ref in ("S", "W"):
        grados = -grados
    return grados


def convertir_fecha_exif(texto: Any) -> Optional[datetime]:
    """Convierte ``"AAAA:MM:DD HH:MM:SS"`` (formato EXIF) a ``datetime``; ``None`` si no es válida."""
    t = _texto(texto)
    if not t:
        return None
    for formato in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(t[:19], formato)
        except ValueError:
            continue
    return None


def leer_xmp_dji(ruta: RutaLike, max_bytes: int = BYTES_BUSQUEDA_XMP) -> Dict[str, Optional[float]]:
    """Busca los campos XMP de DJI (altura relativa e inclinación del gimbal) en los bytes crudos."""
    resultado: Dict[str, Optional[float]] = {"alt_relativa_m": None, "gimbal_pitch_deg": None}
    try:
        with open(ruta, "rb") as fh:
            datos = fh.read(max_bytes)
    except OSError:
        return resultado
    if b"drone-dji" not in datos:
        return resultado
    for campo, patrones in _PATRONES_XMP.items():
        for patron in patrones:
            m = patron.search(datos)
            if m:
                resultado[campo] = float(m.group(1))
                break
    return resultado


def leer_metadatos(ruta: RutaLike, leer_exif: bool = True) -> MetadatosCaptura:
    """Lee EXIF y XMP de DJI de una imagen.

    Nunca lanza excepción por metadatos dañados: el problema se describe en ``error``.

    Args:
        ruta: archivo de imagen (JPEG, TIFF, PNG).
        leer_exif: si es falso solo se buscan los campos XMP (útil para formatos sin soporte).
    """
    from PIL import Image

    meta = MetadatosCaptura()
    if leer_exif:
        try:
            with Image.open(ruta) as im:
                meta.ancho_px, meta.alto_px = int(im.size[0]), int(im.size[1])
                exif = im.getexif()
                meta.marca = _texto(exif.get(_TAG_MAKE))
                meta.modelo = _texto(exif.get(_TAG_MODEL))
                sub = exif.get_ifd(_IFD_EXIF)
                meta.fecha_hora = convertir_fecha_exif(sub.get(_TAG_DATETIME_ORIGINAL))
                meta.subsegundos = _texto(sub.get(_TAG_SUBSEC_ORIGINAL))
                meta.exposicion_s = _flotante(sub.get(_TAG_EXPOSURE_TIME))
                meta.iso = _entero(sub.get(_TAG_ISO))
                meta.focal_mm = _flotante(sub.get(_TAG_FOCAL_LENGTH))
                gps = exif.get_ifd(_IFD_GPS)
                if gps:
                    lat = convertir_dms(gps.get(2), gps.get(1))
                    lon = convertir_dms(gps.get(4), gps.get(3))
                    meta.lat = lat if lat is not None and -90.0 <= lat <= 90.0 else None
                    meta.lon = lon if lon is not None and -180.0 <= lon <= 180.0 else None
                    alt = _flotante(gps.get(6))
                    ref_alt = gps.get(5)
                    if isinstance(ref_alt, bytes):
                        ref_alt = ref_alt[0] if ref_alt else 0
                    if alt is not None and ref_alt == 1:
                        alt = -alt
                    meta.alt_gps_m = alt
        except Exception as e:  # noqa: BLE001 - los metadatos dañados no deben detener el flujo
            meta.error = f"{type(e).__name__}: {e}"
    xmp = leer_xmp_dji(ruta)
    meta.alt_relativa_m = xmp["alt_relativa_m"]
    meta.gimbal_pitch_deg = xmp["gimbal_pitch_deg"]
    return meta
