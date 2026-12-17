#!/usr/bin/env python3
"""Prueba de humo de entrenar_cnn_base.py con teselas SINTÉTICAS.

Genera 40 teselas de 64x64 px por clase (sano, dano_cogollero, otro_dano) con texturas
dibujadas por procedimiento (no son maíz ni plagas) y entrena ResNet-18 con pesos
aleatorios durante 2 épocas en CPU. Las cifras resultantes NO dicen nada sobre la
detección de plagas: solo demuestran que el flujo corre de principio a fin.

Uso (desde cualquier carpeta):
    python3 ejemplos/prueba_humo_cnn/ejecutar_prueba_humo.py
"""

from __future__ import annotations

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(RAIZ))

import entrenar_cnn_base  # noqa: E402
from plagas_uav.sintetico import generar_teselas_sinteticas  # noqa: E402

NOTA = (
    "PRUEBA DE HUMO CON DATOS SINTÉTICOS: texturas dibujadas por procedimiento, no imágenes de maíz ni de plagas. "
    "Estas cifras NO dicen nada sobre la detección de plagas; solo demuestran que el flujo de entrenamiento corre de principio a fin."
)


def main() -> int:
    """Genera los datos (si no existen) y entrena."""
    datos = AQUI / "datos_sinteticos"
    if not datos.exists():
        generar_teselas_sinteticas(datos, n_por_clase=40, tam=64, semilla=42)
    return entrenar_cnn_base.main(
        [
            "--datos", str(datos),
            "--salida", str(AQUI / "resultados"),
            "--modelo", "resnet18",
            "--epocas", "2",
            "--lote", "16",
            "--tam", "64",
            "--dispositivo", "cpu",
            "--semilla", "42",
            "--clases", str(RAIZ / "clases_teselas.txt"),
            "--nota", NOTA,
        ]
    )


if __name__ == "__main__":
    sys.exit(main())
