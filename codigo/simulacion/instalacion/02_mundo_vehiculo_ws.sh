#!/usr/bin/env bash
# Genera los mundos de la parcela, instala el Tarot F450 en PX4 y compila el paquete ROS 2.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")/.." && pwd)"
PX4_DIR="${PX4_DIR:-$HOME/PX4-Autopilot}"
python3 "$AQUI/mundos/generar_mundo_parcela.py" --etapa mazorca --px4 "$PX4_DIR"
python3 "$AQUI/mundos/generar_mundo_parcela.py" --etapa cogollo --px4 "$PX4_DIR"
PX4_DIR="$PX4_DIR" bash "$AQUI/vehiculos/tarot_f450/instalar_tarot_px4.sh"
set +u; source /opt/ros/jazzy/setup.bash 2>/dev/null || true; set -u
cd "$AQUI/ros2_ws" && colcon build
( cd "$AQUI/ros2_ws/src/mision_levantamiento" && python3 -m pytest -q test )
echo "Listo. Corre:  bash $AQUI/ejecutar_simulacion.sh"
