"""Métricas de acuerdo y de clasificación.

- Kappa de Cohen simple (nominal) y ponderado (lineal o cuadrático) para escalas ordinales.
- Interpretación de kappa según las bandas de Landis y Koch (1977).
- Matriz de confusión, precisión, exhaustividad (recall) y F1 por clase; F1 macro.

Referencia de las bandas: Landis, J. R., & Koch, G. G. (1977). The measurement of
observer agreement for categorical data. *Biometrics*, 33(1), 159-174.
"""

from __future__ import annotations

from typing import Any, Dict, Hashable, List, Optional, Sequence, Tuple

import numpy as np

#: Bandas de Landis y Koch (1977): (límite superior inclusivo, etiqueta en español).
BANDAS_LANDIS_KOCH: Tuple[Tuple[float, str], ...] = (
    (0.0, "pobre (< 0)"),
    (0.20, "leve (0.00-0.20)"),
    (0.40, "aceptable (0.21-0.40)"),
    (0.60, "moderado (0.41-0.60)"),
    (0.80, "sustancial (0.61-0.80)"),
    (1.0, "casi perfecto (0.81-1.00)"),
)


def kappa_cohen(
    a: Sequence[Hashable],
    b: Sequence[Hashable],
    categorias: Optional[Sequence[Hashable]] = None,
    pesos: Optional[str] = None,
) -> Optional[float]:
    """Kappa de Cohen entre dos listas de etiquetas pareadas.

    kappa = 1 - sum(w * O) / sum(w * E), donde O es la matriz de proporciones
    observadas, E = (marginales de a) x (marginales de b) y w es la matriz de
    desacuerdo: 1 fuera de la diagonal (simple), |i-j|/(k-1) (lineal) o
    ((i-j)/(k-1))^2 (cuadrático). Con pesos, el orden de ``categorias`` define la escala.

    Args:
        a, b: etiquetas del evaluador A y del B (misma longitud).
        categorias: todas las categorías posibles, en orden. Si se omite, se usan las
            observadas ordenadas (no recomendable con pesos).
        pesos: ``None`` (simple), ``"lineal"`` o ``"cuadratico"``.

    Returns:
        El valor de kappa o ``None`` si no está definido (sin pares o sin variabilidad
        esperada, p. ej. ambos evaluadores usan una sola categoría).
    """
    if len(a) != len(b):
        raise ValueError("Las listas deben tener la misma longitud")
    n = len(a)
    if n == 0:
        return None
    cats = list(categorias) if categorias is not None else sorted(set(a) | set(b), key=str)
    indice = {c: i for i, c in enumerate(cats)}
    faltan = (set(a) | set(b)) - set(indice)
    if faltan:
        raise ValueError(f"Etiquetas fuera de las categorías: {sorted(faltan, key=str)}")
    k = len(cats)
    obs = np.zeros((k, k), dtype=np.float64)
    for x, y in zip(a, b):
        obs[indice[x], indice[y]] += 1.0
    obs /= n
    esp = np.outer(obs.sum(axis=1), obs.sum(axis=0))
    i, j = np.indices((k, k))
    if pesos is None:
        w = (i != j).astype(np.float64)
    elif pesos == "lineal":
        w = np.abs(i - j) / max(k - 1, 1)
    elif pesos == "cuadratico":
        w = ((i - j) / max(k - 1, 1)) ** 2
    else:
        raise ValueError("pesos debe ser None, 'lineal' o 'cuadratico'")
    denominador = float((w * esp).sum())
    if denominador <= 1e-15:
        return None
    return 1.0 - float((w * obs).sum()) / denominador


def interpretar_kappa(k: Optional[float]) -> str:
    """Etiqueta de Landis y Koch (1977) para un valor de kappa."""
    if k is None:
        return "no definido"
    if k < 0:
        return BANDAS_LANDIS_KOCH[0][1]
    for limite, etiqueta in BANDAS_LANDIS_KOCH[1:]:
        if k <= limite + 1e-12:
            return etiqueta
    return BANDAS_LANDIS_KOCH[-1][1]


def acuerdo_observado(a: Sequence[Hashable], b: Sequence[Hashable]) -> Optional[float]:
    """Proporción de pares con la misma etiqueta."""
    if not a:
        return None
    return sum(1 for x, y in zip(a, b) if x == y) / len(a)


def matriz_confusion(y_true: Sequence[int], y_pred: Sequence[int], n_clases: int) -> np.ndarray:
    """Matriz de confusión (filas: clase verdadera, columnas: clase predicha)."""
    m = np.zeros((n_clases, n_clases), dtype=np.int64)
    for t, p in zip(y_true, y_pred):
        m[int(t), int(p)] += 1
    return m


def prf_desde_matriz(m: np.ndarray, nombres: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
    """Precisión, exhaustividad, F1 y soporte por clase a partir de una matriz de confusión.

    Cuando el denominador es cero la métrica vale 0.0 (convención de scikit-learn con
    ``zero_division=0``).
    """
    filas = []
    for c in range(m.shape[0]):
        tp = float(m[c, c])
        fp = float(m[:, c].sum() - tp)
        fn = float(m[c, :].sum() - tp)
        p = tp / (tp + fp) if tp + fp > 0 else 0.0
        r = tp / (tp + fn) if tp + fn > 0 else 0.0
        f1 = 2 * p * r / (p + r) if p + r > 0 else 0.0
        filas.append(
            {
                "clase": nombres[c] if nombres else c,
                "precision": p,
                "recall": r,
                "f1": f1,
                "soporte": int(m[c, :].sum()),
            }
        )
    return filas


def f1_macro(m: np.ndarray, solo_presentes: bool = True) -> float:
    """F1 macro: promedio simple del F1 por clase.

    Con ``solo_presentes=True`` (igual que ``sklearn.metrics.f1_score(average="macro")``
    sin ``labels``) se promedian solo las clases que aparecen en la verdad o en la
    predicción; con ``False`` se promedian todas las filas de la matriz.
    """
    filas = prf_desde_matriz(m)
    predichas = m.sum(axis=0)
    usar = [
        f["f1"]
        for c, f in enumerate(filas)
        if not solo_presentes or f["soporte"] > 0 or predichas[c] > 0
    ]
    return float(np.mean(usar)) if usar else 0.0


def exactitud(m: np.ndarray) -> float:
    """Exactitud (accuracy) a partir de la matriz de confusión."""
    total = m.sum()
    return float(np.trace(m) / total) if total else 0.0
