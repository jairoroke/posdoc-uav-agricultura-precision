"""Hashes de integridad (SHA-256) y hash perceptual (pHash) para casi-duplicados."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from .archivos import RutaLike

_TABLA_BITS = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)


def sha256_archivo(ruta: RutaLike, bloque: int = 1 << 20) -> str:
    """Calcula el SHA-256 (hexadecimal) de un archivo leyendo por bloques de ``bloque`` bytes."""
    h = hashlib.sha256()
    with open(ruta, "rb") as fh:
        for trozo in iter(lambda: fh.read(bloque), b""):
            h.update(trozo)
    return h.hexdigest()


def phash_entero(imagen: Any, tam_hash: int = 8) -> int:
    """Hash perceptual (``imagehash.phash``) de una imagen, como entero sin signo.

    Con ``tam_hash=8`` el hash tiene 64 bits. Acepta una ruta o una imagen PIL.
    """
    import imagehash
    from PIL import Image

    if isinstance(imagen, (str, Path)):
        with Image.open(imagen) as im:
            h = imagehash.phash(im, hash_size=tam_hash)
    else:
        h = imagehash.phash(imagen, hash_size=tam_hash)
    return int(str(h), 16)


def distancia_hamming(a: int, b: int) -> int:
    """Número de bits distintos entre dos hashes enteros."""
    return bin(int(a) ^ int(b)).count("1")


def distancias_hamming(h: int, otros: Sequence[int]) -> np.ndarray:
    """Distancias de Hamming entre el hash ``h`` (64 bits) y cada hash de ``otros``.

    Implementación vectorizada con NumPy; funciona con NumPy 1.x y 2.x.
    """
    if len(otros) == 0:
        return np.zeros(0, dtype=np.int64)
    arr = np.ascontiguousarray(np.asarray(otros, dtype=np.uint64))
    x = np.bitwise_xor(arr, np.uint64(h))
    if hasattr(np, "bitwise_count"):  # NumPy >= 2.0
        return np.bitwise_count(x).astype(np.int64)
    return contar_bits_tabla(x)


def contar_bits_tabla(x: np.ndarray) -> np.ndarray:
    """Cuenta los bits en 1 de cada ``uint64`` con una tabla de 256 entradas (respaldo para NumPy 1.x)."""
    x = np.ascontiguousarray(x, dtype=np.uint64)
    return _TABLA_BITS[x.view(np.uint8).reshape(-1, 8)].sum(axis=1).astype(np.int64)
