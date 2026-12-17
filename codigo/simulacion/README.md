# Simulación de la misión de levantamiento (ROS 2 + PX4 + Gazebo)

> **Es una reconstrucción.** El paquete original de la actividad A1
> (`sim_autonomia_actualizado.zip`, con el que se obtuvo la corrida 7) no está en
> este repositorio. Esta carpeta lo rehace a partir de la descripción del informe
> de A1 con componentes oficiales (ROS 2 Jazzy, Gazebo Harmonic, PX4 v1.15.4,
> MAVROS) y se probó completa sin pantalla. Sus números **no** son los de la
> corrida 7.

## Qué contiene

| Carpeta | Contenido |
|---|---|
| `instalacion/` | `00_ubuntu24_ros2_gazebo.sh` (ROS 2 Jazzy, ros_gz, MAVROS por apt), `01_px4.sh` (PX4 v1.15.4 y Gazebo Harmonic), `02_mundo_vehiculo_ws.sh` (mundos, Tarot F450, compilación y pruebas). `alternativa_conda_robostack.sh` es la ruta sin apt que se usó para probarla. |
| `mundos/generar_mundo_parcela.py` | Parcela de maíz: 50 surcos, 2293 plantas (0.80 m entre surcos, 0.50 m entre plantas), etapa `cogollo` o `mazorca` (2739 mazorcas). Tres plantas altas de 1.20, 1.50 y 1.35 m con colisión, usadas como obstáculos. Origen geográfico en San Antonio Sabanillas, Cardonal, Hgo. Escribe el SDF en PX4 y `obstaculos_<mundo>.json`. |
| `vehiculos/tarot_f450/` | `modelo_jairo/` es el modelo de Gazebo del Tarot F450 exportado del ensamble de Fusion (Tarot_450_Green): mallas STL de brazos rojos y blancos, patas de 163 mm, caja de acrílico con la Jetson Orin Nano, Cube Orange, GPS Here3 en mástil, antenas y cámara Survey3; 2.348 kg. `generar_modelo_tarot.py` lo pasa al formato de PX4 (sensores y plugins con los nombres del x500) y `instalar_tarot_px4.sh` lo agrega a PX4 junto con el airframe `4450_gz_tarot_f450`. |
| `ros2_ws/src/mision_levantamiento/` | Paquete ROS 2 (ament_python): planificador en serpentín, controladores PID y NFTSMC, filtro CBF de dos capas, nodo OFFBOARD por MAVROS, puente del reloj de Gazebo y 13 pruebas pytest. |
| `ejecutar_simulacion.sh` | Arranca Gazebo, PX4 SITL, MAVROS y la misión; guarda trayectoria, resumen y figura. |
| `video/` | `grabar_video.sh` graba una misión con dos cámaras de Gazebo (una sigue al dron y otra ve toda la parcela) y arma el MP4 con `armar_video.py`. Sin pantalla usa Xvfb y render por software. |
| `scripts/graficar_corrida.py` | Figura de planta, altura y error de una corrida. |
| `resultados/` | Tres corridas de prueba (CSV, resumen JSON, figura y registro de la misión). |

## Misión

1. Despegue a la altura de vuelo (1 m/s).
2. Traslado al inicio de la parcela y serpentín a lo largo de los surcos a 2 m/s.
   El espaciado entre carriles sale de la huella de la Survey3W (FOV de 87°) y del
   traslape lateral: a 10 m y 60 % son 7.59 m (4 carriles, 110 m de ruta).
3. Regreso, descenso a 1.5 m y aterrizaje en `AUTO.LAND`.

Lazo de control: la referencia avanza a velocidad constante (se frena si el dron
se atrasa más de 1.5 m). El controlador (PID o NFTSMC) calcula la aceleración del
doble integrador y se manda a PX4 como velocidad `v_ref + τ·u` (τ = 0.5 s) por
`/mavros/setpoint_raw/local`. Antes pasa por el filtro CBF:

