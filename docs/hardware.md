# Physical robot: hardware stack and ROS 2 integration

The team clarified the actual electronics after the Phase 2 report. The Raspberry Pi is the **single-board computer (SBC)** running Linux and ROS 2. The ESP32 is the **microcontroller** for ultrasonic sensors and the MPU inertial sensor. The USB webcam and YDLIDAR are connected to the Pi. Four ordinary Johnson geared DC motors are driven through motor-driver boards. No wheel encoders are confirmed; do not claim wheel feedback or encoder odometry. Two dual-channel H-bridges are the reference four-channel implementation, subject to checking the actual driver model and wiring.

| Component | Function | Connection / ROS interface |
|---|---|---|
| Raspberry Pi (previously identified as Pi 5) | Main computation: ROS 2, perception, Cartographer, Nav2 | Linux USB, ROS DDS, motor interface (reference GPIO adapter) |
| ESP32 | Sensor timing and I2C acquisition | USB serial JSON telemetry to Pi; 115200 baud reference protocol |
| Two front ultrasonic modules | Short-range proximity | ESP32 trigger/echo reference; /ultrasonic/front_left and /ultrasonic/front_right |
| MPU sensor | Acceleration and angular velocity | ESP32 I2C; /imu/data_raw; MPU6050 reference profile, verify model |
| YDLIDAR (X2 profile from earlier testing) | 360-degree 2D distance measurements | USB serial; official YDLIDAR SDK + ROS 2 Humble driver; /scan |
| USB webcam on upper tier | Door-tag detection, not depth sensing | UVC/V4L2; /front_camera/image_raw and /front_camera/camera_info |
| Four normal Johnson DC gearmotors | Four-wheel skid-steer/differential motion | Four driver channels; left two and right two share target direction/speed |
| Motor-driver boards | Switch motor supply and direction | Reference two dual H-bridges with PWM/IN1/IN2 per channel; actual topology, current and control wiring not yet confirmed |

Additional visible components in report photos included a 16×2 LCD, battery/power bank, MDF tiers and metal chassis; LCD control/power wiring was not specified. The CAD envelope is approximately 138 × 178 × 192 mm, **not measured physical prototype dimensions**. The simulated 0.35 × 0.35 × 0.80 m chassis is a development model.

## Data and control flow

```mermaid
flowchart LR
    UL[Left ultrasonic] --> E[ESP32 MCU]
    UR[Right ultrasonic] --> E
    MPU[MPU over I2C] --> E
    E -->|USB serial JSON| BR[Pi: ESP32 bridge]
    BR -->|Range topics| CM[Nav2 costmaps]
    BR -->|Raw IMU| DIAG[IMU diagnostics / future calibrated fusion]
    Y[YDLIDAR X2] -->|USB serial| SDK[Upstream YDLIDAR SDK + ROS 2 driver]
    SDK -->|LaserScan /scan| SLAM[Cartographer 2D scan matching]
    SLAM -->|/map + TF| CM
    SLAM -->|local odom TF| O[Scan-derived odometry estimate]
    O --> CM
    C[USB camera] --> U[usb_cam]
    U --> A[AprilTag 36h11 detection]
    CM --> N[Nav2 goal planning and /cmd_vel]
    N --> G[Hardware motion NOT connected by default]
    M[Manual commissioning /manual_cmd_vel] --> D[Optional four-channel driver]
    D --> H[2 dual-channel H-bridges - reference]
    H --> W[4 Johnson motors]
```

### ESP32 sensor acquisition

The reference Arduino sketch in [firmware/esp32_sensors](../firmware/esp32_sensors/esp32_sensors.ino) initializes a two-module trigger/echo configuration and MPU6050 over I2C. The sketch includes the proposed DevKit pin assignment below. Confirm the actual board, MPU model/address and voltage levels before enabling the firmware. If using 5 V ultrasonic echo outputs, use compatible level shifting to 3.3 V; never feed 5 V into an ESP32 GPIO. Confirm motor and sensor power supplies, shared signal reference as required, fuse/protection and EMI suppression.

Each ultrasonic reading converts measured round-trip echo time to metres using d = t × 343 m/s / 2. A timeout is unknown, not open space. Sensors are triggered sequentially to reduce acoustic cross-talk. The MPU6050 reference configuration reads signed accelerometer and gyro registers and converts counts to m/s² and rad/s at ±2g and ±250°/s. The firmware uses receive-time synchronization at the Pi, roughly 7–8 packets/second in this initial profile; accurate high-rate IMU fusion needs separate sampling and timestamp calibration.

Example serial line (illustrative data, not a measurement):

```json
{"v":1,"left_m":0.45,"right_m":null,"accel_mps2":[0,0,9.81],"gyro_radps":[0,0,0.01]}
```

The bridge uses nonblocking serial, bounded lines, protocol validation and reconnection. It publishes fresh, finite sensor data only, with ROS sensor-data QoS. Unavailable ranges are skipped instead of interpreted as free space. IMU orientation is marked unavailable; raw MPU measurements are **not** a GPS or position estimate. Axis alignment, offsets, real range limits, field of view, noise covariance and timing must be calibrated.

