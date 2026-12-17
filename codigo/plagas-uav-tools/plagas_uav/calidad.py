"""Métricas de calidad de captura: nitidez (varianza del Laplaciano) y exposición.

Nitidez: se convierte la imagen a escala de grises, se redimensiona para que su lado
mayor mida ``lado_max`` píxeles y se calcula la varianza de la respuesta del operador
Laplaciano (``cv2.Laplacian`` con apertura 1, núcleo 3x3). El valor DEPENDE DE LA
ESCALA de análisis, del contenido de la escena (suelo desnudo frente a dosel cerrado) y
de la compresión: solo es comparable entre imágenes analizadas con el mismo
``lado_max`` y conviene calibrar el umbral por cámara y altura de vuelo.

Exposición (sobre la imagen en gris a resolución completa, 8 bits): brillo medio,
desviación estándar (contraste) y porcentaje de píxeles oscuros (<= ``nivel_oscuro``)
y saturados (>= ``nivel_saturado``). Las imágenes de 16 bits se llevan a 8 bits
dividiendo entre 257 (escala completa).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from .archivos import RutaLike


@dataclass
class UmbralesCalidad:
    """Umbrales de las banderas de calidad (todos configurables desde la línea de comandos)."""

    nitidez_min: float = 100.0
    brillo_min: float = 50.0
    brillo_max: float = 205.0
    pct_oscuro_max: float = 20.0
    pct_saturado_max: float = 20.0
    nivel_oscuro: int = 5
    nivel_saturado: int = 250

    def como_dict(self) -> Dict[str, Any]:
        """Diccionario con los umbrales (para reportes y JSON)."""
        return asdict(self)


def leer_gris_8bits(ruta: RutaLike) -> np.ndarray:
    """Lee una imagen como matriz 2D ``uint8`` en escala de grises.

    Usa ``cv2.imdecode`` sobre los bytes del archivo (funciona con rutas con acentos en
    Windows) y, si OpenCV no puede decodificarla, intenta con Pillow.

    Raises:
        ValueError: si ningún decodificador puede leer el archivo.
    """
    import cv2

    datos = np.fromfile(str(ruta), dtype=np.uint8)
    img = cv2.imdecode(datos, cv2.IMREAD_UNCHANGED) if datos.size else None
    if img is None:
        try:
            from PIL import Image

            with Image.open(ruta) as im:
                img = np.asarray(im.convert("L"))
        except Exception as e:  # noqa: BLE001
            raise ValueError(f"no se pudo decodificar la imagen ({type(e).__name__})") from e
    if img.ndim == 3:
        if img.shape[2] == 4:
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY)
        elif img.shape[2] == 3:
            img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            img = img[:, :, 0]
    if img.dtype == np.uint16:
        img = (img.astype(np.float32) / 257.0).round().astype(np.uint8)
    elif img.dtype != np.uint8:
        f = img.astype(np.float64)
        rango = float(f.max() - f.min()) or 1.0
        img = ((f - f.min()) / rango * 255.0).round().astype(np.uint8)
    return img


def redimensionar_lado_mayor(gris: np.ndarray, lado_max: int) -> np.ndarray:
    """Redimensiona para que el lado mayor mida ``lado_max`` px (0 = sin redimensionar).

    Usa ``INTER_AREA`` al reducir e ``INTER_LINEAR`` al ampliar.
    """
    import cv2

    if lado_max <= 0:
        return gris
    alto, ancho = gris.shape[:2]
    mayor = max(alto, ancho)
    if mayor == lado_max:
        return gris
    escala = lado_max / float(mayor)
    nuevo = (max(1, int(round(ancho * escala))), max(1, int(round(alto * escala))))
    interp = cv2.INTER_AREA if escala < 1 else cv2.INTER_LINEAR
    return cv2.resize(gris, nuevo, interpolation=interp)


def varianza_laplaciano(gris: np.ndarray) -> float:
    """Varianza de la respuesta del Laplaciano (``cv2.CV_64F``, apertura 1)."""
    import cv2

    return float(cv2.Laplacian(gris, cv2.CV_64F).var())


def medir_calidad(
    ruta: RutaLike, lado_max: int = 1024, umbrales: Optional[UmbralesCalidad] = None
) -> Dict[str, Any]:
    """Mide nitidez y exposición de una imagen.

    Returns:
        Diccionario con ``ancho_px``, ``alto_px``, ``lado_analisis_px``, ``nitidez_lapvar``,
        ``brillo_medio``, ``contraste_std``, ``pct_oscuro`` y ``pct_saturado``.
    """
    u = umbrales or UmbralesCalidad()
    gris = leer_gris_8bits(ruta)
    alto, ancho = gris.shape[:2]
    reducida = redimensionar_lado_mayor(gris, lado_max)
    return {
        "ancho_px": int(ancho),
        "alto_px": int(alto),
        "lado_analisis_px": int(max(reducida.shape[:2])),
        "nitidez_lapvar": varianza_laplaciano(reducida),
        "brillo_medio": float(gris.mean()),
        "contraste_std": float(gris.std()),
        "pct_oscuro": float((gris <= u.nivel_oscuro).mean() * 100.0),
        "pct_saturado": float((gris >= u.nivel_saturado).mean() * 100.0),
    }


def banderas_calidad(metricas: Dict[str, Any], umbrales: UmbralesCalidad) -> Dict[str, bool]:
    """Evalúa las banderas ``borrosa``, ``subexpuesta`` y ``sobreexpuesta``.

    - borrosa: nitidez < ``nitidez_min``.
    - subexpuesta: brillo medio < ``brillo_min`` o % oscuros > ``pct_oscuro_max``.
    - sobreexpuesta: brillo medio > ``brillo_max`` o % saturados > ``pct_saturado_max``.
    """
    nit = metricas.get("nitidez_lapvar")
    bri = metricas.get("brillo_medio")
    osc = metricas.get("pct_oscuro")
    sat = metricas.get("pct_saturado")
    return {
        "borrosa": nit is not None and nit < umbrales.nitidez_min,
        "subexpuesta": (bri is not None and bri < umbrales.brillo_min)
        or (osc is not None and osc > umbrales.pct_oscuro_max),
        "sobreexpuesta": (bri is not None and bri > umbrales.brillo_max)
        or (sat is not None and sat > umbrales.pct_saturado_max),
    }


def nombres_banderas(banderas: Dict[str, bool]) -> List[str]:
    """Lista de banderas activas, en orden fijo."""
    return [b for b in ("borrosa", "subexpuesta", "sobreexpuesta") if banderas.get(b)]


def percentiles(valores: List[float], ps=(5, 10, 25, 50, 75, 90, 95)) -> Dict[str, float]:
    """Mínimo, percentiles y máximo de una lista (interpolación lineal de NumPy)."""
    if not valores:
        return {}
    arr = np.asarray(valores, dtype=np.float64)
    salida = {"min": float(arr.min())}
    for p in ps:
        salida[f"p{p}"] = float(np.percentile(arr, p))
    salida["max"] = float(arr.max())
    return salida


def es_legible_como_imagen(ruta: Path) -> bool:
    """Indica si la extensión se puede analizar (DNG y otros RAW no)."""
    return ruta.suffix.lower() in (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp")
