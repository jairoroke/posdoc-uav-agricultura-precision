"""Etiquetas en formato YOLO, archivo de clases, fusión de clases e IoU.

Formato YOLO (una caja por renglón, coordenadas normalizadas a [0, 1]):

- Verdad de terreno (5 columnas): ``clase cx cy w h``
- Predicción (6 columnas): ``clase cx cy w h confianza``

La IoU en coordenadas normalizadas es igual a la IoU en píxeles, porque escalar
cada eje por separado multiplica todas las áreas por el mismo factor.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from .archivos import RutaLike

#: Tolerancia para aceptar coordenadas ligeramente fuera de [0, 1] por redondeo.
TOLERANCIA_COORD = 1e-3


class ErrorFormatoYOLO(ValueError):
    """Error de formato en un archivo de etiquetas YOLO."""


@dataclass(frozen=True)
class Caja:
    """Caja delimitadora en formato YOLO normalizado."""

    clase: int
    cx: float
    cy: float
    w: float
    h: float
    conf: Optional[float] = None

    def xyxy(self) -> Tuple[float, float, float, float]:
        """Esquinas (x1, y1, x2, y2) normalizadas."""
        return (self.cx - self.w / 2, self.cy - self.h / 2, self.cx + self.w / 2, self.cy + self.h / 2)

    @property
    def area(self) -> float:
        """Área normalizada (fracción de la imagen)."""
        return self.w * self.h

    def como_linea(self, con_confianza: bool = False) -> str:
        """Renglón YOLO con 6 decimales (y la confianza si se pide)."""
        base = f"{self.clase} {self.cx:.6f} {self.cy:.6f} {self.w:.6f} {self.h:.6f}"
        if con_confianza:
            return f"{base} {0.0 if self.conf is None else self.conf:.6f}"
        return base


def _parsear_clase(texto: str) -> int:
    valor = float(texto)
    if not math.isfinite(valor) or valor != int(valor) or valor < 0:
        raise ValueError(f"id de clase inválido: {texto!r}")
    return int(valor)


def leer_archivo_yolo(ruta: RutaLike, con_confianza: bool = False) -> List[Caja]:
    """Lee un archivo de etiquetas YOLO.

    Args:
        ruta: archivo ``.txt``. Si no existe se devuelve una lista vacía.
        con_confianza: ``False`` exige 5 columnas (verdad de terreno);
            ``True`` exige 6 columnas (predicciones con confianza).

    Raises:
        ErrorFormatoYOLO: si un renglón no tiene el número de columnas esperado,
            no es numérico o tiene ancho/alto no positivos. El mensaje indica archivo y renglón.
    """
    ruta = Path(ruta)
    if not ruta.exists():
        return []
    esperadas = 6 if con_confianza else 5
    cajas: List[Caja] = []
    with open(ruta, encoding="utf-8") as fh:
        for n, linea in enumerate(fh, start=1):
            texto = linea.strip()
            if not texto or texto.startswith("#"):
                continue
            partes = texto.split()
            if len(partes) != esperadas:
                tipo = "predicción (clase cx cy w h conf)" if con_confianza else "verdad (clase cx cy w h)"
                raise ErrorFormatoYOLO(
                    f"{ruta}:{n}: se esperaban {esperadas} columnas de {tipo} y hay {len(partes)}"
                )
            try:
                clase = _parsear_clase(partes[0])
                cx, cy, w, h = (float(x) for x in partes[1:5])
                conf = float(partes[5]) if con_confianza else None
            except ValueError as e:
                raise ErrorFormatoYOLO(f"{ruta}:{n}: valor no numérico ({e})") from e
            valores = [cx, cy, w, h] + ([conf] if conf is not None else [])
            if not all(math.isfinite(v) for v in valores):  # type: ignore[arg-type]
                raise ErrorFormatoYOLO(f"{ruta}:{n}: valor no finito")
            if w <= 0 or h <= 0:
                raise ErrorFormatoYOLO(f"{ruta}:{n}: ancho y alto deben ser positivos (w={w}, h={h})")
            cajas.append(Caja(clase, cx, cy, w, h, conf))
    return cajas


def problemas_caja(caja: Caja, n_clases: Optional[int] = None) -> List[str]:
    """Lista de problemas de una caja (clase fuera de rango o coordenadas fuera de [0, 1])."""
    problemas = []
    if n_clases is not None and not 0 <= caja.clase < n_clases:
        problemas.append(f"clase {caja.clase} fuera de rango (0..{n_clases - 1})")
    x1, y1, x2, y2 = caja.xyxy()
    if min(x1, y1) < -TOLERANCIA_COORD or max(x2, y2) > 1 + TOLERANCIA_COORD:
        problemas.append("caja fuera de la imagen (coordenadas fuera de [0, 1])")
    return problemas


def escribir_archivo_yolo(ruta: RutaLike, cajas: Sequence[Caja], con_confianza: bool = False) -> None:
    """Escribe cajas en formato YOLO (archivo vacío si no hay cajas: imagen de fondo)."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as fh:
        for c in cajas:
            fh.write(c.como_linea(con_confianza) + "\n")


