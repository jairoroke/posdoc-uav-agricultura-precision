"""Estilo común de las gráficas PNG de los reportes (matplotlib, sin pantalla).

Paleta: superficie clara, tinta neutra, rejilla fina sólida y colores de serie fijos
(serie 1 azul, serie 2 naranja; par validado para daltonismo). Las intensidades
(matrices de confusión) usan una sola rampa de azul, de claro a oscuro.
"""

from __future__ import annotations

from typing import Any, Tuple

SUPERFICIE = "#fcfcfb"
TINTA = "#0b0b0b"
TINTA_SECUNDARIA = "#52514e"
TINTA_TENUE = "#898781"
REJILLA = "#e1e0d9"
EJE = "#c3c2b7"
#: Colores de serie en orden fijo (no se reciclan).
SERIES: Tuple[str, ...] = ("#2a78d6", "#eb6834", "#1baf7a")
#: Rampa secuencial de un solo tono (azul), de claro a oscuro.
RAMPA_AZUL: Tuple[str, ...] = (
    "#cde2fb", "#b7d3f6", "#9ec5f4", "#86b6ef", "#6da7ec", "#5598e7", "#3987e5",
    "#2a78d6", "#256abf", "#1c5cab", "#184f95", "#104281", "#0d366b",
)


def pyplot() -> Any:
    """Importa ``matplotlib.pyplot`` con el backend sin pantalla ``Agg``."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.titleweight": "semibold",
            "figure.facecolor": SUPERFICIE,
            "savefig.facecolor": SUPERFICIE,
        }
    )
    return plt


def estilizar(ax: Any, rejilla_y: bool = True, rejilla_x: bool = False) -> None:
    """Aplica superficie, ejes discretos y rejilla fina sólida a un eje de matplotlib."""
    ax.set_facecolor(SUPERFICIE)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color(EJE)
        ax.spines[lado].set_linewidth(1.0)
    ax.tick_params(colors=TINTA_SECUNDARIA, labelcolor=TINTA_SECUNDARIA, length=3)
    ax.xaxis.label.set_color(TINTA_SECUNDARIA)
    ax.yaxis.label.set_color(TINTA_SECUNDARIA)
    ax.title.set_color(TINTA)
    ax.set_axisbelow(True)
    if rejilla_y:
        ax.grid(axis="y", color=REJILLA, linewidth=0.8, linestyle="-")
    if rejilla_x:
        ax.grid(axis="x", color=REJILLA, linewidth=0.8, linestyle="-")


def mapa_secuencial() -> Any:
    """Mapa de color de un solo tono (azul claro a azul oscuro) para intensidades."""
    from matplotlib.colors import LinearSegmentedColormap

    return LinearSegmentedColormap.from_list("azul_secuencial", list(RAMPA_AZUL))


def color_texto_sobre(hex_fondo: str) -> str:
    """Tinta o blanco según la luminancia del fondo (para números dentro de celdas)."""
    h = hex_fondo.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    luminancia = 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
    return "#ffffff" if luminancia < 0.35 else TINTA
