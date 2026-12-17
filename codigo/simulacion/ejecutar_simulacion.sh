#!/usr/bin/env bash
# Corre la simulación completa sin pantalla: PX4 SITL + Gazebo + MAVROS + misión.
#
# Variables (todas opcionales):
#   MUNDO=parcela_maiz_mazorca | parcela_maiz_cogollo
#   VEHICULO=tarot_f450 | x500
#   MODO=levantamiento | cbf          (cbf: pasadas a baja altura sobre las 3 plantas altas)
#   CONTROLADOR=pid | nftsmc
#   ALTURA=10.0  VELOCIDAD=2.0  TRASLAPE=0.60  USAR_CBF=true
#   HEADLESS=1   (0 abre la ventana de Gazebo)
#   PUENTE_RELOJ=ros_gz | python   (por defecto python si hay un entorno conda activo)
#   PX4_DIR=~/PX4-Autopilot  WS_DIR=<este repo>/codigo/simulacion/ros2_ws
#   SALIDA=resultados/<fecha>_<modo>_<controlador>
# Ejemplo:
#   MUNDO=parcela_maiz_mazorca VEHICULO=tarot_f450 CONTROLADOR=nftsmc bash ejecutar_simulacion.sh
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
MUNDO="${MUNDO:-parcela_maiz_mazorca}"
VEHICULO="${VEHICULO:-tarot_f450}"
MODO="${MODO:-levantamiento}"
CONTROLADOR="${CONTROLADOR:-pid}"
if [ "$MODO" = "cbf" ]; then ALTURA="${ALTURA:-1.0}"; VELOCIDAD="${VELOCIDAD:-1.0}"; fi
ALTURA="${ALTURA:-10.0}"; VELOCIDAD="${VELOCIDAD:-2.0}"; TRASLAPE="${TRASLAPE:-0.60}"
USAR_CBF="${USAR_CBF:-true}"
# Puente del reloj de Gazebo: ros_gz (apt) o python (conda/RoboStack)
if [ -z "${PUENTE_RELOJ:-}" ]; then
  if [ -n "${CONDA_PREFIX:-}" ]; then PUENTE_RELOJ=python; else PUENTE_RELOJ=ros_gz; fi
fi
export HEADLESS="${HEADLESS:-1}"
PX4_DIR="${PX4_DIR:-$HOME/PX4-Autopilot}"
WS_DIR="${WS_DIR:-$AQUI/ros2_ws}"
SALIDA="${SALIDA:-$AQUI/resultados/$(date +%Y%m%d_%H%M%S)_${MODO}_${CONTROLADOR}}"
TIEMPO_MAX="${TIEMPO_MAX:-600}"
mkdir -p "$SALIDA"
PARCELA="${PARCELA:-$AQUI/mundos/obstaculos_${MUNDO}.json}"
[ -f "$PARCELA" ] || { echo "Falta $PARCELA: corre mundos/generar_mundo_parcela.py"; exit 1; }
set +u; [ -f "$WS_DIR/install/setup.bash" ] && source "$WS_DIR/install/setup.bash"; set -u

PIDS=()
limpiar() {
  for p in "${PIDS[@]}"; do kill -INT -- -"$p" 2>/dev/null; done
  sleep 2
  for p in "${PIDS[@]}"; do kill -KILL -- -"$p" 2>/dev/null; done
  pkill -x px4 2>/dev/null; pkill -f "gz sim" 2>/dev/null
}
trap limpiar EXIT

echo "[1/4] Gazebo con el mundo $MUNDO"
# El mundo con mazorcas tiene ~7 300 piezas visuales y Gazebo tarda unos segundos en
# cargarlo; por eso se arranca aparte y PX4 se conecta en modo "standalone".
export GZ_SIM_RESOURCE_PATH="$PX4_DIR/Tools/simulation/gz/models:$PX4_DIR/Tools/simulation/gz/worlds"
GZ_OPC="-r -v 1"; [ "$HEADLESS" = "1" ] && GZ_OPC="-s $GZ_OPC"
setsid gz sim $GZ_OPC "$PX4_DIR/Tools/simulation/gz/worlds/$MUNDO.sdf" > "$SALIDA/gazebo.log" 2>&1 &
PIDS+=($!)
for i in $(seq 1 120); do
  it=$(timeout 3 gz topic -e -t /world/$MUNDO/stats -n 1 2>/dev/null | awk '/^iterations/{print $2}')
  [ -n "$it" ] && [ "$it" -gt 500 ] && break; sleep 1
done
echo "      Gazebo listo (iteración ${it:-?})"

echo "[2/4] PX4 SITL ($VEHICULO)"
# PX4 necesita una entrada estándar abierta; sin ella llena el registro con el prompt pxh>.
( cd "$PX4_DIR" && exec setsid bash -c "tail -f /dev/null | PX4_GZ_STANDALONE=1 PX4_GZ_WORLD=$MUNDO make px4_sitl gz_$VEHICULO" ) \
  > "$SALIDA/px4.log" 2>&1 &
PIDS+=($!)
for i in $(seq 1 180); do grep -q "Startup script returned successfully" "$SALIDA/px4.log" && break; sleep 1; done
grep -q "Startup script returned successfully" "$SALIDA/px4.log" || { echo "PX4 no arrancó; ver $SALIDA/px4.log"; exit 1; }

echo "[3/4] MAVROS"
setsid ros2 launch mavros px4.launch fcu_url:=udp://:14540@127.0.0.1:14580 > "$SALIDA/mavros.log" 2>&1 &
PIDS+=($!)
sleep 8
# PX4 tarda unos segundos en converger el estimador (yaw); se espera a que acepte armar
for i in $(seq 1 60); do grep -q "Ready for takeoff" "$SALIDA/px4.log" && break; sleep 1; done
sleep 10

echo "[4/4] Misión: modo=$MODO controlador=$CONTROLADOR altura=$ALTURA m v=$VELOCIDAD m/s cbf=$USAR_CBF"
timeout "$TIEMPO_MAX" ros2 launch mision_levantamiento mision.launch.py \
  modo:=$MODO controlador:=$CONTROLADOR altura:=$ALTURA velocidad:=$VELOCIDAD traslape:=$TRASLAPE \
  usar_cbf:=$USAR_CBF puente_reloj:=$PUENTE_RELOJ archivo_parcela:="$PARCELA" salida:="$SALIDA/trayectoria" 2>&1 | tee "$SALIDA/mision.log"

if [ -f "$SALIDA/trayectoria.csv" ]; then
  python3 "$AQUI/scripts/graficar_corrida.py" "$SALIDA" --parcela "$PARCELA" || true
  echo "Resultados en $SALIDA"
else
  echo "La misión no terminó; revisa $SALIDA/*.log"; exit 1
fi
