"""Fixtures compartidos por las pruebas."""

from __future__ import annotations

from pathlib import Path

import pytest

from utilidades import RAIZ_REPO


@pytest.fixture
def clases_proyecto(tmp_path: Path) -> Path:
    """Archivo de clases del proyecto (copia de clases.txt del repositorio)."""
    destino = tmp_path / "clases.txt"
    destino.write_text((RAIZ_REPO / "clases.txt").read_text(encoding="utf-8"), encoding="utf-8")
    return destino