* **Capa 1, obstáculos:** `h = ‖p_xy − c‖² − (r + 0.8)²` con `ḣ ≥ −α h`, solo si el
  dron está por debajo de la planta + 0.5 m. Si el dron llega de frente al centro,
  se agrega una componente tangente (no cambia `h`) para rodear el obstáculo.
* **Capa 2, envolvente:** altura mínima y máxima, y velocidad horizontal ≤ 4 m/s.

Las restricciones se resuelven como QP (mínima corrección) con el método de
Hildreth, sin librerías externas. La misión usa el reloj de Gazebo (`/clock`,
`use_sim_time`), así que no depende de qué tan rápido corra la computadora.

## Uso

```bash
# Ubuntu 24.04
bash instalacion/00_ubuntu24_ros2_gazebo.sh
bash instalacion/01_px4.sh
bash instalacion/02_mundo_vehiculo_ws.sh

# Levantamiento a 10 m con PID (por defecto) o NFTSMC
MUNDO=parcela_maiz_mazorca VEHICULO=tarot_f450 CONTROLADOR=nftsmc bash ejecutar_simulacion.sh
# Prueba del filtro CBF: pasadas a 1 m que cruzan por el centro de las 3 plantas altas
MODO=cbf CONTROLADOR=pid bash ejecutar_simulacion.sh
# Con ventana de Gazebo
HEADLESS=0 bash ejecutar_simulacion.sh
```

Gazebo se arranca aparte y PX4 se conecta en modo `PX4_GZ_STANDALONE=1`, porque el
mundo con mazorcas (~7300 piezas visuales) tarda unos segundos en cargar y PX4
solo espera 1 s al crear el modelo.

## Corridas de prueba (parcela con mazorcas, Tarot F450)

Tiempo de simulación. Error = distancia horizontal entre el dron y la referencia
durante el serpentín (o las pasadas).

| Corrida | Altura | Duración | Error xy RMS | Error xy máx | Error z RMS | Distancia mínima a planta alta |
|---|---|---|---|---|---|---|
| `lev_pid` | 10 m | 86.0 s | 0.52 m | 1.36 m | 0.31 m | 12.4 m (CBF inactiva) |
| `lev_nftsmc` | 10 m | 122.7 s | 0.48 m | 1.24 m | 0.35 m | 13.2 m (CBF inactiva) |
| `cbf_pid` | 1 m | 143.0 s | 0.51 m | 1.74 m | 0.22 m | 0.98 m (margen pedido 0.80 m) |

Las dos corridas a 10 m se hicieron antes de agregar la componente tangente y de
subir el margen de 0.6 a 0.8 m; a esa altura la capa 1 no actúa, así que no
cambian. El serpentín duró lo mismo con ambos controladores (55 s); la corrida
con NFTSMC es más larga porque el descenso final tardó 47 s: con estas ganancias
el NFTSMC se acerca lento al último punto (la fase termina a menos de 0.5 m).

## Video

```bash
MODO=cbf CONTROLADOR=pid bash video/grabar_video.sh            # → video/simulacion_cbf_pid.mp4
MODO=levantamiento CONTROLADOR=pid bash video/grabar_video.sh
```

El script agrega las cámaras a una copia del mundo (`<mundo>_video.sdf`) y una cámara de persecución al modelo del Tarot. El modelo original se restaura al terminar. Los videos ya grabados están en [`medios/simulacion/`](../../medios/simulacion/) y usan el modelo `modelo_jairo` (Tarot F450 de Fusion). Con ese modelo: levantamiento a 10 m con PID en 87.9 s, error xy RMS 0.48 m y máximo 1.27 m; CBF a 1 m con PID en 135.9 s, error xy RMS 0.53 m y distancia mínima a planta alta 1.01 m. La tabla de arriba es de las corridas previas con el modelo derivado del x500.

## Probado con

ROS 2 Jazzy, Gazebo Sim 8.10 (Harmonic), PX4 v1.15.4, MAVROS 2 y Python 3.12,
instalados con conda-forge/RoboStack en Linux x86-64, sin pantalla.
