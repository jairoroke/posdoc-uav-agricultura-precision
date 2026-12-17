import math
import pytest
from mision_levantamiento.planificador import (ancho_huella, espaciado_carriles, ruta_serpentin,
                                               Referencia, longitud)


def test_huella_y_espaciado_10m_60():
    assert ancho_huella(10.0, 87.0) == pytest.approx(2 * 10 * math.tan(math.radians(43.5)))
    assert espaciado_carriles(10.0, 0.60, 87.0) == pytest.approx(0.4 * ancho_huella(10.0, 87.0))


def test_serpentin_alterna_sentido_y_cubre_area():
    pts = ruta_serpentin(3.0, 25.5, -19.6, 19.6, 10.0, 0.60, 87.0)
    assert len(pts) % 2 == 0 and len(pts) >= 4
    for i in range(0, len(pts), 2):
        a, b = pts[i], pts[i + 1]
        assert a[1] == b[1]
        assert (a[0], b[0]) == ((3.0, 25.5) if (i // 2) % 2 == 0 else (25.5, 3.0))
    media = 0.5 * ancho_huella(10.0, 87.0)
    assert pts[0][1] == pytest.approx(-19.6 + media)
    assert pts[-1][1] == pytest.approx(19.6 - media)


def test_espaciado_real_no_excede_el_pedido():
    pts = ruta_serpentin(0, 20, 0, 60, 10.0, 0.60, 87.0)
    ys = sorted({p[1] for p in pts})
    d = espaciado_carriles(10.0, 0.60, 87.0)
    assert all(b - a <= d + 1e-9 for a, b in zip(ys, ys[1:]))


def test_area_angosta_un_carril_y_altura_constante():
    pts = ruta_serpentin(0, 10, 0, 2, 10.0)
    assert len(pts) == 2 and pts[0][1] == pytest.approx(1.0)
    assert all(p[2] == 10.0 for p in pts)


def test_referencia_avanza_a_velocidad_constante():
    ref = Referencia([(0, 0, 0), (10, 0, 0), (10, 5, 0)], 2.0)
    assert ref.total == pytest.approx(15.0)
    p, v, fin = ref.en(2.5)
    assert p == pytest.approx((5.0, 0.0, 0.0)) and v == pytest.approx((2.0, 0.0, 0.0)) and not fin
    p, v, fin = ref.en(6.0)
    assert p == pytest.approx((10.0, 2.0, 0.0)) and v == pytest.approx((0.0, 2.0, 0.0))
    assert ref.en(100)[2] and longitud(ref.p) == pytest.approx(15.0)