### YDLIDAR driver and scan mapping

Install the upstream [YDLidar-SDK](https://github.com/YDLIDAR/YDLidar-SDK) and [ydlidar_ros2_driver Humble branch](https://github.com/YDLIDAR/ydlidar_ros2_driver/tree/humble), not a generic RPLIDAR driver. The installer creates a separate overlay to keep simulation independent of physical dependencies. The [X2 launch profile](../hotel_robot_navigation/config/ydlidar_x2.yaml) follows the upstream X2 profile and [SDK model table](https://github.com/YDLIDAR/YDLidar-SDK/blob/master/doc/Dataset.md): 115200 baud, triangle model, 3 kHz samples, single-channel serial, no intensity, 0.1–8 m range; frequency is an initial 6 Hz request, not a measured or guaranteed rate. X2 rotation speed is hardware/PWM dependent. Check the model label, connector, serial adapter and scan orientation before changing these settings. Use device-specific stable USB paths (or carefully defined udev rules), not ambiguous ttyUSB numbering.

The normal Johnson motors do not provide confirmed encoders. Simulation retains wheel odometry + EKF. The physical development configuration instead uses lidar-only Cartographer scan matching and lets Cartographer publish map→odom→base_footprint. A scan-derived estimate computes twist from successive local odom TF poses and publishes /odometry/filtered for Nav2; it does not broadcast TF or pretend to be encoder/EKF feedback. The IMU is available separately for diagnostics; it is not fused until mounting, bias and timing are verified. This approach is experimental and can drift or lose tracking in repetitive corridors. Do not run autonomous motion without validated localization, motion feedback and independent safety controls.

### USB camera and AprilTag

The webcam is a normal USB color camera. usb_cam publishes image_raw and camera_info in the front_camera namespace; the detector decodes AprilTag family 36h11. Supply a real camera calibration YAML URL and surveyed tag sizes and room poses. The detector only reports calibrated distances where valid; it cannot infer depth from the camera alone. The physical frame in the measured URDF must match the actual upper-tier camera and optical axis.

### Motor control

The supplied four-motor adapter is an **optional reference for four independently wired PWM/IN1/IN2 channels** (typically two dual H-bridges). It is not a claim about the installed driver model, pin map, or whether the physical driver control currently comes from Pi GPIO or ESP32. If the actual driver uses a different interface, implement that adapter instead. Do not use the old L298N/encoder/three-ultrasonic Pi GPIO nodes; they are legacy prototypes.

For a skid-steer model, v_left = v − ωL/2 and v_right = v + ωL/2, where L is the measured effective track. A calibrated scale converts those requested side velocities into bounded PWM duty; each side drives front and rear motor channels. This is **open loop**, so motor speed depends on load, supply and slip. No fake odometry is produced. The reference driver starts disabled, disables PWM before direction reversal, and drops commands after 250 ms without a fresh message. Software watchdogs cannot replace an independent emergency stop, physical power isolation or driver hardware watchdog. Test safely with drive wheels raised first and correct motor polarity. Size the driver and power supply for motor stall current; record driver model, ratings, actual pinout and measured track/velocity. The example motor config contains proposed pins and a provisional 20% duty cap, but deliberately leaves the measured track/speed unset and commissioning disabled.

## Proposed reference wiring (not the photographed prototype's verified wiring)

This complete example is for a classic ESP32 DevKit with MPU6050 and trigger/echo ultrasonic modules, plus two dual H-bridge motor-driver boards accepting 3.3 V PWM/direction input. Match the hardware datasheets before connecting; driver-specific supply, logic thresholds and stall-current capacity cannot be inferred.

| ESP32 signal | GPIO | Connection |
|---|---:|---|
| I2C SDA | 21 | MPU SDA (3.3 V-compatible) |
| I2C SCL | 22 | MPU SCL (3.3 V-compatible) |
| Left ultrasonic trigger | 25 | TRIG (check logic compatibility) |
| Left ultrasonic echo | 34 | ECHO through suitable 3.3 V level shifter |
| Right ultrasonic trigger | 26 | TRIG (check logic compatibility) |
| Right ultrasonic echo | 35 | ECHO through suitable 3.3 V level shifter |
| ESP32 USB | USB | Raspberry Pi USB serial |

The MPU module needs a verified 3.3 V-compatible supply/I2C pull-ups. Power each ultrasonic module at its documented voltage and use an appropriate echo divider/level translator where needed. Ground references must be shared within each signal interface. YDLIDAR and the webcam connect to the Pi via their USB adapters; USB bandwidth and current capacity must be checked.

| Motor/driver channel | Pi BCM PWM/EN | Pi BCM IN1 | Pi BCM IN2 | Pi physical header pins (EN, IN1, IN2) |
|---|---:|---:|---:|---|
| Driver 1 A / front left | 12 | 5 | 6 | 32, 29, 31 |
| Driver 1 B / rear left | 13 | 16 | 20 | 33, 36, 38 |
| Driver 2 A / front right | 18 | 23 | 24 | 12, 16, 18 |
| Driver 2 B / rear right | 19 | 25 | 26 | 35, 22, 37 |

Each driver channel connects its two motor output terminals to one Johnson motor. Keep motor power off until each channel's direction and enable behavior have been confirmed; never power motors through the Pi GPIO/header. Use a separate correctly rated motor supply with protection, an accessible hardware emergency disconnect, and suitable ground/logic interfacing. Provide driver-enable pull-downs or equivalent hardware disable so reboot/failure leaves motors off. If the driver's actual interface is not PWM+IN1+IN2 per channel, use a compatible design instead. Ensure board default jumpers do not override enable control. Record the real supply voltage and stall current before sizing the driver, fuse and wiring. Exact supply voltage and current intentionally are not fabricated.

The firmware and [motor channel example](../hotel_robot_navigation/config/motor_channels.example.json) implement these proposed pin names. They are not confirmation of the installed wiring and cannot actuate until explicitly commissioned.

## Install and run on the Raspberry Pi

Ubuntu 22.04 64-bit with ROS 2 Humble; use the existing simulation README for core ROS dependencies. On the Pi:

```bash
sudo apt install -y ros-humble-usb-cam python3-serial
bash scripts/install_ydlidar_humble.sh
source /opt/ros/humble/setup.bash
source "$HOME/ydlidar_humble_ws/install/setup.bash"
colcon build --symlink-install
source install/setup.bash
ls -l /dev/serial/by-id /dev/v4l/by-id
```

If the serial devices need permissions, verify the user's group and appropriate udev permissions; do not globally chmod every serial device. Select the actual device paths from the listing. Flash the reference firmware only after confirming GPIO and voltage; the sketch includes the proposed pinout but will not acquire data until its wiring-verified flag is deliberately enabled. The motor adapter additionally requires a compatible gpiozero pin backend (e.g. lgpio on Pi 5); verify availability for the Pi OS/kernel.

**Sensor-only bringup (no autonomous motion, no GPIO access):**

```bash
ros2 launch hotel_robot_navigation robot_system.launch.py \
  esp32_port:=/dev/serial/by-id/YOUR_ESP32 \
  lidar_port:=/dev/serial/by-id/YOUR_YDLIDAR \
  camera_device:=/dev/v4l/by-id/YOUR_CAMERA
```

Substitute actual paths and supported camera pixel format. Add camera_info_url:=file:///absolute/path/calibration.yaml if available. Check each stream:

```bash
ros2 topic hz /scan
ros2 topic echo /scan --once --qos-reliability best_effort
ros2 topic echo /imu/data_raw --once --qos-reliability best_effort
ros2 topic echo /ultrasonic/front_left --once --qos-reliability best_effort
ros2 topic echo /ultrasonic/front_right --once --qos-reliability best_effort
ros2 topic hz /front_camera/image_raw
ros2 topic echo /front_camera/camera_info --once --qos-reliability best_effort
ros2 topic echo /tag_detections --once
```

The sensor-only launch uses the illustrative URDF unless given a measured one. For all mapping/physical navigation, first measure robot footprint, LiDAR and camera mounts, sensor angles, wheel radius and base geometry; export a verified plain URDF file with the same frame names. Add commissioned_hardware:=true measured_urdf:=/absolute/robot.urdf enable_mapping:=true to the sensor command. Check /map, /odometry/filtered and TF before saving a map. Move the robot by hand in a supervised clear area for first mapping. No drive output is needed.

Optional **planning-only Nav2**: enable_navigation:=true physical_nav2_params:=/absolute/verified_nav2.yaml. Start from the existing simulation config but measure and update footprint, speed, stopping distance, costmap range and recovery parameters. Nav2 output is isolated from physical motors in this launch. For reference bench motor output, enable_motors:=true motor_config:=/absolute/commissioned_driver.json with the validated four-channel configuration. It listens only to /manual_cmd_vel, not autonomous /cmd_vel. No real autonomous delivery is enabled by these options alone. A separate commissioned controller/interlock and test procedure is required before routing autonomous velocity to motor hardware.

## Verification boundary

Static and pure-Python tests check configuration, serial decoding and motor mixing. ESP32 firmware, USB devices, GPIO, Pi platform dependencies, physical scan odometry, Nav2 and autonomous actuation require real-board tests. No encoder hardware, measured navigation accuracy, or fully working autonomous robot is claimed. The report's ₹21,910 estimate is not a verified receipt total.

## Voice and guest application on the Pi

The Pi can additionally host the loopback guest UI and authenticated Vapi bridge with optional Ollama TinyLlama. The physical launch permits only previews, not task dispatch or motor commands; see [voice and guest app setup](voice-and-guest-app.md). Local model performance and network connectivity remain to be tested.
