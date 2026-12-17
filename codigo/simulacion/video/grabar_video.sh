#!/usr/bin/env bash
# Graba una misión con dos cámaras de Gazebo y arma un MP4.
# Uso: MODO=levantamiento CONTROLADOR=pid bash video/grabar_video.sh [salida.mp4]
# Sin pantalla usa Xvfb y render por software (lento pero funciona).
set -uo pipefail
AQUI="$(cd "$(dirname "$0")/.." && pwd)"
PX4_DIR="${PX4_DIR:-$HOME/PX4-Autopilot}"
MUNDO_BASE="${MUNDO_BASE:-parcela_maiz_mazorca}"
MODO="${MODO:-levantamiento}"; CONTROLADOR="${CONTROLADOR:-pid}"
TMPV="${TMPV:-$(mktemp -d)}"
SALIDA_MP4="${1:-$AQUI/video/simulacion_${MODO}_${CONTROLADOR}.mp4}"
python3 "$AQUI/video/preparar_camaras.py" --px4 "$PX4_DIR" --mundo "$MUNDO_BASE" --salida "$TMPV/frames"
trap 'python3 "$AQUI/video/preparar_camaras.py" --px4 "$PX4_DIR" --restaurar; kill $SUBS 2>/dev/null' EXIT
if [ -z "${DISPLAY:-}" ]; then
  Xvfb :99 -screen 0 1280x1024x24 >/dev/null 2>&1 & export DISPLAY=:99; sleep 2
  export LIBGL_ALWAYS_SOFTWARE=1
fi
W="${MUNDO_BASE}_video"
# Gazebo solo guarda imágenes de una cámara si alguien está suscrito a su tema
( for t in "/world/$W/model/camara_general/link/l/sensor/general/image" \
           "/world/$W/model/tarot_f450_0/link/base_link/sensor/persecucion/image"; do
    ( until gz topic -l 2>/dev/null | grep -qx "$t"; do sleep 2; done; gz topic -e -t "$t" > /dev/null ) &
  done; wait ) &
SUBS=$!
MUNDO="$W" PARCELA="$AQUI/mundos/obstaculos_${MUNDO_BASE}.json" MODO="$MODO" CONTROLADOR="$CONTROLADOR" \
  SALIDA="$TMPV/corrida" TIEMPO_MAX="${TIEMPO_MAX:-1500}" bash "$AQUI/ejecutar_simulacion.sh"
pkill -f "gz topic -e -t /world/$W" 2>/dev/null
if [ "$MODO" = "cbf" ]; then TIT="Filtro CBF: pasadas a 1 m que rodean las plantas altas · $CONTROLADOR"
else TIT="Levantamiento en serpentín a 10 m · $CONTROLADOR · PX4 SITL + Gazebo + ROS 2"; fi
python3 "$AQUI/video/armar_video.py" "$TMPV/frames" "$SALIDA_MP4" --titulo "$TIT" --inicio "${INICIO:-0}"
cp "$TMPV/corrida/trayectoria_resumen.json" "${SALIDA_MP4%.mp4}_resumen.json" 2>/dev/null || true
echo "video: $SALIDA_MP4   (cuadros en $TMPV/frames)"
