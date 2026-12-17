"""Nodo ROS 2 de la misión: despegue, serpentín, regreso y aterrizaje en OFFBOARD vía MAVROS.

Lazo: referencia r(t) a velocidad constante -> controlador (PID o NFTSMC) da una
aceleración u para el doble integrador -> velocidad nominal v_nom = v_ref + tau*u
(el lazo de velocidad de PX4 se aproxima como primer orden con constante tau, así
que una corrección de velocidad tau*u equivale a pedir la aceleración u)
-> filtro CBF de dos capas -> /mavros/setpoint_raw/local (velocidad, ENU).
El reloj es el de la simulación (/clock de Gazebo vía ros_gz_bridge y
use_sim_time), así que la misión no depende de qué tan rápido corra la
computadora (factor de tiempo real).
La referencia avanza más lento (o se detiene) si el dron se queda atrás más de
"holgura" metros, para que no se corten las esquinas del serpentín.
Guarda un CSV con la trayectoria y un JSON con el resumen al terminar.
"""
import csv
import json
import math
import os
import time

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from geometry_msgs.msg import PoseStamped, TwistStamped
from mavros_msgs.msg import PositionTarget, State
from mavros_msgs.srv import CommandBool, SetMode

from .planificador import ruta_serpentin, Referencia, longitud
from .controladores import crear
from .cbf import FiltroCBF


