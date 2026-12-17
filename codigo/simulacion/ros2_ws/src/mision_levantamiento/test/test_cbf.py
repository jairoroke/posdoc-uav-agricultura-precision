"""Pruebas del filtro CBF y de los controladores con un doble integrador p'' = u."""
import math
import pytest
from mision_levantamiento.cbf import FiltroCBF, qp_hildreth
from mision_levantamiento.controladores import PID, NFTSMC

OBST = [dict(x=5.0, y=0.0, radio=0.15, altura=1.5)]


def simular(ctrl, filtro=None, p0=(0.0, 0.0, 1.0), meta=(10.0, 0.0, 1.0), T=20.0, dt=0.01, tau=0.5):
    p, v = list(p0), [0.0, 0.0, 0.0]
    dmin, n_act = math.inf, 0
    for _ in range(int(T / dt)):
        e = [meta[k] - p[k] for k in range(3)]
        de = [-v[k] for k in range(3)]
        u = ctrl(e, de, (0, 0, 0), dt)
        v_cmd = [tau * u[k] for k in range(3)]   # v_ref = 0 (punto fijo)
        if filtro:
            v_cmd, act = filtro.filtrar(p, v_cmd)
            n_act += act
            dmin = min(dmin, filtro.distancia_minima(p))
        # lazo de velocidad de primer orden (como el de PX4)
        v = [v[k] + dt * (v_cmd[k] - v[k]) / tau for k in range(3)]
        p = [p[k] + dt * v[k] for k in range(3)]
    return p, dmin, n_act


def test_qp_hildreth_proyecta_sobre_semiplano():
    v, _ = qp_hildreth([1.0, 0.0, 0.0], [[-1.0, 0.0, 0.0]], [0.0])
    assert v == pytest.approx([0.0, 0.0, 0.0], abs=1e-9)
    v, _ = qp_hildreth([1.0, 2.0, 0.0], [[1.0, 0.0, 0.0]], [0.0])   # ya factible
    assert v == pytest.approx([1.0, 2.0, 0.0])


def test_cbf_inactiva_por_encima_del_obstaculo():
    f = FiltroCBF(OBST)
    assert f.barreras((4.0, 0.0, 10.0)) == [None]
    v, act = f.filtrar((4.0, 0.0, 10.0), [2.0, 0.0, 0.0])
    assert not act and v == pytest.approx([2.0, 0.0, 0.0])


def test_cbf_pid_evita_obstaculo_en_linea_recta():
    f = FiltroCBF(OBST, d_s=0.8)
    p, dmin, n = simular(PID(), f, p0=(0.0, 0.0, 1.0), T=40.0)   # de frente al centro
    assert n > 0 and dmin >= 0.8 - 0.05
    assert p[0] > 9.5                     # no se queda atorado frente al obstáculo


def test_cbf_nftsmc_evita_obstaculo_en_linea_recta():
    f = FiltroCBF(OBST, d_s=0.8)
    p, dmin, n = simular(NFTSMC(), f, p0=(0.0, -0.05, 1.0), T=40.0)
    assert n > 0 and dmin >= 0.8 - 0.05
    assert p[0] > 9.5


def test_sin_cbf_el_dron_atraviesa_el_obstaculo():
    _, _, _ = simular(PID())
    f = FiltroCBF(OBST)
    p, v = [0.0, 0.0, 1.0], [0.0, 0.0, 0.0]
    d = math.inf
    pid = PID()
    for _ in range(1500):
        u = pid([10 - p[0], -p[1], 0.0], [-v[0], -v[1], -v[2]], (0, 0, 0), 0.01)
        v = [v[k] + 0.01 * u[k] for k in range(3)]
        p = [p[k] + 0.01 * v[k] for k in range(3)]
        d = min(d, f.distancia_minima(p))
    assert d < 0.0


def test_capa2_respeta_altura_minima_y_velocidad_maxima():
    f = FiltroCBF([], z_min=0.3, v_max=4.0)
    v, act = f.filtrar((0.0, 0.0, 0.3), [6.0, 0.0, -2.0])
    assert act and v[2] >= -1e-9 and math.hypot(v[0], v[1]) <= 4.0 + 1e-9


def test_controladores_convergen_sin_obstaculos():
    for c in (PID(), NFTSMC()):
        p, _, _ = simular(c, None, T=40.0)
        assert p == pytest.approx([10.0, 0.0, 1.0], abs=0.05)


def test_nftsmc_rechaza_exponente_invalido():
    with pytest.raises(ValueError):
        NFTSMC(p=3, q=1)
