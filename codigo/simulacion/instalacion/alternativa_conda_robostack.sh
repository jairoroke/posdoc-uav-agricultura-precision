#!/usr/bin/env bash
# Ruta alternativa sin apt (la que se usó para probar esta reconstrucción en un
# contenedor donde packages.ros.org y packages.osrfoundation.org estaban bloqueados):
# ROS 2 Jazzy, Gazebo Harmonic, ros_gz y MAVROS desde conda-forge + RoboStack.
set -euo pipefail
PREFIJO="${PREFIJO:-$HOME/ros_env}"
MM="${MM:-$HOME/.local/bin/micromamba}"
if [ ! -x "$MM" ]; then
  mkdir -p "$(dirname "$MM")"
  curl -Ls https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xvj -C "$(dirname "$MM")/.." bin/micromamba
fi
export MAMBA_ROOT_PREFIX="${MAMBA_ROOT_PREFIX:-$HOME/.mamba}"
"$MM" create -y -p "$PREFIJO" -c conda-forge -c robostack-jazzy \
  python=3.12 ros-jazzy-ros-base ros-jazzy-ros-gz ros-jazzy-mavros ros-jazzy-mavros-extras \
  colcon-common-extensions pytest compilers cmake ninja make empy=3.3.4 kconfiglib \
  jinja2 pyyaml jsonschema future pyserial numpy matplotlib gz-msgs10-python
"$PREFIJO/bin/pip" install pyros-genmsg
# Geoides para MAVROS
sudo mkdir -p /usr/local/share/GeographicLib/geoids
curl -sSL -o /tmp/egm96-5.tar.bz2 https://sourceforge.net/projects/geographiclib/files/geoids-distrib/egm96-5.tar.bz2/download
sudo tar xjf /tmp/egm96-5.tar.bz2 -C /usr/local/share/GeographicLib/
cat <<MSG
Entorno listo. Para usarlo:
  eval "\$($MM shell hook -s bash)"; micromamba activate $PREFIJO
Para compilar PX4 v1.15.4 en este entorno hicieron falta:
  export CMAKE_POLICY_VERSION_MINIMUM=3.5
  export CXXFLAGS="-Wno-error=deprecated-declarations"
  (cd PX4-Autopilot/platforms/nuttx/NuttX/nuttx && git tag -f nuttx-11.0.0)   # si el clon es superficial
En este entorno ros_gz_bridge no carga (abseil distinto); ejecutar_simulacion.sh usa
entonces el puente propio del reloj (PUENTE_RELOJ=python).
MSG
