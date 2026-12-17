#!/usr/bin/env bash
# Instala el Tarot F450 en un árbol de PX4 v1.15.x y recompila SITL.
# Uso: PX4_DIR=~/PX4-Autopilot bash instalar_tarot_px4.sh
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
PX4_DIR="${PX4_DIR:-$HOME/PX4-Autopilot}"
python3 "$AQUI/generar_modelo_tarot.py" --px4 "$PX4_DIR"
AF="$PX4_DIR/ROMFS/px4fmu_common/init.d-posix/airframes"
cp "$AQUI/4450_gz_tarot_f450" "$AF/"
grep -q "4450_gz_tarot_f450" "$AF/CMakeLists.txt" || \
  sed -i 's/^\(\s*\)4001_gz_x500$/\14001_gz_x500\n\14450_gz_tarot_f450/' "$AF/CMakeLists.txt"
grep -n "4450_gz_tarot_f450" "$AF/CMakeLists.txt"
cd "$PX4_DIR" && make px4_sitl
echo "Listo: ahora puedes correr  make px4_sitl gz_tarot_f450"
