"""Filtro de seguridad CBF de dos capas sobre la velocidad comandada.

Capa 1 (obstáculos): cada planta alta es un cilindro vertical (centro c, radio r,
altura H). Con d_s de margen se usa
    h_i(p) = ||p_xy - c_xy||^2 - (r + d_s)^2
y se impone  dh_i/dt = 2 (p_xy - c_xy) . v_xy >= -alpha h_i.  La restricción
solo se activa si el dron está por debajo de H + d_z (encima del cilindro no
hay riesgo de choque).
Capa 2 (envolvente): altura mínima y máxima (h = z - z_min, h = z_max - z)
y norma de velocidad horizontal acotada por v_max.

Las restricciones lineales a . v >= b se resuelven como el QP
    min ||v - v_nom||^2   s.a.  a_i . v >= b_i
con el método de Hildreth (proyecciones duales), que converge para cualquier
conjunto factible y no necesita librerías externas.

Bloqueo frontal: si el dron va directo al centro de un obstáculo, la CBF solo lo
frena y se queda detenido frente a él. Para salir, cuando la capa 1 recorta la
velocidad se agrega una componente tangente al círculo de seguridad (a la
izquierda del avance, o del lado al que ya apunta v_nom) con la rapidez perdida.
Esa componente cumple dh/dt = 0, así que no rompe la restricción; después se
vuelve a resolver el QP para conservar todas las garantías.
"""
import math


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def qp_hildreth(v_nom, A, b, iters=200, tol=1e-9):
    """min ||v - v_nom||^2  s.a.  A v >= b."""
    if not A:
        return list(v_nom), 0
    lam = [0.0] * len(A)
    nrm = [_dot(a, a) for a in A]
    v = list(v_nom)
    for it in range(iters):
        cambio = 0.0
        for i, a in enumerate(A):
            if nrm[i] < 1e-12:
                continue
            viol = b[i] - _dot(a, v)
            nuevo = max(0.0, lam[i] + viol / nrm[i])
            d = nuevo - lam[i]
            if d != 0.0:
                v = [v[k] + d * a[k] for k in range(len(v))]
                lam[i] = nuevo
                cambio = max(cambio, abs(d))
        if cambio < tol:
            return v, it + 1
    return v, iters


class FiltroCBF:
    def __init__(self, obstaculos, d_s=0.8, d_z=0.5, alpha=1.0, z_min=0.3, z_max=30.0,
                 alpha_z=1.0, v_max=4.0):
        self.obst = [dict(o) for o in obstaculos]
        self.d_s, self.d_z, self.alpha = d_s, d_z, alpha
        self.z_min, self.z_max, self.alpha_z, self.v_max = z_min, z_max, alpha_z, v_max
        self._lado = {}       # lado elegido para rodear cada obstáculo

    def barreras(self, p):
        """Valores de h_i de la capa 1 (None si el obstáculo no está activo)."""
        out = []
        for o in self.obst:
            if p[2] > o["altura"] + self.d_z:
                out.append(None)
                continue
            dx, dy = p[0] - o["x"], p[1] - o["y"]
            out.append(dx * dx + dy * dy - (o["radio"] + self.d_s) ** 2)
        return out

    def distancia_minima(self, p):
        """Distancia horizontal mínima a la superficie de un obstáculo activo (inf si ninguno)."""
        d = math.inf
        for o in self.obst:
            if p[2] <= o["altura"] + self.d_z:
                d = min(d, math.hypot(p[0] - o["x"], p[1] - o["y"]) - o["radio"])
        return d

    def filtrar(self, p, v_nom, capa2=True):
        """Devuelve (v_segura, activo) para la posición p y la velocidad nominal v_nom."""
        A, b = [], []
        for o, h in zip(self.obst, self.barreras(p)):
            if h is None:
                continue
            A.append([2 * (p[0] - o["x"]), 2 * (p[1] - o["y"]), 0.0])
            b.append(-self.alpha * h)
        if capa2:
            A.append([0.0, 0.0, 1.0]);  b.append(-self.alpha_z * (p[2] - self.z_min))
            A.append([0.0, 0.0, -1.0]); b.append(-self.alpha_z * (self.z_max - p[2]))
        v, _ = qp_hildreth(list(v_nom), A, b)
        v = self._rodear(p, v_nom, v, A, b)
        if capa2:
            vh = math.hypot(v[0], v[1])
            if vh > self.v_max:
                v[0] *= self.v_max / vh
                v[1] *= self.v_max / vh
        activo = any(abs(v[k] - v_nom[k]) > 1e-6 for k in range(3))
        return v, activo

    def _rodear(self, p, v_nom, v, A, b):
        rap_nom = math.hypot(v_nom[0], v_nom[1])
        perdida = rap_nom - math.hypot(v[0], v[1])
        if perdida < 0.05 * max(rap_nom, 1e-9):
            return v
        # obstáculo activo más cercano
        mejor, hmin = None, math.inf
        for o, h in zip(self.obst, self.barreras(p)):
            if h is None or h > 4.0 * (o["radio"] + self.d_s) ** 2:
                self._lado.pop(id(o), None)
            if h is not None and h < hmin:
                mejor, hmin = o, h
        if mejor is None:
            return v
        nx, ny = p[0] - mejor["x"], p[1] - mejor["y"]
        nn = math.hypot(nx, ny)
        if nn < 1e-9:
            return v
        tx, ty = -ny / nn, nx / nn
        clave = id(mejor)
        lado = self._lado.get(clave)
        if lado is None:                              # se elige una vez y se conserva
            c = tx * v_nom[0] + ty * v_nom[1]
            lado = -1.0 if c < -0.05 * rap_nom else 1.0
            self._lado[clave] = lado
        tx, ty = lado * tx, lado * ty
        vt = tx * v[0] + ty * v[1]
        extra = max(0.0, perdida - vt)
        w = [v[0] + extra * tx, v[1] + extra * ty, v[2]]
        w, _ = qp_hildreth(w, A, b)
        return w
