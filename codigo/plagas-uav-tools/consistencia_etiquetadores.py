#!/usr/bin/env python3
"""Consistencia entre dos etiquetadores sobre las mismas imágenes (actividad A7).

Compara dos carpetas de etiquetas YOLO (5 columnas) imagen por imagen:

- Emparejamiento uno a uno SIN considerar la clase, con el algoritmo húngaro
  (``scipy.optimize.linear_sum_assignment``): se maximiza primero el número de pares
  con IoU >= ``--iou`` y, entre soluciones con el mismo número, la IoU total.
- Acuerdo de localización: F1 = 2·pares / (cajas A + cajas B) e IoU media de los pares.
- Acuerdo de clase sobre los pares: porcentaje de coincidencia y kappa de Cohen.
- Severidad (clases ordinales leve < moderado < severo, ids 0, 1 y 2 por omisión):
  kappa ponderado lineal y cuadrático usando solo pares en que ambas clases son de severidad.
- Nivel imagen: kappa de "hay algún daño" (al menos una caja) y de "hay daño de cogollero".

Incluye las bandas de interpretación de Landis y Koch (1977) y el criterio de aceptación
DEFINIDO POR EL PROYECTO: F1 de localización >= 0.80 y kappa >= 0.61 antes de escalar
el etiquetado.

Ejemplo:
    python3 consistencia_etiquetadores.py --a etiquetas/ana --b etiquetas/luis --clases clases.txt \\
        --iou 0.5 --salida reportes/consistencia.md --json reportes/consistencia.json
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.optimize import linear_sum_assignment

from plagas_uav import __version__
from plagas_uav.cli import activar_espanol
from plagas_uav.archivos import aviso, escribir_json
from plagas_uav.metricas import BANDAS_LANDIS_KOCH, acuerdo_observado, interpretar_kappa, kappa_cohen
from plagas_uav.reportes import ahora_iso, fmt, fmt_pct, tabla_markdown
from plagas_uav.yolo import Caja, ErrorFormatoYOLO, leer_clases, leer_directorio_yolo, matriz_iou

#: Tolerancia numérica al comparar IoU con el umbral.
EPS_IOU = 1e-9


@dataclass
class ResultadoImagen:
    """Emparejamiento de una imagen."""

    nombre: str
    clases_a: List[int]
    clases_b: List[int]
    pares: List[Tuple[int, int, float]] = field(default_factory=list)

    @property
    def n_a(self) -> int:
        return len(self.clases_a)

    @property
    def n_b(self) -> int:
        return len(self.clases_b)

    @property
    def f1(self) -> Optional[float]:
        """F1 de localización de la imagen (``None`` si ninguno etiquetó cajas)."""
        total = self.n_a + self.n_b
        return None if total == 0 else 2.0 * len(self.pares) / total

    @property
    def desacuerdos_clase(self) -> int:
        """Pares emparejados con clase distinta."""
        return sum(1 for i, j, _ in self.pares if self.clases_a[i] != self.clases_b[j])


def emparejar(a: Sequence[Caja], b: Sequence[Caja], umbral: float) -> List[Tuple[int, int, float]]:
    """Emparejamiento uno a uno (húngaro) de cajas de A y B con IoU >= ``umbral``, sin mirar la clase.

    El peso de cada par válido es ``K + IoU`` con ``K = min(nA, nB) + 1``: así se maximiza
    primero el número de pares y después la IoU total (orden lexicográfico).

    Returns:
        Lista de tuplas (índice en A, índice en B, IoU).
    """
    if not a or not b:
        return []
    m = matriz_iou(a, b)
    valido = m >= umbral - EPS_IOU
    if not valido.any():
        return []
    k = min(len(a), len(b)) + 1
    peso = np.where(valido, k + m, 0.0)
    filas, columnas = linear_sum_assignment(peso, maximize=True)
    return [(int(i), int(j), float(m[i, j])) for i, j in zip(filas, columnas) if valido[i, j]]


def comparar(
    etq_a: Dict[str, List[Caja]], etq_b: Dict[str, List[Caja]], umbral: float
) -> List[ResultadoImagen]:
    """Compara las imágenes presentes en ambas carpetas."""
    comunes = sorted(set(etq_a) & set(etq_b))
    resultados = []
    for nombre in comunes:
        a, b = etq_a[nombre], etq_b[nombre]
        resultados.append(
            ResultadoImagen(nombre, [c.clase for c in a], [c.clase for c in b], emparejar(a, b, umbral))
        )
    return resultados


def calcular_metricas(
    resultados: Sequence[ResultadoImagen], n_clases: int, clases_severidad: Sequence[int]
) -> Dict[str, Any]:
    """Métricas globales, por clase y matriz de clases de los pares."""
    n_a = sum(r.n_a for r in resultados)
    n_b = sum(r.n_b for r in resultados)
    pares_clase = [(r.clases_a[i], r.clases_b[j]) for r in resultados for i, j, _ in r.pares]
    ious = [iou for r in resultados for _, _, iou in r.pares]
    m = len(pares_clase)
    ya = [p[0] for p in pares_clase]
    yb = [p[1] for p in pares_clase]
    categorias = list(range(n_clases))
    sev = set(clases_severidad)
    pares_sev = [(x, y) for x, y in pares_clase if x in sev and y in sev]
    cats_sev = sorted(sev)
    img_a = [int(r.n_a > 0) for r in resultados]
    img_b = [int(r.n_b > 0) for r in resultados]
    cog_a = [int(any(c in sev for c in r.clases_a)) for r in resultados]
    cog_b = [int(any(c in sev for c in r.clases_b)) for r in resultados]

    k_clase = kappa_cohen(ya, yb, categorias) if m else None
    globales: Dict[str, Any] = {
        "imagenes_comparadas": len(resultados),
        "cajas_a": n_a,
        "cajas_b": n_b,
        "pares": m,
        "sin_par_a": n_a - m,
        "sin_par_b": n_b - m,
        "f1_localizacion": (2.0 * m / (n_a + n_b)) if (n_a + n_b) else None,
        "iou_medio_pares": float(np.mean(ious)) if ious else None,
        "acuerdo_clase_pares": acuerdo_observado(ya, yb) if m else None,
        "kappa_clase_pares": k_clase,
        "pares_severidad": len(pares_sev),
        "kappa_severidad_lineal": kappa_cohen([x for x, _ in pares_sev], [y for _, y in pares_sev], cats_sev, "lineal")
        if pares_sev
        else None,
        "kappa_severidad_cuadratico": kappa_cohen([x for x, _ in pares_sev], [y for _, y in pares_sev], cats_sev, "cuadratico")
        if pares_sev
        else None,
        "kappa_imagen_algun_dano": kappa_cohen(img_a, img_b, [0, 1]) if resultados else None,
        "acuerdo_imagen_algun_dano": acuerdo_observado(img_a, img_b) if resultados else None,
        "kappa_imagen_dano_cogollero": kappa_cohen(cog_a, cog_b, [0, 1]) if resultados else None,
        "acuerdo_imagen_dano_cogollero": acuerdo_observado(cog_a, cog_b) if resultados else None,
    }
    # Matriz de clases de los pares (+ columna/fila "sin par").
    matriz = np.zeros((n_clases + 1, n_clases + 1), dtype=np.int64)
    for x, y in pares_clase:
        matriz[x, y] += 1
    for r in resultados:
        emparejados_a = {i for i, _, _ in r.pares}
        emparejados_b = {j for _, j, _ in r.pares}
        for i, c in enumerate(r.clases_a):
            if i not in emparejados_a:
                matriz[c, n_clases] += 1
        for j, c in enumerate(r.clases_b):
            if j not in emparejados_b:
                matriz[n_clases, c] += 1
    por_clase = []
    for c in range(n_clases):
        na_c = sum(r.clases_a.count(c) for r in resultados)
        nb_c = sum(r.clases_b.count(c) for r in resultados)
        acuerdos = int(matriz[c, c])
        por_clase.append(
            {
                "clase": c,
                "cajas_a": na_c,
                "cajas_b": nb_c,
                "pares_misma_clase": acuerdos,
                "f1_clase": (2.0 * acuerdos / (na_c + nb_c)) if (na_c + nb_c) else None,
                "pares_a_c_b_otra": int(matriz[c, :n_clases].sum() - acuerdos),
                "pares_b_c_a_otra": int(matriz[:n_clases, c].sum() - acuerdos),
                "sin_par_a": int(matriz[c, n_clases]),
                "sin_par_b": int(matriz[n_clases, c]),
            }
        )
    return {"globales": globales, "por_clase": por_clase, "matriz_pares": matriz.tolist()}


def peores_imagenes(resultados: Sequence[ResultadoImagen], n: int) -> List[Dict[str, Any]]:
    """Imágenes con desacuerdo, de peor a mejor (F1 ascendente, más cajas sin par, más desacuerdos de clase)."""
    filas = []
    for r in resultados:
        sin_par = (r.n_a - len(r.pares)) + (r.n_b - len(r.pares))
        if (r.f1 is not None and r.f1 < 1.0) or r.desacuerdos_clase > 0:
            filas.append(
                {
                    "imagen": r.nombre,
                    "cajas_a": r.n_a,
                    "cajas_b": r.n_b,
                    "pares": len(r.pares),
                    "sin_par": sin_par,
                    "f1": r.f1,
                    "iou_medio": float(np.mean([p[2] for p in r.pares])) if r.pares else None,
                    "desacuerdos_clase": r.desacuerdos_clase,
                }
            )
    filas.sort(key=lambda f: (f["f1"] if f["f1"] is not None else 1.0, -f["sin_par"], -f["desacuerdos_clase"], f["imagen"]))
    return filas[:n]


def evaluar_criterio(g: Dict[str, Any], f1_min: float, kappa_min: float) -> Dict[str, Any]:
    """Criterio de aceptación definido por el proyecto."""
    f1, k = g["f1_localizacion"], g["kappa_clase_pares"]
    if f1 is None or k is None:
        estado = "NO EVALUABLE"
    else:
        estado = "CUMPLE" if (f1 >= f1_min and k >= kappa_min) else "NO CUMPLE"
    return {"f1_min": f1_min, "kappa_min": kappa_min, "f1": f1, "kappa": k, "estado": estado}


def reporte_markdown(datos: Dict[str, Any], nombres: Sequence[str]) -> str:
    """Contenido del reporte en Markdown."""
    g = datos["metricas"]["globales"]
    crit = datos["criterio"]
    ent = datos["entradas"]
    n = len(nombres)
    sev = ", ".join(f"{c}: {nombres[c]}" for c in ent["clases_severidad"])
    L: List[str] = [
        "# Reporte de consistencia entre etiquetadores",
        "",
        f"- Fecha: {datos['fecha']}",
        f"- Herramienta: consistencia_etiquetadores.py, versión {__version__}",
        f"- Etiquetador A: `{ent['a']}`",
        f"- Etiquetador B: `{ent['b']}`",
        f"- Clases: {', '.join(f'{i}: {x}' for i, x in enumerate(nombres))}",
        f"- Umbral de IoU para emparejar: {ent['iou']}",
        f"- Imágenes comparadas (con archivo en ambas carpetas): {g['imagenes_comparadas']}; "
        f"solo en A: {len(ent['solo_en_a'])}; solo en B: {len(ent['solo_en_b'])}",
        "",
        "## 1. Resumen",
        "",
        tabla_markdown(
            ["Métrica", "Valor", "Interpretación (Landis y Koch, 1977)"],
            [
                ["Cajas de A", g["cajas_a"], ""],
                ["Cajas de B", g["cajas_b"], ""],
                ["Pares emparejados (IoU >= umbral)", g["pares"], ""],
                ["Cajas de A sin par", g["sin_par_a"], ""],
                ["Cajas de B sin par", g["sin_par_b"], ""],
                ["F1 de localización = 2·pares/(A+B)", g["f1_localizacion"], ""],
                ["IoU media de los pares", g["iou_medio_pares"], ""],
                ["Acuerdo de clase en los pares", fmt_pct(g["acuerdo_clase_pares"]), ""],
                ["Kappa de Cohen (clase, pares)", g["kappa_clase_pares"], interpretar_kappa(g["kappa_clase_pares"])],
                [f"Pares con ambas clases de severidad ({sev})", g["pares_severidad"], ""],
                ["Kappa ponderado lineal (severidad)", g["kappa_severidad_lineal"], interpretar_kappa(g["kappa_severidad_lineal"])],
                ["Kappa ponderado cuadrático (severidad)", g["kappa_severidad_cuadratico"], interpretar_kappa(g["kappa_severidad_cuadratico"])],
                ["Kappa nivel imagen: hay algún daño", g["kappa_imagen_algun_dano"], interpretar_kappa(g["kappa_imagen_algun_dano"])],
                ["Kappa nivel imagen: hay daño de cogollero", g["kappa_imagen_dano_cogollero"], interpretar_kappa(g["kappa_imagen_dano_cogollero"])],
            ],
        ),
        "",
        "## 2. Criterio de aceptación (definido por el proyecto)",
        "",
        f"Criterio DEFINIDO POR EL PROYECTO, no es un estándar externo: **F1 de localización >= {crit['f1_min']:.2f} y "
        f"kappa >= {crit['kappa_min']:.2f} antes de escalar el etiquetado**. El kappa evaluado es el de Cohen sobre las "
        "clases de los pares emparejados.",
        "",
        f"Resultado: **{crit['estado']}** (F1 de localización = {fmt(crit['f1'])}; kappa = {fmt(crit['kappa'])}).",
        "",
        "## 3. Acuerdo por clase",
        "",
    ]
    filas_c = [
        [f"{p['clase']}: {nombres[p['clase']]}", p["cajas_a"], p["cajas_b"], p["pares_misma_clase"], p["f1_clase"],
         p["pares_a_c_b_otra"], p["pares_b_c_a_otra"], p["sin_par_a"], p["sin_par_b"]]
        for p in datos["metricas"]["por_clase"]
    ]
    L += [
        tabla_markdown(
            ["Clase", "Cajas A", "Cajas B", "Pares misma clase", "F1 de clase", "Pares A=clase, B otra",
             "Pares B=clase, A otra", "Sin par A", "Sin par B"],
            filas_c,
        ),
        "",
        "F1 de clase = 2·(pares con esa clase en A y en B) / (cajas A de la clase + cajas B de la clase).",
        "",
        "## 4. Matriz de clases de los pares (filas: A; columnas: B)",
        "",
    ]
    matriz = datos["metricas"]["matriz_pares"]
    etiquetas = [f"{i}: {x}" for i, x in enumerate(nombres)] + ["sin par"]
    L += [
        tabla_markdown(["A \\ B"] + etiquetas, [[etiquetas[i]] + matriz[i] for i in range(n + 1)]),
        "",
        "La columna 'sin par' cuenta cajas de A sin pareja en B; la fila 'sin par', cajas de B sin pareja en A.",
        "",
        "## 5. Imágenes con mayor desacuerdo",
        "",
    ]
    peores = datos["peores_imagenes"]
    if peores:
        L.append(
            tabla_markdown(
                ["Imagen", "Cajas A", "Cajas B", "Pares", "Cajas sin par", "F1", "IoU media", "Desacuerdos de clase"],
                [[p["imagen"], p["cajas_a"], p["cajas_b"], p["pares"], p["sin_par"], p["f1"], p["iou_medio"], p["desacuerdos_clase"]] for p in peores],
            )
        )
    else:
        L.append("No hay imágenes con desacuerdo.")
    if ent["solo_en_a"] or ent["solo_en_b"]:
        L += [
            "",
            "Imágenes excluidas de la comparación por tener archivo en una sola carpeta (primeras 20): "
            + ", ".join((ent["solo_en_a"] + ent["solo_en_b"])[:20]),
        ]
    L += ["", "## 6. Interpretación de kappa (Landis y Koch, 1977)", ""]
    bandas = [["< 0", "pobre"], ["0.00 a 0.20", "leve"], ["0.21 a 0.40", "aceptable"], ["0.41 a 0.60", "moderado"],
              ["0.61 a 0.80", "sustancial"], ["0.81 a 1.00", "casi perfecto"]]
    assert len(bandas) == len(BANDAS_LANDIS_KOCH)
    L += [
        tabla_markdown(["Kappa", "Grado de acuerdo"], bandas),
        "",
        "Referencia: Landis, J. R., & Koch, G. G. (1977). The measurement of observer agreement for categorical data. "
        "Biometrics, 33(1), 159-174.",
        "",
        "## 7. Método",
        "",
        "- Por imagen se calcula la IoU entre todas las cajas de A y de B y se resuelve un emparejamiento uno a uno con el "
        "algoritmo húngaro, sin considerar la clase; solo cuentan los pares con IoU >= umbral. El peso de cada par válido es "
        "K + IoU (K = mín(nA, nB) + 1), de modo que primero se maximiza el número de pares y después la IoU total.",
        "- Kappa de Cohen: κ = (po − pe) / (1 − pe). Kappa ponderado: κw = 1 − Σ w·O / Σ w·E con w = |i−j|/(k−1) (lineal) "
        "o ((i−j)/(k−1))² (cuadrático) sobre la escala ordinal leve < moderado < severo.",
        "- 'No definido' significa que kappa no se puede calcular (sin pares o sin variabilidad: ambos usaron una sola categoría).",
        "- Nivel imagen: 'hay algún daño' = la imagen tiene al menos una caja de cualquier clase; 'hay daño de cogollero' = "
        f"al menos una caja de las clases de severidad ({sev}).",
        "",
    ]
    return "\n".join(L)


def construir_parser() -> argparse.ArgumentParser:
    """Argumentos de línea de comandos."""
    activar_espanol()
    p = argparse.ArgumentParser(
        description="Acuerdo entre dos etiquetadores: emparejamiento por IoU, F1, IoU media y kappa (actividad A7).",
        epilog="Ejemplo: python3 consistencia_etiquetadores.py --a etq/ana --b etq/luis --clases clases.txt --salida consistencia.md",
    )
    p.add_argument("--a", required=True, help="carpeta de etiquetas YOLO del etiquetador A")
    p.add_argument("--b", required=True, help="carpeta de etiquetas YOLO del etiquetador B")
    p.add_argument("--clases", required=True, help="archivo de clases (un nombre por renglón)")
    p.add_argument("--iou", type=float, default=0.5, help="IoU mínima para emparejar cajas (0.5)")
    p.add_argument("--salida", required=True, help="ruta del reporte Markdown (.md)")
    p.add_argument("--json", help="ruta opcional del JSON con todas las métricas")
    p.add_argument("--clases-severidad", nargs="+", type=int, default=[0, 1, 2],
                   help="ids de las clases ordinales de severidad, de menor a mayor (0 1 2)")
    p.add_argument("--peores", type=int, default=10, help="número de imágenes con mayor desacuerdo a listar (10)")
    p.add_argument("--f1-min", type=float, default=0.80, help="criterio del proyecto: F1 de localización mínimo (0.80)")
    p.add_argument("--kappa-min", type=float, default=0.61, help="criterio del proyecto: kappa mínimo (0.61)")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Punto de entrada."""
    args = construir_parser().parse_args(argv)
    try:
        nombres = leer_clases(args.clases)
        etq_a = leer_directorio_yolo(args.a)
        etq_b = leer_directorio_yolo(args.b)
    except (OSError, ValueError, ErrorFormatoYOLO) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    if not 0.0 < args.iou <= 1.0:
        print("ERROR: --iou debe estar en (0, 1]", file=sys.stderr)
        return 2
    n = len(nombres)
    fuera = sorted({c.clase for d in (etq_a, etq_b) for cajas in d.values() for c in cajas if not 0 <= c.clase < n})
    if fuera:
        print(f"ERROR: hay ids de clase fuera de clases.txt: {fuera}", file=sys.stderr)
        return 2
    if any(not 0 <= c < n for c in args.clases_severidad):
        print("ERROR: --clases-severidad tiene ids fuera de clases.txt", file=sys.stderr)
        return 2
    solo_a = sorted(set(etq_a) - set(etq_b))
    solo_b = sorted(set(etq_b) - set(etq_a))
    if solo_a or solo_b:
        aviso(f"{len(solo_a)} imagen(es) solo en A y {len(solo_b)} solo en B: se comparan únicamente las comunes")
    resultados = comparar(etq_a, etq_b, args.iou)
    if not resultados:
        print("ERROR: no hay archivos de etiquetas con el mismo nombre en ambas carpetas", file=sys.stderr)
        return 2
    metricas = calcular_metricas(resultados, n, args.clases_severidad)
    datos: Dict[str, Any] = {
        "herramienta": "consistencia_etiquetadores.py",
        "version": __version__,
        "fecha": ahora_iso(),
        "entradas": {
            "a": str(Path(args.a).resolve()),
            "b": str(Path(args.b).resolve()),
            "clases": nombres,
            "iou": args.iou,
            "clases_severidad": args.clases_severidad,
            "solo_en_a": solo_a,
            "solo_en_b": solo_b,
        },
        "metricas": metricas,
        "criterio": evaluar_criterio(metricas["globales"], args.f1_min, args.kappa_min),
        "peores_imagenes": peores_imagenes(resultados, args.peores),
    }
    salida = Path(args.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(reporte_markdown(datos, nombres), encoding="utf-8")
    if args.json:
        escribir_json(args.json, datos)
    g = metricas["globales"]
    print(
        f"Imágenes: {g['imagenes_comparadas']}; F1 de localización: {fmt(g['f1_localizacion'])}; "
        f"kappa de clase: {fmt(g['kappa_clase_pares'])}; criterio del proyecto: {datos['criterio']['estado']}. Reporte: {salida}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
