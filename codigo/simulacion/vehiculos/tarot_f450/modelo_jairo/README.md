# tarot_f450_gazebo

Modelo del Tarot F450 para **Gazebo Harmonic** con **ROS 2 Jazzy**, sacado del ensamble de Fusion:
marco DJI F450 con patas de 163 mm encimadas sobre los pies de fábrica, motores Holybro 2216 KV920 con hélices 1045,
ESC T-Motor AIR 20A, Cube Orange sobre su carrier board, Jetson Orin Nano en caja de acrílico transparente, GPS Here3 en mástil y cámara MAPIR Survey3 al frente.

Masa total: **2.4 kg** (el dato que diste). Autopiloto: ninguno todavía; los motores se mandan por velocidad.

## Qué trae

```
tarot_f450_gazebo/
├── models/tarot_f450/        modelo SDF (model.sdf, model.config) y mallas STL en metros
├── worlds/tarot_f450.sdf     mundo con suelo, sol, coordenadas GPS y los sistemas de sensores
├── config/puente_ros_gz.yaml puente ROS 2 <-> Gazebo
├── launch/tarot_f450.launch.py
├── package.xml, CMakeLists.txt
└── README.md
```

## Compilar y lanzar

```bash
# Requisitos (Ubuntu 24.04): ROS 2 Jazzy, Gazebo Harmonic y el puente ros_gz
sudo apt install ros-jazzy-ros-gz ros-jazzy-actuator-msgs

mkdir -p ~/ros2_ws/src && cp -r tarot_f450_gazebo ~/ros2_ws/src/
cd ~/ros2_ws && colcon build --packages-select tarot_f450_gazebo
source install/setup.bash
ros2 launch tarot_f450_gazebo tarot_f450.launch.py
```

Sin ROS (solo Gazebo):

```bash
export GZ_SIM_RESOURCE_PATH=$GZ_SIM_RESOURCE_PATH:$(pwd)/tarot_f450_gazebo/models
gz sim -r tarot_f450_gazebo/worlds/tarot_f450.sdf
```

## Probar los motores

Velocidad para flotar con 2.4 kg: **712 rad/s** por motor (6800 rpm). Arriba de eso sube.

```bash
# Desde Gazebo
gz topic -t /tarot_f450/command/motor_speed --msgtype gz.msgs.Actuators -p 'velocity:[712, 712, 712, 712]'
# Desde ROS 2 (con el launch corriendo)
ros2 topic pub --once /tarot_f450/command/motor_speed actuator_msgs/msg/Actuators "{velocity: [712.0, 712.0, 712.0, 712.0]}"
```

Sin controlador, en lazo abierto se va a inclinar y desplazar: el centro de masa no está exactamente bajo el centro de empuje.
Para volar en serio hace falta tu controlador (por ROS 2) o un autopiloto (ArduPilot SITL o PX4 SITL).

## Tópicos (ROS 2)

| Tópico | Tipo | Qué es |
|---|---|---|
| `/tarot_f450/command/motor_speed` | actuator_msgs/msg/Actuators | entrada: velocidad de los 4 motores en rad/s |
| `/tarot_f450/imu` | sensor_msgs/msg/Imu | IMU en la Cube Orange, 250 Hz |
| `/tarot_f450/air_pressure` | sensor_msgs/msg/FluidPressure | barómetro en la Cube Orange, 50 Hz |
| `/tarot_f450/magnetometer` | sensor_msgs/msg/MagneticField | brújula del Here3, 100 Hz |
| `/tarot_f450/navsat` | sensor_msgs/msg/NavSatFix | GPS del Here3, 8 Hz (máximo del Here3) |
| `/tarot_f450/survey3/image` y `/camera_info` | sensor_msgs/msg/Image, CameraInfo | cámara Survey3 mirando hacia abajo, 5 Hz |
| `/tarot_f450/odometry` | nav_msgs/msg/Odometry | estado real (pose y velocidades), 50 Hz |
| `/tarot_f450/joint_states` | sensor_msgs/msg/JointState | giro de las hélices |
| `/clock` | rosgraph_msgs/msg/Clock | reloj de la simulación |

## Convenciones

- `base_link` está en el centro de la cara inferior de la placa inferior. X hacia adelante, Y a la izquierda, Z hacia arriba.
- Centro de masa: (4.3, -0.6, 22.8) mm. Las puntas de las patas quedan a 131.2 mm debajo del origen; el mundo lo pone a 0.135 m de altura.
- Motores en orden Quad X, el mismo de PX4 y ArduPilot:

