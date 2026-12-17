"""Regresión (21-oct-2026): con grupos del mismo tamaño la partición no debe seguir el orden alfabético."""
from plagas_uav.particion import dividir_por_grupos


def test_grupos_unitarios_no_se_separan_por_nombre():
    tamanos = {f"A_{i:04d}": 1 for i in range(300)}
    tamanos.update({f"B_{i:04d}": 1 for i in range(300)})
    asig = dividir_por_grupos(tamanos, [70, 15, 15], semilla=42)
    for part in ("val", "test"):
        miembros = [g for g, p in asig.items() if p == part]
        n_a = sum(g.startswith("A_") for g in miembros)
        assert 0.25 < n_a / len(miembros) < 0.75, (part, n_a, len(miembros))
