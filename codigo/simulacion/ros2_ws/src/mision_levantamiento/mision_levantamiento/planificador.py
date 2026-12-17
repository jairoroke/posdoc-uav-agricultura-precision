"""Planificador de ruta en serpentín (boustrophedon) para el levantamiento.

El espaciado entre carriles sale de la huella de la cámara a la altura de
vuelo y del traslape lateral pedido:
    ancho_huella = 2 * h * tan(FOV/2)
    espaciado    = ancho_huella * (1 - traslape)
Los carriles van a lo largo del eje x (a lo largo de los surcos) y se recorren
alternando el sentido.
"""
import math

# MAPIR Survey3W: FOV horizontal de 87 grados (hoja de datos de MAPIR)
FOV_SURVEY3W_DEG = 87.0


def ancho_huella(altura, fov_deg=FOV_SURVEY3W_DEG):
    if altura <= 0:
        raise ValueError("la altura debe ser positiva")
    return 2.0 * altura * math.tan(math.radians(fov_deg) / 2.0)


def espaciado_carriles(altura, traslape=0.60, fov_deg=FOV_SURVEY3W_DEG):
    if not 0.0 <= traslape < 1.0:
        raise ValueError("el traslape debe estar en [0, 1)")
    return ancho_huella(altura, fov_deg) * (1.0 - traslape)


def ruta_serpentin(xmin, xmax, ymin, ymax, altura, traslape=0.60, fov_deg=FOV_SURVEY3W_DEG):
    """Puntos (x, y, z) del serpentín que cubre el rectángulo dado.

    El primer carril va a media huella del borde ymin y el último no rebasa
    ymax menos media huella (si el área es más angosta que una huella, se
    vuela un solo carril por el centro).
    """
    if xmax <= xmin or ymax <= ymin:
        raise ValueError("límites inválidos")
    d = espaciado_carriles(altura, traslape, fov_deg)
    media = 0.5 * ancho_huella(altura, fov_deg)
    ancho = ymax - ymin
    if ancho <= 2 * media:
        ys = [0.5 * (ymin + ymax)]
    else:
        n = int(math.ceil((ancho - 2 * media) / d)) + 1
        paso = (ancho - 2 * media) / (n - 1) if n > 1 else 0.0
        ys = [ymin + media + i * paso for i in range(n)]
    pts = []
    for i, y in enumerate(ys):
        xa, xb = (xmin, xmax) if i % 2 == 0 else (xmax, xmin)
        pts.append((xa, y, altura))
        pts.append((xb, y, altura))
    return pts


def longitud(puntos):
    return sum(math.dist(a, b) for a, b in zip(puntos, puntos[1:]))


class Referencia:
    """Punto de referencia que avanza sobre la ruta a velocidad constante."""

    def __init__(self, puntos, velocidad):
        if len(puntos) < 2:
            raise ValueError("se necesitan al menos 2 puntos")
        self.p = [tuple(map(float, q)) for q in puntos]
        self.v = float(velocidad)
        self.seg = [math.dist(a, b) for a, b in zip(self.p, self.p[1:])]
        self.total = sum(self.seg)

    def en(self, t):
        """(posición, velocidad, terminado) en el tiempo t desde el inicio."""
        s = max(0.0, self.v * t)
        if s >= self.total:
            return self.p[-1], (0.0, 0.0, 0.0), True
        for (a, b), L in zip(zip(self.p, self.p[1:]), self.seg):
            if s <= L and L > 0:
                u = s / L
                pos = tuple(a[k] + u * (b[k] - a[k]) for k in range(3))
                vel = tuple(self.v * (b[k] - a[k]) / L for k in range(3))
                return pos, vel, False
            s -= L
        return self.p[-1], (0.0, 0.0, 0.0), True