def leer_directorio_yolo(directorio: RutaLike, con_confianza: bool = False) -> Dict[str, List[Caja]]:
    """Lee todos los ``.txt`` de una carpeta (no recursivo). Clave: nombre sin extensión.

    Se ignoran ``classes.txt`` y ``clases.txt`` si están en la misma carpeta.
    """
    d = Path(directorio)
    if not d.is_dir():
        raise FileNotFoundError(f"No existe la carpeta de etiquetas: {d}")
    salida: Dict[str, List[Caja]] = {}
    for ruta in sorted(d.glob("*.txt")):
        if ruta.name.lower() in ("classes.txt", "clases.txt") or ruta.name.startswith("."):
            continue
        salida[ruta.stem] = leer_archivo_yolo(ruta, con_confianza)
    return salida


def leer_clases(ruta: RutaLike) -> List[str]:
    """Lee el archivo de clases: un nombre por renglón; el número de renglón es el id (desde 0)."""
    with open(ruta, encoding="utf-8-sig") as fh:
        nombres = [linea.strip() for linea in fh if linea.strip() and not linea.strip().startswith("#")]
    if not nombres:
        raise ValueError(f"El archivo de clases está vacío: {ruta}")
    if len(set(nombres)) != len(nombres):
        raise ValueError(f"Hay nombres de clase repetidos en {ruta}")
    return nombres


@dataclass(frozen=True)
class Fusion:
    """Mapa de fusión de clases: id original -> id nuevo, y nombres de las clases nuevas."""

    mapa: Mapping[int, int]
    nombres: Tuple[str, ...]

    def aplicar(self, cajas: Sequence[Caja]) -> List[Caja]:
        """Devuelve las cajas con el id de clase ya fusionado."""
        return [replace(c, clase=self.mapa[c.clase]) for c in cajas]

    def describir(self, nombres_originales: Sequence[str]) -> List[str]:
        """Renglones legibles "a, b -> nuevo" para los reportes."""
        renglones = []
        for nuevo, nombre in enumerate(self.nombres):
            origen = [nombres_originales[k] for k, v in sorted(self.mapa.items()) if v == nuevo]
            renglones.append(f"{', '.join(origen)} -> {nuevo}: {nombre}")
        return renglones


def _nombre_comun(nombres: Sequence[str]) -> str:
    """Prefijo común por palabras (separador ``_``); si no hay, une los nombres con ``+``."""
    if len(nombres) == 1:
        return nombres[0]
    partes = [n.split("_") for n in nombres]
    comun: List[str] = []
    for tokens in zip(*partes):
        if all(t == tokens[0] for t in tokens):
            comun.append(tokens[0])
        else:
            break
    return "_".join(comun) if comun else "+".join(nombres)