| Motor | Eslabón | Posición | Giro (visto desde arriba) |
|---|---|---|---|
| 0 | rotor_0 | adelante derecha | antihorario (ccw) |
| 1 | rotor_1 | atrás izquierda | antihorario (ccw) |
| 2 | rotor_2 | adelante izquierda | horario (cw) |
| 3 | rotor_3 | atrás derecha | horario (cw) |

## Masas

| Pieza | Cantidad | Masa total (g) | De dónde sale |
|---|---|---|---|
| Marco DJI F450 (2 placas y 4 brazos) | 6 | 282.0 | Ficha DJI F450: 282 g de marco; repartido entre placas y brazos por volumen |
| Motor Holybro 2216-920KV | 4 | 252.0 | ficha de tienda: 63 g |
| Jetson Orin Nano Developer Kit | 1 | 174.0 | foro NVIDIA: 0.174 kg; inercia como caja de su envolvente |
| ESC T-Motor AIR 20A | 4 | 84.0 | T-Motor: 21 g con cable |
| MAPIR Survey3 (con bateria) | 1 | 76.0 | MAPIR: 76 g con bateria |
| Cube Orange | 1 | 73.0 | GetFPV (Standard Set): 73 g; no aclara si incluye la carrier [COMPLETAR: pesar] |
| Here3 | 1 | 48.8 | ficha: 48.8 g |
| Carrier board ADS-B de la Cube | 1 | 45.0 | Robu.in: 45 g aprox. [COMPLETAR: pesar] |
| Caja de acrilico (modelada) | 1 | 116.8 | ESTIMADO: volumen x acrilico 1.19 g/cm3 |
| Pata 163 mm | 4 | 88.4 | ESTIMADO: volumen de tu STL x PLA 1.24 g/cm3 (100 % relleno) |
| Case impreso de la Survey3 | 1 | 30.0 | ESTIMADO: volumen x PLA 1.24 g/cm3 |
| Separadores de laton (8 + 4) | 1 | 28.4 | ESTIMADO: volumen x laton 8.5 g/cm3 |
| Base de camara (cajon) | 1 | 21.5 | ESTIMADO: volumen x PLA 1.24 g/cm3 |
| Antenas Wi-Fi (2) | 1 | 16.8 | ESTIMADO: volumen x 1.5 g/cm3 |
| Mastil del GPS | 1 | 13.8 | ESTIMADO: volumen x plastico 1.25 g/cm3 |
| Receptor RC y modulo de potencia | 1 | 13.3 | ESTIMADO: volumen x 1.5 g/cm3 |
| Bateria + cables, tornilleria y lo no modelado | 1 | 984.3 | RESTO para llegar a 2.4 kg (dato de Jairo); geometria de la bateria de referencia |
| Hélices 1045 (eslabones rotor_0 a rotor_3) | 4 | 52.0 | T-Motor T1045: 13 g por hélice (referencia de una 10x4.5) |
| **Total** | | **2400.0** | Dato tuyo: 2.4 kg listo para volar |

**Ojo:** con fichas técnicas y estimados suman 1415.7 g; para llegar a los 2.4 kg que diste faltan **984.3 g**. Los puse en la batería
(misma forma que la batería de referencia de 3S 3000 mAh), junto con cables y tornillería. Si pesas la batería o el dron completo, se corrige.

Inercia de `base_link` respecto a su centro de masa (kg m²): Ixx 0.0180, Iyy 0.0198, Izz 0.0264, Ixy -1.35e-04, Ixz 7.11e-04, Iyz 1.12e-04.
Cada pieza se calculó con su malla (densidad uniforme) y su masa de la tabla; la Jetson, como caja de su envolvente.

## Motores

- Empuje = motorConstant × w², con **motorConstant = 1.1605e-05 N/(rad/s)²**. Sale de la prueba de T-Motor para el motor AIR2216II KV920 con hélice T1045 a 16 V
  (30 %, 35 % y 40 % de acelerador: 1.1495e-05, 1.1597e-05, 1.1723e-05).
- La relación par/empuje de esa misma prueba da 0.0146 a 0.0165 m; se usa **momentConstant = 0.016**, igual que el modelo x500 de PX4.
- Constantes de tiempo (0.0125 s subida, 0.025 s bajada), coeficientes de arrastre y **maxRotVelocity = 1000 rad/s** son los del x500 de PX4
  (mismo tipo de motor 2216 KV920 y hélice 1045).
