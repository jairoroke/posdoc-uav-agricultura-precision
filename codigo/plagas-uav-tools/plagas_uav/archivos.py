"""Utilidades de archivos: listado de imágenes y lectura/escritura de CSV y JSON."""

from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Union

from . import EXTENSIONES_IMAGEN

RutaLike = Union[str, "os.PathLike[str]"]


def listar_imagenes(
    directorio: RutaLike,
    extensiones: Sequence[str] = EXTENSIONES_IMAGEN,
    recursivo: bool = True,
) -> List[Path]:
    """Lista las imágenes de ``directorio`` ordenadas por ruta.

    Se ignoran archivos ocultos (que empiezan con ``.``), por ejemplo los
    ``._DJI_0001.JPG`` que macOS deja en las tarjetas SD.

    Args:
        directorio: carpeta a recorrer.
        extensiones: extensiones aceptadas (sin distinguir mayúsculas).
        recursivo: si es verdadero, también recorre subcarpetas.

    Returns:
        Lista de rutas ordenada alfabéticamente por ruta relativa.
    """
    raiz = Path(directorio)
    if not raiz.is_dir():
        raise FileNotFoundError(f"No existe la carpeta: {raiz}")
    exts = {e.lower() for e in extensiones}
    patron = "**/*" if recursivo else "*"
    rutas = [
        p
        for p in raiz.glob(patron)
        if p.is_file()
        and p.suffix.lower() in exts
        and not p.name.startswith(".")
        and not any(parte.startswith(".") for parte in p.relative_to(raiz).parts[:-1])
    ]
    return sorted(rutas, key=lambda p: p.relative_to(raiz).as_posix())


def escribir_csv(ruta: RutaLike, filas: Iterable[Mapping[str, Any]], campos: Sequence[str]) -> None:
    """Escribe ``filas`` en un CSV UTF-8 con las columnas ``campos`` (en ese orden).

    Los valores ``None`` se escriben como celda vacía; los flotantes se escriben tal cual.
    """
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", newline="", encoding="utf-8") as fh:
        escritor = csv.DictWriter(fh, fieldnames=list(campos), extrasaction="ignore")
        escritor.writeheader()
        for fila in filas:
            escritor.writerow({k: ("" if v is None else v) for k, v in fila.items()})


def leer_csv(ruta: RutaLike) -> List[Dict[str, str]]:
    """Lee un CSV UTF-8 (acepta BOM) y devuelve una lista de diccionarios."""
    with open(ruta, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def escribir_json(ruta: RutaLike, datos: Any) -> None:
    """Escribe ``datos`` como JSON UTF-8 legible (indentado, sin escapar acentos)."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, indent=2, default=str)
        fh.write("\n")


def leer_json(ruta: RutaLike) -> Any:
    """Lee un archivo JSON UTF-8."""
    with open(ruta, encoding="utf-8") as fh:
        return json.load(fh)


def a_flotante(valor: Optional[str]) -> Optional[float]:
    """Convierte una celda de CSV a ``float``; devuelve ``None`` si está vacía o no es numérica."""
    if valor is None:
        return None
    texto = str(valor).strip()
    if texto == "":
        return None
    try:
        return float(texto)
    except ValueError:
        return None


def aviso(mensaje: str) -> None:
    """Imprime una advertencia en la salida de error estándar."""
    print(f"AVISO: {mensaje}", file=sys.stderr)


def aviso_fuerte(mensaje: str) -> None:
    """Imprime una advertencia muy visible (recuadro) en la salida de error estándar."""
    linea = "=" * 78
    print(f"\n{linea}\nADVERTENCIA IMPORTANTE: {mensaje}\n{linea}\n", file=sys.stderr)
