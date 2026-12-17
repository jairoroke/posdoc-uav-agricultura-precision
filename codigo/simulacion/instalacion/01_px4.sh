#!/usr/bin/env bash
# PX4 v1.15.4 con SITL para Gazebo (gz). Instala Gazebo Harmonic con el script de PX4.
set -euo pipefail
PX4_DIR="${PX4_DIR:-$HOME/PX4-Autopilot}"
[ -d "$PX4_DIR" ] || git clone --recursive --branch v1.15.4 https://github.com/PX4/PX4-Autopilot.git "$PX4_DIR"
bash "$PX4_DIR/Tools/setup/ubuntu.sh" --no-nuttx
cd "$PX4_DIR" && make px4_sitl
echo "PX4 compilado. Prueba rápida: cd $PX4_DIR && make px4_sitl gz_x500"
