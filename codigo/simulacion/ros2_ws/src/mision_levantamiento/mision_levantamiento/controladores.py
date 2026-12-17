"""Controladores de seguimiento para el modelo doble integrador p'' = u (por eje).

PID: u = a_ref + Kp e + Kd e' + Ki int(e)   (con anti-windup por saturación)
NFTSMC (modos deslizantes terminal rápido no singular):
    s  = e + (1/beta) |e'|^(p/q) sign(e')          1 < p/q < 2
    u  = a_ref + beta (q/p) |e'|^(2 - p/q) sign(e') + k1 s + k2 |s|^rho sign(s)
con e = p_ref - p, e' = v_ref - v. La ley hace s' = -(p/q)/beta |e'|^(p/q-1) (k1 s + k2|s|^rho sign s),
que lleva s a cero en tiempo finito y no tiene singularidad en e' = 0.
Las salidas se saturan a a_max por eje.
"""
import math


def _sgn(x):
    return (x > 0) - (x < 0)


def _sat(x, lim):
    return max(-lim, min(lim, x))


class PID:
    def __init__(self, kp=1.2, kd=1.6, ki=0.05, a_max=3.0, i_max=2.0):
        self.kp, self.kd, self.ki, self.a_max, self.i_max = kp, kd, ki, a_max, i_max
        self.i = [0.0, 0.0, 0.0]

    def reiniciar(self):
        self.i = [0.0, 0.0, 0.0]

    def __call__(self, e, de, a_ref, dt):
        u = []
        for k in range(3):
            self.i[k] = _sat(self.i[k] + e[k] * dt, self.i_max)
            u.append(_sat(a_ref[k] + self.kp * e[k] + self.kd * de[k] + self.ki * self.i[k], self.a_max))
        return u


class NFTSMC:
    def __init__(self, beta=1.5, p=5, q=3, k1=1.0, k2=0.6, rho=0.6, a_max=3.0):
        if not 1 < p / q < 2:
            raise ValueError("se requiere 1 < p/q < 2")
        self.beta, self.p, self.q, self.k1, self.k2, self.rho, self.a_max = beta, p, q, k1, k2, rho, a_max

    def reiniciar(self):
        pass

    def superficie(self, e, de):
        g = self.p / self.q
        return [e[k] + (1.0 / self.beta) * abs(de[k]) ** g * _sgn(de[k]) for k in range(3)]

    def __call__(self, e, de, a_ref, dt=None):
        g = self.p / self.q
        s = self.superficie(e, de)
        u = []
        for k in range(3):
            eq = self.beta / g * abs(de[k]) ** (2 - g) * _sgn(de[k])
            alc = self.k1 * s[k] + self.k2 * abs(s[k]) ** self.rho * _sgn(s[k])
            u.append(_sat(a_ref[k] + eq + alc, self.a_max))
        return u


def crear(nombre, **kw):
    nombre = nombre.lower()
    if nombre == "pid":
        return PID(**kw)
    if nombre == "nftsmc":
        return NFTSMC(**kw)
    raise ValueError(f"controlador desconocido: {nombre}")
