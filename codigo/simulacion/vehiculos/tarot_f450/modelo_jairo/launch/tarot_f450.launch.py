# Lanza Gazebo Harmonic con el mundo del Tarot F450 y el puente ROS 2 <-> Gazebo.
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import AppendEnvironmentVariable, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    pkg = get_package_share_directory('tarot_f450_gazebo')
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')
    mundo = os.path.join(pkg, 'worlds', 'tarot_f450.sdf')

    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')),
        launch_arguments={'gz_args': '-r ' + mundo}.items(),
    )

    puente = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        parameters=[{
            'config_file': os.path.join(pkg, 'config', 'puente_ros_gz.yaml'),
            'use_sim_time': True,
        }],
        output='screen',
    )

    return LaunchDescription([
        AppendEnvironmentVariable('GZ_SIM_RESOURCE_PATH', os.path.join(pkg, 'models')),
        gz_sim,
        puente,
    ])
