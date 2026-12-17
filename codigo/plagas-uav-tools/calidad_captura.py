#!/usr/bin/env python3
"""Reporte de calidad de captura: nitidez, exposición y resolución por imagen (actividad A3).

Por imagen se mide:

- ancho y alto en píxeles;
- nitidez = varianza del Laplaciano sobre la imagen en gris redimensionada para que su
  lado mayor mida ``--lado-max`` px (el valor DEPENDE de esa escala: no compare
  valores calculados con distintos ``--lado-max``);
- brillo medio, desviación estándar (contraste) y porcentaje de píxeles <= 5 y >= 250.

Banderas (umbrales configurables):

- ``borrosa``: nitidez < ``--umbral-nitidez`` (100 por omisión: punto de partida NO calibrado);
- ``subexpuesta``: brillo medio < 50 o más de 20 % de píxeles oscuros;
- ``sobreexpuesta``: brillo medio > 205 o más de 20 % de píxeles saturados.

Salidas en ``--salida``: ``calidad.csv``, ``reporte_calidad.md`` e ``histograma_nitidez.png``.

Ejemplo:
    python3 calidad_captura.py --imagenes datos/crudos/2026/2026-11-21_P01_V01 --salida reportes/calidad_P01_V01
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from plagas_uav import EXTENSIONES_IMAGEN, __version__
from plagas_uav.cli import activar_espanol
from plagas_uav.archivos import aviso, escribir_csv, listar_imagenes
from plagas_uav.calidad import (
    UmbralesCalidad,
    banderas_calidad,
    medir_calidad,
    nombres_banderas,
    percentiles,
)
from plagas_uav.exif import leer_metadatos
from plagas_uav.reportes import ahora_iso, fmt, tabla_markdown

CAMPOS_CSV = [
    "archivo",
    "camara",
    "ancho_px",
    "alto_px",
    "lado_analisis_px",
    "nitidez_lapvar",
    "brillo_medio",
    "contraste_std",
    "pct_oscuro",
    "pct_saturado",
    "borrosa",
    "subexpuesta",
    "sobreexpuesta",
    "banderas",
    "error",
]


def analizar_imagen(ruta: Path, raiz: Path, lado_max: int, umbrales: UmbralesCalidad) -> Dict[str, Any]:
    """Mide una imagen y evalúa sus banderas. Los errores de lectura quedan en la columna ``error``."""
    fila: Dict[str, Any] = {"archivo": ruta.relative_to(raiz).as_posix()}
    try:
        fila["camara"] = leer_metadatos(ruta).camara
    except Exception:  # noqa: BLE001 - la cámara es informativa
        fila["camara"] = None
    try:
        m = medir_calidad(ruta, lado_max, umbrales)
    except Exception as e:  # noqa: BLE001 - una imagen dañada no debe detener el reporte
        fila["error"] = f"{type(e).__name__}: {e}"
        return fila
    b = banderas_calidad(m, umbrales)
    fila.update(
        {
            "ancho_px": m["ancho_px"],
            "alto_px": m["alto_px"],
            "lado_analisis_px": m["lado_analisis_px"],
            "nitidez_lapvar": round(m["nitidez_lapvar"], 2),
            "brillo_medio": round(m["brillo_medio"], 2),
            "contraste_std": round(m["contraste_std"], 2),
            "pct_oscuro": round(m["pct_oscuro"], 3),
            "pct_saturado": round(m["pct_saturado"], 3),
            "borrosa": int(b["borrosa"]),
            "subexpuesta": int(b["subexpuesta"]),
            "sobreexpuesta": int(b["sobreexpuesta"]),
            "banderas": ";".join(nombres_banderas(b)),
            "error": None,
        }
    )
    return fila


def histograma(filas: Sequence[Dict[str, Any]], umbral: float, ruta: Path) -> bool:
    """Histograma de nitidez (escala logarítmica en x) con la línea del umbral. Devuelve si se escribió."""
    valores = [f["nitidez_lapvar"] for f in filas if f.get("nitidez_lapvar") is not None]
    if len(valores) < 2:
        return False
    try:
        import numpy as np

        from plagas_uav import graficas as gr

        plt = gr.pyplot()
    except ImportError:
        return False
    positivos = [max(v, 1e-3) for v in valores]
    inferior = min(min(positivos), umbral) * 0.9
    superior = max(max(positivos), umbral) * 1.1
    bordes = np.logspace(np.log10(inferior), np.log10(superior), 30)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(positivos, bins=bordes, color=gr.SERIES[0], edgecolor=gr.SUPERFICIE, linewidth=1.2)
    ax.axvline(umbral, color=gr.TINTA_SECUNDARIA, linewidth=1.2)
    a_la_derecha = np.log10(umbral) > (np.log10(inferior) + np.log10(superior)) / 2
    ax.annotate(
        f"umbral = {umbral:g}", xy=(umbral, 1.0), xycoords=("data", "axes fraction"),
        xytext=(-4 if a_la_derecha else 4, -4), textcoords="offset points", va="top",
        ha="right" if a_la_derecha else "left", color=gr.TINTA_SECUNDARIA, fontsize=9,
    )
    ax.set_xscale("log")
    ax.set_xlabel("Varianza del Laplaciano (escala logarítmica)")
    ax.set_ylabel("Número de imágenes")
    ax.set_title(f"Distribución de nitidez (n = {len(valores)})", loc="left")
    gr.estilizar(ax)
    fig.tight_layout()
    fig.savefig(ruta, dpi=120)
    plt.close(fig)
    return True


def reporte_markdown(
    filas: Sequence[Dict[str, Any]],
    args: argparse.Namespace,
    umbrales: UmbralesCalidad,
    omitidos: Sequence[str],
    con_histograma: bool,
) -> str:
    """Contenido de ``reporte_calidad.md``."""
    ok = [f for f in filas if not f.get("error")]
    errores = [f for f in filas if f.get("error")]
    n = len(ok)
    cuenta = {b: sum(1 for f in ok if f.get(b)) for b in ("borrosa", "subexpuesta", "sobreexpuesta")}
    con_bandera = [f for f in ok if f.get("banderas")]
    nitidez = [f["nitidez_lapvar"] for f in ok]
    pct = lambda k: f"{100.0 * k / n:.1f} %" if n else "n/d"  # noqa: E731

    L: List[str] = [
        "# Reporte de calidad de captura",
        "",
        f"- Carpeta analizada: `{Path(args.imagenes).resolve()}`",
        f"- Fecha del análisis: {ahora_iso()}",
        f"- Herramienta: calidad_captura.py, versión {__version__}",
        f"- Imágenes encontradas: {len(filas)} (analizadas: {n}; con error de lectura: {len(errores)}); "
        f"archivos DNG u otros no analizables omitidos: {len(omitidos)}",
        "",
        "## 1. Parámetros",
        "",
        tabla_markdown(
            ["Parámetro", "Valor"],
            [
                ["Lado mayor para medir nitidez (--lado-max, px)", args.lado_max],
                ["Umbral de nitidez (varianza del Laplaciano)", umbrales.nitidez_min],
                ["Brillo medio mínimo / máximo (0-255)", f"{umbrales.brillo_min:g} / {umbrales.brillo_max:g}"],
                [f"% máximo de píxeles oscuros (<= {umbrales.nivel_oscuro})", umbrales.pct_oscuro_max],
                [f"% máximo de píxeles saturados (>= {umbrales.nivel_saturado})", umbrales.pct_saturado_max],
            ],
            decimales=1,
        ),
        "",
        "## 2. Resultados",
        "",
        tabla_markdown(
            ["Concepto", "Imágenes", "% de analizadas"],
            [
                ["Analizadas", n, pct(n)],
                ["Borrosas", cuenta["borrosa"], pct(cuenta["borrosa"])],
                ["Subexpuestas", cuenta["subexpuesta"], pct(cuenta["subexpuesta"])],
                ["Sobreexpuestas", cuenta["sobreexpuesta"], pct(cuenta["sobreexpuesta"])],
                ["Con al menos una bandera", len(con_bandera), pct(len(con_bandera))],
                ["Sin banderas", n - len(con_bandera), pct(n - len(con_bandera))],
            ],
        ),
        "",
        "## 3. Distribución de nitidez (varianza del Laplaciano)",
        "",
    ]
    if nitidez:
        grupos: Dict[str, List[float]] = {"Todas": nitidez}
        camaras = sorted({f.get("camara") or "sin dato de cámara" for f in ok})
        if len(camaras) > 1:
            for cam in camaras:
                grupos[cam] = [f["nitidez_lapvar"] for f in ok if (f.get("camara") or "sin dato de cámara") == cam]
        claves = ["min", "p5", "p10", "p25", "p50", "p75", "p90", "p95", "max"]
        filas_p = []
        for nombre, vals in grupos.items():
            p = percentiles(vals)
            filas_p.append([nombre, len(vals)] + [p[k] for k in claves])
        L += [tabla_markdown(["Grupo", "n", "mín", "P5", "P10", "P25", "P50", "P75", "P90", "P95", "máx"], filas_p, 1), ""]
        if con_histograma:
            L += ["Histograma: `histograma_nitidez.png` (la línea vertical marca el umbral).", ""]
        brillo = percentiles([f["brillo_medio"] for f in ok], ps=(5, 50, 95))
        L += [
            "## 4. Exposición",
            "",
            tabla_markdown(
                ["Métrica", "mín", "P5", "P50", "P95", "máx"],
                [
                    ["Brillo medio (0-255)"] + [brillo[k] for k in ("min", "p5", "p50", "p95", "max")],
                    ["% píxeles oscuros"] + [percentiles([f["pct_oscuro"] for f in ok], ps=(5, 50, 95))[k] for k in ("min", "p5", "p50", "p95", "max")],
                    ["% píxeles saturados"] + [percentiles([f["pct_saturado"] for f in ok], ps=(5, 50, 95))[k] for k in ("min", "p5", "p50", "p95", "max")],
                ],
                2,
            ),
            "",
        ]
    L += ["## 5. Imágenes con banderas", ""]
    if con_bandera:
        orden = sorted(con_bandera, key=lambda f: f["nitidez_lapvar"])
        L.append(
            tabla_markdown(
                ["Archivo", "Nitidez", "Brillo medio", "% oscuros", "% saturados", "Banderas"],
                [
                    [f["archivo"], f["nitidez_lapvar"], f["brillo_medio"], f["pct_oscuro"], f["pct_saturado"], f["banderas"]]
                    for f in orden[: args.max_listado]
                ],
                2,
            )
        )
        if len(orden) > args.max_listado:
            L.append(f"\n... y {len(orden) - args.max_listado} más (lista completa en `calidad.csv`).")
    else:
        L.append("Ninguna imagen tiene banderas con los umbrales actuales.")
    if errores:
        L += ["", "Imágenes que no se pudieron leer:", ""] + [f"- `{f['archivo']}`: {f['error']}" for f in errores]
    L += ["", "## 6. Recomendación: calibrar el umbral de nitidez por cámara", ""]
    if nitidez:
        p = percentiles(nitidez)
        L.append(
            f"En este conjunto la mediana de nitidez es {fmt(p['p50'], 1)} y el percentil 10 es {fmt(p['p10'], 1)}; "
            f"con el umbral actual ({umbrales.nitidez_min:g}) se marcaron {cuenta['borrosa']} de {n} imágenes como borrosas."
        )
    L += [
        "",
        "El umbral por omisión (100) es solo un punto de partida y NO está calibrado para este proyecto. Procedimiento sugerido:",
        "",
        "1. Separar las imágenes por cámara y altura de vuelo (la varianza del Laplaciano cambia con el GSD, el contenido de la escena y la compresión).",
        "2. Revisar visualmente unas 20 imágenes alrededor de los percentiles 5 a 25 de la tabla de la sección 3.",
        "3. Elegir como umbral el valor por debajo del cual las imágenes ya no permiten reconocer los síntomas que se van a etiquetar.",
        "4. Volver a correr este script con `--umbral-nitidez <valor>` y registrar el valor elegido en el protocolo de captura.",
        "",
        "## 7. Notas",
        "",
        f"- La nitidez se calcula con la imagen en gris redimensionada a {args.lado_max} px en su lado mayor "
        "(INTER_AREA al reducir, INTER_LINEAR al ampliar; 0 = sin redimensionar), con `cv2.Laplacian` (núcleo 3x3).",
        "- La exposición se mide sobre la imagen en gris a resolución completa (8 bits; las de 16 bits se dividen entre 257).",
        "- En `calidad.csv` las banderas valen 1 (activa) o 0.",
        "",
    ]
    return "\n".join(L)


def construir_parser() -> argparse.ArgumentParser:
    """Argumentos de línea de comandos."""
    activar_espanol()
    p = argparse.ArgumentParser(
        description="Mide nitidez y exposición de cada imagen y genera calidad.csv y reporte_calidad.md (actividad A3).",
        epilog="Ejemplo: python3 calidad_captura.py --imagenes datos/crudos/2026/2026-11-21_P01_V01 --salida reportes/calidad",
    )
    p.add_argument("--imagenes", required=True, help="carpeta con imágenes (se recorre recursivamente)")
    p.add_argument("--salida", required=True, help="carpeta donde se escriben calidad.csv, reporte_calidad.md e histograma")
    p.add_argument("--umbral-nitidez", type=float, default=100.0, help="varianza del Laplaciano mínima (100; calibrar por cámara)")
    p.add_argument("--lado-max", type=int, default=1024, help="lado mayor (px) al que se redimensiona para medir nitidez (1024; 0 = sin cambio)")
    p.add_argument("--brillo-min", type=float, default=50.0, help="brillo medio mínimo antes de marcar subexpuesta (50)")
    p.add_argument("--brillo-max", type=float, default=205.0, help="brillo medio máximo antes de marcar sobreexpuesta (205)")
    p.add_argument("--pct-oscuro-max", type=float, default=20.0, help="%% máximo de píxeles oscuros (20)")
    p.add_argument("--pct-saturado-max", type=float, default=20.0, help="%% máximo de píxeles saturados (20)")
    p.add_argument("--nivel-oscuro", type=int, default=5, help="nivel de gris considerado oscuro, <= (5)")
    p.add_argument("--nivel-saturado", type=int, default=250, help="nivel de gris considerado saturado, >= (250)")
    p.add_argument("--no-recursivo", action="store_true", help="no recorrer subcarpetas")
    p.add_argument("--max-listado", type=int, default=50, help="máximo de imágenes con bandera listadas en el reporte (50)")
    return p


def umbrales_desde_args(args: argparse.Namespace) -> UmbralesCalidad:
    """Construye los umbrales a partir de los argumentos."""
    return UmbralesCalidad(
        nitidez_min=args.umbral_nitidez,
        brillo_min=args.brillo_min,
        brillo_max=args.brillo_max,
        pct_oscuro_max=args.pct_oscuro_max,
        pct_saturado_max=args.pct_saturado_max,
        nivel_oscuro=args.nivel_oscuro,
        nivel_saturado=args.nivel_saturado,
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Punto de entrada."""
    args = construir_parser().parse_args(argv)
    raiz = Path(args.imagenes)
    if not raiz.is_dir():
        print(f"ERROR: no existe la carpeta {raiz}", file=sys.stderr)
        return 2
    umbrales = umbrales_desde_args(args)
    rutas = listar_imagenes(raiz, EXTENSIONES_IMAGEN, recursivo=not args.no_recursivo)
    omitidos = [p.name for p in listar_imagenes(raiz, (".dng",), recursivo=not args.no_recursivo)]
    if not rutas:
        print(f"ERROR: no hay imágenes analizables ({', '.join(EXTENSIONES_IMAGEN)}) en {raiz}", file=sys.stderr)
        return 2
    filas = []
    for i, ruta in enumerate(rutas, start=1):
        filas.append(analizar_imagen(ruta, raiz, args.lado_max, umbrales))
        if i % 100 == 0:
            print(f"  {i}/{len(rutas)} imágenes analizadas", file=sys.stderr)
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    escribir_csv(salida / "calidad.csv", filas, CAMPOS_CSV)
    con_hist = histograma([f for f in filas if not f.get("error")], umbrales.nitidez_min, salida / "histograma_nitidez.png")
    (salida / "reporte_calidad.md").write_text(reporte_markdown(filas, args, umbrales, omitidos, con_hist), encoding="utf-8")
    errores = sum(1 for f in filas if f.get("error"))
    if errores:
        aviso(f"{errores} imagen(es) no se pudieron leer (ver columna 'error' de calidad.csv)")
    marcadas = sum(1 for f in filas if f.get("banderas"))
    print(f"{len(filas)} imágenes analizadas, {marcadas} con banderas. Salida en {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