- Con eso: empuje máximo total 46.4 N, empuje/peso 1.97 y vuelo estacionario al 71 % de la velocidad máxima.
  Los 1000 rad/s corresponden a un 4S; si usas 3S el motor no llega a esa velocidad y hay que bajar `maxRotVelocity` [COMPLETAR].

## Colisiones

Son cajas simples (placas, caja de la Jetson, batería, cámara y los 4 brazos) y una esfera de 5 mm en la punta de cada pata, con fricción 1.0.
Las hélices no tienen colisión. Las mallas son solo visuales.

## Pendientes [COMPLETAR]

- Masa real de la batería (o del dron completo) y número de celdas.
- Masa real de la Cube Orange y de su carrier: GetFPV da 73 g para el Standard Set sin aclarar si incluye la carrier, y Robu da 45 g aprox. para la carrier ADS-B; se usaron 73 g + 45 g.
- Cuál Survey3 va montada: el modelo usa el campo de visión de la **Survey3N (41°)**; para la **Survey3W** cambia `horizontal_fov` a 1.5184 (87°).
- Coordenadas y altitud de la parcela en `worlds/tarot_f450.sdf` (ahora: poblado de Ixmiquilpan, altitud 0 m).
- Hélices reales: si no son 10x4.5, cambia `motorConstant`.
- Texto exacto del crédito a la SECIHTI según el convenio (cláusula cuarta, inciso f).

## Cómo se revisó

No pude correr Gazebo en mi entorno. Se revisó que los XML sean válidos, que todas las mallas existan, que masas e inercias sean físicamente
posibles (definidas positivas y con la desigualdad del triángulo) y se armó una vista del modelo leyendo el propio `model.sdf`
para confirmar orientación y posiciones. Pruébalo en tu Ubuntu antes de usarlo para resultados.

## Mallas de terceros

Las mallas vienen de CAD de terceros (marco F450 de GrabCAD, Cube Orange y carrier board de CubePilot, Jetson Orin Nano de NVIDIA, Here3 de CubePilot,
antenas y batería de GrabCAD) más piezas modeladas a mano (ESC, caja, mástil, cámara y base). Úsalas solo internamente; revisa las
condiciones de cada fuente antes de publicar el paquete.

## Créditos

Trabajo de la estancia posdoctoral en el CDA-IPN con apoyo de la SECIHTI. [COMPLETAR: leyenda exacta según el convenio.]

## Fuentes

- DJI F450, peso del marco 282 g: https://www.getfpv.com/discontinued/dji-flamewheel-f450-basic-kit.html
- Holybro 2216-920KV, 63 g: https://aws.robu.in/?p=1429634
- T-Motor T1045 (13 g) y prueba AIR2216II KV920 + T1045: https://store.tmotor.com/goods.php?id=1220
- T-Motor AIR 20A, 21 g con cable: https://uav-en.tmotor.com/2023/Air-Gear_0328/858.html
- Cube Orange, 73 g (Standard Set): https://www.getfpv.com/cubepilot-the-cube-orange-standard-set.html
- Carrier ADS-B, 45 g aprox.: https://robu.in/product/adsb-carrier-board ; misma huella que la carrier estándar: https://ardupilot.org/copter/docs/common-thecubeorange-overview.html
- Plano de la carrier estándar (Cube + carrier = 31.42 mm de alto): https://docs.cubepilot.org/carrier-boards/standard-carrier-board-footprint-and-dimensions
- Jetson Orin Nano Developer Kit, 0.174 kg: https://forums.developer.nvidia.com/t/general-questions-about-jetson-nano-orin-8gb-and-jetson-nano-super/324971
- Here3, 48.8 g y 8 Hz: https://www.getfpv.com/cubepilot-here3-can-gnss-gps-module.html ; modelos 3D de CubePilot (Here3, Cube y carrier): https://docs.cubepilot.org/3d-printing/cubepilot-product-3d-model
- MAPIR Survey3, 76 g con batería: https://pr.mono.ipros.com/en/klv/product/detail/2001236924 ; lentes de 41° y 87°: https://seesense.eu/products/cameras/multispectral/mapir-survey3-multispectral-camera-with-87-lens/
- Modelo x500 de PX4 (constantes del motor, ruido de sensores): https://github.com/PX4/PX4-gazebo-models/tree/main/models
- Ixmiquilpan, coordenadas: https://en.wikipedia.org/wiki/Ixmiquilpan
