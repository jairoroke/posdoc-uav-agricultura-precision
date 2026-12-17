"""División train/val/test sin fuga de información entre grupos (vuelos, parcelas o imágenes de origen)."""

from __future__ import annotations

from typing import Dict, Optional, Sequence

import numpy as np

PARTICIONES = ("train", "val", "test")


def dividir_por_grupos(
    tamanos: Dict[str, int], porcentajes: Sequence[float], semilla: int, intentos: int = 300
) -> Dict[str, str]:
    """Asigna grupos completos a train/val/test acercándose a los porcentajes (en imágenes).

    Llenado voraz (cada grupo va a la partición con mayor déficit respecto a su objetivo),
    forzando que ninguna partición con porcentaje > 0 quede vacía. Se prueban el orden
    "grupos grandes primero" y ``intentos`` órdenes aleatorios (semilla fija) y se elige la
    asignación con menor suma de |fracción real - fracción objetivo|.
    """
    nombres = sorted(tamanos)
    total = float(sum(tamanos.values()))
    objetivo = [p / 100.0 * total for p in porcentajes]
    requeridas = [i for i, p in enumerate(porcentajes) if p > 0]
    rng = np.random.default_rng(semilla)
    # Desempate aleatorio entre grupos del mismo tamaño: con orden alfabético, si todos los grupos
    # miden lo mismo (p. ej. una imagen por grupo) la partición seguía el orden de los nombres y
    # podía separar clases o parcelas enteras (corregido el 21-oct-2026).
    azar = {g: float(x) for g, x in zip(nombres, rng.random(len(nombres)))}
    ordenes = [sorted(nombres, key=lambda g: (-tamanos[g], azar[g]))]
    ordenes += [[nombres[i] for i in rng.permutation(len(nombres))] for _ in range(intentos)]
    mejor: Optional[Dict[str, str]] = None
    mejor_costo = float("inf")
    for orden in ordenes:
        conteo = [0.0] * len(porcentajes)
        vacias = set(requeridas)
        asignacion: Dict[str, str] = {}
        for idx, g in enumerate(orden):
            restantes = len(orden) - idx
            candidatas = sorted(vacias) if len(vacias) >= restantes else requeridas
            s = max(candidatas, key=lambda i: (objetivo[i] - conteo[i], -i))
            asignacion[g] = PARTICIONES[s]
            conteo[s] += tamanos[g]
            vacias.discard(s)
        costo = sum(abs(conteo[i] / total - porcentajes[i] / 100.0) for i in range(len(porcentajes)))
        if costo < mejor_costo - 1e-12:
            mejor, mejor_costo = asignacion, costo
    assert mejor is not None
    return mejor


def dividir_por_imagen(nombres: Sequence[str], porcentajes: Sequence[float], semilla: int) -> Dict[str, str]:
    """División aleatoria elemento por elemento (sin grupos).

    Garantiza al menos un elemento en val (si hay 2 o más) y en test (si hay 3 o más)
    cuando su porcentaje es mayor que 0, y nunca deja train vacío.
    """
    rng = np.random.default_rng(semilla)
    orden = [nombres[i] for i in rng.permutation(len(nombres))]
    n = len(orden)
    n_val = int(round(n * porcentajes[1] / 100.0))
    n_test = int(round(n * porcentajes[2] / 100.0))
    if porcentajes[1] > 0 and n_val == 0 and n >= 2:
        n_val = 1
    if porcentajes[2] > 0 and n_test == 0 and n >= 3:
        n_test = 1
    while n - n_val - n_test < 1 and (n_val > 0 or n_test > 0):
        if n_test > 0:
            n_test -= 1
        else:
            n_val -= 1
    n_train = n - n_val - n_test
    asignacion = {}
    for i, nombre in enumerate(orden):
        asignacion[nombre] = "train" if i < n_train else ("val" if i < n_train + n_val else "test")
    return asignacion


def dividir_estratificado(etiquetas: Dict[str, int], porcentajes: Sequence[float], semilla: int) -> Dict[str, str]:
    """División por elemento estratificada por clase (cada clase se reparte con los mismos porcentajes)."""
    asignacion: Dict[str, str] = {}
    for k, clase in enumerate(sorted(set(etiquetas.values()))):
        miembros = sorted(n for n, c in etiquetas.items() if c == clase)
        asignacion.update(dividir_por_imagen(miembros, porcentajes, semilla + k))
    return asignacion
