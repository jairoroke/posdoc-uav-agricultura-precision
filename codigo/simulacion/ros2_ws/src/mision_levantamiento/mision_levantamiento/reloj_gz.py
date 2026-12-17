"""Puente mínimo del reloj de Gazebo (/clock de gz-transport) a ROS 2 (/clock).

Hace lo mismo que  ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock
y sirve cuando ros_gz_bridge no carga (por ejemplo, en una instalación con conda
donde la librería abseil no coincide). Necesita los enlaces de Python de
gz-transport13 y gz-msgs10 (paquetes python3-gz-transport13 / gz-msgs10-python).
"""
import rclpy
from rclpy.node import Node
from rosgraph_msgs.msg import Clock as RosClock
from gz.msgs10.clock_pb2 import Clock as GzClock
from gz.transport13 import Node as GzNode


class RelojGz(Node):
    def __init__(self):
        super().__init__("reloj_gz")
        self.pub = self.create_publisher(RosClock, "/clock", 10)
        self.gz = GzNode()
        if not self.gz.subscribe(GzClock, "/clock", self._cb):
            raise RuntimeError("no se pudo suscribir a /clock de Gazebo")
        self.get_logger().info("reenviando /clock de Gazebo a ROS 2")

    def _cb(self, m):
        out = RosClock()
        out.clock.sec = m.sim.sec
        out.clock.nanosec = m.sim.nsec
        self.pub.publish(out)


def main():
    rclpy.init()
    n = RelojGz()
    try:
        rclpy.spin(n)
    except KeyboardInterrupt:
        pass
