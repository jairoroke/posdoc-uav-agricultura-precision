"""Utilidades para escribir reportes en Markdown (tablas y formato de números)."""

from __future__ import annotations

import datetime as dt
from typing import Any, Iterable, List, Optional, Sequence


def fmt(valor: Any, decimales: int = 3) -> str:
    """Formatea un valor para una tabla: ``None`` -> "n/d", flotantes con ``decimales``."""
    if valor is None:
        return "n/d"
    if isinstance(valor, bool):
        return "sí" if valor else "no"
    if isinstance(valor, float):
        if valor != valor:  # NaN
            return "n/d"
        return f"{valor:.{decimales}f}"
    return str(valor)


def fmt_pct(valor: Optional[float], decimales: int = 1) -> str:
    """Formatea una proporción (0-1) como porcentaje."""
    return "n/d" if valor is None else f"{100.0 * valor:.{decimales}f} %"


def celda(valor: Any, decimales: int = 3) -> str:
    """Texto seguro para una celda Markdown (escapa ``|`` y saltos de línea)."""
    return fmt(valor, decimales).replace("|", "\\|").replace("\n", " ")


def tabla_markdown(encabezados: Sequence[str], filas: Iterable[Sequence[Any]], decimales: int = 3) -> str:
    """Construye una tabla Markdown."""
    lineas: List[str] = [
        "| " + " | ".join(celda(e) for e in encabezados) + " |",
        "|" + "|".join("---" for _ in encabezados) + "|",
    ]
    for fila in filas:
        lineas.append("| " + " | ".join(celda(v, decimales) for v in fila) + " |")
    return "\n".join(lineas)


def ahora_iso() -> str:
    """Fecha y hora local actual en ISO 8601 (segundos)."""
    return dt.datetime.now().isoformat(timespec="seconds")


def hoy_compacto() -> str:
    """Fecha local actual como AAAAMMDD."""
    return dt.date.today().strftime("%Y%m%d")