class Mision(Node):
    def __init__(self):
        super().__init__("mision_levantamiento")
        dp = self.declare_parameter
        self.modo = dp("modo", "levantamiento").value          # levantamiento | cbf
        self.altura = float(dp("altura", 10.0).value)
        self.vel = float(dp("velocidad", 2.0).value)
        self.vel_z = float(dp("velocidad_vertical", 1.0).value)
        self.traslape = float(dp("traslape", 0.60).value)
        self.fov = float(dp("fov_deg", 87.0).value)
        self.tau = float(dp("tau", 0.5).value)
        self.usar_cbf = bool(dp("usar_cbf", True).value)
        self.holgura = float(dp("holgura", 1.5).value)
        nombre_ctrl = dp("controlador", "pid").value
        archivo = dp("archivo_parcela", "").value
        self.salida = os.path.expanduser(dp("salida", "~/resultados_sim/corrida").value)
        os.makedirs(os.path.dirname(self.salida) or ".", exist_ok=True)

        with open(archivo) as f:
            self.parcela = json.load(f)
        self.ctrl = crear(nombre_ctrl)
        self.nombre_ctrl = nombre_ctrl
        self.cbf = FiltroCBF(self.parcela["obstaculos"])

        self.state = State()
        self.p = None
        self.v = (0.0, 0.0, 0.0)
        self.t_prev = None
        self.create_subscription(State, "/mavros/state", self._cb_state, 10)
        self.create_subscription(PoseStamped, "/mavros/local_position/pose", self._cb_pose, qos_profile_sensor_data)
        self.create_subscription(TwistStamped, "/mavros/local_position/velocity_local", self._cb_vel,
                                 qos_profile_sensor_data)
        self.pub = self.create_publisher(PositionTarget, "/mavros/setpoint_raw/local", 10)
        self.cli_arm = self.create_client(CommandBool, "/mavros/cmd/arming")
        self.cli_modo = self.create_client(SetMode, "/mavros/set_mode")

        self.fase = "espera"
        self.t0 = None
        self.ultimo_pedido = 0.0
        self.fases = []
        self.ref = None
        self.filas = []
        self.dt = 0.05
        self.create_timer(self.dt, self._paso)
        self.get_logger().info(f"modo={self.modo} controlador={nombre_ctrl} altura={self.altura} m "
                               f"v={self.vel} m/s cbf={'sí' if self.usar_cbf else 'no'}")

    # ---------------------------------------------------------------- callbacks
    def _cb_state(self, m):
        self.state = m

    def _cb_pose(self, m):
        q = m.pose.position
        self.p = (q.x, q.y, q.z)

    def _cb_vel(self, m):
        t = m.twist.linear
        self.v = (t.x, t.y, t.z)

    # ---------------------------------------------------------------- utilidades
    def _publicar(self, v):
        sp = PositionTarget()
        sp.header.stamp = self.get_clock().now().to_msg()
        sp.coordinate_frame = PositionTarget.FRAME_LOCAL_NED   # MAVROS convierte de ENU
        sp.type_mask = (PositionTarget.IGNORE_PX | PositionTarget.IGNORE_PY | PositionTarget.IGNORE_PZ |
                        PositionTarget.IGNORE_AFX | PositionTarget.IGNORE_AFY | PositionTarget.IGNORE_AFZ |
                        PositionTarget.IGNORE_YAW_RATE)
        sp.velocity.x, sp.velocity.y, sp.velocity.z = v
        sp.yaw = 0.0
        self.pub.publish(sp)

    def _pedir(self, cliente, req):
        ahora = time.monotonic()
        if ahora - self.ultimo_pedido > 1.0 and cliente.service_is_ready():
            cliente.call_async(req)
            self.ultimo_pedido = ahora

    def _planear(self):
        x0, y0, z0 = self.p
        H = self.altura
        L = self.parcela["limites"]
        if self.modo == "cbf":
            pts = []
            for i, o in enumerate(self.parcela["obstaculos"]):
                xa, xb = (L["xmin"], L["xmax"]) if i % 2 == 0 else (L["xmax"], L["xmin"])
                pts += [(xa, o["y"], H), (xb, o["y"], H)]
        else:
            pts = ruta_serpentin(L["xmin"], L["xmax"], L["ymin"], L["ymax"], H, self.traslape, self.fov)
        self.ruta = pts
        self.fases = [("despegue", [(x0, y0, z0), (x0, y0, H)], self.vel_z),
                      ("traslado", [(x0, y0, H), pts[0]], self.vel),
                      ("serpentin" if self.modo != "cbf" else "pasadas_cbf", pts, self.vel),
                      ("regreso", [pts[-1], (x0, y0, H)], self.vel)]
        if H > 2.0:
            self.fases.append(("descenso", [(x0, y0, H), (x0, y0, 1.5)], 1.5 * self.vel_z))
        self.get_logger().info(f"ruta: {len(pts)} puntos, {longitud(pts):.1f} m")

    def _siguiente_fase(self):
        if not self.fases:
            self.fase = "aterrizaje"
            return
        nombre, pts, v = self.fases.pop(0)
        self.fase = nombre
        self.ref = Referencia(pts, v)
        self.s_ref = 0.0
        self.ctrl.reiniciar()
        self.get_logger().info(f"fase: {nombre} ({self.ref.total:.1f} m a {v} m/s)")

    # ---------------------------------------------------------------- lazo
    def _paso(self):
        ahora = self.get_clock().now().nanoseconds * 1e-9
        if self.p is None or ahora <= 0.0 or not self.state.connected:
            return
        if self.t0 is None:
            self.t0 = ahora
        dt = 0.0 if self.t_prev is None else ahora - self.t_prev
        self.t_prev = ahora
        if self.fase == "espera":
            self._publicar((0.0, 0.0, 0.0))
            if ahora - self.t0 < 3.0:
                return
            if self.state.mode != "OFFBOARD":
                self._pedir(self.cli_modo, SetMode.Request(custom_mode="OFFBOARD"))
            elif not self.state.armed:
                self._pedir(self.cli_arm, CommandBool.Request(value=True))
            else:
                self._planear()
                self._siguiente_fase()
            return
        if dt <= 0.0:          # sin pose nueva desde el último ciclo
            return
        if self.fase == "aterrizaje":
            if self.state.mode != "AUTO.LAND":
                self._pedir(self.cli_modo, SetMode.Request(custom_mode="AUTO.LAND"))
            self._registrar(ahora, self.p, (math.nan,) * 3, (0, 0, 0), (0, 0, 0), False)
            if not self.state.armed:
                self._terminar()
            return

        r, vr, fin = self.ref.en(self.s_ref)
        e = [r[k] - self.p[k] for k in range(3)]
        # avance de la referencia: normal si el error es menor que la holgura, se frena si no
        n_e = math.sqrt(sum(x * x for x in e))
        self.s_ref += dt * max(0.0, min(1.0, 2.0 - n_e / self.holgura))
        de = [vr[k] - self.v[k] for k in range(3)]
        u = self.ctrl(e, de, (0.0, 0.0, 0.0), dt)
        v_nom = [vr[k] + self.tau * u[k] for k in range(3)]
        if self.usar_cbf:
            v_cmd, activo = self.cbf.filtrar(self.p, v_nom)
        else:
            v_cmd, activo = v_nom, False
        self._publicar(tuple(v_cmd))
        self._registrar(ahora, r, v_nom, v_cmd, e, activo)
        if ahora - getattr(self, "_ult_log", -1e9) >= 5.0:
            self._ult_log = ahora
            self.get_logger().info(f"t={ahora - self.t0:6.1f} s  p=({self.p[0]:.1f}, {self.p[1]:.1f}, {self.p[2]:.1f})  "
                                   f"ref=({r[0]:.1f}, {r[1]:.1f}, {r[2]:.1f})  cbf={'sí' if activo else 'no'}")
        if fin and math.dist(self.p, r) < 0.5:
            self._siguiente_fase()

    def _registrar(self, ahora, r, v_nom, v_cmd, e, activo):
        p = self.p
        self.filas.append(dict(t=round(ahora - self.t0, 3), fase=self.fase, x=p[0], y=p[1], z=p[2],
                               x_ref=r[0], y_ref=r[1], z_ref=r[2], vx=self.v[0], vy=self.v[1], vz=self.v[2],
                               vx_nom=v_nom[0], vy_nom=v_nom[1], vz_nom=v_nom[2],
                               vx_cmd=v_cmd[0], vy_cmd=v_cmd[1], vz_cmd=v_cmd[2],
                               cbf_activo=int(activo), d_min=self.cbf.distancia_minima(p)))

    def _terminar(self, completa=True):
        if not self.filas:
            return
        with open(self.salida + ".csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(self.filas[0].keys()))
            w.writeheader()
            w.writerows(self.filas)
        fases_ruta = ("serpentin", "pasadas_cbf")
        err = [math.hypot(f["x_ref"] - f["x"], f["y_ref"] - f["y"]) for f in self.filas if f["fase"] in fases_ruta]
        errz = [abs(f["z_ref"] - f["z"]) for f in self.filas if f["fase"] in fases_ruta]
        dmin = min(f["d_min"] for f in self.filas)
        res = dict(completa=completa, fase_final=self.fase, modo=self.modo, controlador=self.nombre_ctrl, cbf=self.usar_cbf, altura_m=self.altura,
                   velocidad_ms=self.vel, traslape=self.traslape, mundo=self.parcela["mundo"],
                   puntos_ruta=len(getattr(self, "ruta", [])),
                   longitud_ruta_m=round(longitud(self.ruta), 2) if getattr(self, "ruta", None) else None,
                   duracion_s=round(self.filas[-1]["t"] - next((f["t"] for f in self.filas if f["fase"] == "despegue"),
                                                               self.filas[0]["t"]), 1),
                   error_xy_rms_m=round(math.sqrt(sum(x * x for x in err) / len(err)), 3) if err else None,
                   error_xy_max_m=round(max(err), 3) if err else None,
                   error_z_rms_m=round(math.sqrt(sum(x * x for x in errz) / len(errz)), 3) if errz else None,
                   muestras_cbf_activo=sum(f["cbf_activo"] for f in self.filas),
                   distancia_min_obstaculo_m=None if math.isinf(dmin) else round(dmin, 3))
        with open(self.salida + "_resumen.json", "w") as f:
            json.dump(res, f, indent=2, ensure_ascii=False)
        self.get_logger().info(("misión terminada: " if completa else "misión interrumpida: ")
                               + json.dumps(res, ensure_ascii=False))
        self.filas = []
        if completa:
            raise SystemExit


def main():
    rclpy.init()
    n = Mision()
    try:
        rclpy.spin(n)
    except SystemExit:
        pass
    except KeyboardInterrupt:
        n._terminar(completa=False)      # guarda lo que se alcanzó a registrar
    finally:
        n.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
