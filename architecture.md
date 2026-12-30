# Report-aligned architecture

The four objectives are Design, AprilTag room verification, Simulation, and Integration. See the [README](README.md) for the architecture diagram and reproducible development steps, and [Phase 2 traceability](docs/report-alignment.md) for what is demonstrated versus planned.

## Simulation ROS 2 interfaces

| Interface | Producer → consumer | Purpose |
| --- | --- | --- |
| /scan | LiDAR → Cartographer and Nav2 costmaps | Range stream |
| /odom, /imu/data_raw | Base and IMU → EKF | Motion inputs |
| /odometry/filtered | EKF → Cartographer, Nav2 | Fused motion estimate |
| /tf | EKF and selected mapper/localizer → consumers | map → odom → base_footprint → sensor transforms |
| /map | Cartographer occupancy grid / SLAM Toolbox / map server → costmaps | Occupancy grid |
| /front_camera/image_raw, /front_camera/camera_info | Camera → detector | Images and calibrated projection |
| /tag_detections | Detector → experimental task manager | Per-frame JSON with ID and calibrated distance |
| /delivery/submit | Guest UI / Vapi → task manager | Acknowledged, validated intake with replay cache |
| /delivery/request | Confirmable typed request → experimental task manager | Structured intent only |
| /delivery/operator_event | Staff → task manager | Confirm, loaded, picked_up, cancel pre-dispatch, status |
| /delivery/status | Task manager → operator | State and transition history (simulation only) |
| NavigateToPose | Task manager → Nav2 | Simulation navigation goal |
| /cmd_vel | Nav2 / teleop → Gazebo (default) or optional simulation-only final guard | Requested velocity |
| /cmd_vel_guarded (opt-in) | Guard → Gazebo differential-drive plugin | Bounded velocity, zero for stale/invalid data or nearby LiDAR returns |

A conceptual ROS room-lookup service, speech pipeline, durable audit logging, guest notification channel, and multi-floor transfer are future work. The current registry is shared directly as a configuration file, not a remote service. No LLM has access to velocity commands. See [integration](docs/integration.md).


## Physical interfaces

The Raspberry Pi is the main ROS 2 SBC. The ESP32 MCU publishes ultrasonic and raw MPU telemetry over USB serial; the Pi runs the [ESP32 sensor bridge](hotel_robot_hardware/hotel_robot_hardware/esp32_sensor_bridge.py), USB camera and official YDLIDAR SDK/driver. Cartographer uses laser-only scan matching because the normal Johnson motors have no confirmed encoders. Its local odom TF is the input to the experimental scan-derived odometry publisher, not the simulated EKF. Physical Nav2 planning requires a measured URDF and calibrated Nav2 config. Its /cmd_vel is isolated from the optional four-channel bench driver, which receives only /manual_cmd_vel. Details and actual commissioning requirements are in [physical hardware documentation](docs/hardware.md).

The [voice and guest application](docs/voice-and-guest-app.md) uses optional cloud Vapi speech, local TinyLlama structured interpretation and a dedicated ROS 2 service with a guest preview and staff confirmation gate. The physical launch is proposal-only.
