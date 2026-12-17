"""Generadores de imágenes SINTÉTICAS para pruebas automáticas y pruebas de humo.

ADVERTENCIA: estas imágenes son texturas dibujadas por procedimiento. No representan
maíz, daño de gusano cogollero ni ninguna plaga real; cualquier métrica obtenida con
ellas solo demuestra que el código corre de principio a fin.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Sequence

import numpy as np

from .archivos import RutaLike

CLASES_TESELAS = ("sano", "dano_cogollero", "otro_dano")


def textura_aleatoria(alto: int, ancho: int, semilla: int, amplitud_fina: float = 40.0) -> np.ndarray:
    """Textura RGB ``uint8`` con estructura de baja frecuencia (distinta por semilla) y detalle fino.

    La componente de baja frecuencia hace que el hash perceptual sea distinto entre
    semillas; el ruido fino (``amplitud_fina``) da una varianza del Laplaciano alta.
    """
    import cv2

    rng = np.random.default_rng(semilla)
    base = rng.uniform(40, 215, size=(6, 6, 3)).astype(np.float32)
    grueso = cv2.resize(base, (ancho, alto), interpolation=cv2.INTER_CUBIC)
    fino = rng.normal(0.0, amplitud_fina, size=(alto, ancho, 1)).astype(np.float32)
    return np.clip(grueso + fino, 0, 255).astype(np.uint8)


def desenfocar(img: np.ndarray, sigma: float = 4.0) -> np.ndarray:
    """Desenfoque gaussiano (simula imagen movida o fuera de foco)."""
    import cv2

    return cv2.GaussianBlur(img, (0, 0), sigmaX=sigma, sigmaY=sigma)


def ajustar_brillo(img: np.ndarray, delta: int) -> np.ndarray:
    """Suma ``delta`` a todos los canales con saturación en [0, 255]."""
    return np.clip(img.astype(np.int16) + delta, 0, 255).astype(np.uint8)


def uniforme(alto: int, ancho: int, valor: int, ruido: float = 3.0, semilla: int = 0) -> np.ndarray:
    """Imagen casi uniforme de nivel ``valor`` (para simular sub o sobreexposición)."""
    rng = np.random.default_rng(semilla)
    img = valor + rng.normal(0.0, ruido, size=(alto, ancho, 3))
    return np.clip(img, 0, 255).astype(np.uint8)


def _fondo_hojas(tam: int, rng: np.random.Generator) -> np.ndarray:
    """Fondo verde con franjas diagonales (evoca hojas vistas desde arriba, sin pretender realismo)."""
    import cv2

    verde = np.array([rng.uniform(30, 60), rng.uniform(110, 160), rng.uniform(40, 70)], dtype=np.float32)
    img = np.ones((tam, tam, 3), dtype=np.float32) * verde[::-1]  # BGR
    for _ in range(int(rng.integers(3, 7))):
        p1 = tuple(int(v) for v in rng.integers(0, tam, size=2))
        p2 = tuple(int(v) for v in rng.integers(0, tam, size=2))
        tono = (verde[::-1] * rng.uniform(0.6, 0.9)).tolist()
        cv2.line(img, p1, p2, tono, thickness=int(rng.integers(2, max(3, tam // 10))))
    img += rng.normal(0.0, 6.0, size=img.shape).astype(np.float32)
    return img


def tesela_sintetica(clase: str, tam: int, rng: np.random.Generator) -> np.ndarray:
    """Dibuja una tesela sintética ``uint8`` BGR para una de las clases de ``CLASES_TESELAS``."""
    import cv2

    img = _fondo_hojas(tam, rng)
    if clase == "dano_cogollero":
        # "ventanas" claras irregulares y puntos cafés: patrón sintético arbitrario
        for _ in range(int(rng.integers(2, 5))):
            centro = tuple(int(v) for v in rng.integers(tam // 8, tam - tam // 8, size=2))
            ejes = (int(rng.integers(2, max(3, tam // 6))), int(rng.integers(2, max(3, tam // 10))))
            cv2.ellipse(img, centro, ejes, float(rng.uniform(0, 180)), 0, 360, (200, 230, 235), -1)
        for _ in range(int(rng.integers(3, 8))):
            centro = tuple(int(v) for v in rng.integers(0, tam, size=2))
            cv2.circle(img, centro, int(rng.integers(1, 3)), (30, 60, 90), -1)
    elif clase == "otro_dano":
        # moteado amarillo disperso: patrón sintético arbitrario
        for _ in range(int(rng.integers(15, 30))):
            centro = tuple(int(v) for v in rng.integers(0, tam, size=2))
            cv2.circle(img, centro, int(rng.integers(1, 3)), (40, 190, 210), -1)
    elif clase != "sano":
        raise ValueError(f"Clase sintética desconocida: {clase}")
    return np.clip(img, 0, 255).astype(np.uint8)


def generar_teselas_sinteticas(
    raiz: RutaLike,
    n_por_clase: int = 40,
    tam: int = 64,
    semilla: int = 0,
    clases: Sequence[str] = CLASES_TESELAS,
) -> Dict[str, List[Path]]:
    """Escribe ``raiz/<clase>/<clase>_<nnnn>.png`` con teselas sintéticas.

    Returns:
        Diccionario clase -> lista de rutas escritas.
    """
    import cv2

    raiz = Path(raiz)
    rng = np.random.default_rng(semilla)
    salida: Dict[str, List[Path]] = {}
    for clase in clases:
        carpeta = raiz / clase
        carpeta.mkdir(parents=True, exist_ok=True)
        rutas = []
        for i in range(n_por_clase):
            ruta = carpeta / f"{clase}_{i:04d}.png"
            cv2.imwrite(str(ruta), tesela_sintetica(clase, tam, rng))
            rutas.append(ruta)
        salida[clase] = rutas
    return salida
