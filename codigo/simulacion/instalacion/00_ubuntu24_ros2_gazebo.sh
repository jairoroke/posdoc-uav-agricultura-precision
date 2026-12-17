#!/usr/bin/env bash
# Ruta recomendada: Ubuntu 24.04 + ROS 2 Jazzy + Gazebo Harmonic (apt).
# Instala ROS 2 Jazzy, el puente ros_gz, MAVROS y los datos de GeographicLib.
set -euo pipefail
sudo apt-get update
sudo apt-get install -y curl gnupg lsb-release software-properties-common git python3-pip
sudo add-apt-repository -y universe
# Repositorio de ROS 2 (paquete oficial ros2-apt-source)
VER=$(curl -s https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest | grep -F tag_name | awk -F\" '{print $4}')
curl -L -o /tmp/ros2-apt-source.deb \
  "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${VER}/ros2-apt-source_${VER}.$(. /etc/os-release && echo $VERSION_CODENAME)_all.deb"
sudo dpkg -i /tmp/ros2-apt-source.deb
sudo apt-get update
sudo apt-get install -y ros-jazzy-desktop ros-dev-tools \
  ros-jazzy-ros-gz ros-jazzy-mavros ros-jazzy-mavros-extras python3-pytest
# Geoides para MAVROS (sin esto el nodo se cierra al arrancar)
sudo /opt/ros/jazzy/lib/mavros/install_geographiclib_datasets.sh
grep -q "/opt/ros/jazzy/setup.bash" ~/.bashrc || echo "source /opt/ros/jazzy/setup.bash" >> ~/.bashrc
echo "ROS 2 Jazzy listo. Sigue con 01_px4.sh"
