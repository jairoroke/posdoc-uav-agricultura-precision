from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration as LC
from launch_ros.actions import Node

from launch.conditions import LaunchConfigurationEquals as Igual

# El reloj de Gazebo llega a ROS 2 por /clock y la misión usa ese reloj (use_sim_time).
# puente_reloj:=ros_gz usa ros_gz_bridge (instalación con apt); puente_reloj:=python usa
# el puente propio reloj_gz (instalación con conda/RoboStack).
PUENTES = [
    Node(package="ros_gz_bridge", executable="parameter_bridge", output="log",
         arguments=["/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock"], condition=Igual("puente_reloj", "ros_gz")),
    Node(package="mision_levantamiento", executable="reloj_gz", output="log",
         condition=Igual("puente_reloj", "python")),
]

ARGS = {"puente_reloj": "ros_gz", "modo": "levantamiento", "controlador": "pid", "altura": "10.0", "velocidad": "2.0",
        "traslape": "0.60", "usar_cbf": "true", "archivo_parcela": "", "salida": "~/resultados_sim/corrida"}


def generate_launch_description():
    mision = Node(package="mision_levantamiento", executable="mision", output="screen",
              parameters=[{"use_sim_time": True, "modo": LC("modo"), "controlador": LC("controlador"),
                           "altura": LC("altura"), "velocidad": LC("velocidad"),
                           "traslape": LC("traslape"), "usar_cbf": LC("usar_cbf"),
                           "archivo_parcela": LC("archivo_parcela"), "salida": LC("salida")}])
    # al terminar la misión se cierra todo el launch (incluido el puente del reloj)
    fin = RegisterEventHandler(OnProcessExit(target_action=mision, on_exit=[EmitEvent(event=Shutdown())]))
    return LaunchDescription([DeclareLaunchArgument(k, default_value=v) for k, v in ARGS.items()]
                             + PUENTES + [mision, fin])