def parsear_fusion(texto: str, nombres_originales: Sequence[str]) -> Fusion:
    """Interpreta la opción ``--fusionar``.

    Sintaxis: grupos separados por espacio, cada uno ``origenes:destino[=nombre]``.
    Ejemplo del proyecto: ``"0,1,2:0 3:1"`` fusiona leve, moderado y severo en
    ``dano_cogollero`` (0) y deja ``otro_dano`` como 1. Si no se da ``=nombre``, el
    nombre nuevo es el prefijo común por palabras de las clases fusionadas.

    Reglas: toda clase original debe aparecer exactamente una vez y los ids nuevos
    deben ser consecutivos desde 0.

    Raises:
        ValueError: con un mensaje que explica el problema.
    """
    n = len(nombres_originales)
    mapa: Dict[int, int] = {}
    nombres_explicitos: Dict[int, str] = {}
    grupos = texto.replace(";", " ").split()
    if not grupos:
        raise ValueError("--fusionar está vacío")
    for grupo in grupos:
        if ":" not in grupo:
            raise ValueError(f"Grupo de fusión inválido {grupo!r}: use origenes:destino, p. ej. 0,1,2:0")
        izq, der = grupo.split(":", 1)
        nombre = None
        if "=" in der:
            der, nombre = der.split("=", 1)
            nombre = nombre.strip()
            if not nombre:
                raise ValueError(f"Nombre vacío en el grupo {grupo!r}")
        try:
            destino = int(der)
            origenes = [int(x) for x in izq.split(",") if x.strip() != ""]
        except ValueError as e:
            raise ValueError(f"Grupo de fusión inválido {grupo!r}: los ids deben ser enteros") from e
        if not origenes:
            raise ValueError(f"Grupo de fusión sin clases de origen: {grupo!r}")
        for o in origenes:
            if not 0 <= o < n:
                raise ValueError(f"La clase {o} no existe (hay {n} clases: 0..{n - 1})")
            if o in mapa:
                raise ValueError(f"La clase {o} aparece más de una vez en --fusionar")
            mapa[o] = destino
        if nombre is not None:
            if destino in nombres_explicitos and nombres_explicitos[destino] != nombre:
                raise ValueError(f"El destino {destino} tiene dos nombres distintos")
            nombres_explicitos[destino] = nombre
    faltan = sorted(set(range(n)) - set(mapa))
    if faltan:
        raise ValueError(
            "Faltan clases en --fusionar: " + ", ".join(f"{k} ({nombres_originales[k]})" for k in faltan)
        )
    destinos = sorted(set(mapa.values()))
    if destinos != list(range(len(destinos))):
        raise ValueError(f"Los ids nuevos deben ser consecutivos desde 0; se recibió {destinos}")
    nombres_nuevos = []
    for d in destinos:
        if d in nombres_explicitos:
            nombres_nuevos.append(nombres_explicitos[d])
        else:
            nombres_nuevos.append(_nombre_comun([nombres_originales[k] for k in sorted(mapa) if mapa[k] == d]))
    return Fusion(mapa=dict(mapa), nombres=tuple(nombres_nuevos))


def iou(a: Caja, b: Caja) -> float:
    """Intersección sobre unión de dos cajas."""
    ax1, ay1, ax2, ay2 = a.xyxy()
    bx1, by1, bx2, by2 = b.xyxy()
    iw = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    ih = max(0.0, min(ay2, by2) - max(ay1, by1))
    inter = iw * ih
    union = a.area + b.area - inter
    return inter / union if union > 0 else 0.0


def matriz_iou(a: Sequence[Caja], b: Sequence[Caja]) -> np.ndarray:
    """Matriz de IoU de forma (len(a), len(b)), vectorizada con NumPy."""
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)), dtype=np.float64)
    A = np.array([c.xyxy() for c in a], dtype=np.float64)
    B = np.array([c.xyxy() for c in b], dtype=np.float64)
    iw = np.clip(np.minimum(A[:, None, 2], B[None, :, 2]) - np.maximum(A[:, None, 0], B[None, :, 0]), 0, None)
    ih = np.clip(np.minimum(A[:, None, 3], B[None, :, 3]) - np.maximum(A[:, None, 1], B[None, :, 1]), 0, None)
    inter = iw * ih
    area_a = (A[:, 2] - A[:, 0]) * (A[:, 3] - A[:, 1])
    area_b = (B[:, 2] - B[:, 0]) * (B[:, 3] - B[:, 1])
    union = area_a[:, None] + area_b[None, :] - inter
    with np.errstate(divide="ignore", invalid="ignore"):
        m = np.where(union > 0, inter / union, 0.0)
    return m
